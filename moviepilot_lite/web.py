# -*- coding: utf-8 -*-
"""
Web 后台（端口 3000）：
    GET  /           状态页：目录配置概览 + 最近整理历史 + 最近日志（15 秒自动刷新）
    GET  /settings   设置页：编辑 config.yaml（TMDB/代理/重命名模板/目录配置/Jellyfin/日志/Web）
    POST /settings   保存设置（校验后写回 config.yaml）
    GET  /category   二级分类策略（category.yaml）编辑
    POST /category   保存分类策略
    POST /restart    重启服务（使设置生效）
    GET  /icon.png   应用图标（CasaOS 卡片也用）
    GET  /api/status JSON 状态
    GET  /healthz    健康检查
可选访问密码：settings.web.password（留空 = 不登录，仅在局域网自用时建议留空）。
"""
import base64
import html
import json
import os
import re
import signal
import threading
import time
import urllib.parse
import yaml
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __title__, __version__
from .config import Config
from .logger import get_logger

log = get_logger("web")

CONFIG_HEADER = "# MoviePilot-Lite 配置文件（由 Web 设置页保存生成）\n"


def _project_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_raw(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa
        return {}


def _dump_raw(path, data):
    text = CONFIG_HEADER + yaml.safe_dump(data, allow_unicode=True, sort_keys=False,
                                          default_flow_style=False)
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
    settings["movie_rename_format"] = g("movie_rename_format")
    settings["tv_rename_format"] = g("tv_rename_format")
    settings["rmt_mediaext"] = _split_exts(g("rmt_mediaext"))
    settings["rmt_subext"] = _split_exts(g("rmt_subext"))

    jf = settings.get("jellyfin") or {}
    jf["enabled"] = _bool(form.get("jellyfin_enabled"))
    jf["host"] = (g("jellyfin_host") or "").rstrip("/")
    jf["apikey"] = g("jellyfin_apikey")
    jf["refresh_delay"] = _as_int(g("jellyfin_refresh_delay", "5"), 5)
    settings["jellyfin"] = jf

    web = settings.get("web") or {}
    web["enabled"] = _bool(form.get("web_enabled"))
    web["host"] = g("web_host") or "0.0.0.0"
    web["port"] = _as_int(g("web_port", "3000"), 3000)
    web["password"] = g("web_password")
    web.setdefault("icon", "")
    settings["web"] = web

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

        def f(name, d=""):
            v = form.get(p + name, d)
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


CSS = """
:root{--bg:#0f0e15;--panel:#191722;--panel2:#211e2e;--line:#2e2a42;--txt:#e6e2f2;--muted:#9a94b3;
--accent:#8b6dff;--accent2:#6c4fe0;--ok:#2f8f5b;--err:#b0415a}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--txt);font:14px/1.65 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:26px 22px 60px}
header{display:flex;align-items:center;gap:14px;margin-bottom:4px}
header img{width:46px;height:46px;border-radius:12px;box-shadow:0 4px 16px rgba(139,109,255,.25)}
h1{font-size:21px;margin:0;letter-spacing:.5px} .sub{color:var(--muted);font-size:12px}
nav{margin:16px 0 20px;display:flex;gap:10px;flex-wrap:wrap}
nav a{color:#cfc7ee;text-decoration:none;padding:7px 16px;border-radius:999px;background:var(--panel);
border:1px solid var(--line);font-size:13.5px}
nav a:hover{border-color:var(--accent)} nav a.act{background:var(--accent2);border-color:var(--accent2);color:#fff}
section{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px 20px 18px;margin-bottom:18px}
h2{font-size:15px;margin:0 0 14px;padding-bottom:10px;border-bottom:1px solid var(--line);color:#cbb8ff;font-weight:600}
table{width:100%;border-collapse:collapse;font-size:13px}
td,th{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);word-break:break-all;vertical-align:middle}
th{color:var(--muted);font-weight:normal;font-size:12.5px}
pre{margin:0;max-height:380px;overflow:auto;font:12px/1.55 Consolas,monospace;white-space:pre-wrap;color:#b9b4cc;background:#12101a;border-radius:8px;padding:10px}
input[type=text],input[type=password],input[type=number],select,textarea{background:#13111c;color:var(--txt);
border:1px solid var(--line);border-radius:8px;padding:8px 10px;font:inherit;font-size:13px;transition:border-color .15s,box-shadow .15s}
input:focus,select:focus,textarea:focus{outline:none;border-color:var(--accent);box-shadow:0 0 0 3px rgba(139,109,255,.18)}
textarea{width:100%;font-family:Consolas,"Microsoft YaHei",monospace}
table input[type=text],table select{width:100%}
button{background:var(--accent2);color:#fff;border:0;border-radius:9px;padding:9px 18px;font-size:14px;cursor:pointer;transition:filter .15s}
button:hover{filter:brightness(1.12)} button.gray{background:#3a3556} button.small{padding:5px 10px;font-size:12.5px;border-radius:7px}
.msg{background:#173226;border:1px solid var(--ok);color:#b9f0cd;border-radius:10px;padding:11px 14px;margin:0 0 16px}
.err{background:#3a1d26;border-color:var(--err);color:#f3bcc8}
.row{display:grid;grid-template-columns:260px 1fr;gap:10px 16px;align-items:center;margin:8px 0}
.row label{color:#b9b4cc;font-size:13.5px}
.row input[type=text],.row input[type=password],.row input[type=number],.row select{width:100%}
.tpl-label{color:#b9b4cc;font-size:13.5px;margin:12px 0 6px}
.pw{position:relative;display:flex;align-items:center}
.pw input{width:100%;padding-right:42px}
.pw button{position:absolute;right:4px;background:transparent;color:var(--muted);padding:4px 8px;font-size:15px;line-height:1}
.pw button:hover{color:#fff;filter:none}
.savebar{position:sticky;bottom:0;background:linear-gradient(transparent,var(--bg) 30%);padding:14px 0 6px;display:flex;gap:12px;align-items:center}
.tbl-wrap{overflow-x:auto}
@media(max-width:760px){.row{grid-template-columns:1fr}.wrap{padding:16px 14px 40px}}
"""


def make_server(cfg, history):
    web_cfg = cfg.settings.get("web") or {}
    host = web_cfg.get("host") or "0.0.0.0"
    port = int(web_cfg.get("port") or 3000)
    icon_path = web_cfg.get("icon") or ""
    if not icon_path or not os.path.isabs(icon_path):
        icon_path = os.path.join(_project_root(), icon_path or "icon.png")
    log_file = os.path.join(cfg.log_dir, "moviepilot_lite.log")

    def tail_lines(path, n):
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                return f.readlines()[-n:]
        except OSError:
            return []

    def current_password():
        raw = _load_raw(cfg.config_path)
        return (((raw.get("settings") or {}).get("web") or {}).get("password")) or ""

    def nav(active):
        items = [("/", "状态"), ("/settings", "设置"), ("/category", "分类策略")]
        return "<nav>" + "".join(
            '<a href="%s" class="%s">%s</a>' % (u, "act" if u == active else "", t)
            for u, t in items) + "</nav>"

    class Handler(BaseHTTPRequestHandler):
        server_version = "MoviePilot-Lite"

        def log_message(self, fmt, *args):
            pass

        # -------------------------------------------------------------- utils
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

        def _authed(self, path):
            if path in ("/icon.png", "/favicon.ico", "/healthz"):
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
            self._send(401, "需要登录", "text/plain; charset=utf-8",
                       {"WWW-Authenticate": 'Basic realm="MoviePilot-Lite"'})
            return False

        def _page(self, title, active, body):
            return ("<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>"
                    "<meta name='viewport' content='width=device-width, initial-scale=1'>"
                    "<title>%s</title><link rel='icon' type='image/png' href='/icon.png'>"
                    "<style>%s</style></head><body><div class='wrap'>"
                    "<header><img src='/icon.png' alt='icon'><div><h1>%s</h1>"
                    "<div class='sub'>%s · 配置文件 %s</div></div></header>%s%s</div></body></html>"
                    % (html.escape(title), CSS, html.escape(__title__),
                       html.escape(__version__), html.escape(cfg.config_path),
                       nav(active), body))

        # -------------------------------------------------------------- GET
        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if not self._authed(path):
                return
            if path in ("/icon.png", "/favicon.ico"):
                try:
                    with open(icon_path, "rb") as f:
                        self._send(200, f.read(), "image/png")
                except OSError:
                    self._send(404, "not found")
                return
            if path == "/healthz":
                self._send(200, "ok", "text/plain")
                return
            if path == "/api/status":
                self._send(200, json.dumps({
                    "title": __title__, "version": __version__,
                    "config": cfg.config_path, "log_file": log_file,
                    "history": history.tail(10),
                }, ensure_ascii=False), "application/json; charset=utf-8")
                return
            if path == "/":
                self._send(200, self._status_page())
                return
            if path == "/settings":
                self._send(200, self._settings_page())
                return
            if path == "/category":
                self._send(200, self._category_page())
                return
            self._send(404, "not found")

        # -------------------------------------------------------------- POST
        def do_POST(self):
            path = self.path.split("?", 1)[0]
            if not self._authed(path):
                return
            length = _as_int(self.headers.get("Content-Length"), 0)
            body = self.rfile.read(length).decode("utf-8", errors="replace") if length else ""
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
                    os.remove(tmp)
                    errors.extend(problems)
                if errors:
                    self._send(200, self._settings_page(raw_override=raw, errors=errors))
                    return
                try:
                    import shutil
                    shutil.copyfile(cfg.config_path, cfg.config_path + ".bak")
                except Exception:  # noqa
                    pass
                _dump_raw(cfg.config_path, raw)
                log.info("设置已保存（Web 设置页）")
                self._send(200, self._message_page(
                    "设置已保存（旧配置已备份为 config.yaml.bak）。重启服务后生效。", show_restart=True))
                return
            if path == "/category":
                form = {k: v[0] for k, v in urllib.parse.parse_qs(body, keep_blank_values=True).items()}
                text = form.get("content", "")
                try:
                    data = yaml.safe_load(text)
                except Exception as e:  # noqa
                    self._send(200, self._category_page(text_override=text,
                                                        error="YAML 语法错误：%s" % e))
                    return
                if not isinstance(data, dict) or not ("movie" in data or "tv" in data):
                    self._send(200, self._category_page(text_override=text,
                                                        error="内容需要包含 movie / tv 两个一级分类"))
                    return
                tmp = cfg.category_path + ".part"
                with open(tmp, "w", encoding="utf-8") as f:
                    f.write(text)
                os.replace(tmp, cfg.category_path)
                log.info("分类策略已保存（Web 分类策略页）")
                self._send(200, self._message_page("分类策略已保存。重启服务后生效。", show_restart=True))
                return
            if path == "/restart":
                self._send(200, "<!doctype html><meta charset='utf-8'><meta http-equiv='refresh' content='8;url=/'>"
                                "<body style='background:#14131a;color:#dcd8e8;font-family:sans-serif;padding:40px'>"
                                "正在重启 MoviePilot-Lite…… 8 秒后自动返回状态页。</body>")
                log.info("收到重启请求（Web），进程退出后由 Docker 自动拉起")
                threading.Thread(target=lambda: (time.sleep(1.0), os.kill(os.getpid(), signal.SIGTERM)),
                                 daemon=True).start()
                return
            self._send(404, "not found")

        # -------------------------------------------------------------- pages
        def _message_page(self, msg, show_restart=False, error=False):
            body = "<section><div class='msg %s'>%s</div>" % ("err" if error else "", html.escape(msg))
            body += "<p><a href='/'>返回状态页</a> &nbsp; <a href='/settings'>设置</a> &nbsp; <a href='/category'>分类策略</a></p>"
            if show_restart:
                body += ("<form method='post' action='/restart'>"
                         "<button type='submit'>立即重启服务生效</button></form>")
            body += "</section>"
            return self._page("消息", "", body)

        def _status_page(self):
            e = html.escape
            rows = []
            for d in cfg.directories:
                rows.append(
                    "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                        e(str(d.get("name") or "")), e(str(d.get("media_type") or "全部")),
                        e(str(d.get("media_category") or "全部")),
                        e(str(d.get("download_path") or "")), e(str(d.get("library_path") or ""))))
            hist_rows = []
            for h in history.tail(10):
                hist_rows.append(
                    "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                        e(str(h.get("time") or "")), e(str(h.get("media_type") or "")),
                        e(str(h.get("title") or "")), e(str(h.get("dest") or ""))))
            logs = "".join(e(line) for line in tail_lines(log_file, 80))
            body = """<meta http-equiv="refresh" content="15">
<section><h2>目录配置（按顺序匹配）</h2><div class="tbl-wrap"><table>
<tr><th>名称</th><th>媒体类型</th><th>媒体类别</th><th>监控目录</th><th>媒体库目录</th></tr>
%s</table></div></section>
<section><h2>最近整理记录</h2><div class="tbl-wrap"><table>
<tr><th>时间</th><th>类型</th><th>标题</th><th>目标路径</th></tr>
%s</table></div></section>
<section><h2>最近日志</h2><pre>%s</pre></section>""" % (
                "".join(rows), "".join(hist_rows) or '<tr><td colspan="4">暂无</td></tr>', logs)
            return self._page("状态", "/", body)

        def _dir_row(self, i, d):
            e = html.escape
            d = d or {}

            def opt(val, cur, label):
                return '<option value="%s"%s>%s</option>' % (
                    e(val), " selected" if str(cur or "") == val else "", e(label))

            def chk(field, val):
                return ('<input type="checkbox" data-field="%s" name="dir_%d_%s" %s>'
                        % (field, i, field, "checked" if val else ""))

            def inp(field, val, ph=""):
                return ('<input type="text" data-field="%s" name="dir_%d_%s" value="%s" placeholder="%s">'
                        % (field, i, field, e(str(val or "")), e(ph)))

            return (
                "<tr class='dirrow'>"
                "<td>%s</td><td>%s</td><td>%s</td>"
                "<td><select data-field='media_type' name='dir_%d_media_type'>%s%s%s</select></td>"
                "<td>%s</td>"
                "<td><select data-field='monitor_type' name='dir_%d_monitor_type'>%s%s</select></td>"
                "<td>%s</td>"
                "<td><select data-field='transfer_type' name='dir_%d_transfer_type'>%s</select></td>"
                "<td><select data-field='overwrite_mode' name='dir_%d_overwrite_mode'>%s%s</select></td>"
                "<td>%s %s %s</td>"
                "<td><button type='button' class='gray small' onclick='delRow(this)'>删除</button></td>"
                "</tr>") % (
                inp("name", d.get("name")), inp("download_path", d.get("download_path"), "/DATA/Media/_incoming"),
                inp("library_path", d.get("library_path"), "/DATA/Media/Movies"),
                i, opt("", d.get("media_type"), "全部"), opt("电影", d.get("media_type"), "电影"),
                opt("电视剧", d.get("media_type"), "电视剧"),
                inp("media_category", d.get("media_category"), "二级分类名，空=全部"),
                i, opt("monitor", d.get("monitor_type") or "monitor", "monitor 监控"),
                opt("", d.get("monitor_type") if d.get("monitor_type") is not None else "", "不监控"),
                inp("monitor_mode", d.get("monitor_mode") or "fast", "fast"),
                i, opt("move", d.get("transfer_type") or "move", "move"),
                i, opt("size", d.get("overwrite_mode") or "size", "size"),
                opt("never", d.get("overwrite_mode"), "never"),
                chk("renaming", d.get("renaming", True)), chk("scraping", d.get("scraping", True)),
                chk("notify", d.get("notify", True)),
            )

        def _settings_page(self, raw_override=None, errors=None):
            e = html.escape
            raw = raw_override if raw_override is not None else _load_raw(cfg.config_path)
            s = raw.get("settings") or {}
            jf = s.get("jellyfin") or {}
            web = s.get("web") or {}
            lg = s.get("logging") or {}
            dirs = raw.get("directories") or []

            def row(label, field, val, typ="text"):
                return ("<div class='row'><label>%s</label>"
                        "<input type='%s' name='%s' value='%s'></div>"
                        % (e(label), typ, e(field), e(str(val if val is not None else ""))))

            def pwrow(label, field, val):
                return ("<div class='row'><label>%s</label><div class='pw'>"
                        "<input type='password' name='%s' value='%s' autocomplete='off'>"
                        "<button type='button' onclick='togglePw(this)' title='显示/隐藏'>👁</button>"
                        "</div></div>" % (e(label), e(field), e(str(val or ""))))

            def check(label, field, val):
                return ("<div class='row'><label>%s</label>"
                        "<span><input type='checkbox' name='%s' %s></span></div>"
                        % (e(label), e(field), "checked" if val else ""))

            def select(label, field, val, options):
                opts = "".join('<option value="%s"%s>%s</option>' % (
                    e(v), " selected" if str(val or "") == v else "", e(t)) for v, t in options)
                return ("<div class='row'><label>%s</label><select name='%s'>%s</select></div>"
                        % (e(label), e(field), opts))

            msg = ""
            if errors:
                msg = "<div class='msg err'>保存失败：<br>%s</div>" % "<br>".join(e(x) for x in errors)
            body = [msg, "<form method='post' action='/settings' onsubmit='reindex()'>"]

            body.append("<section><h2>TMDB / 网络</h2>")
            body.append(pwrow("TMDB API Key（32 位）", "tmdb_api_key", s.get("tmdb_api_key")))
            body.append(row("元数据语言", "tmdb_lang", s.get("tmdb_lang", "zh-CN")))
            body.append(row("TMDB API 域名", "tmdb_api_domain", s.get("tmdb_api_domain", "api.themoviedb.org")))
            body.append(row("TMDB 图片域名", "tmdb_image_domain", s.get("tmdb_image_domain", "image.tmdb.org")))
            body.append(row("代理地址（留空 = 直连）", "proxy_host", s.get("proxy_host")))
            body.append("</section>")

            body.append("<section><h2>整理 / 重命名</h2>")
            body.append("<div class='tpl-label'>电影重命名模板（movie_rename_format）</div>"
                        "<textarea name='movie_rename_format' rows='3'>%s</textarea>"
                        % e(str(s.get("movie_rename_format") or "")))
            body.append("<div class='tpl-label'>剧集重命名模板（tv_rename_format）</div>"
                        "<textarea name='tv_rename_format' rows='4'>%s</textarea>"
                        % e(str(s.get("tv_rename_format") or "")))
            body.append(row("默认字幕语言", "default_sub", s.get("default_sub", "zh-cn")))
            body.append(select("整理方式", "transfer_type", s.get("transfer_type", "move"),
                               [("move", "move（移动）")]))
            body.append(select("全局覆盖模式", "overwrite_mode", s.get("overwrite_mode", "size"),
                               [("size", "大小不同才覆盖，相同跳过"), ("never", "已存在则跳过")]))
            body.append(row("监控轮询间隔（秒）", "monitor_interval", s.get("monitor_interval", 3), "number"))
            body.append(row("文件稳定判定（秒）", "stable_seconds", s.get("stable_seconds", 6), "number"))
            body.append("<div class='tpl-label'>视频后缀（空格/逗号分隔）</div>"
                        "<textarea name='rmt_mediaext' rows='2'>%s</textarea>"
                        % e(" ".join(s.get("rmt_mediaext") or [])))
            body.append("<div class='tpl-label'>字幕后缀（空格/逗号分隔）</div>"
                        "<textarea name='rmt_subext' rows='1'>%s</textarea>"
                        % e(" ".join(s.get("rmt_subext") or [])))
            body.append("</section>")

            body.append("<section><h2>Jellyfin 媒体库刷新</h2>")
            body.append(check("启用 Jellyfin 刷新", "jellyfin_enabled", jf.get("enabled")))
            body.append(row("Jellyfin 地址", "jellyfin_host", jf.get("host", "http://jellyfin:8096")))
            body.append(pwrow("Jellyfin API Key", "jellyfin_apikey", jf.get("apikey")))
            body.append(row("刷新延迟（秒）", "jellyfin_refresh_delay", jf.get("refresh_delay", 5), "number"))
            body.append("</section>")

            body.append("<section><h2>目录配置（按顺序匹配）</h2>")
            body.append("<input type='hidden' name='dir_count' id='dir_count' value='%d'>" % len(dirs))
            body.append("<div class='tbl-wrap'><table id='dirtable'><tr><th>名称</th><th>监控目录</th><th>媒体库目录</th>"
                        "<th>媒体类型</th><th>媒体类别</th><th>监控方式</th><th>monitor_mode</th>"
                        "<th>整理方式</th><th>覆盖模式</th><th>重命名 / 刮削 / 通知</th><th></th></tr>")
            for i, d in enumerate(dirs):
                body.append(self._dir_row(i, d))
            body.append("</table></div>")
            body.append("<p><button type='button' class='gray small' onclick='addRow()'>＋ 添加目录配置</button></p>")
            body.append("</section>")

            body.append("<section><h2>Web 后台 / 日志</h2>")
            body.append(check("启用 Web 后台（本页面）", "web_enabled", web.get("enabled", True)))
            body.append(row("Web 监听地址", "web_host", web.get("host", "0.0.0.0")))
            body.append(row("Web 端口", "web_port", web.get("port", 3000), "number"))
            body.append(pwrow("Web 访问密码（留空 = 不需要登录）", "web_password", web.get("password")))
            body.append(select("日志级别", "logging_level", lg.get("level", "INFO"),
                               [("DEBUG", "DEBUG"), ("INFO", "INFO"), ("WARNING", "WARNING"), ("ERROR", "ERROR")]))
            body.append(check("日志同时输出到控制台", "logging_console", lg.get("console", True)))
            body.append(row("单日志文件大小上限（字节）", "logging_max_bytes",
                            lg.get("max_bytes", 10 * 1024 * 1024), "number"))
            body.append(row("日志备份份数", "logging_backup_count", lg.get("backup_count", 7), "number"))
            body.append("</section>")

            body.append("<div class='savebar'><button type='submit'>保存设置</button>"
                        "<span class='sub'>保存后需重启服务生效</span></div></form>")
            body.append("<template id='rowtpl'>" + self._dir_row(0, {
                "monitor_type": "monitor", "monitor_mode": "fast", "transfer_type": "move",
                "overwrite_mode": "size", "renaming": True, "scraping": True, "notify": True}) + "</template>")
            body.append("""<script>
function addRow(){
  var t=document.getElementById('rowtpl').content.cloneNode(true);
  document.getElementById('dirtable').appendChild(t);
}
function delRow(btn){ btn.closest('tr').remove(); }
function reindex(){
  var rows=document.querySelectorAll('#dirtable tr.dirrow');
  rows.forEach(function(tr,i){
    tr.querySelectorAll('[data-field]').forEach(function(el){
      el.name='dir_'+i+'_'+el.getAttribute('data-field');
    });
  });
  document.getElementById('dir_count').value=rows.length;
}
function togglePw(btn){
  var inp=btn.parentNode.querySelector('input');
  if(inp.type==='password'){inp.type='text';btn.textContent='🙈';}
  else{inp.type='password';btn.textContent='👁';}
}
</script>""")
            return self._page("设置", "/settings", "".join(body))

        def _category_page(self, text_override=None, error=None):
            e = html.escape
            text = text_override
            if text is None:
                try:
                    with open(cfg.category_path, "r", encoding="utf-8", errors="replace") as f:
                        text = f.read()
                except OSError:
                    text = ""
            msg = "<div class='msg err'>%s</div>" % e(error) if error else ""
            body = (msg +
                    "<section><h2>二级分类策略 category.yaml</h2>"
                    "<form method='post' action='/category'>"
                    "<textarea name='content' rows='26' spellcheck='false'>%s</textarea>"
                    "<p><button type='submit'>保存分类策略</button></p></form></section>" % e(text))
            return self._page("分类策略", "/category", body)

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
    log.info("Web 后台已启动：http://%s:%s/" % (web_cfg.get("host") or "0.0.0.0",
                                               web_cfg.get("port") or 3000))
    return server
