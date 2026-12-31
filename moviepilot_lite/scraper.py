# -*- coding: utf-8 -*-
"""
刮削 —— 对应原版整理入库后的「刮削」环节（原版由 MediaChain 刮削进 NFO + 图片）：
  * tvshow.nfo / season.nfo / 单集 nfo / 电影 nfo —— 字段结构与原版产出一致
  * poster.jpg / fanart.jpg / backdrop.jpg / thumb.jpg / landscape.jpg / logo.png /
    seasonNN-poster.jpg / Season N/poster.jpg / 单集剧照 .jpg
图片/文字均来自 TMDB（zh-CN）。
"""
import os
from xml.sax.saxutils import escape as xml_escape

from .logger import get_logger

log = get_logger("media")

COUNTRY_NAMES = {
    "US": "United States of America", "JP": "Japan", "CN": "China", "HK": "Hong Kong",
    "TW": "Taiwan", "GB": "United Kingdom", "KR": "South Korea", "FR": "France",
    "DE": "Germany", "CA": "Canada", "AU": "Australia", "IN": "India", "TH": "Thailand",
    "RU": "Russia", "IT": "Italy", "ES": "Spain", "NZ": "New Zealand", "SG": "Singapore",
    "MY": "Malaysia", "PH": "Philippines", "ID": "Indonesia", "VN": "Vietnam",
    "MX": "Mexico", "BR": "Brazil", "SE": "Sweden", "NO": "Norway", "DK": "Denmark",
    "FI": "Finland", "NL": "Netherlands", "BE": "Belgium", "CH": "Switzerland",
    "AT": "Austria", "PL": "Poland", "CZ": "Czech Republic", "TR": "Turkey",
    "IL": "Israel", "AE": "United Arab Emirates", "SA": "Saudi Arabia", "ZA": "South Africa",
    "AR": "Argentina", "CL": "Chile", "CO": "Colombia", "PE": "Peru", "IE": "Ireland",
    "PT": "Portugal", "GR": "Greece", "UA": "Ukraine", "HU": "Hungary", "RO": "Romania",
}


def _cdata(s):
    return "<![CDATA[" + (s or "").replace("]]>", "]]]]><![CDATA[>") + "]]>"


def _write(path, text):
    tmp = path + ".part"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def _copy_if_missing(src, dst):
    try:
        if os.path.exists(src) and not os.path.exists(dst):
            import shutil
            shutil.copyfile(src, dst)
    except Exception:  # noqa
        pass


def _profile_url(path):
    return ("https://image.tmdb.org/t/p/original" + path) if path else ""


def _country_name(code):
    return COUNTRY_NAMES.get((code or "").upper(), code or "")


def pick_image(items, prefer=("zh", None, "en", "ja")):
    if not items:
        return None
    rank = {l: i for i, l in enumerate(prefer)}

    def _k(it):
        lang = it.get("iso_639_1")
        return (rank.get(lang, 50), -float(it.get("vote_average") or 0),
                -(it.get("vote_count") or 0))

    return sorted(items, key=_k)[0].get("file_path")


def _actor_block(a):
    return ("  <actor>\n"
            "    <name>%s</name>\n"
            "    <type>Actor</type>\n"
            "    <role>%s</role>\n"
            "    <tmdbid>%s</tmdbid>\n"
            "    <thumb>%s</thumb>\n"
            "    <profile>%s</profile>\n"
            "  </actor>\n") % (
        xml_escape(a.get("name") or ""), xml_escape(a.get("role") or ""), a.get("id") or "",
        xml_escape(a.get("thumb") or ""), xml_escape(a.get("profile") or ""))


# --------------------------------------------------------------------------- NFO

