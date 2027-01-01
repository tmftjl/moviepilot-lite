# -*- coding: utf-8 -*-
"""
配置加载 —— 配置文件为 config/config.yaml（主配置）、config/category.yaml（二级分类策略，
与 MoviePilot 原版同一份文件、同一套匹配规则）。
"""
import os

import yaml

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_CONFIG_PATH = os.path.join(BASE_DIR, "config", "config.yaml")

# 原版 MoviePilot 的默认值（对应 app/core/config.py），精简版照搬用到的部分
DEFAULT_SETTINGS = {
    "tmdb_api_key": "",
    "tmdb_lang": "zh-CN",
    "tmdb_api_domain": "api.themoviedb.org",
    "tmdb_image_domain": "image.tmdb.org",
    "proxy_host": "",
    "rmt_mediaext": ['.mp4', '.mkv', '.ts', '.iso', '.rmvb', '.avi', '.mov', '.mpeg', '.mpg', '.wmv',
                     '.3gp', '.asf', '.m4v', '.flv', '.m2ts', '.strm', '.tp', '.f4v'],
    "rmt_subext": ['.srt', '.ass', '.ssa', '.sup'],
    "default_sub": "zh-cn",
    "custom_identifiers": [],
    "customization": [],
    "custom_release_groups": [],
    "movie_rename_format": (
        "{{title}}{% if year %} ({{year}}){% endif %}"
        "/{{title}}{% if year %} ({{year}}){% endif %}{% if part %}-{{part}}{% endif %}"
        "{% if videoFormat %} - {{videoFormat}}{% endif %}{{fileExt}}"
    ),
    "tv_rename_format": (
        "{{title}}{% if year %} ({{year}}){% endif %}"
        "/Season {{season}}"
        "/{{title}} - {{season_episode}}{% if part %}-{{part}}{% endif %}"
        "{% if episode %} - 第 {{episode}} 集{% endif %}{{fileExt}}"
    ),
    "monitor_interval": 3,
    "stable_seconds": 6,
    "transfer_type": "move",
    "overwrite_mode": "size",
    "jellyfin": {
        "enabled": False,
        "host": "http://127.0.0.1:8096",
        "apikey": "",
        "refresh_delay": 5,
    },
    "logging": {
        "level": "INFO",
        "dir": "logs",
        "console": True,
        "max_bytes": 10 * 1024 * 1024,
        "backup_count": 7,
    },
    "web": {
        "enabled": True,
        "host": "0.0.0.0",
        "port": 3000,
        "icon": "",
        "password": "",
    },
}


class ConfigError(Exception):
    pass


class Config(object):
    def __init__(self, config_path=None):
        self.config_path = os.path.abspath(config_path or DEFAULT_CONFIG_PATH)
        self.config_dir = os.path.dirname(self.config_path)
        if not os.path.exists(self.config_path):
            raise ConfigError("配置文件不存在: %s" % self.config_path)
        with open(self.config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        if not isinstance(data, dict):
            raise ConfigError("config.yaml 格式错误")

        settings = dict(DEFAULT_SETTINGS)
        user_settings = data.get("settings") or {}
        if isinstance(user_settings, dict):
            # jellyfin / logging / web 做一层深合并，其余直接覆盖
            for k, v in user_settings.items():
                if k in ("jellyfin", "logging", "web") and isinstance(v, dict):
                    merged = dict(settings.get(k) or {})
                    merged.update(v)
                    settings[k] = merged
                else:
                    settings[k] = v
        self.settings = settings
        self.directories = data.get("directories") or []
        if not isinstance(self.directories, list):
            raise ConfigError("directories 配置格式错误")

        # 日志目录相对配置文件所在项目根目录解析（除非是绝对路径）
        log_cfg = settings.get("logging") or {}
        log_dir = log_cfg.get("dir") or "logs"
        if not os.path.isabs(log_dir):
            log_dir = os.path.join(BASE_DIR, log_dir)
        self.log_dir = log_dir

        self.category_path = data.get("category_path") or os.path.join(self.config_dir, "category.yaml")

    # ------------------------------------------------------------------ helpers
    def get(self, key, default=None):
        return self.settings.get(key, default)

    @property
    def tmdb_api_key(self):
        return self.settings.get("tmdb_api_key") or ""

    @property
    def proxy(self):
        p = self.settings.get("proxy_host") or ""
        return p.strip() or None

    @property
    def jellyfin(self):
        return self.settings.get("jellyfin") or {}

    def validate(self, check_secrets=True):
        """返回问题列表（空列表 = 通过）。"""
        problems = []
        if not self.directories:
            problems.append("directories 为空：请至少配置一个监控目录")
        for i, d in enumerate(self.directories):
            for key in ("name", "download_path", "library_path"):
                if not d.get(key):
                    problems.append("directories[%d] 缺少 %s" % (i, key))
            if d.get("transfer_type") not in (None, "move"):
                problems.append("directories[%d] transfer_type=%r 不受支持（精简版仅支持 move）"
                                % (i, d.get("transfer_type")))
            if d.get("renaming") is False:
                problems.append("directories[%d] renaming=false 不受支持（精简版仅支持 renaming=true）" % i)
            if d.get("overwrite_mode") not in (None, "size", "never"):
                problems.append("directories[%d] overwrite_mode=%r 不受支持（size / never）"
                                % (i, d.get("overwrite_mode")))
        if check_secrets:
            key = self.tmdb_api_key
            if not key or "PUT_" in key or len(key) != 32:
                problems.append("settings.tmdb_api_key 未配置（需要 32 位 TMDB API Key）")
            jf = self.jellyfin
            if jf.get("enabled") and (not jf.get("apikey") or "PUT_" in jf.get("apikey", "")):
                problems.append("settings.jellyfin.enabled=true 但未配置 apikey")
        if not os.path.exists(self.category_path):
            problems.append("category.yaml 不存在: %s" % self.category_path)
        return problems
