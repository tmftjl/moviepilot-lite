# -*- coding: utf-8 -*-
"""
媒体识别 —— 用解析出的标题去 TMDB 搜索/匹配（移植自原版 chain/media.py + modules/themoviedb
的 recognize_media / _prepare_search_names / _search_by_name / tmdbapi.match / match_multi 逻辑）。
目录路由匹配 —— 移植自原版 helper/directory.py 的 get_dir() 匹配规则（顺序匹配 + 媒体类型/类别过滤）。
"""
import re

from .logger import get_logger
from .tmdb import TmdbError

log = get_logger("media")

# 原版 MediaType 的取值
MEDIA_TYPE_MOVIE = "电影"
MEDIA_TYPE_TV = "电视剧"

# 原版 StringUtils.clear：忽略特殊字符 + 去空格 + 大写（用于标题精确比较）
_CLEAR_RE = re.compile(r"[、.。,，·:：;；!！?？'’\"“”()（）\[\]【】「」\-—―\+\|\\_/&#～~]")
_ZW_RE = re.compile(r"[\u200B-\u200D\uFEFF]")


def _clear(text):
    if not text:
        return ""
    text = _ZW_RE.sub("", _CLEAR_RE.sub("", text))
    return re.sub(r"\s+", "", text).upper()


def _compare_names(name, tmdb_names):
    """原版 tmdbapi.__compare_names：忽略大小写和特殊字符后完全相等。"""
    if not name or not tmdb_names:
        return False
    if isinstance(tmdb_names, str):
        tmdb_names = [tmdb_names]
    q = _clear(name)
    if not q:
        return False
    for n in tmdb_names:
        if n and _clear(n) == q:
            return True
    return False


def _compare_prefix_cjk(name, tmdb_names):
    """中文名补充匹配：TMDB 中文标题常在后面拼接副标题/副名（如「君主·埃尔梅罗二世事件簿 -魔眼收集列车...」），
    搜索词是 TMDB 标题前缀且后接分隔符时视为匹配（仅用于中文搜索词、且在精确/别名匹配之后）。"""
    if not name or not tmdb_names:
        return False
    if not re.search(r"[\u4e00-\u9fff]", name):
        return False
    if isinstance(tmdb_names, str):
        tmdb_names = [tmdb_names]
    q = name.strip().lower()
    if not q:
        return False
    for n in tmdb_names:
        s = (n or "").strip().lower()
        if len(s) > len(q) and s.startswith(q) and s[len(q)] in " -–—:：·・/|（(【[，,":
            return True
    return False


def _year_range(year):
    """原版 _generate_year_range：有年份时按 年/年+1/年-1 依次查询。"""
    if not year:
        return [None]
    try:
        y = int(year)
    except (TypeError, ValueError):
        return [None]
    return [str(y), str(y + 1), str(y - 1)]


def _call(errors, attempts, fn, *args):
    """调用 TMDB 搜索；网络/接口错误记录后返回 None（原版记录错误返回空）。"""
    attempts[0] += 1
    try:
        return fn(*args) or []
    except TmdbError as e:
        errors.append(e)
        return None


def _alias_names(tmdb, kind, item, errors, attempts):
    """原版第二轮匹配：get_info 取别名/译名（tmdbapi.__get_names）。"""
    return _call(errors, attempts, tmdb.alternative_names, kind, item.get("id")) or []


def _match_movie(tmdb, name, year, errors, attempts):
    """原版 __search_movie_by_name + match(mtype=MOVIE)：按年份降序、过滤年份，
    第一轮匹配标题/原标题，第二轮匹配别名/译名。"""
    for search_year in _year_range(year):
        movies = _call(errors, attempts, tmdb.search_movie, name, search_year)
        if not movies:
            continue
        movies = sorted(movies, key=lambda x: x.get("release_date") or "0000-00-00", reverse=True)
        if search_year:
            movies = [m for m in movies if (m.get("release_date") or "")[:4] == search_year]
        for movie in movies:
            if _compare_names(name, [movie.get("title"), movie.get("original_title")]):
                return movie
        for movie in movies:
            if _compare_names(name, _alias_names(tmdb, "movie", movie, errors, attempts)):
                return movie
        for movie in movies:
            if _compare_prefix_cjk(name, [movie.get("title"), movie.get("original_title")]):
                return movie
    return None


def _match_tv(tmdb, name, year, errors, attempts):
    """原版 __search_tv_by_name + match(mtype=TV)：按首播日期降序、过滤年份，
    第一轮匹配标题/原名，第二轮匹配别名/译名。"""
    for search_year in _year_range(year):
        tvs = _call(errors, attempts, tmdb.search_tv, name, search_year)
        if not tvs:
            continue
        tvs = sorted(tvs, key=lambda x: x.get("first_air_date") or "0000-00-00", reverse=True)
        if search_year:
            tvs = [t for t in tvs if (t.get("first_air_date") or "")[:4] == search_year]
        for tv in tvs:
            if _compare_names(name, [tv.get("name"), tv.get("original_name")]):
                return tv
        for tv in tvs:
            if _compare_names(name, _alias_names(tmdb, "tv", tv, errors, attempts)):
                return tv
        for tv in tvs:
            if _compare_prefix_cjk(name, [tv.get("name"), tv.get("original_name")]):
                return tv
    return None


