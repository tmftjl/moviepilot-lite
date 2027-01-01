# -*- coding: utf-8 -*-
"""
文件名解析 —— 从文件名/目录名解析出 标题 / 季 / 集 / 年份。

覆盖当前在用的命名形式：
  * 字幕组方括号命名   [Sakurato] Seitokai ni mo Ana wa Aru！ [01v2][AVC-8bit 1080P AAC][CHS].mp4
  * 标准命名           Show.Name.S01E05.1080p.mkv / Show - S01E05 / Show 1x05
  * 中文集数           番名 第05集 / 第 5 话
  * EP/E 命名          Show EP05 / Show E05
  * 横杠集数           番名 - 05.mp4
  * 纯数字文件名        18.mp4（番名取所在文件夹名，如 余红旧事/18.mp4）
  * 电影文件名         片名.2024.1080p.mkv / 魔法少女伊莉雅：雪下的誓言 劇場版 xxx 2017.mp4
"""
import os
import re

_PUNCT_RE = re.compile(r"[\s\u3000!！?？:：,，.。·・\-—–_/\\（）()\[\]【】「」『』《》〈〉～~“”\"'‘’|+&☆★♪]+")

EP_SXE = re.compile(r"(?i)(?:^|[^0-9a-z])s(\d{1,2})[ ._-]?e(\d{1,4})(?![0-9])")
EP_X = re.compile(r"(?i)(?:^|[^0-9a-z])(\d{1,2})x(\d{1,4})(?![0-9])")
EP_BRACKET = re.compile(r"\[(\d{1,3})(?:[vV]\d+)?\]")
EP_CN = re.compile(r"第\s*(\d{1,4})\s*[集话話期]")
EP_WORD = re.compile(r"(?i)(?:^|[^a-z0-9])(?:ep|e)(\d{1,4})(?![0-9])")
EP_DASH = re.compile(r"\s[-–—]\s(\d{1,4})(?:[vV]\d+)?(?=\s*(?:\[|【|\(|\.|$))")
EP_BARE = re.compile(r"^0*(\d{1,4})(?:[vV]\d+)?$")

_YEAR_SUFFIX_RE = re.compile(r"[\s._\-]*[\(（\[【]?\s*((?:19|20)\d{2})\s*[\)）\]】]?\s*$")
_TAIL_TAG_RE = re.compile(r"[\s._\-]*[\[【][^\]】]*[\]】]\s*$")
_TAIL_NOISE_RE = re.compile(
    r"(?i)(?:[\s._\-]+)(?:\d{3,4}p|4k|8k|uhd|hdr10\+?|hdr|dv|dovi|webrip|web[ -]?dl|web|bluray|blu[ -]?ray|"
    r"bdrip|brrip|dvdrip|hdrip|hdtv|remux|x264|x265|h\.?264|h\.?265|hevc|avc|10bit|8bit|aac|ac3|eac3|"
    r"dts|flac|dual[ -]?audio|chs|cht|gb|big5|简繁|简日|繁日|简体|繁体|中字|中英|双语|无删减|高清|超清|完整版)"
    r"[\s._\-\]]*$")


def norm(s):
    """归一化：小写、去空格和常见标点，用于标题比较。"""
    return _PUNCT_RE.sub("", (s or "").lower())


def clean_title(t):
    """去掉前后缀标签：开头 [字幕组]、【xxx】；结尾 (2024)、[1080P]、x264 等噪音。"""
    t = (t or "").strip(" ._-–—~")
    while True:
        m = re.match(r"^\s*[\[【][^\]】]*[\]】]\s*", t)
        if not m:
            break
        t = t[m.end():]
    for _ in range(8):
        before = t
        t = _YEAR_SUFFIX_RE.sub("", t)
        t = _TAIL_TAG_RE.sub("", t)
        t = _TAIL_NOISE_RE.sub("", t)
        t = t.strip(" ._-–—~")
        if t == before:
            break
    return t


def _valid_episode(v):
    return 0 < int(v) < 1900



