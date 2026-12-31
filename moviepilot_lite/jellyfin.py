# -*- coding: utf-8 -*-
"""
Jellyfin 媒体库刷新 —— 对应原版插件 MediaServerRefresh（mediaserverrefresh）：
整理入库完成后，延迟 N 秒调用 Jellyfin API 刷新媒体库。
"""
import json
import time
import urllib.request

from .logger import get_logger

log = get_logger("mediaserverrefresh")


class JellyfinClient(object):
    def __init__(self, host, apikey, delay=5, timeout=20):
        self.host = (host or "").rstrip("/")
        self.apikey = apikey or ""
        self.delay = float(delay or 0)
        self.timeout = timeout
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _headers(self):
        return {"Authorization": 'MediaBrowser Token="%s"' % self.apikey,
                "User-Agent": "MoviePilot-Lite/1.0"}

    def ping(self):
        """探测 Jellyfin（/System/Info/Public 无需鉴权）。"""
        req = urllib.request.Request(self.host + "/System/Info/Public",
                                     headers={"User-Agent": "MoviePilot-Lite/1.0"})
        with self._opener.open(req, timeout=self.timeout) as r:
            return json.loads(r.read().decode("utf-8"))

    def refresh_library(self):
        """通知 Jellyfin 刷新整个媒体库（POST /Library/Refresh）。"""
        if self.delay > 0:
            log.info("延迟 %s 秒后刷新媒体库..." % int(self.delay))
            time.sleep(self.delay)
        req = urllib.request.Request(self.host + "/Library/Refresh", method="POST", data=b"",
                                     headers=self._headers())
        with self._opener.open(req, timeout=self.timeout) as r:
            log.info("刷新媒体库成功：HTTP %s" % r.status)
            return r.status