def _multi_sort_key(item):
    """原版 _sort_multi_results：电影在前，再按日期降序。"""
    date = item.get("release_date") or item.get("first_air_date") or "0000-00-00"
    return ("1" if item.get("media_type") == "movie" else "0") + date


def _match_multi(tmdb, name, errors, attempts):
    """原版 match_multi：/search/multi 按电影优先+日期降序，第一轮标题/原名，第二轮别名/译名。"""
    multis = _call(errors, attempts, tmdb.search_multi, name)
    if not multis:
        return None
    ordered = [m for m in sorted(multis, key=_multi_sort_key, reverse=True)
               if m.get("media_type") in ("movie", "tv")]
    for item in ordered:
        if item.get("media_type") == "movie":
            if _compare_names(name, [item.get("title"), item.get("original_title")]):
                return "movie", item
        else:
            if _compare_names(name, [item.get("name"), item.get("original_name")]):
                return "tv", item
    for item in ordered:
        kind = item.get("media_type")
        if _compare_names(name, _alias_names(tmdb, kind, item, errors, attempts)):
            return kind, item
    return None


def _search_by_name(tmdb, name, mtype, year, errors, attempts):
    """原版 _search_by_name。mtype: "tv" / "movie" / None(UNKNOWN)。返回 (kind, item) 或 None。"""
    if mtype == "tv":
        info = _match_tv(tmdb, name, year, errors, attempts)
        if not info:
            info = _match_tv(tmdb, name, None, errors, attempts)
        return ("tv", info) if info else None
    if mtype is None and not year:
        return _match_multi(tmdb, name, errors, attempts)
    # 电影 / 未知类型但带年份：先按电影查，再按电视剧查，最后 multi
    info = _match_movie(tmdb, name, year, errors, attempts)
    if info:
        return "movie", info
    info = _match_tv(tmdb, name, year, errors, attempts)
    if info:
        return "tv", info
    return _match_multi(tmdb, name, errors, attempts)


def recognize(tmdb, parse, parent_dir=None):
    """
    识别视频对应的 TMDB 媒体（与原版 themoviedb.recognize_media 保持一致）：
      * 搜索名称：解析出的候选名称（中文名 / 简体中文名 / 英文名）
      * 类型 + 年份规则：UNKNOWN 且无年份 → match_multi；
        电视剧 → 先带年份再不带年份搜 TV；
        其余 → 先电影（年/年+1/年-1），再电视剧，最后 match_multi
      * 名称比较：忽略特殊字符和大小写后完全相等，不做模糊匹配/相关性兜底
    :return: (kind, tmdb_id) 或 None（无法识别）
    :raises TmdbError: 网络/接口故障（可重试）
    """
    mtype = parse.get("media_type")
    if parse.get("tmdb_id"):
        _kind = {"电视剧": "tv", "电影": "movie"}.get(mtype or "")
        if _kind:
            log.info("文件名指定了 TMDB ID：%s %s" % (mtype, parse["tmdb_id"]))
            return _kind, str(parse["tmdb_id"])

    if mtype == "电视剧":
        kind_hint = "tv"
    elif mtype == "电影":
        kind_hint = "movie"
    elif parse.get("episode") is not None or parse.get("season") is not None:
        # 原版 MetaVideo / MetaAnime 解析出季或集时 type=TV
        kind_hint = "tv"
    else:
        kind_hint = None

    names = []
    for q in (parse.get("alt_titles") or []):
        q = (q or "").strip()
        if not q:
            continue
        if all(_clear(q) != _clear(x) for x in names):
            names.append(q)
    if parse.get("title"):
        t = parse["title"].strip()
        if t and all(_clear(t) != _clear(x) for x in names):
            names.append(t)
    if not names:
        return None

    year = parse.get("year")
    errors = []
    attempts = [0]
    for name in names:
        log.info("正在识别 %s ..." % name)
        res = _search_by_name(tmdb, name, kind_hint, year, errors, attempts)
        if res:
            kind, item = res
            nm = item.get("name") or item.get("title")
            dt = item.get("first_air_date") or item.get("release_date") or ""
            log.info("TMDB识别结果：%s %s (%s) %s"
                     % ("电视剧" if kind == "tv" else "电影", nm, dt[:4], item.get("id")))
            return kind, item.get("id")
    if errors and len(errors) >= attempts[0]:
        raise errors[-1]
    return None


def select_directory(directories, media_type, category):
    """
    目录路由匹配 —— 按配置顺序匹配（移植原版 helper/directory.py get_dir 的匹配规则）：
      * 未启用 monitor_type 的目录跳过
      * 目录 media_type 为空 → 全部类型匹配
      * 目录 media_type 相等且 media_category 为空 → 全部类别匹配
      * 目录 media_type、media_category 都相等 → 匹配
    :param media_type: "电影" / "电视剧"
    :param category:   category.yaml 匹配出的二级分类名，如 "动漫"、"国产剧"
    """
    matched = []
    for d in directories:
        if not d.get("monitor_type"):
            continue
        if not media_type or not d.get("media_type"):
            matched.append(d)
            continue
        if d.get("media_type") == media_type and not d.get("media_category"):
            matched.append(d)
            continue
        if d.get("media_type") == media_type and d.get("media_category") == category:
            matched.append(d)
            continue
    return matched[0] if matched else None
