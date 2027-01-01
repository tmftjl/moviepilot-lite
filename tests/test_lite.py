# -*- coding: utf-8 -*-
"""MoviePilot-Lite 单元测试（无需第三方测试框架）: python tests/test_lite.py"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from moviepilot_lite.category import CategoryHelper
from moviepilot_lite.config import Config
from moviepilot_lite.parser import parse_video_name
from moviepilot_lite.recognizer import recognize, select_directory
from moviepilot_lite.template import render_template

FAILED = []


def check(name, actual, expected):
    if actual != expected:
        FAILED.append(name)
        print("FAIL %s\n  actual  : %r\n  expected: %r" % (name, actual, expected))
    else:
        print("ok   %s" % name)


# ------------------------------------------------------------------ parser
p = parse_video_name("[Sakurato] Seitokai ni mo Ana wa Aru！ [01v2][AVC-8bit 1080P AAC][CHS]", "/in")
check("fansub title", p["title"], "Seitokai ni mo Ana wa Aru！")
check("fansub episode", p["episode"], 1)
check("fansub season(default)", p["season"], None)

p = parse_video_name("18", "/DATA/Media/_incoming/余红旧事")
check("bare episode", p["episode"], 18)
check("bare title from dir", p["title"], "余红旧事")
check("bare flag", p["bare"], True)

p = parse_video_name("余红旧事 - S01E34 - 第 34 集", "/in")
check("mp-named title", p["title"], "余红旧事")
check("mp-named season", p["season"], 1)
check("mp-named episode", p["episode"], 34)

p = parse_video_name("Show.Name.S02E05.1080p.WEB-DL.x265", "/in")
check("sxe title", p["title"], "Show.Name")
check("sxe season", p["season"], 2)
check("sxe episode", p["episode"], 5)

p = parse_video_name("魔法少女伊莉雅：雪下的誓言 劇場版 Fate kaleid liner プリズマ☆イリヤ 雪下の誓い 2017", "/in")
check("movie no episode", p["episode"], None)
check("movie year", p["year"], 2017)

# 全方括号 + 中文番名（anitopy 会跳过非拉丁方括号组，这里取中文方括号组作番名）
p = parse_video_name("[DBD-Raws][君主·埃尔梅罗二世事件簿][10][1080P][BDRip][HEVC-10bit][FLAC]", "/in")
check("bracket cjk title", p["title"], "君主·埃尔梅罗二世事件簿")
check("bracket cjk episode", p["episode"], 10)
p = parse_video_name("[桜都字幕组][某番名][05][1080P][简体]", "/in")
check("bracket cjk skip group and tags", p["title"], "某番名")
check("bracket cjk skip tags episode", p["episode"], 5)


# ------------------------------------------------------------------ recognizer（与原版一致：精确匹配，无模糊/相关性兜底）
class _FakeTmdb(object):
    def __init__(self, movies=None, tvs=None, multis=None, aliases=None):
        self._movies = movies or {}
        self._tvs = tvs or {}
        self._multis = multis or {}
        self._aliases = aliases or {}
        self.calls = []

    def search_movie(self, query, year=None):
        self.calls.append(("movie", query, year))
        return self._movies.get(query, [])

    def search_tv(self, query, year=None):
        self.calls.append(("tv", query, year))
        return self._tvs.get(query, [])

    def search_multi(self, query):
        self.calls.append(("multi", query, None))
        return self._multis.get(query, [])

    def alternative_names(self, kind, tmdb_id):
        self.calls.append(("aliases", kind, tmdb_id))
        return self._aliases.get(tmdb_id, [])


qy = {"id": 95842, "name": "庆余年", "original_name": "庆余年", "first_air_date": "2019-11-26"}
p = parse_video_name("庆余年 - S01E01", "/in")
check("exact tv match", recognize(_FakeTmdb(tvs={"庆余年": [qy]}), p, "/in"), ("tv", 95842))

alias_item = {"id": 55, "name": "Another Name", "original_name": "Another", "first_air_date": "2020-01-01"}
p = parse_video_name("某剧 - S01E01", "/in")
check("tv alias match",
      recognize(_FakeTmdb(tvs={"某剧": [alias_item]}, aliases={55: ["某剧"]}), p, "/in"), ("tv", 55))

long_cn = {"id": 85368, "name": "君主·埃尔梅罗二世事件簿 -魔眼收集列车 Grace note-",
           "original_name": "ロード・エルメロイⅡ世の事件簿 -魔眼蒐集列車 Grace note-",
           "first_air_date": "2019-07-06"}
p = parse_video_name("[DBD-Raws][君主·埃尔梅罗二世事件簿][10][1080P][BDRip][HEVC-10bit][FLAC]", "/in")
check("cjk prefix tv match",
      recognize(_FakeTmdb(tvs={"君主·埃尔梅罗二世事件簿": [long_cn]}), p, "/in"), ("tv", 85368))
no_sep = {"id": 56, "name": "君主·埃尔梅罗二世事件簿之别的", "original_name": "x", "first_air_date": "2020-01-01"}
check("cjk prefix requires separator",
      recognize(_FakeTmdb(tvs={"君主·埃尔梅罗二世事件簿": [no_sep]}), p, "/in"), None)

other = {"id": 1, "name": "庆余年之帝王业", "original_name": "庆余年之帝王业", "first_air_date": "2024-01-01"}
p = parse_video_name("庆余年 - S01E01", "/in")
check("no fuzzy match", recognize(_FakeTmdb(tvs={"庆余年": [other]}), p, "/in"), None)

fm = _FakeTmdb(multis={"庆余年1": [{"media_type": "movie", "id": 9, "title": "庆余年1", "release_date": "2024-01-01"}]})
p = parse_video_name("庆余年1", "/in")
check("unknown no year uses only multi", recognize(fm, p, "/in"), ("movie", 9))
check("unknown no year no movie/tv search", [c for c in fm.calls if c[0] != "multi"], [])
check("unknown no year multi called once", [c[0] for c in fm.calls], ["multi"])

fm = _FakeTmdb(multis={"某片": [{"media_type": "movie", "id": 10, "title": "某片", "release_date": "2020-01-01"}]})
p = parse_video_name("某片", "/in")
check("multi exact movie", recognize(fm, p, "/in"), ("movie", 10))

fm = _FakeTmdb(movies={"某片": [{"id": 11, "title": "某片", "original_title": "某片", "release_date": "2020-05-01"}]})
p = parse_video_name("某片.2020.1080p", "/in")
check("year movie exact match", recognize(fm, p, "/in"), ("movie", 11))
check("year movie searched with year range",
      [c[2] for c in fm.calls if c[0] == "movie"][:1], ["2020"])

# ------------------------------------------------------------------ template
cfg = Config(os.path.join(ROOT, "config", "config.yaml"))
tv_tpl = cfg.get("tv_rename_format")
movie_tpl = cfg.get("movie_rename_format")
r = render_template(tv_tpl, {"title": "学生会也有洞！", "year": "2026", "season": 1, "episode": 1,
                             "season_episode": "S01E01", "part": None, "videoFormat": None, "fileExt": ".mp4"})
check("tv template", r, "学生会也有洞！ (2026)/Season 1/学生会也有洞！ - S01E01 - 第 1 集.mp4")
r = render_template(tv_tpl, {"title": "某剧", "year": "", "season": 2, "episode": 10,
                             "season_episode": "S02E10", "fileExt": ".mkv"})
check("tv template no year", r, "某剧/Season 2/某剧 - S02E10 - 第 10 集.mkv")
r = render_template(movie_tpl, {"title": "Fate／kaleid liner プリズマ☆イリヤ", "year": "2013", "fileExt": ".mp4"})
check("movie template", r, "Fate／kaleid liner プリズマ☆イリヤ (2013)/Fate／kaleid liner プリズマ☆イリヤ (2013).mp4")
r = render_template("{% if not year %}无年份/{% endif %}{{title}}{{fileExt}}", {"title": "x", "fileExt": ".mp4"})
check("not condition", r, "无年份/x.mp4")

# ------------------------------------------------------------------ category (ported MoviePilot logic)
cat = CategoryHelper(os.path.join(ROOT, "config", "category.yaml"))
check("tv anime jp", cat.get_tv_category({"genre_ids": [16, 35], "origin_country": ["JP"]}), "动漫")
check("tv anime us (all anime)", cat.get_tv_category({"genre_ids": [16], "origin_country": ["US"]}), "动漫")
check("tv cn drama", cat.get_tv_category({"genre_ids": [18], "origin_country": ["CN"]}), "国产剧")
check("tv documentary", cat.get_tv_category({"genre_ids": [99], "origin_country": ["US"]}), "纪录片")
check("movie anime", cat.get_movie_category({"genre_ids": [16], "original_language": "ja"}), "动画电影")
check("movie zh", cat.get_movie_category({"genre_ids": [18], "original_language": "zh"}), "华语电影")
check("movie foreign", cat.get_movie_category({"genre_ids": [18], "original_language": "en"}), "外语电影")

# ------------------------------------------------------------------ directory routing (ported get_dir rules)
dirs = cfg.directories
check("route tv anime", select_directory(dirs, "电视剧", "动漫")["library_path"], "/DATA/Media/Movies")
check("route tv drama", select_directory(dirs, "电视剧", "国产剧")["library_path"], "/DATA/Media/剧集")
check("route movie anime", select_directory(dirs, "电影", "动画电影")["library_path"], "/DATA/Media/Movies")
check("route movie live", select_directory(dirs, "电影", "外语电影")["library_path"], "/DATA/Media/电影")

# ------------------------------------------------------------------ web settings form round-trip
import copy
import tempfile
import yaml

from moviepilot_lite.web import apply_settings_form

raw0 = yaml.safe_load(open(os.path.join(ROOT, "config", "config.yaml"), encoding="utf-8"))
s0 = raw0.get("settings") or {}
form = {
    "tmdb_api_key": s0.get("tmdb_api_key"), "tmdb_lang": s0.get("tmdb_lang"),
    "tmdb_api_domain": s0.get("tmdb_api_domain"), "tmdb_image_domain": s0.get("tmdb_image_domain"),
    "proxy_host": s0.get("proxy_host"), "default_sub": s0.get("default_sub"),
    "monitor_interval": str(s0.get("monitor_interval")), "stable_seconds": str(s0.get("stable_seconds")),
    "transfer_type": s0.get("transfer_type"), "overwrite_mode": s0.get("overwrite_mode"),
    "movie_rename_format": s0.get("movie_rename_format"),
    "tv_rename_format": s0.get("tv_rename_format"),
    "rmt_mediaext": " ".join(s0.get("rmt_mediaext") or []),
    "rmt_subext": " ".join(s0.get("rmt_subext") or []),
    "jellyfin_enabled": "on" if (s0.get("jellyfin") or {}).get("enabled") else "",
    "jellyfin_host": (s0.get("jellyfin") or {}).get("host"),
    "jellyfin_apikey": (s0.get("jellyfin") or {}).get("apikey"),
    "jellyfin_refresh_delay": str((s0.get("jellyfin") or {}).get("refresh_delay")),
    "web_enabled": "on", "web_host": "0.0.0.0", "web_port": "3000", "web_password": "",
    "logging_level": "INFO", "logging_console": "on",
    "logging_max_bytes": "10485760", "logging_backup_count": "7",
    "dir_count": str(len(raw0.get("directories") or [])),
}
for i, d in enumerate(raw0.get("directories") or []):
    p = "dir_%d_" % i
    for k in ("name", "download_path", "library_path", "media_type", "media_category",
              "monitor_type", "monitor_mode", "transfer_type", "overwrite_mode"):
        form[p + k] = str(d.get(k) if d.get(k) is not None else "")
    for k in ("renaming", "scraping", "notify"):
        if d.get(k):
            form[p + k] = "on"
raw2, errs = apply_settings_form(copy.deepcopy(raw0), form)
check("form roundtrip no errors", errs, [])
check("form roundtrip tv template", raw2["settings"]["tv_rename_format"], s0.get("tv_rename_format"))
check("form roundtrip dirs count", len(raw2["directories"]), len(raw0.get("directories") or []))
check("form roundtrip dir0", raw2["directories"][0].get("media_category"), "动漫")
with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8") as tf:
    tf.write(yaml.safe_dump(raw2, allow_unicode=True, sort_keys=False))
    tfname = tf.name
cfg2 = Config(tfname)
check("saved config loads", cfg2.directories[2].get("library_path"), "/DATA/Media/剧集")
os.unlink(tfname)

if FAILED:
    print("\n%d test(s) FAILED: %s" % (len(FAILED), FAILED))
    sys.exit(1)
print("\nALL TESTS PASSED")