def build_tvshow_nfo(details):
    ext = details.get("external_ids") or {}
    ac = details.get("aggregate_credits") or {}
    out = ['<?xml version="1.0" encoding="utf-8"?>\n<tvshow>\n']
    tid = details.get("id")
    out.append("  <tmdbid>%s</tmdbid>\n" % tid)
    out.append('  <uniqueid type="tmdb" default="false">%s</uniqueid>\n' % tid)
    if ext.get("tvdb_id"):
        out.append("  <tvdbid>%s</tvdbid>\n" % ext["tvdb_id"])
        out.append('  <uniqueid type="tvdb">%s</uniqueid>\n' % ext["tvdb_id"])
    if ext.get("imdb_id"):
        out.append("  <imdbid>%s</imdbid>\n" % ext["imdb_id"])
        out.append('  <uniqueid type="imdb" default="true">%s</uniqueid>\n' % ext["imdb_id"])
    overview = details.get("overview") or ""
    out.append("  <plot>%s</plot>\n" % _cdata(overview))
    out.append("  <outline>%s</outline>\n" % _cdata(overview))
    directors = []
    for c in (ac.get("crew") or []):
        jobs = [j.get("job") for j in (c.get("jobs") or [])]
        if "Director" in jobs or c.get("job") == "Director":
            if c.get("name") not in [d[0] for d in directors]:
                directors.append((c.get("name"), c.get("id")))
    for name, pid in directors[:5]:
        out.append('  <director tmdbid="%s">%s</director>\n' % (pid or "", xml_escape(name or "")))
    for c in (ac.get("cast") or [])[:20]:
        roles = c.get("roles") or []
        role = roles[0].get("character") if roles else c.get("character")
        out.append(_actor_block({
            "name": c.get("name"), "role": role or "", "id": c.get("id"),
            "thumb": _profile_url(c.get("profile_path")),
            "profile": "https://www.themoviedb.org/person/%s" % c.get("id"),
        }))
    for g in (details.get("genres") or []):
        out.append("  <genre>%s</genre>\n" % xml_escape(g.get("name") or ""))
    if details.get("vote_average"):
        out.append("  <rating>%.1f</rating>\n" % float(details["vote_average"]))
    studios = []
    for s in (details.get("production_companies") or []) + (details.get("networks") or []):
        nm = s.get("name")
        if nm and nm not in studios:
            studios.append(nm)
    for s in studios:
        out.append("  <studio>%s</studio>\n" % xml_escape(s))
    for c in (details.get("origin_country") or []):
        out.append("  <country>%s</country>\n" % xml_escape(_country_name(c)))
    out.append("  <title>%s</title>\n" % xml_escape(details.get("name") or ""))
    out.append("  <originaltitle>%s</originaltitle>\n" % xml_escape(details.get("original_name") or ""))
    fd = details.get("first_air_date") or ""
    out.append("  <premiered>%s</premiered>\n" % fd)
    out.append("  <year>%s</year>\n" % fd[:4])
    out.append("  <season>-1</season>\n")
    out.append("  <episode>-1</episode>\n")
    out.append("</tvshow>\n")
    return "".join(out)


def build_season_nfo(season_no, season_data):
    sd = season_data or {}
    plot = sd.get("overview") or ""
    ad = sd.get("air_date") or ""
    out = ['<?xml version="1.0" encoding="utf-8"?>\n<season>\n']
    out.append("  <plot>%s</plot>\n" % _cdata(plot))
    out.append("  <outline>%s</outline>\n" % _cdata(plot))
    out.append("  <title>第 %s 季</title>\n" % season_no)
    out.append("  <premiered>%s</premiered>\n" % ad)
    out.append("  <releasedate>%s</releasedate>\n" % ad)
    out.append("  <year>%s</year>\n" % ad[:4])
    out.append("  <seasonnumber>%s</seasonnumber>\n" % season_no)
    out.append("</season>\n")
    return "".join(out)


def build_episode_nfo(ep):
    aired = ep.get("air_date") or ""
    out = ['<?xml version="1.0" encoding="utf-8"?>\n<episodedetails>\n']
    out.append('  <uniqueid type="tmdb" default="true">%s</uniqueid>\n' % ep.get("id"))
    out.append("  <tmdbid>%s</tmdbid>\n" % ep.get("id"))
    out.append("  <title>%s</title>\n" % xml_escape(ep.get("name") or ""))
    ov = ep.get("overview") or ""
    out.append("  <plot>%s</plot>\n" % _cdata(ov))
    out.append("  <outline>%s</outline>\n" % _cdata(ov))
    out.append("  <aired>%s</aired>\n" % aired)
    out.append("  <year>%s</year>\n" % aired[:4])
    out.append("  <season>%s</season>\n" % ep.get("season_number"))
    out.append("  <episode>%s</episode>\n" % ep.get("episode_number"))
    if ep.get("vote_average"):
        out.append("  <rating>%.1f</rating>\n" % float(ep["vote_average"]))
    out.append("</episodedetails>\n")
    return "".join(out)


