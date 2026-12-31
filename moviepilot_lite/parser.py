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
    return {"title": title, "season": season, "episode": episode, "year": year, "bare": bare}
