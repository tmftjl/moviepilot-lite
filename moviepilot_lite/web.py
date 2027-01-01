# -*- coding: utf-8 -*-
"""
Web 后台（端口 3000）：
    GET  /                       状态总览页（KPI + 目录路由 + 整理历史 + 实时日志）
    GET  /settings               设置页（编辑 config.yaml，含实时模板预览 & 连通性测试）
    POST /settings               保存设置（支持表单 POST 与 AJAX JSON）
    POST /restart                重启服务（使设置生效）
    GET  /icon.png               应用图标（CasaOS 卡片也用，缺失时回退内置 SVG）
    GET  /static/<file>          前端静态资源（app.css / app.js）
    GET  /api/status             兼容旧版 JSON 状态
    GET  /api/dashboard          仪表盘实时轮询 JSON（目录 / 历史 / 日志 / 统计）
    POST /api/test               TMDB / Jellyfin 连通性测速
    POST /api/preview-template   重命名模板实时渲染预览
    POST /api/validate-category  分类策略 YAML 实时校验与规则解析
    POST /api/trigger-refresh    手动触发 Jellyfin 媒体库刷新
    GET  /healthz                健康检查
可选访问密码：settings.web.password（留空 = 不登录，仅在局域网自用时建议留空）。
"""
import base64
import html
import json
import os
import re
import shutil
import signal
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import yaml

from . import __title__, __version__
from .config import Config
from .jellyfin import JellyfinClient
from .logger import get_logger
from .template import TemplateError, render_template
from .tmdb import TmdbClient, TmdbError

log = get_logger("web")

CONFIG_HEADER = "# MoviePilot-Lite 配置文件（由 Web 设置页保存生成）\n"
ASSET_VERSION = "2.0.11"

_LOG_LINE_RE = re.compile(
    r"^\[(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})\]\s+\[([A-Z]+)\]\s+\[([^\]]+)\]\s*(.*)$"
)

_FALLBACK_ICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">'
    '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
    '<stop offset="0%" stop-color="#8b7bff"/><stop offset="100%" stop-color="#5b46e8"/>'
    '</linearGradient></defs>'
    '<rect width="64" height="64" rx="16" fill="url(#g)"/>'
    '<circle cx="32" cy="32" r="18" fill="none" stroke="rgba(255,255,255,0.28)" stroke-width="2.5"/>'
    '<path d="M26 22.5 L44 32 L26 41.5 Z" fill="#ffffff" stroke="#ffffff" stroke-width="2" stroke-linejoin="round"/>'
    '<circle cx="46" cy="18" r="4" fill="#38bdf8"/>'
    '</svg>'
)

_STATIC_MIME = {
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
}


def _project_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _static_dir():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


