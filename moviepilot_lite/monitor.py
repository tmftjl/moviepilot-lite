# -*- coding: utf-8 -*-
"""
目录监控 + 整理入库引擎 —— 对应原版 monitor（目录监控）+ chain/transfer + chain/media 的整理链路。

流程（与 MoviePilot 原版一致）：
  监控目录发现新视频 → 识别标题 (TMDB) → 计算二级分类 (category.yaml) →
  匹配目录配置（媒体类型/类别）→ 按重命名模板改名为目标路径 → 移动 →
  外挂字幕配对 → 刮削 (NFO/图片) → 通知 Jellyfin 刷新媒体库
"""
import os
import time
import traceback

from .category import CategoryHelper
from .history import History
from .jellyfin import JellyfinClient
from .logger import get_logger
from .parser import parse_video_name
from .recognizer import (MEDIA_TYPE_MOVIE, MEDIA_TYPE_TV, recognize)
from .scraper import scrape_movie, scrape_tv
from .tmdb import TmdbClient, TmdbError
from .transfer import (cleanup_empty_dirs, move_file, move_subtitles,
                       render_dest, sanitize_filename, season_episode)

log_monitor = get_logger("monitor")
log_media = get_logger("media")
log_transfer = get_logger("transfer")


class Engine(object):
    def __init__(self, cfg):
        self.cfg = cfg
        try:
            from .mpmeta.shims import configure as _mpmeta_configure
            _mpmeta_configure(cfg.config_path)
        except Exception:
            pass
        self.mediaext = {e.lower() for e in cfg.get("rmt_mediaext") or []}
        self.subext = {e.lower() for e in cfg.get("rmt_subext") or []}
        self.tmdb = TmdbClient(
            api_key=cfg.tmdb_api_key,
            lang=cfg.get("tmdb_lang") or "zh-CN",
            api_domain=cfg.get("tmdb_api_domain") or "api.themoviedb.org",
            image_domain=cfg.get("tmdb_image_domain") or "image.tmdb.org",
            proxy=cfg.proxy,
        )
        self.category = CategoryHelper(cfg.category_path)
        self.history = History(cfg.log_dir)
        jf = cfg.jellyfin
        self.jellyfin = None
        if jf.get("enabled"):
            self.jellyfin = JellyfinClient(jf.get("host"), jf.get("apikey"),
                                           delay=jf.get("refresh_delay") or 0)
        self.monitor_entries = [d for d in cfg.directories if d.get("monitor_type") == "monitor"]
        self.watch_paths = sorted({os.path.normpath(d["download_path"]) for d in self.monitor_entries
                                   if d.get("download_path")})

    # ------------------------------------------------------------------ routing

    def _select_directory(self, media_type, category, src_path):
        """按原版 helper/directory.py get_dir 的规则选择目录配置：
        优先在源目录所在的 download_path 配置中匹配，否则在全部配置中按顺序匹配。"""
        dirs = self.cfg.directories
        src_abs = os.path.abspath(src_path)
        matching = []
        for d in dirs:
            dp = d.get("download_path")
            if dp and (src_abs == os.path.abspath(dp) or
                       src_abs.startswith(os.path.abspath(dp).rstrip(os.sep) + os.sep)):
                matching.append(d)
        candidates = matching if matching else dirs
        matched = []
        for d in candidates:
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

    # ------------------------------------------------------------------ process

    @staticmethod
    def _category_info(details):
        """TMDB 详情接口返回的是 genres:[{id,name}]；分类策略（category.yaml）按 genre_ids 匹配，
        这里与 MoviePilot 一致地补出 genre_ids 字段。"""
        info = dict(details or {})
        if not info.get("genre_ids"):
            info["genre_ids"] = [g.get("id") for g in (details.get("genres") or [])]
        return info

    def process_video(self, path):
        """处理单个视频文件。返回 True=已入库，False=无法识别（保留在原处）。"""
        base = os.path.basename(path)
        stem, ext = os.path.splitext(base)
        ext = ext.lower()
        parent = os.path.dirname(path)
        log_monitor.info("开始整理文件: %s" % path)
        parse = parse_video_name(stem, parent)
        log_media.info("开始识别标题：%s ..." % base)
        log_media.debug("解析结果：title=%r season=%s episode=%s year=%s"
                        % (parse["title"], parse["season"], parse["episode"], parse["year"]))

        # 网络/接口异常直接上抛，由主循环稍后重试
        res = recognize(self.tmdb, parse, parent)
        if res is None:
            log_media.warning("%s 无法识别媒体信息（TMDB 无匹配），保留在待整理目录" % base)
            return False
        kind, tmdb_id = res

        season_no = None
        ep_no = None
        season_data = None
        episode = None
        if kind == "tv":
            if parse.get("episode") is None:
                log_media.warning("%s 识别为电视剧但未能解析集数，保留在待整理目录" % base)
                return False
            details = self.tmdb.tv_details(tmdb_id)
            season_no = parse.get("season") if parse.get("season") is not None else 1
            ep_no = parse["episode"]
            try:
                season_data = self.tmdb.tv_season(tmdb_id, season_no)
            except TmdbError as e:
                log_media.warning("获取季信息失败：%s" % e)
            if season_data:
                for e in season_data.get("episodes") or []:
                    if e.get("episode_number") == ep_no:
                        episode = e
                        break
            title = details.get("name") or details.get("original_name") or parse.get("title")
            year = (details.get("first_air_date") or "")[:4]
            media_type = MEDIA_TYPE_TV
            category = self.category.get_tv_category(self._category_info(details)) if self.category.is_tv_category else ""
        else:
            details = self.tmdb.movie_details(tmdb_id)
            title = details.get("title") or details.get("original_title") or parse.get("title")
            year = (details.get("release_date") or "")[:4]
            media_type = MEDIA_TYPE_MOVIE
            category = self.category.get_movie_category(self._category_info(details)) if self.category.is_movie_category else ""

        log_media.info("%s 识别到媒体信息：%s %s (%s)" % (base, media_type, title, year or "未知年份"))

        dir_conf = self._select_directory(media_type, category, path)
        if not dir_conf:
            log_monitor.warning("未找到匹配的目录配置（%s / %s），%s 保留在待整理目录"
                                % (media_type, category or "无类别", base))
            return False
        lib = dir_conf["library_path"]
        log_transfer.info("获取整理目标路径：【local】%s" % lib)

        safe_title = sanitize_filename(title or "")
        if media_type == MEDIA_TYPE_TV:
            context = {
                "title": safe_title, "year": year or None, "season": season_no,
                "episode": ep_no, "season_episode": season_episode(season_no, ep_no),
                "fileExt": ext,
            }
            template = self.cfg.get("tv_rename_format")
        else:
            context = {"title": safe_title, "year": year or None, "fileExt": ext}
            template = self.cfg.get("movie_rename_format")
        dest = render_dest(lib, template, context)

        log_transfer.info("正在整理文件：【local】%s 到 【local】%s，操作类型：move" % (path, dest))
        try:
            move_file(path, dest, overwrite_mode=dir_conf.get("overwrite_mode")
                      or self.cfg.get("overwrite_mode") or "size")
        except Exception as e:  # noqa
            log_transfer.error("文件 %s 整理失败：%s" % (path, e))
            raise
        log_transfer.info("文件 %s 整理成功" % path)
        dest_dir = os.path.dirname(dest)
        new_stem = os.path.splitext(os.path.basename(dest))[0]
        log_transfer.info("%s 入库成功：%s" % (base, dest_dir))

        # 外挂字幕配对
        incoming_root = dir_conf.get("download_path")
        is_root_incoming = os.path.abspath(parent) == os.path.abspath(incoming_root)
        try:
            move_subtitles(parent, ep_no, new_stem, dest_dir, stem,
                           self.subext, self.cfg.get("default_sub") or "zh-cn", is_root_incoming)
        except Exception as e:  # noqa
            log_transfer.warning("字幕整理异常：%s" % e)

        # 刮削（原版可在目录配置里关闭 scraping）
        if dir_conf.get("scraping", True):
            log_media.info("开始刮削：%s ..." % dest)
            try:
                if media_type == MEDIA_TYPE_TV:
                    show_dir = os.path.dirname(dest_dir)
                    scrape_tv(self.tmdb, show_dir, dest_dir, season_no, details,
                              season_data, episode, new_stem)
                else:
                    scrape_movie(self.tmdb, dest_dir, new_stem, details)
            except Exception as e:  # noqa
                log_media.error("刮削失败：%s" % e)

        cleanup_empty_dirs(path, incoming_root)

        self.history.add({
            "status": "success", "src": path, "dest": dest, "media_type": media_type,
            "title": title, "year": year, "tmdb_id": tmdb_id, "category": category,
            "library": lib,
        })
        return True

    # ------------------------------------------------------------------ scan/loop

    def iter_video_files(self):
        for wp in self.watch_paths:
            if not os.path.isdir(wp):
                continue
            for root, dirs, files in os.walk(wp):
                dirs[:] = sorted(d for d in dirs if not d.startswith("."))
                for f in sorted(files):
                    if f.startswith(".") or f.lower().endswith(".tmp"):
                        continue
                    if os.path.splitext(f)[1].lower() not in self.mediaext:
                        continue
                    yield os.path.join(root, f)

    def _refresh_media_server(self):
        if not self.jellyfin:
            return
        try:
            self.jellyfin.refresh_library()
        except Exception as e:  # noqa
            log_monitor.error("刷新媒体库失败：%s" % e)

    def log_startup(self):
        from . import __title__, __version__
        log_monitor.info("%s %s 启动" % (__title__, __version__))
        log_monitor.info("监控目录：%s" % (", ".join(self.watch_paths) or "（无）"))
        log_monitor.info("找到 %d 个目录监控配置" % len(self.monitor_entries))
        for d in self.monitor_entries:
            log_monitor.info("  - %s：%s -> %s（类型:%s 类别:%s）"
                             % (d.get("name"), d.get("download_path"), d.get("library_path"),
                                d.get("media_type") or "全部", d.get("media_category") or "全部"))
        log_monitor.info("目录监控启动完成: 本地监控 %d 个" % len(self.watch_paths))

    def run_once(self):
        """立即处理监控目录下所有视频（不等待稳定判定）。"""
        any_moved = False
        for p in list(self.iter_video_files()):
            try:
                if self.process_video(p):
                    any_moved = True
            except Exception:  # noqa
                log_monitor.error("处理 %s 出错：\n%s" % (p, traceback.format_exc()))
        if any_moved:
            self._refresh_media_server()
        return any_moved

    def loop(self):
        interval = float(self.cfg.get("monitor_interval") or 3)
        stable = float(self.cfg.get("stable_seconds") or 6)
        self.log_startup()
        pending = {}  # path -> (sig, first_seen)
        failed = {}   # path -> sig（无法识别，文件变化后会重试）
        while True:
            any_moved = False
            try:
                seen = set()
                for p in self.iter_video_files():
                    seen.add(p)
                    try:
                        st = os.stat(p)
                    except OSError:
                        continue
                    sig = (st.st_size, st.st_mtime_ns)
                    if failed.get(p) == sig:
                        continue
                    if st.st_size <= 0:
                        continue
                    if p in pending and pending[p][0] == sig:
                        if time.time() - pending[p][1] >= stable:
                            pending.pop(p, None)
                            try:
                                ok = self.process_video(p)
                            except Exception:  # noqa (网络故障等：稍后重试)
                                log_monitor.error("处理 %s 出错，稍后重试：\n%s"
                                                  % (p, traceback.format_exc()))
                                pending[p] = (sig, time.time())
                                continue
                            if ok:
                                any_moved = True
                            else:
                                failed[p] = sig
                    else:
                        pending[p] = (sig, time.time())
                for k in list(pending):
                    if k not in seen:
                        pending.pop(k, None)
                for k in list(failed):
                    if k not in seen:
                        failed.pop(k, None)
            except Exception:  # noqa
                log_monitor.error("监控循环异常：\n%s" % traceback.format_exc())
            if any_moved:
                self._refresh_media_server()
            time.sleep(interval)