# 方括号命名 [字幕组][番名][NCED][1080P][BDRip]... 里，用来识别「非标题」的标签组
_TAG_WORDS = {
    "bd", "bdrip", "bdremux", "brrip", "dvdrip", "hdrip", "hdtv", "remux", "webrip",
    "web", "dl", "webdl", "bluray", "blu", "ray", "tv", "sp", "ova", "oad", "op", "ed",
    "ncop", "nced", "pv", "cm", "menu", "creditless", "tokuten", "special", "extras",
    "x264", "x265", "avc", "hevc", "av1", "hdr", "hdr10", "hdr10+", "dv", "dovi", "sdr",
    "aac", "ac3", "eac3", "dts", "dtshd", "flac", "opus", "mp3", "pcm", "lac", "dual",
    "audio", "ma10p", "hi10p", "main10", "chs", "cht", "gb", "big5", "gbk", "utf8",
    "简繁", "简繁外挂", "简繁内封", "简体", "繁体", "简日", "繁日", "简中", "繁中",
    "中字", "中英", "双语", "内封", "内嵌", "外挂", "外挂字幕", "字幕", "无修", "合集",
    "全集", "特典", "合集+特典", "rev", "repack", "fin", "end", "mkv", "mp4",
}
_TECH_TOKEN_RE = re.compile(
    r"(?i)^(?:\d{3,4}[pi]|[48]k|uhd|\d{1,2}bit|x26[45]|h\.?26[45]|ma10p|hi10p|hdr10\+?|\d+\.\d+ch)$")
_GROUP_SPLIT_RE = re.compile(r"[\s._\-+&/]+")
_BRACKET_GROUP_RE = re.compile(r"[\[【]([^\]】]*)[\]】]")


def _is_tag_group(g):
    """判断方括号里的一组内容是不是技术标签/集数/年份（而不是标题）。"""
    g = (g or "").strip()
    if not g:
        return True
    if re.match(r"(?i)^\d{1,3}(?:[vV]\d+)?$", g):   # 01 / 01v2
        return True
    if re.match(r"^(?:19|20)\d{2}$", g):             # 年份
        return True
    tokens = [t for t in _GROUP_SPLIT_RE.split(g) if t]
    if not tokens:
        return True
    for t in tokens:
        tl = t.lower()
        if tl in _TAG_WORDS or _TECH_TOKEN_RE.match(t):
            continue
        return False
    return True


def bracket_title(text):
    """从全方括号命名（[字幕组][番名][标签]...）里取番名：
    跳过第一组（通常是字幕组/发布组）和技术标签组，取第一组像标题的内容。"""
    groups = [m.group(1).strip() for m in _BRACKET_GROUP_RE.finditer(text or "")]
    cands = [(i, g) for i, g in enumerate(groups) if not _is_tag_group(g)]
    for i, g in cands:
        if i > 0:
            return g
    return cands[0][1] if cands else ""


def _mpmeta_parse(stem):
    """
    调用原版 MoviePilot 的识别入口 MetaInfo()（mpmeta 包，原样搬运：自定义识别词 WordsMatcher
    → find_metainfo → MetaAnime/MetaVideo）。返回 None 表示不可用（缺少依赖时自动降级为纯正则解析）。
    """
    try:
        from .mpmeta import MetaInfo
    except Exception:
        return None
    try:
        m = MetaInfo(stem)
    except Exception:
        return None
    names = []

    def _add_name(x):
        x = (x or "").strip()
        if not x or x in names:
            return
        # anitopy 解析纯中文方括号标题失败时会把 [HEVC-10bit] 之类的技术标签当标题，这里过滤掉
        if _is_tag_group(x) or _TECH_TOKEN_RE.match(x):
            return
        names.append(x)

    for x in (getattr(m, "cn_name", None), getattr(m, "en_name", None), getattr(m, "name", None),
              getattr(m, "original_name", None)):
        _add_name(x)
    episode = getattr(m, "begin_episode", None)
    season = getattr(m, "begin_season", None)
    year = None
    try:
        year = int(getattr(m, "year")) if getattr(m, "year", None) else None
    except Exception:
        year = None
    # 自定义识别词把英/日文标题替换成中文后，anitopy 的动漫识别分支可能取错标题（把标签组当标题），
    # 这里用替换后的标题再走一次 MetaVideo 取回正确名称。
    if getattr(m, "apply_words", None):
        try:
            from .mpmeta.words import WordsMatcher
            from .mpmeta.metavideo import MetaVideo
            replaced, _ = WordsMatcher().prepare(stem)
            if replaced and replaced != stem:
                v = MetaVideo(replaced)
                for x in (getattr(v, "cn_name", None), getattr(v, "en_name", None),
                          getattr(v, "name", None), getattr(v, "original_name", None)):
                    _add_name(x)
                if episode is None:
                    episode = getattr(v, "begin_episode", None)
                if season is None:
                    season = getattr(v, "begin_season", None)
                if year is None and getattr(v, "year", None):
                    try:
                        year = int(v.year)
                    except Exception:
                        pass
        except Exception:
            pass
    tmdbid = getattr(m, "tmdbid", None)
    mtype = getattr(getattr(m, "type", None), "value", None)  # 电影 / 电视剧 / 未知
    if not names and episode is None and season is None and year is None and not tmdbid:
        return None
    return {
        "names": names,
        "season": season,
        "episode": episode,
        "year": year,
        "tmdbid": int(tmdbid) if tmdbid else None,
        "media_type": mtype if mtype in ("电影", "电视剧") else None,
        "apply_words": list(getattr(m, "apply_words", None) or []),
    }


