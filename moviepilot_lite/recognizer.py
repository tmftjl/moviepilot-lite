# -*- coding: utf-8 -*-
"""
媒体识别 —— 用解析出的标题去 TMDB 搜索/匹配（对应原版 chain/media.py 的识别环节），
目录路由匹配 —— 移植自原版 helper/directory.py 的 get_dir() 匹配规则（顺序匹配 + 媒体类型/类别过滤）。
"""
import difflib
import os

from .logger import get_logger
from .parser import clean_title, norm
from .tmdb import TmdbError

log = get_logger("media")

# 原版 MediaType 的取值
MEDIA_TYPE_MOVIE = "电影"
MEDIA_TYPE_TV = "电视剧"


def score_candidate(query, item, kind):
    q = norm(query)
    if not q:
        return 0.0
    if kind == "tv":
        names = [item.get("name"), item.get("original_name")]
    else:
        names = [item.get("title"), item.get("original_title")]
    best = 0.0
    for n in names:
        if not n:
            continue
        nn = norm(n)
        if not nn:
            continue
        if q == nn:
            sc = 100.0
        elif q in nn or nn in q:
            sc = 85.0
        else:
            sc = 65.0 * difflib.SequenceMatcher(None, q, nn).ratio()
        best = max(best, sc)
    return best + min(float(item.get("popularity") or 0) / 1000.0, 3.0)


def _search(tmdb, kind, query, year):
    """带年份优先、无年份回退的搜索；网络错误上抛 TmdbError。"""
    attempts = []
    if year:
        attempts.append(year)
    attempts.append(None)
    results = []
    last_err = None
    tried = 0
    for y in attempts:
        try:
            tried += 1
            if kind == "tv":
                results = tmdb.search_tv(query, y)
            else:
                results = tmdb.search_movie(query, y)
            last_err = None
        except TmdbError as e:
            last_err = e
            results = []
            continue
        if results:
            return results
    if last_err is not None and tried == len(attempts):
        raise last_err
    return results


def _try_query(tmdb, q, kinds, ep, year):
    """对一个候选标题做 TMDB 搜索。返回 (best, fallbacks, errors)。"""
    best = None
    fallbacks = []  # (kind, top_result, query) —— TMDB 相关性兜底（罗马音/别名搜索）
    errors = []
    for kind in kinds:
        try:
            results = _search(tmdb, kind, q, year)
        except TmdbError as e:
            errors.append(e)
            continue
        if results:
            fallbacks.append((kind, results[0], q))
        for item in results[:8]:
            sc = score_candidate(q, item, kind)
            if ep is not None and kind == "tv":
                sc += 15
            if ep is None and kind == "movie":
                sc += 10
            if best is None or sc > best[0]:
                best = (sc, kind, item, q)
        if best and best[0] >= 95:
            break
    return best, fallbacks, errors


def recognize(tmdb, parse, parent_dir):
    """
    识别视频对应的 TMDB 媒体。
    按候选标题顺序尝试：文件名解析出的标题优先，其次所在文件夹名；
    某个标题只要 TMDB 有结果就采用（含相关性兜底），不再尝试后续候选标题。
    :return: (kind, tmdb_id) 或 None（无法识别）
    :raises TmdbError: 网络/接口故障（可重试）
    """
    if parse.get("tmdb_id"):
        _kind = {"电视剧": "tv", "电影": "movie"}.get(parse.get("media_type") or "")
        if _kind:
            log.info("文件名指定了 TMDB ID：%s %s" % (parse.get("media_type"), parse["tmdb_id"]))
            return _kind, str(parse["tmdb_id"])
    queries = []
    for q in (parse.get("alt_titles") or []):
        if q and all(norm(q) != norm(x) for x in queries):
            queries.append(q)
    if parse.get("title") and all(norm(parse["title"]) != norm(x) for x in queries):
        queries.append(parse["title"])
    parent_title = clean_title(os.path.basename((parent_dir or "").rstrip("/\\")))
    if parent_title and all(norm(parent_title) != norm(q) for q in queries):
        queries.append(parent_title)
    if not queries:
        return None

    ep = parse.get("episode")
    kinds = ["tv", "movie"] if ep is not None else ["movie", "tv"]
    year = parse.get("year")
    all_errors = []
    for q in queries[:4]:
        best, fallbacks, errors = _try_query(tmdb, q, kinds, ep, year)
        all_errors.extend(errors)
        if best and best[0] >= 55:
            sc, kind, item, _q = best
            nm = item.get("name") or item.get("title")
            dt = item.get("first_air_date") or item.get("release_date") or ""
            log.info("TMDB识别结果：%s %s (%s) %s"
                     % ("电视剧" if kind == "tv" else "电影", nm, dt[:4], item.get("id")))
            return kind, item["id"]
        if fallbacks:
            fb = None
            for f in fallbacks:
                if f[0] == kinds[0]:
                    fb = f
                    break
            if fb is None:
                fb = fallbacks[0]
            kind, item, _q = fb
            nm = item.get("name") or item.get("title")
            dt = item.get("first_air_date") or item.get("release_date") or ""
            log.info("TMDB识别结果（相关性兜底）：%s %s (%s) %s"
                     % ("电视剧" if kind == "tv" else "电影", nm, dt[:4], item.get("id")))
            return kind, item["id"]
    if all_errors and len(all_errors) >= len(queries[:4]) * len(kinds):
        raise all_errors[-1]
    return None


def select_directory(directories, media_type, category):
    """
    目录路由匹配 —— 按配置顺序匹配（移植原版 helper/directory.py get_dir 的匹配规则）：
      * 未启用 monitor_type 的目录跳过
      * 目录 media_type 为空 → 全部类型匹配
      * 目录 media_type 相等且 media_category 为空 → 全部类别匹配
      * 目录 media_type、media_category 都相等 → 匹配
    :param media_type: "电影" / "电视剧"
    :param category:   category.yaml 匹配出的二级分类名，如 "动漫"、"动画电影"、"国产剧"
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
