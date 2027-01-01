# -*- coding: utf-8 -*-
"""
TMDB API 客户端（原版对应 app/modules/themoviedb/tmdbapi.py 的用到的接口部分）。
所有请求经 settings.proxy_host 指定的代理（如 http://127.0.0.1:7890）。
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from .logger import get_logger

log = get_logger("themoviedb")


class TmdbError(Exception):
    pass


class TmdbClient(object):
    def __init__(self, api_key, lang="zh-CN", api_domain="api.themoviedb.org",
                 image_domain="image.tmdb.org", proxy=None, timeout=30):
        self.api_key = api_key
        self.lang = lang
        self.api_domain = api_domain
        self.image_domain = image_domain
        self.proxy = proxy
        self.timeout = timeout

    # ------------------------------------------------------------------ http
    def _opener(self, use_proxy=True):
        if use_proxy and self.proxy:
            return urllib.request.build_opener(
                urllib.request.ProxyHandler({"http": self.proxy, "https": self.proxy}))
        return urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _get(self, path, **params):
        params["api_key"] = self.api_key
        params.setdefault("language", self.lang)
        url = "https://%s/3%s?%s" % (self.api_domain, path, urllib.parse.urlencode(params))
        req = urllib.request.Request(url, headers={"User-Agent": "MoviePilot-Lite/1.0"})
        try:
            with self._opener(True).open(req, timeout=self.timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise TmdbError("TMDB HTTP %s: %s" % (e.code, e.reason))
        except Exception as e:  # noqa  (URLError/timeout/...)
            raise TmdbError("TMDB 请求失败: %s" % e)

    # ------------------------------------------------------------------ api
    def ping(self):
        """连通性检测（GET /configuration）。"""
        return self._get("/configuration")

    def search_tv(self, query, year=None):
        p = {"query": query, "include_adult": "false"}
        if year:
            p["first_air_date_year"] = str(year)
        return self._get("/search/tv", **p).get("results") or []

    def search_movie(self, query, year=None):
        p = {"query": query, "include_adult": "false"}
        if year:
            p["year"] = str(year)
        return self._get("/search/movie", **p).get("results") or []

    def search_multi(self, query):
        p = {"query": query, "include_adult": "false"}
        return self._get("/search/multi", **p).get("results") or []

    def alternative_names(self, kind, tmdb_id):
        """原版 tmdbapi.__get_names：取 TMDB 的别名/译名（用于搜索结果的第二轮匹配）。"""
        path = ("/tv/%s" % tmdb_id) if kind == "tv" else ("/movie/%s" % tmdb_id)
        data = self._get(path, append_to_response="alternative_titles,translations")
        names = []
        if kind == "tv":
            alt = (data.get("alternative_titles") or {}).get("results") or []
            for item in alt:
                name = item.get("title")
                if name and name not in names:
                    names.append(name)
            for tr in (data.get("translations") or {}).get("translations") or []:
                name = (tr.get("data") or {}).get("name")
                if name and name not in names:
                    names.append(name)
        else:
            alt = (data.get("alternative_titles") or {}).get("titles") or []
            for item in alt:
                title = item.get("title")
                if title and title not in names:
                    names.append(title)
            for tr in (data.get("translations") or {}).get("translations") or []:
                title = (tr.get("data") or {}).get("title")
                if title and title not in names:
                    names.append(title)
        return names

    def tv_details(self, tmdb_id):
        return self._get("/tv/%s" % tmdb_id,
                         append_to_response="external_ids,aggregate_credits,credits,images",
                         include_image_language="zh,en,null")

    def tv_season(self, tmdb_id, season_no):
        return self._get("/tv/%s/season/%s" % (tmdb_id, season_no))

    def movie_details(self, tmdb_id):
        return self._get("/movie/%s" % tmdb_id,
                         append_to_response="external_ids,credits,images",
                         include_image_language="zh,en,null")

    # ------------------------------------------------------------------ images
    def image_url(self, path):
        return "https://%s/t/p/original%s" % (self.image_domain, path)

    def download_image(self, tmdb_path, dest_path, timeout=60):
        if not tmdb_path:
            return False
        if os.path.exists(dest_path) and os.path.getsize(dest_path) > 0:
            return True
        url = self.image_url(tmdb_path)
        req = urllib.request.Request(url, headers={"User-Agent": "MoviePilot-Lite/1.0"})
        try:
            with self._opener(True).open(req, timeout=timeout) as r:
                data = r.read()
            os.makedirs(os.path.dirname(dest_path), exist_ok=True)
            tmp = dest_path + ".part"
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, dest_path)
            return True
        except Exception as e:  # noqa
            log.warning("图片下载失败 %s: %s" % (url, e))
            return False