def parse_video_name(stem, parent_dir):
    """
    解析视频文件名（或字幕文件名）。

    :param stem: 不含扩展名的文件名
    :param parent_dir: 文件所在目录（纯数字文件名时用目录名当番名）
    :return: dict(title, season, episode, year, bare)
    """
    s = (stem or "").strip()
    season = None
    episode = None
    title_part = s
    matched = False

    m = EP_SXE.search(s)
    if m:
        season = int(m.group(1))
        episode = int(m.group(2))
        title_part = s[:m.start()]
        matched = True
    if not matched:
        m = EP_X.search(s)
        if m and _valid_episode(m.group(2)):
            season = int(m.group(1))
            episode = int(m.group(2))
            title_part = s[:m.start()]
            matched = True
    if not matched:
        m = EP_BRACKET.search(s)
        if m and _valid_episode(m.group(1)):
            episode = int(m.group(1))
            title_part = s[:m.start()]
            matched = True
    if not matched:
        m = EP_CN.search(s)
        if m:
            episode = int(m.group(1))
            title_part = s[:m.start()]
            matched = True
    if not matched:
        for m in EP_WORD.finditer(s):
            if not _valid_episode(m.group(1)):
                continue
            episode = int(m.group(1))
            title_part = s[:m.start()]
            matched = True
            break
    if not matched:
        m = EP_DASH.search(s)
        if m and _valid_episode(m.group(1)):
            episode = int(m.group(1))
            title_part = s[:m.start()]
            matched = True
    if not matched:
        m = EP_BARE.match(s)
        if m and _valid_episode(m.group(1)):
            episode = int(m.group(1))
            title_part = ""
            matched = True

    bare = bool(matched and episode is not None and not title_part.strip())

    title = clean_title(title_part) if title_part.strip() else ""
    if not title:
        # [字幕组][番名][标签]... 这种把番名也放进方括号的命名，clean_title 会把整串都当标签去掉
        title = bracket_title(title_part.strip() or s)
    if not title:
        parent = os.path.basename((parent_dir or "").rstrip("/\\"))
        title = clean_title(parent)
        # 如果所在目录是 Season 1 / S01 之类，再往上取一层
        if re.match(r"(?i)^(season|s)\s*\d+$", title or ""):
            grand = os.path.basename(os.path.dirname((parent_dir or "").rstrip("/\\")))
            title = clean_title(grand)

    year = None
    ym = re.search(r"(?<!\d)((?:19|20)\d{2})(?!\d)", s)
    if ym:
        y = int(ym.group(1))
        if 1900 <= y <= 2099:
            year = y

    alt_titles = []
    # 原版 MoviePilot 的识别入口 MetaInfo()（WordsMatcher 自定义识别词 → find_metainfo → MetaAnime/MetaVideo）
    mm = _mpmeta_parse(s)
    if mm:
        if not title and mm["names"]:
            title = mm["names"][0]
        if season is None and mm.get("season") is not None:
            season = mm["season"]
        if episode is None and mm.get("episode") is not None:
            episode = mm["episode"]
            if title_part.strip() == "" and not title:
                title = mm["names"][0] if mm["names"] else ""
        if year is None and mm.get("year"):
            year = mm["year"]
        for n in mm["names"]:
            if n not in alt_titles:
                alt_titles.append(n)
    if title and title not in alt_titles:
        alt_titles.insert(0, title)
    return {"title": title, "season": season, "episode": episode, "year": year,
            "bare": bare, "alt_titles": alt_titles,
            "tmdb_id": mm.get("tmdbid") if mm else None,
            "media_type": mm.get("media_type") if mm else None,
            "apply_words": mm.get("apply_words") if mm else None}