def _load_raw(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa
        return {}


def _dump_raw(path, data):
    text = CONFIG_HEADER + yaml.safe_dump(
        data, allow_unicode=True, sort_keys=False, default_flow_style=False
    )
    tmp = path + ".part"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def _as_int(v, default):
    try:
        return int(str(v).strip())
    except Exception:  # noqa
        return default


def _bool(v):
    return str(v).strip().lower() in ("1", "true", "on", "yes")


def _split_exts(v):
    return [x.strip().lower() for x in re.split(r"[\s,;]+", str(v or "")) if x.strip()]


def _parse_log_lines(lines):
    parsed = []
    for raw_line in lines:
        line = raw_line.rstrip("\r\n")
        m = _LOG_LINE_RE.match(line)
        if m:
            parsed.append({
                "ts": m.group(1),
                "level": m.group(2),
                "module": m.group(3),
                "msg": m.group(4),
                "raw": line,
            })
        elif line.strip():
            if parsed:
                parsed[-1]["msg"] += "\n" + line
                parsed[-1]["raw"] += "\n" + line
            else:
                parsed.append({
                    "ts": "",
                    "level": "INF",
                    "module": "sys",
                    "msg": line,
                    "raw": line,
                })
    return parsed


def _parse_category_struct(data):
    out = {"movie": [], "tv": []}
    if not isinstance(data, dict):
        return out
    for kind in ("movie", "tv"):
        sec = data.get(kind)
        if not isinstance(sec, dict):
            continue
        for name, conds in sec.items():
            rules = []
            if isinstance(conds, dict):
                for k, v in conds.items():
                    rules.append({"key": str(k), "val": "" if v is None else str(v)})
            out[kind].append({"name": str(name), "rules": rules})
    return out


def _load_category_names(category_path):
    try:
        with open(category_path, "r", encoding="utf-8", errors="replace") as f:
            data = yaml.safe_load(f) or {}
    except Exception:  # noqa
        return []
    names = []
    if isinstance(data, dict):
        for kind in ("movie", "tv"):
            sec = data.get(kind)
            if isinstance(sec, dict):
                for name in sec.keys():
                    s = str(name)
                    if s not in names:
                        names.append(s)
    return names


def _load_history_summary(history, limit=80):
    all_rows = []
    try:
        with open(history.path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    all_rows.append(json.loads(line))
                except Exception:  # noqa
                    continue
    except OSError:
        all_rows = []

    today_prefix = time.strftime("%Y-%m-%d")
    today = 0
    movies = 0
    tv = 0
    for h in all_rows:
        t = str(h.get("time") or "")
        if t.startswith(today_prefix):
            today += 1
        mt = str(h.get("media_type") or "")
        if mt == "电影":
            movies += 1
        elif mt == "电视剧":
            tv += 1

    recent = list(reversed(all_rows[-limit:]))
    return {
        "stats": {
            "total": len(all_rows),
            "today": today,
            "movies": movies,
            "tv": tv,
        },
        "recent": recent,
    }


def apply_settings_form(raw, form):
    """把设置页表单（扁平 key -> value）写回配置 dict。返回 (raw, errors)。"""
    raw = json.loads(json.dumps(raw or {}))
    errors = []
    settings = raw.get("settings") or {}

    def g(k, d=""):
        v = form.get(k, d)
        return v.strip() if isinstance(v, str) else v

    settings["tmdb_api_key"] = g("tmdb_api_key")
    settings["tmdb_lang"] = g("tmdb_lang") or "zh-CN"
    settings["tmdb_api_domain"] = g("tmdb_api_domain") or "api.themoviedb.org"
    settings["tmdb_image_domain"] = g("tmdb_image_domain") or "image.tmdb.org"
    settings["proxy_host"] = g("proxy_host")
    settings["default_sub"] = g("default_sub") or "zh-cn"
    settings["monitor_interval"] = _as_int(g("monitor_interval", "3"), 3)
    settings["stable_seconds"] = _as_int(g("stable_seconds", "6"), 6)
    settings["transfer_type"] = g("transfer_type") or "move"
    settings["overwrite_mode"] = g("overwrite_mode") or "size"
    # 重命名模板不在控制台显示（仅 config.yaml 手动改）；表单未提交时保留原值
    if "movie_rename_format" in form:
        settings["movie_rename_format"] = g("movie_rename_format")
    if "tv_rename_format" in form:
        settings["tv_rename_format"] = g("tv_rename_format")
    settings["rmt_mediaext"] = _split_exts(g("rmt_mediaext"))
    settings["rmt_subext"] = _split_exts(g("rmt_subext"))
    for _k in ("custom_identifiers", "customization", "custom_release_groups"):
        if _k in form:
            settings[_k] = [x.strip() for x in g(_k).splitlines() if x.strip()]

    jf = settings.get("jellyfin") or {}
    if "jellyfin_enabled" in form:
        jf["enabled"] = _bool(form.get("jellyfin_enabled"))
    elif "enabled" not in jf:
        jf["enabled"] = True
    jf["host"] = (g("jellyfin_host") or "").rstrip("/")
    jf["apikey"] = g("jellyfin_apikey")
    jf["refresh_delay"] = _as_int(g("jellyfin_refresh_delay", "5"), 5)
    settings["jellyfin"] = jf

    if any(k in form for k in ("web_enabled", "web_host", "web_port", "web_password")):
        web = settings.get("web") or {}
        web["enabled"] = _bool(form.get("web_enabled"))
        web["host"] = g("web_host") or "0.0.0.0"
        web["port"] = _as_int(g("web_port", "3000"), 3000)
        web["password"] = g("web_password")
        web.setdefault("icon", "")
        settings["web"] = web

    if any(k in form for k in ("logging_level", "logging_console", "logging_max_bytes", "logging_backup_count")):
        lg = settings.get("logging") or {}
        lg["level"] = g("logging_level") or "INFO"
        lg["console"] = _bool(form.get("logging_console"))
        lg["max_bytes"] = _as_int(g("logging_max_bytes", str(10 * 1024 * 1024)), 10 * 1024 * 1024)
        lg["backup_count"] = _as_int(g("logging_backup_count", "7"), 7)
        settings["logging"] = lg
    raw["settings"] = settings

    try:
        count = int(form.get("dir_count", "0"))
    except Exception:  # noqa
        count = 0
    dirs = []
    for i in range(count):
        p = "dir_%d_" % i

        def f(name, d="", _p=p):
            v = form.get(_p + name, d)
            return v.strip() if isinstance(v, str) else v

        d = {
            "name": f("name"),
            "download_path": f("download_path"),
            "library_path": f("library_path"),
            "media_type": f("media_type"),
            "media_category": f("media_category"),
            "monitor_type": f("monitor_type"),
            "monitor_mode": f("monitor_mode") or "fast",
            "transfer_type": f("transfer_type") or "move",
            "overwrite_mode": f("overwrite_mode") or "size",
            "renaming": _bool(form.get(p + "renaming")),
            "scraping": _bool(form.get(p + "scraping")),
            "notify": _bool(form.get(p + "notify")),
        }
        if not d["download_path"] and not d["library_path"] and not d["name"]:
            continue
        if not d["download_path"] or not d["library_path"]:
            errors.append("目录配置第 %d 行缺少 监控目录 / 媒体库目录" % (i + 1))
            continue
        dirs.append(d)
    raw["directories"] = dirs
    return raw, errors


# Inline SVG icon helper (Lucide-style 24x24 crisp stroke icons)
ICONS = {
    "dashboard": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="9" rx="2"/><rect x="14" y="3" width="7" height="5" rx="2"/><rect x="14" y="12" width="7" height="9" rx="2"/><rect x="3" y="16" width="7" height="5" rx="2"/></svg>',
    "settings": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>',
    "category": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/></svg>',
    "refresh": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 16h5v5"/></svg>',
    "power": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M18.36 6.64a9 9 0 1 1-12.73 0"/><line x1="12" y1="2" x2="12" y2="12"/></svg>',
    "sun": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32l1.41 1.41M2 12h2m16 0h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>',
    "moon": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>',
    "folder": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>',
    "film": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="2" width="20" height="20" rx="2.5"/><line x1="7" y1="2" x2="7" y2="22"/><line x1="17" y1="2" x2="17" y2="22"/><line x1="2" y1="12" x2="22" y2="12"/><line x1="2" y1="7" x2="7" y2="7"/><line x1="2" y1="17" x2="7" y2="17"/><line x1="17" y1="17" x2="22" y2="17"/><line x1="17" y1="7" x2="22" y2="7"/></svg>',
    "tv": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="7" width="20" height="15" rx="2"/><polyline points="17 2 12 7 7 2"/></svg>',
    "globe": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>',
    "server": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="3" width="20" height="8" rx="2"/><rect x="2" y="13" width="20" height="8" rx="2"/><line x1="6" y1="7" x2="6.01" y2="7"/><line x1="6" y1="17" x2="6.01" y2="17"/></svg>',
    "terminal": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>',
    "clock": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>',
    "arrow": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><line x1="5" y1="12" x2="19" y2="12"/><polyline points="13 6 19 12 13 18"/></svg>',
    "search": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>',
    "eye": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>',
    "plus": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>',
    "trash": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg>',
    "up": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="18 15 12 9 6 15"/></svg>',
    "down": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>',
    "check": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>',
    "alert": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
    "copy": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>',
    "zap": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>',
    "save": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/><polyline points="17 21 17 13 7 13 7 21"/><polyline points="7 3 7 8 15 8"/></svg>',
    "book": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>',
    "pause": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="6" y="4" width="4" height="16" rx="1"/><rect x="14" y="4" width="4" height="16" rx="1"/></svg>',
    "play": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="6 4 20 12 6 20 6 4"/></svg>',
    "sliders": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/><line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/><line x1="17" y1="16" x2="23" y2="16"/></svg>',
}


def make_server(cfg, history):
    started_at = time.time()
    web_cfg = cfg.settings.get("web") or {}
    host = web_cfg.get("host") or "0.0.0.0"
    port = int(web_cfg.get("port") or 3000)
    icon_path = web_cfg.get("icon") or ""
    if not icon_path or not os.path.isabs(icon_path):
        icon_path = os.path.join(_project_root(), icon_path or "icon.png")
    log_file = os.path.join(cfg.log_dir, "moviepilot_lite.log")
    static_dir = _static_dir()

    def tail_lines(path, n):
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                return f.readlines()[-n:]
        except OSError:
            return []

    def current_password():
        raw = _load_raw(cfg.config_path)
        return (((raw.get("settings") or {}).get("web") or {}).get("password")) or ""

    def build_dashboard_payload():
        watch_paths = sorted({
            os.path.normpath(d["download_path"])
            for d in cfg.directories
            if d.get("monitor_type") == "monitor" and d.get("download_path")
        })
        jf = cfg.jellyfin
        lg = cfg.settings.get("logging") or {}
        key = cfg.tmdb_api_key
        tmdb_ok = bool(key and "PUT_" not in key and len(key) == 32)
        hist_info = _load_history_summary(history, limit=100)
        log_lines = _parse_log_lines(tail_lines(log_file, 200))
        return {
            "title": __title__,
            "version": __version__,
            "uptime_seconds": int(time.time() - started_at),
            "server_time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "config_path": cfg.config_path,
            "config_problems": cfg.validate(),
            "summary": {
                "watch_paths": watch_paths,
                "dir_count": len(cfg.directories),
                "monitor_count": sum(1 for d in cfg.directories if d.get("monitor_type") == "monitor"),
                "monitor_interval": cfg.get("monitor_interval") or 3,
                "stable_seconds": cfg.get("stable_seconds") or 6,
                "proxy_host": cfg.proxy or "",
                "tmdb_configured": tmdb_ok,
                "tmdb_lang": cfg.get("tmdb_lang") or "zh-CN",
                "tmdb_api_domain": cfg.get("tmdb_api_domain") or "api.themoviedb.org",
                "jellyfin_enabled": bool(jf.get("enabled")),
                "jellyfin_host": jf.get("host") or "",
                "jellyfin_refresh_delay": jf.get("refresh_delay") or 5,
                "log_level": lg.get("level") or "INFO",
            },
            "directories": cfg.directories,
            "stats": hist_info["stats"],
            "history": hist_info["recent"],
            "logs": log_lines,
        }

    class Handler(BaseHTTPRequestHandler):
        server_version = "MoviePilot-Lite"

        def log_message(self, fmt, *args):
            pass

        # -------------------------------------------------------------- utils
        def _wants_json(self):
            accept = (self.headers.get("Accept") or "").lower()
            xrw = (self.headers.get("X-Requested-With") or "").lower()
            return "application/json" in accept or xrw in ("fetch", "xmlhttprequest")

        def _send(self, code, body, ctype="text/html; charset=utf-8", extra=None):
            data = body if isinstance(body, bytes) else body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            try:
                self.wfile.write(data)
            except BrokenPipeError:
                pass

        def _send_json(self, code, obj):
            self._send(
                code,
                json.dumps(obj, ensure_ascii=False),
                "application/json; charset=utf-8",
            )

        def _read_body(self):
            length = _as_int(self.headers.get("Content-Length"), 0)
            if length <= 0:
                return ""
            return self.rfile.read(length).decode("utf-8", errors="replace")

        def _read_json(self):
            raw = self._read_body()
            if not raw:
                return {}
            try:
                data = json.loads(raw)
                return data if isinstance(data, dict) else {}
            except Exception:  # noqa
                return {}

        def _authed(self, path):
            if path in ("/icon.png", "/favicon.ico", "/healthz") or path.startswith("/static/"):
                return True
            pw = current_password()
            if not pw:
                return True
            h = self.headers.get("Authorization") or ""
            if h.startswith("Basic "):
                try:
                    got = base64.b64decode(h[6:]).decode("utf-8").split(":", 1)[1]
                    if got == pw:
                        return True
                except Exception:  # noqa
                    pass
            self._send(
                401,
                "需要登录",
                "text/plain; charset=utf-8",
                {"WWW-Authenticate": 'Basic realm="MoviePilot-Lite"'},
            )
            return False

        def _page(self, page_title, page_sub, active, content_html, header_actions="", page_id="status",
                  show_header=True):
            e = html.escape
            topbar_left = ""
            if show_header:
                topbar_left = (
                    '<div class="topbar-left">'
                    '<h1 class="page-title">%s</h1>'
                    '<p class="page-sub">%s</p>'
                    '</div>' % (e(page_title), e(page_sub)))
            nav_items = [
                ("/", "dashboard", "概览与日志"),
                ("/settings", "settings", "系统设置"),
            ]
            nav_html = []
            for url, ico, label in nav_items:
                act = " active" if url == active else ""
                nav_html.append(
                    '<a href="%s" class="tnav-link%s"><span class="ico">%s</span><span>%s</span></a>'
                    % (url, act, ICONS[ico], e(label))
                )

            return """<!doctype html>
<html lang="zh-CN" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{page_title} · {app_title}</title>
<link rel="icon" href="/icon.png">
<script>
(function(){{
  var t = localStorage.getItem('mp_theme');
  if (t === 'light' || t === 'dark') document.documentElement.setAttribute('data-theme', t);
}})();
</script>
<link rel="stylesheet" href="/static/app.css?v={ver}">
</head>
<body data-page="{page_id}">
<header class="tnav">
  <div class="tnav-inner">
    <a href="/" class="tnav-brand">
      <img src="/icon.png" alt="MoviePilot-Lite" class="tnav-logo">
      <span class="tnav-name">{app_title}</span>
      <span class="tnav-ver">v{app_ver}</span>
    </a>
    <nav class="tnav-links">{nav_html}</nav>
    <div class="tnav-actions">
      <button type="button" class="icon-btn" id="themeToggle" title="切换明暗主题">
        <span class="ico ico-sun">{ico_sun}</span>
        <span class="ico ico-moon">{ico_moon}</span>
      </button>
      <button type="button" class="icon-btn danger" id="restartTrigger" title="重启服务">
        <span class="ico">{ico_power}</span>
      </button>
    </div>
  </div>
</header>

<div class="main-col">
  <header class="topbar">
    {topbar_left}
    <div class="topbar-actions">{header_actions}</div>
  </header>

  <main class="content">
    {content_html}
  </main>
</div>

<!-- Restart Modal -->
<div class="modal-backdrop" id="restartModal" aria-hidden="true">
  <div class="modal-card" role="dialog" aria-modal="true">
    <div class="modal-head">
      <div class="modal-icon warn"><span class="ico">{ico_power}</span></div>
      <div>
        <h3 class="modal-title" id="restartModalTitle">重启 MoviePilot-Lite 服务</h3>
        <p class="modal-desc" id="restartModalDesc">将向当前进程发送 SIGTERM，由 Docker / systemd 自动拉起以应用最新配置。</p>
      </div>
    </div>
    <div class="restart-progress" id="restartProgress" hidden>
      <div class="spinner"></div>
      <div class="restart-progress-text">
        <strong id="restartStage">正在发送重启指令…</strong>
        <span id="restartSub">自动检测服务恢复状态中，请稍候</span>
      </div>
    </div>
    <div class="modal-foot" id="restartModalFoot">
      <button type="button" class="btn btn-secondary" onclick="MP.closeRestartModal()">取消</button>
      <button type="button" class="btn btn-primary" id="confirmRestartBtn" onclick="MP.doRestart()">立即重启</button>
    </div>
  </div>
</div>

<!-- Toast Container -->
<div class="toast-stack" id="toastStack" aria-live="polite"></div>

<script src="/static/app.js?v={ver}"></script>
</body>
</html>""".format(
                page_title=e(page_title),
                page_sub=e(page_sub),
                app_title=e(__title__),
                app_ver=e(__version__),
                ver=ASSET_VERSION,
                page_id=e(page_id),
                nav_html="".join(nav_html),
                ico_sun=ICONS["sun"],
                ico_moon=ICONS["moon"],
                ico_power=ICONS["power"],
                header_actions=header_actions,
                topbar_left=topbar_left,
                content_html=content_html,
            )

        # -------------------------------------------------------------- GET
        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if not self._authed(path):
                return
            if path.startswith("/static/"):
                fname = os.path.basename(path[len("/static/"):])
                ext = os.path.splitext(fname)[1].lower()
                if ext not in _STATIC_MIME:
                    self._send(404, "not found", "text/plain")
                    return
                fpath = os.path.join(static_dir, fname)
                if not os.path.isfile(fpath):
                    self._send(404, "not found", "text/plain")
                    return
                try:
                    with open(fpath, "rb") as f:
                        self._send(200, f.read(), _STATIC_MIME[ext],
                                   {"Cache-Control": "public, max-age=3600"})
                except OSError:
                    self._send(404, "not found", "text/plain")
                return

            if path in ("/icon.png", "/favicon.ico"):
                try:
                    with open(icon_path, "rb") as f:
                        self._send(200, f.read(), "image/png",
                                   {"Cache-Control": "public, max-age=3600"})
                except OSError:
                    self._send(200, _FALLBACK_ICON_SVG, "image/svg+xml",
                               {"Cache-Control": "public, max-age=3600"})
                return

            if path == "/healthz":
                self._send(200, "ok", "text/plain")
                return

            if path == "/api/status":
                self._send_json(200, {
                    "title": __title__,
                    "version": __version__,
                    "config": cfg.config_path,
                    "log_file": log_file,
                    "uptime_seconds": int(time.time() - started_at),
                    "history": history.tail(10),
                })
                return

            if path == "/api/dashboard":
                self._send_json(200, build_dashboard_payload())
                return

            if path == "/":
                self._send(200, self._status_page())
                return
            if path == "/settings":
                self._send(200, self._settings_page())
                return
            self._send(404, "not found", "text/plain")

        # -------------------------------------------------------------- POST
        def do_POST(self):
            path = self.path.split("?", 1)[0]
            if not self._authed(path):
                return

            if path == "/api/test":
                self._handle_api_test()
                return

            if path == "/api/preview-template":
                self._handle_preview_template()
                return

            if path == "/api/validate-category":
                self._handle_validate_category()
                return

            if path == "/api/trigger-refresh":
                self._handle_trigger_refresh()
                return

            body = self._read_body()

            if path == "/settings":
                form = {k: v[0] for k, v in urllib.parse.parse_qs(body, keep_blank_values=True).items()}
                raw, errors = apply_settings_form(_load_raw(cfg.config_path), form)
                if not errors:
                    tmp = cfg.config_path + ".check"
                    _dump_raw(tmp, raw)
                    try:
                        problems = Config(tmp).validate()
                    except Exception as e:  # noqa
                        problems = ["配置无法解析：%s" % e]
                    finally:
                        if os.path.exists(tmp):
                            os.remove(tmp)
                    errors.extend(problems)
                if errors:
                    if self._wants_json():
                        self._send_json(400, {"ok": False, "errors": errors})
                    else:
                        self._send(200, self._settings_page(raw_override=raw, errors=errors))
                    return
                try:
                    shutil.copyfile(cfg.config_path, cfg.config_path + ".bak")
                except Exception:  # noqa
                    pass
                _dump_raw(cfg.config_path, raw)
                log.info("设置已保存（Web 设置页）")
                msg = "设置已保存（旧配置已备份为 config.yaml.bak），重启服务后生效。"
                if self._wants_json():
                    self._send_json(200, {"ok": True, "message": msg, "need_restart": True})
                else:
                    self._send(200, self._message_page(msg, show_restart=True))
                return

            if path == "/restart":
                if self._wants_json():
                    self._send_json(200, {"ok": True, "message": "正在重启服务..."})
                else:
                    self._send(
                        200,
                        "<!doctype html><meta charset='utf-8'><meta http-equiv='refresh' content='6;url=/'>"
                        "<body style='background:#0b0c10;color:#e6e8f0;font-family:system-ui,sans-serif;"
                        "display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0'>"
                        "<div style='text-align:center'><h2>正在重启 MoviePilot-Lite…</h2>"
                        "<p style='color:#9499ad'>6 秒后自动返回概览页</p></div></body>",
                    )
                log.info("收到重启请求（Web），进程退出后由 Docker / systemd 自动拉起")
                threading.Thread(
                    target=lambda: (time.sleep(0.8), os.kill(os.getpid(), signal.SIGTERM)),
                    daemon=True,
                ).start()
                return

            self._send(404, "not found", "text/plain")

        # -------------------------------------------------------------- API handlers
        def _handle_api_test(self):
            payload = self._read_json()
            target = payload.get("target") or "all"
            raw = _load_raw(cfg.config_path)
            s = raw.get("settings") or {}
            jf_raw = s.get("jellyfin") or {}
            result = {}

            if target in ("tmdb", "all"):
                api_key = (payload.get("tmdb_api_key") if "tmdb_api_key" in payload
                           else s.get("tmdb_api_key")) or ""
                lang = payload.get("tmdb_lang") or s.get("tmdb_lang") or "zh-CN"
                api_domain = payload.get("tmdb_api_domain") or s.get("tmdb_api_domain") or "api.themoviedb.org"
                img_domain = payload.get("tmdb_image_domain") or s.get("tmdb_image_domain") or "image.tmdb.org"
                proxy = (payload.get("proxy_host") if "proxy_host" in payload
                         else s.get("proxy_host")) or ""
                proxy = proxy.strip() or None
                if not api_key or "PUT_" in api_key:
                    result["tmdb"] = {"ok": False, "ms": 0, "message": "未填写有效的 TMDB API Key"}
                else:
                    t0 = time.time()
                    try:
                        TmdbClient(api_key, lang, api_domain, img_domain, proxy, timeout=10).ping()
                        ms = int((time.time() - t0) * 1000)
                        via = proxy if proxy else "直连"
                        result["tmdb"] = {"ok": True, "ms": ms, "message": "连接正常（%s）" % via}
                    except TmdbError as e:
                        ms = int((time.time() - t0) * 1000)
                        result["tmdb"] = {"ok": False, "ms": ms, "message": str(e)}
                    except Exception as e:  # noqa
                        ms = int((time.time() - t0) * 1000)
                        result["tmdb"] = {"ok": False, "ms": ms, "message": str(e)}

            if target in ("jellyfin", "all"):
                jf_host = (payload.get("jellyfin_host") if "jellyfin_host" in payload
                           else jf_raw.get("host")) or ""
                jf_key = (payload.get("jellyfin_apikey") if "jellyfin_apikey" in payload
                          else jf_raw.get("apikey")) or ""
                if not jf_host:
                    result["jellyfin"] = {"ok": False, "ms": 0, "message": "未填写 Jellyfin 地址"}
                else:
                    t0 = time.time()
                    try:
                        info = JellyfinClient(jf_host, jf_key, delay=0, timeout=10).ping()
                        ms = int((time.time() - t0) * 1000)
                        prod = info.get("ProductName") or "Jellyfin"
                        ver = info.get("Version") or ""
                        result["jellyfin"] = {
                            "ok": True,
                            "ms": ms,
                            "message": "%s %s 连接正常" % (prod, ver),
                            "product": prod,
                            "version": ver,
                        }
                    except Exception as e:  # noqa
                        ms = int((time.time() - t0) * 1000)
                        result["jellyfin"] = {"ok": False, "ms": ms, "message": str(e)}

            self._send_json(200, result)

        def _handle_preview_template(self):
            payload = self._read_json()
            tpl = payload.get("template") or ""
            kind = payload.get("kind") or "tv"
            if kind == "movie":
                sample = {
                    "title": "铃芽之旅",
                    "year": "2022",
                    "part": "",
                    "videoFormat": "1080p",
                    "fileExt": ".mkv",
                }
            else:
                sample = {
                    "title": "葬送的芙莉莲",
                    "year": "2023",
                    "season": 1,
                    "episode": 12,
                    "season_episode": "S01E12",
                    "part": "",
                    "videoFormat": "1080p",
                    "fileExt": ".mkv",
                }
            try:
                out = render_template(tpl, sample)
                self._send_json(200, {"ok": True, "rendered": out})
            except TemplateError as e:
                self._send_json(200, {"ok": False, "error": str(e)})

        def _handle_validate_category(self):
            payload = self._read_json()
            text = payload.get("content") or ""
            try:
                data = yaml.safe_load(text)
            except Exception as e:  # noqa
                self._send_json(200, {"ok": False, "error": "YAML 语法错误：%s" % e})
                return
            if not isinstance(data, dict) or not ("movie" in data or "tv" in data):
                self._send_json(200, {"ok": False, "error": "需要包含 movie 或 tv 一级分类"})
                return
            self._send_json(200, {"ok": True, "parsed": _parse_category_struct(data)})

        def _handle_trigger_refresh(self):
            jf = cfg.jellyfin
            if not jf.get("enabled") or not jf.get("host"):
                self._send_json(400, {"ok": False, "message": "Jellyfin 未启用或未配置地址"})
                return
            try:
                status = JellyfinClient(
                    jf.get("host"), jf.get("apikey"), delay=0, timeout=10
                ).refresh_library()
                self._send_json(200, {"ok": True, "message": "已触发 Jellyfin 媒体库扫描（HTTP %s）" % status})
            except Exception as e:  # noqa
                self._send_json(500, {"ok": False, "message": "刷新失败：%s" % e})

        # -------------------------------------------------------------- pages
        def _message_page(self, msg, show_restart=False, error=False):
            e = html.escape
            cls = "alert-banner err" if error else "alert-banner ok"
            restart_btn = ""
            if show_restart:
                restart_btn = (
                    '<button type="button" class="btn btn-primary" onclick="MP.openRestartModal()">'
                    '<span class="ico">%s</span><span>立即重启服务生效</span></button>'
                    % ICONS["power"]
                )
            body = """
<div class="card message-card">
  <div class="{cls}">
    <span class="ico">{ico}</span>
    <span>{msg}</span>
  </div>
  <div class="message-actions">
    {restart_btn}
    <a href="/" class="btn btn-secondary">返回概览</a>
    <a href="/settings" class="btn btn-ghost">继续编辑设置</a>
  </div>
</div>""".format(
                cls=cls,
                ico=ICONS["alert"] if error else ICONS["check"],
                msg=e(msg),
                restart_btn=restart_btn,
            )
            return self._page("操作结果", "配置变更反馈", "", body, page_id="message")

        def _status_page(self):
            data = build_dashboard_payload()
            initial_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
            header_actions = """
<div class="live-ctrl">
  <span class="live-pill" id="livePill">
    <i class="live-dot"></i>
    <span id="liveStatusText">实时监控 · 5s</span>
  </span>
  <button type="button" class="btn btn-secondary btn-sm" id="pausePollBtn" onclick="MP.togglePolling()" title="暂停/继续自动刷新">
    <span class="ico" id="pausePollIco">{ico_pause}</span>
    <span id="pausePollLabel">暂停</span>
  </button>
  <button type="button" class="btn btn-primary btn-sm" id="manualRefreshBtn" onclick="MP.refreshDashboard(true)">
    <span class="ico">{ico_refresh}</span>
    <span>刷新</span>
  </button>
</div>""".format(ico_pause=ICONS["pause"], ico_refresh=ICONS["refresh"])

            body = """
<div id="configWarnHost"></div>

<section class="kpi-grid" id="kpiGrid">
  <div class="kpi-card">
    <div class="kpi-top">
      <span class="kpi-label">监控与路由</span>
      <span class="kpi-ico sky">{ico_folder}</span>
    </div>
    <div class="kpi-value" id="kpiDirs">--</div>
    <div class="kpi-sub" id="kpiDirsSub">读取中…</div>
  </div>

  <div class="kpi-card">
    <div class="kpi-top">
      <span class="kpi-label">累计整理入库</span>
      <span class="kpi-ico violet">{ico_film}</span>
    </div>
    <div class="kpi-value" id="kpiTotal">--</div>
    <div class="kpi-sub" id="kpiTotalSub">读取中…</div>
  </div>

  <div class="kpi-card">
    <div class="kpi-top">
      <span class="kpi-label">TMDB 元数据</span>
      <span class="kpi-ico emerald">{ico_globe}</span>
    </div>
    <div class="kpi-value sm" id="kpiTmdb">--</div>
    <div class="kpi-sub" id="kpiTmdbSub">读取中…</div>
  </div>

  <div class="kpi-card">
    <div class="kpi-top">
      <span class="kpi-label">Jellyfin 媒体库</span>
      <span class="kpi-ico amber">{ico_server}</span>
    </div>
    <div class="kpi-value sm" id="kpiJf">--</div>
    <div class="kpi-sub-row">
      <span class="kpi-sub" id="kpiJfSub">读取中…</span>
      <button type="button" class="btn-chip" id="jfQuickRefresh" onclick="MP.triggerJellyfinRefresh()" hidden>
        <span class="ico">{ico_zap}</span>刷新库
      </button>
    </div>
  </div>
</section>

<section class="panel panel-terminal">
  <div class="panel-head wrap-head">
    <div class="panel-title-wrap">
      <span class="panel-ico">{ico_terminal}</span>
      <div>
        <h2>实时运行日志</h2>
        <span class="panel-hint" id="logMetaHint">moviepilot_lite.log · 最近 200 行</span>
      </div>
    </div>
    <div class="panel-tools">
      <div class="search-box sm">
        <span class="ico">{ico_search}</span>
        <input type="text" id="logSearch" placeholder="过滤日志关键字…" oninput="MP.renderLogs()">
      </div>
      <div class="seg-group" id="logLevelFilter">
        <button type="button" class="seg-btn active" data-lvl="">全部</button>
        <button type="button" class="seg-btn lvl-inf" data-lvl="INF">INF</button>
        <button type="button" class="seg-btn lvl-wrn" data-lvl="WRN">WRN</button>
        <button type="button" class="seg-btn lvl-err" data-lvl="ERR">ERR</button>
      </div>
      <button type="button" class="btn btn-secondary btn-sm" id="copyLogsBtn" onclick="MP.copyLogs()" title="复制当前日志">
        <span class="ico">{ico_copy}</span>
      </button>
    </div>
  </div>
  <div class="log-console" id="logConsole"></div>
</section>

<section class="panel">
  <div class="panel-head wrap-head">
    <div class="panel-title-wrap">
      <span class="panel-ico">{ico_clock}</span>
      <div>
        <h2>最近整理记录</h2>
        <span class="panel-hint" id="historyCountHint">显示最新入库记录</span>
      </div>
    </div>
    <div class="panel-tools">
      <div class="search-box">
        <span class="ico">{ico_search}</span>
        <input type="text" id="historySearch" placeholder="搜索片名、分类或路径…" oninput="MP.filterHistory()">
      </div>
      <div class="seg-group" id="historyTypeFilter">
        <button type="button" class="seg-btn active" data-type="">全部</button>
        <button type="button" class="seg-btn" data-type="电视剧">电视剧</button>
        <button type="button" class="seg-btn" data-type="电影">电影</button>
      </div>
    </div>
  </div>
  <div class="history-list" id="historyList"></div>
  <div class="pager" id="historyPager"></div>
</section>


<script id="initialDashboardData" type="application/json">{initial_json}</script>
""".format(
                ico_folder=ICONS["folder"],
                ico_film=ICONS["film"],
                ico_globe=ICONS["globe"],
                ico_server=ICONS["server"],
                ico_zap=ICONS["zap"],
                ico_clock=ICONS["clock"],
                ico_search=ICONS["search"],
                ico_terminal=ICONS["terminal"],
                ico_copy=ICONS["copy"],
                initial_json=initial_json,
            )
            return self._page(
                "运行概览",
                "媒体目录监控、自动识别入库与实时运行日志",
                "/",
                body,
                header_actions=header_actions,
                page_id="status",
                show_header=False,
            )

        def _settings_page(self, raw_override=None, errors=None):
            e = html.escape
            raw = raw_override if raw_override is not None else _load_raw(cfg.config_path)
            s = raw.get("settings") or {}
            jf = s.get("jellyfin") or {}
            web = s.get("web") or {}
            lg = s.get("logging") or {}
            dirs = raw.get("directories") or []
            cat_names = _load_category_names(cfg.category_path)
            tmdb_key = cfg.tmdb_api_key
            tmdb_ready = bool(tmdb_key and "PUT_" not in tmdb_key and len(tmdb_key) == 32)
            proxy_label = cfg.proxy or "直连"
            tmdb_dot = "ok" if tmdb_ready else "warn"
            tmdb_label = "已就绪" if tmdb_ready else "待配置"
            jf_dot = "ok" if jf.get("enabled") else "muted"
            jf_label = "已启用" if jf.get("enabled") else "未启用"

            def field(label, name, val, typ="text", hint="", mono=False, placeholder=""):
                cls = "mono" if mono else ""
                hint_html = '<span class="field-hint">%s</span>' % e(hint) if hint else ""
                return (
                    '<div class="field">'
                    '<label for="f_%s">%s</label>'
                    '<input id="f_%s" class="%s" type="%s" name="%s" value="%s" placeholder="%s">'
                    '%s</div>'
                    % (e(name), e(label), e(name), cls, typ, e(name),
                       e(str(val if val is not None else "")), e(placeholder), hint_html)
                )

            def pwfield(label, name, val, hint="", placeholder=""):
                hint_html = '<span class="field-hint">%s</span>' % e(hint) if hint else ""
                return (
                    '<div class="field">'
                    '<label for="f_%s">%s</label>'
                    '<div class="pw-wrap">'
                    '<input id="f_%s" class="mono" type="password" name="%s" value="%s" autocomplete="off" placeholder="%s">'
                    '<button type="button" class="pw-toggle" onclick="MP.togglePw(this)" title="显示/隐藏"><span class="ico">%s</span></button>'
                    '</div>%s</div>'
                    % (e(name), e(label), e(name), e(name), e(str(val or "")),
                       e(placeholder), ICONS["eye"], hint_html)
                )

            def sel(label, name, val, options, hint=""):
                opts = "".join(
                    '<option value="%s"%s>%s</option>' % (
                        e(v), " selected" if str(val or "") == v else "", e(t)
                    )
                    for v, t in options
                )
                hint_html = '<span class="field-hint">%s</span>' % e(hint) if hint else ""
                return (
                    '<div class="field">'
                    '<label for="f_%s">%s</label>'
                    '<select id="f_%s" name="%s">%s</select>%s</div>'
                    % (e(name), e(label), e(name), e(name), opts, hint_html)
                )

            def switch(label, name, val, desc=""):
                desc_html = '<span class="switch-desc">%s</span>' % e(desc) if desc else ""
                return (
                    '<label class="switch-row">'
                    '<div class="switch-copy"><span class="switch-title">%s</span>%s</div>'
                    '<span class="switch-ctrl">'
                    '<input type="checkbox" name="%s" %s>'
                    '<span class="switch-slider"></span>'
                    '</span></label>'
                    % (e(label), desc_html, e(name), "checked" if val else "")
                )

            err_html = ""
            if errors:
                err_html = (
                    '<div class="alert-banner err"><span class="ico">%s</span>'
                    '<div><strong>保存失败：</strong><ul>%s</ul></div></div>'
                    % (ICONS["alert"], "".join("<li>%s</li>" % e(x) for x in errors))
                )

            var_chips_movie = "".join(
                '<button type="button" class="var-chip" onclick="MP.insertVar(\'f_movie_rename_format\', \'{{%s}}\')">{{%s}}</button>'
                % (v, v)
                for v in ("title", "year", "part", "videoFormat", "fileExt")
            )
            var_chips_tv = "".join(
                '<button type="button" class="var-chip" onclick="MP.insertVar(\'f_tv_rename_format\', \'{{%s}}\')">{{%s}}</button>'
                % (v, v)
                for v in ("title", "year", "season", "episode", "season_episode", "part", "fileExt")
            )

            dirs_norm = []
            for d in dirs:
                dirs_norm.append({
                    "name": d.get("name") or "",
                    "download_path": d.get("download_path") or "",
                    "library_path": d.get("library_path") or "",
                    "media_type": d.get("media_type") or "",
                    "media_category": d.get("media_category") or "",
                    "monitor_type": d.get("monitor_type") if d.get("monitor_type") is not None else "monitor",
                    "monitor_mode": d.get("monitor_mode") or "fast",
                    "transfer_type": d.get("transfer_type") or "move",
                    "overwrite_mode": d.get("overwrite_mode") or "size",
                    "renaming": bool(d.get("renaming", True)),
                    "scraping": bool(d.get("scraping", True)),
                    "notify": bool(d.get("notify", True)),
                })
            dirs_json = json.dumps(dirs_norm, ensure_ascii=False).replace("</", "<\\/")
            dm_cat_opts = "".join('<option value="%s">%s</option>' % (e(c), e(c)) for c in cat_names)

            header_actions = """
<div class="live-ctrl">
  <button type="button" class="btn btn-secondary btn-sm" onclick="MP.openEnvModal()">
    <span class="ico">{ico_server}</span>
    <span>运行环境</span>
  </button>
  <button type="button" class="btn btn-secondary btn-sm" onclick="MP.testConnection('all', this)">
    <span class="ico">{ico_zap}</span>
    <span>一键连通性检测</span>
  </button>
  <button type="button" class="btn btn-primary btn-sm" onclick="MP.submitSettings()">
    <span class="ico">{ico_save}</span>
    <span>保存设置</span>
  </button>
</div>""".format(ico_zap=ICONS["zap"], ico_save=ICONS["save"], ico_server=ICONS["server"])

            body = """
<div id="settingsAlertHost">{err_html}</div>

<form method="post" action="/settings" id="settingsForm" onsubmit="return MP.onSettingsSubmit(event)">
  <section class="panel" id="sec-dirs">
    <div class="panel-head">
      <div class="panel-title-wrap">
        <span class="panel-ico">{ico_folder}</span>
        <div>
          <h2>目录路由（按顺序匹配）</h2>
          <span class="panel-hint">按从上到下的顺序匹配，命中第一条即入库</span>
        </div>
      </div>
      <button type="button" class="btn btn-secondary btn-sm" onclick="MP.openDirModal(-1)">
        <span class="ico">{ico_plus}</span><span>添加规则</span>
      </button>
    </div>
    <input type="hidden" name="dir_count" id="dir_count" value="{dir_len}">
    <div id="dirFields" hidden></div>
    <div class="dir-list" id="dirList"></div>
  </section>


  <div class="two-col">
  <section class="panel" id="sec-tmdb">
    <div class="panel-head">
      <div class="panel-title-wrap">
        <span class="panel-ico">{ico_globe}</span>
        <div>
          <h2>TMDB 与网络</h2>
          <span class="panel-hint">用于标题识别、剧集信息与海报 / NFO 刮削</span>
        </div>
      </div>
      <div class="test-inline">
        <span class="test-badge" id="tmdbTestResult"></span>
        <button type="button" class="btn btn-secondary btn-sm" onclick="MP.testConnection('tmdb', this)">
          <span class="ico">{ico_zap}</span><span>测试</span>
        </button>
      </div>
    </div>
    <div class="form-grid">
      {f_tmdb_key}
      {f_proxy}
    </div>
    <details class="adv">
      <summary>高级选项</summary>
      <div class="form-grid mt-12">
        {f_tmdb_lang}
        {f_tmdb_api}
        {f_tmdb_img}
      </div>
    </details>
  </section>

  <section class="panel" id="sec-jellyfin">
    <div class="panel-head">
      <div class="panel-title-wrap">
        <span class="panel-ico">{ico_server}</span>
        <div>
          <h2>Jellyfin 媒体库刷新</h2>
          <span class="panel-hint">整理完成后延迟通知 Jellyfin 扫描新增内容</span>
        </div>
      </div>
      <div class="test-inline">
        <span class="test-badge" id="jfTestResult"></span>
        <button type="button" class="btn btn-secondary btn-sm" onclick="MP.testConnection('jellyfin', this)">
          <span class="ico">{ico_zap}</span><span>测试</span>
        </button>
      </div>
    </div>
    <div class="form-grid">
      {f_jf_host}
      {f_jf_key}
    </div>
    <details class="adv">
      <summary>高级选项</summary>
      <div class="form-grid mt-12">{f_jf_delay}</div>
    </details>
  </section>
  </div>

  <section class="panel" id="sec-words">
    <div class="panel-head">
      <div class="panel-title-wrap">
        <span class="panel-ico">{ico_book}</span>
        <div>
          <h2>自定义识别词</h2>
          <span class="panel-hint">每行一条：屏蔽词直接写；替换写「原词 =&gt; 替换词」；集偏移写「前定位 &lt;&gt; 后定位 &gt;&gt; EP+1」；组合写「原词 =&gt; 替换词 &amp;&amp; 前定位 &lt;&gt; 后定位 &gt;&gt; EP+1」</span>
        </div>
      </div>
    </div>
    <div class="field">
      <textarea id="f_custom_identifiers" class="mono" name="custom_identifiers" rows="4" spellcheck="false" placeholder="# 示例：&#10;# 无修版 =>&#10;# 某字幕组翻译名 => 正确番名">{custom_identifiers}</textarea>
      <span class="field-hint"># 开头的行视为注释；保存后重启服务生效</span>
    </div>
    <details class="adv">
      <summary>更多</summary>
      <div class="form-grid mt-12">
        <div class="field">
          <label for="f_customization">自定义占位符</label>
          <textarea id="f_customization" class="mono" name="customization" rows="2" spellcheck="false">{customization}</textarea>
        </div>
        <div class="field">
          <label for="f_custom_release_groups">自定义制作组 / 字幕组</label>
          <textarea id="f_custom_release_groups" class="mono" name="custom_release_groups" rows="2" spellcheck="false">{custom_release_groups}</textarea>
        </div>
      </div>
    </details>
  </section>

</form>

<div class="modal-backdrop" id="envModal" aria-hidden="true">
  <div class="modal-card" role="dialog" aria-modal="true">
    <div class="modal-head">
      <div class="modal-icon info"><span class="ico">{ico_server_env}</span></div>
      <div>
        <h3 class="modal-title">运行环境</h3>
        <p class="modal-desc">当前接口与服务状态</p>
      </div>
    </div>
    <div class="env-list">
      <div class="env-row"><span class="env-k">TMDB 接口</span><span class="pill-mini {env_tmdb_dot}"><i class="dot"></i>{env_tmdb_label}</span></div>
      <div class="env-row"><span class="env-k">Jellyfin</span><span class="pill-mini {env_jf_dot}"><i class="dot"></i>{env_jf_label}</span></div>
      <div class="env-row"><span class="env-k">代理</span><span class="env-v mono">{env_proxy}</span></div>
    </div>
    <div class="env-path mono" title="{env_cfg}">{env_cfg}</div>
    <div class="modal-foot">
      <button type="button" class="btn btn-primary" onclick="MP.closeEnvModal()">关闭</button>
    </div>
  </div>
</div>

<script id="initialDirsData" type="application/json">{dirs_json}</script>

<div class="modal-backdrop" id="dirModal" aria-hidden="true">
  <div class="modal-card wide" role="dialog" aria-modal="true">
    <div class="modal-head">
      <div class="modal-icon info"><span class="ico">{ico_folder}</span></div>
      <div>
        <h3 class="modal-title" id="dirModalTitle">添加规则</h3>
        <p class="modal-desc">按顺序匹配，命中第一条即入库</p>
      </div>
    </div>
    <div class="dir-form">
      <div class="field">
        <label>规则名称</label>
        <input type="text" id="dm_name" placeholder="如：动漫库-番剧">
      </div>
      <div class="form-grid">
        <div class="field">
          <label>媒体类型</label>
          <select id="dm_media_type">
            <option value="">全部类型</option><option value="电影">电影</option><option value="电视剧">电视剧</option>
          </select>
        </div>
        <div class="field">
          <label>二级分类</label>
          <select id="dm_media_category">
            <option value="">全部类别</option>{dm_cat_opts}
          </select>
        </div>
      </div>
      <div class="form-grid">
        <div class="field">
          <label>监控目录</label>
          <input type="text" class="mono" id="dm_download_path" placeholder="/DATA/Media/_incoming">
        </div>
        <div class="field">
          <label>入库目录</label>
          <input type="text" class="mono" id="dm_library_path" placeholder="/DATA/Media/Movies">
        </div>
      </div>
      <details class="adv">
        <summary>更多选项</summary>
        <div class="form-grid mt-12">
          <div class="field">
            <label>监控状态</label>
            <select id="dm_monitor_type"><option value="monitor">启用监控</option><option value="">不监控</option></select>
          </div>
          <div class="field">
            <label>监控模式</label>
            <input type="text" id="dm_monitor_mode" placeholder="fast">
          </div>
          <div class="field">
            <label>整理方式</label>
            <select id="dm_transfer_type"><option value="move">move（移动）</option></select>
          </div>
          <div class="field">
            <label>覆盖策略</label>
            <select id="dm_overwrite_mode"><option value="size">size（不同大小覆盖）</option><option value="never">never（已存在跳过）</option></select>
          </div>
        </div>
        <div class="dir-toggles mt-12">
          <label class="toggle-chip"><input type="checkbox" id="dm_renaming"><span class="toggle-track"></span><span>重命名</span></label>
          <label class="toggle-chip"><input type="checkbox" id="dm_scraping"><span class="toggle-track"></span><span>刮削 NFO 与图片</span></label>
          <label class="toggle-chip"><input type="checkbox" id="dm_notify"><span class="toggle-track"></span><span>通知标记（兼容项）</span></label>
        </div>
      </details>
    </div>
    <div class="modal-foot">
      <button type="button" class="btn btn-secondary" onclick="MP.closeDirModal()">取消</button>
      <button type="button" class="btn btn-primary" onclick="MP.saveDirModal()">确定</button>
    </div>
  </div>
</div>
""".format(
                dir_len=len(dirs),
                err_html=err_html,
                ico_globe=ICONS["globe"],
                ico_zap=ICONS["zap"],
                ico_folder=ICONS["folder"],
                ico_plus=ICONS["plus"],
                ico_sliders=ICONS["sliders"],
                ico_server=ICONS["server"],
                ico_terminal=ICONS["terminal"],
                ico_save=ICONS["save"],
                f_tmdb_key=pwfield("TMDB API Key", "tmdb_api_key", s.get("tmdb_api_key"),
                                   hint="在 themoviedb.org 账户设置中获取", placeholder="32 位 API Key"),
                f_tmdb_lang=field("元数据语言", "tmdb_lang", s.get("tmdb_lang", "zh-CN"),
                                  hint="默认 zh-CN（简体中文）"),
                f_tmdb_api=field("API 域名", "tmdb_api_domain", s.get("tmdb_api_domain", "api.themoviedb.org"),
                                 mono=True),
                f_tmdb_img=field("图片域名", "tmdb_image_domain", s.get("tmdb_image_domain", "image.tmdb.org"),
                                 mono=True),
                f_proxy=field("代理地址", "proxy_host", s.get("proxy_host"),
                              mono=True, hint="留空 = 直连，如 http://127.0.0.1:7890", placeholder="http://127.0.0.1:7890"),
                dirs_json=dirs_json,
                dm_cat_opts=dm_cat_opts,
                ico_book=ICONS["book"],
                custom_identifiers=e("\n".join(s.get("custom_identifiers") or [])),
                customization=e("\n".join(s.get("customization") or [])),
                custom_release_groups=e("\n".join(s.get("custom_release_groups") or [])),
                var_chips_movie=var_chips_movie,
                var_chips_tv=var_chips_tv,
                movie_tpl=e(str(s.get("movie_rename_format") or "")),
                tv_tpl=e(str(s.get("tv_rename_format") or "")),
                f_sub=field("默认字幕语言", "default_sub", s.get("default_sub", "zh-cn"),
                            mono=True, hint="用于生成 .default.chi.<lang>.ext"),
                f_tt=sel("整理方式", "transfer_type", s.get("transfer_type", "move"),
                         [("move", "move（移动入库）")]),
                f_ow=sel("覆盖模式", "overwrite_mode", s.get("overwrite_mode", "size"),
                         [("size", "大小不同才覆盖，相同跳过"), ("never", "目标已存在则跳过")]),
                f_interval=field("轮询间隔（秒）", "monitor_interval", s.get("monitor_interval", 3),
                                 typ="number", hint="建议 3 ~ 10 秒"),
                f_stable=field("文件稳定判定（秒）", "stable_seconds", s.get("stable_seconds", 6),
                               typ="number", hint="大小与修改时间连续不变后才开始入库"),
                media_ext=e(" ".join(s.get("rmt_mediaext") or [])),
                sub_ext=e(" ".join(s.get("rmt_subext") or [])),
                sw_jf=switch("启用 Jellyfin 自动刷新", "jellyfin_enabled", jf.get("enabled"),
                             "每次整理完成后自动通知媒体服务器扫描"),
                f_jf_host=field("Jellyfin 地址", "jellyfin_host", jf.get("host", "http://127.0.0.1:8096"),
                                mono=True, placeholder="http://127.0.0.1:8096"),
                f_jf_key=pwfield("Jellyfin API Key", "jellyfin_apikey", jf.get("apikey"),
                                 hint="Jellyfin 控制台 → API 密钥中生成"),
                f_jf_delay=field("刷新延迟（秒）", "jellyfin_refresh_delay", jf.get("refresh_delay", 5),
                                 typ="number", hint="等待文件与图片全部落盘后再触发扫描"),
                sw_web=switch("启用 Web 后台", "web_enabled", web.get("enabled", True),
                              "关闭后下次重启将不再监听 Web 端口"),
                sw_console=switch("日志同时输出到控制台", "logging_console", lg.get("console", True),
                                  "便于 docker logs 实时查看"),
                f_web_host=field("Web 监听地址", "web_host", web.get("host", "0.0.0.0"), mono=True),
                f_web_port=field("Web 端口", "web_port", web.get("port", 3000), typ="number"),
                f_web_pw=pwfield("Web 访问密码", "web_password", web.get("password"),
                                 hint="留空则局域网免登录；填写后启用 HTTP Basic 鉴权"),
                f_log_level=sel("日志级别", "logging_level", lg.get("level", "INFO"),
                                [("DEBUG", "DEBUG（详细调试）"), ("INFO", "INFO（标准运行）"),
                                 ("WARNING", "WARNING（仅警告与错误）"), ("ERROR", "ERROR（仅错误）")]),
                f_log_bytes=field("单日志文件上限（字节）", "logging_max_bytes",
                                  lg.get("max_bytes", 10 * 1024 * 1024), typ="number",
                                  hint="默认 10485760（10 MB）自动轮转"),
                f_log_backup=field("历史日志保留份数", "logging_backup_count", lg.get("backup_count", 7),
                                   typ="number"),
                ico_server_env=ICONS["server"],
                env_tmdb_dot=tmdb_dot,
                env_tmdb_label=e(tmdb_label),
                env_jf_dot=jf_dot,
                env_jf_label=e(jf_label),
                env_proxy=e(proxy_label),
                env_cfg=e(cfg.config_path),
            )
            return self._page(
                "系统设置",
                "",
                "/settings",
                body,
                header_actions=header_actions,
                page_id="settings",
                show_header=False,
            )

    server = ThreadingHTTPServer((host, port), Handler)
    return server


def start_web(cfg, history):
    try:
        server = make_server(cfg, history)
    except OSError as e:
        log.warning("Web 后台启动失败（端口被占用？）：%s" % e)
        return None
    t = threading.Thread(target=server.serve_forever, name="web", daemon=True)
    t.start()
    web_cfg = cfg.settings.get("web") or {}
    log.info(
        "Web 后台已启动：http://%s:%s/"
        % (web_cfg.get("host") or "0.0.0.0", web_cfg.get("port") or 3000)
    )
    return server