def build_movie_nfo(details):
    ext = details.get("external_ids") or {}
    credits = details.get("credits") or {}
    out = ['<?xml version="1.0" encoding="utf-8"?>\n<movie>\n']
    tid = details.get("id")
    out.append("  <tmdbid>%s</tmdbid>\n" % tid)
    out.append('  <uniqueid type="tmdb" default="true">%s</uniqueid>\n' % tid)
    if ext.get("imdb_id"):
        out.append("  <imdbid>%s</imdbid>\n" % ext["imdb_id"])
        out.append('  <uniqueid type="imdb">%s</uniqueid>\n' % ext["imdb_id"])
    if ext.get("tvdb_id"):
        out.append("  <tvdbid>%s</tvdbid>\n" % ext["tvdb_id"])
        out.append('  <uniqueid type="tvdb">%s</uniqueid>\n' % ext["tvdb_id"])
    ov = details.get("overview") or ""
    out.append("  <plot>%s</plot>\n" % _cdata(ov))
    out.append("  <outline>%s</outline>\n" % _cdata(ov))
    for c in (credits.get("crew") or []):
        if c.get("job") == "Director":
            out.append('  <director tmdbid="%s">%s</director>\n'
                       % (c.get("id") or "", xml_escape(c.get("name") or "")))
    for c in (credits.get("cast") or [])[:20]:
        out.append(_actor_block({
            "name": c.get("name"), "role": c.get("character") or "", "id": c.get("id"),
            "thumb": _profile_url(c.get("profile_path")),
            "profile": "https://www.themoviedb.org/person/%s" % c.get("id"),
        }))
    for g in (details.get("genres") or []):
        out.append("  <genre>%s</genre>\n" % xml_escape(g.get("name") or ""))
    if details.get("vote_average"):
        out.append("  <rating>%.1f</rating>\n" % float(details["vote_average"]))
    for s in (details.get("production_companies") or []):
        if s.get("name"):
            out.append("  <studio>%s</studio>\n" % xml_escape(s["name"]))
    for c in (details.get("production_countries") or []):
        out.append("  <country>%s</country>\n" % xml_escape(_country_name(c.get("iso_3166_1"))))
    out.append("  <title>%s</title>\n" % xml_escape(details.get("title") or ""))
    out.append("  <originaltitle>%s</originaltitle>\n" % xml_escape(details.get("original_title") or ""))
    rd = details.get("release_date") or ""
    out.append("  <premiered>%s</premiered>\n" % rd)
    out.append("  <releasedate>%s</releasedate>\n" % rd)
    out.append("  <year>%s</year>\n" % rd[:4])
    out.append("</movie>\n")
    return "".join(out)


# --------------------------------------------------------------------------- scrape

def scrape_tv(tmdb, show_dir, season_dir, season_no, details, season_data, episode, ep_stem):
    """刮削剧集：剧集目录 / 季目录 / 单集。"""
    images = details.get("images") or {}
    poster = pick_image(images.get("posters")) or details.get("poster_path")
    if tmdb.download_image(poster, os.path.join(show_dir, "poster.jpg")):
        log.info("已保存图片：%s" % os.path.join(show_dir, "poster.jpg"))
    backdrop = pick_image(images.get("backdrops")) or details.get("backdrop_path")
    fanart = os.path.join(show_dir, "fanart.jpg")
    if tmdb.download_image(backdrop, fanart):
        for n in ("backdrop.jpg", "thumb.jpg", "landscape.jpg"):
            _copy_if_missing(fanart, os.path.join(show_dir, n))
        log.info("已保存图片：%s" % fanart)
    logo = pick_image(images.get("logos"), prefer=("zh", "en", None, "ja"))
    if logo and os.path.splitext(logo)[1].lower() == ".png":
        tmdb.download_image(logo, os.path.join(show_dir, "logo.png"))
    sposter = (season_data or {}).get("poster_path")
    if sposter:
        tmdb.download_image(sposter, os.path.join(show_dir, "season%02d-poster.jpg" % season_no))
        tmdb.download_image(sposter, os.path.join(season_dir, "poster.jpg"))
    if episode:
        if episode.get("still_path"):
            tmdb.download_image(episode["still_path"], os.path.join(season_dir, ep_stem + ".jpg"))
        _write(os.path.join(season_dir, ep_stem + ".nfo"), build_episode_nfo(episode))
    _write(os.path.join(show_dir, "tvshow.nfo"), build_tvshow_nfo(details))
    _write(os.path.join(season_dir, "season.nfo"), build_season_nfo(season_no, season_data))
    log.info("刮削完成：%s" % show_dir)


def scrape_movie(tmdb, movie_dir, base, details):
    """刮削电影。"""
    images = details.get("images") or {}
    poster = pick_image(images.get("posters")) or details.get("poster_path")
    tmdb.download_image(poster, os.path.join(movie_dir, "poster.jpg"))
    backdrop = pick_image(images.get("backdrops")) or details.get("backdrop_path")
    fanart = os.path.join(movie_dir, "fanart.jpg")
    if tmdb.download_image(backdrop, fanart):
        _copy_if_missing(fanart, os.path.join(movie_dir, "backdrop.jpg"))
    _write(os.path.join(movie_dir, base + ".nfo"), build_movie_nfo(details))
    log.info("刮削完成：%s" % movie_dir)
