# -*- coding: utf-8 -*-
"""
整理（重命名 + 移动 + 字幕配对）—— 对应原版 chain/transfer.py 中用到的部分：
  * 重命名模板：原版 MOVIE_RENAME_FORMAT / TV_RENAME_FORMAT（config.yaml 可改）
  * 整理方式：move（原版默认，本地同盘 rename）
  * 覆盖模式 overwrite_mode=size：目标已存在且大小相同 → 跳过；不同 → 覆盖（原版配置项）
  * 外挂字幕按集号自动配对，命名为 <视频名>.default.chi.zh-cn.<ext>（原版 DEFAULT_SUB=zh-cn）
"""
import os
import re
import shutil

from .logger import get_logger
from .parser import parse_video_name, norm
from .template import render_template

log = get_logger("transfer")


def sanitize_filename(name):
    name = (name or "").strip()
    name = name.replace("/", "／").replace("\\", "＼")
    name = re.sub(r'[\x00-\x1f<>:"|?*]', "", name)
    return name.strip(" .")


def render_dest(library_path, template, context):
    """渲染重命名模板得到目标绝对路径（校验不越界）。"""
    rendered = render_template(template, context).replace("\\", "/").strip("/")
    parts = [p for p in rendered.split("/") if p]
    if not parts or any(p in (".", "..") for p in parts):
        raise ValueError("重命名模板渲染结果非法: %r" % rendered)
    return os.path.join(library_path, *parts)


def season_episode(season, episode):
    return "S%02dE%02d" % (int(season), int(episode))


def move_file(src, dst, overwrite_mode="size"):
    """移动文件到目标路径。"""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        try:
            if overwrite_mode == "size" and os.path.getsize(dst) == os.path.getsize(src):
                os.remove(src)
                log.info("目标文件已存在且大小相同，跳过：%s" % os.path.basename(dst))
                return False
            if overwrite_mode == "never":
                log.warning("目标文件已存在（overwrite_mode=never），跳过：%s" % os.path.basename(dst))
                return False
            os.remove(dst)
        except OSError:
            pass
    try:
        os.rename(src, dst)
    except OSError:
        shutil.move(src, dst)
    return True


def _sub_lang(filename, default_sub):
    if re.search(r"(?i)(?:CHT|繁|big5)", filename):
        return "zh-tw"
    return default_sub or "zh-cn"


def move_subtitles(src_dir, episode, new_stem, dest_dir, video_stem,
                   sub_exts, default_sub, is_root_incoming):
    """把与视频同集号的外挂字幕移动到目标目录并按原版格式改名。"""
    moved = 0
    roots = [src_dir]
    if not is_root_incoming:
        # 同目录下的字幕子目录（如 字幕/、Subs/），最多下探两层
        for root, dirs, _files in os.walk(src_dir):
            rel = os.path.relpath(root, src_dir)
            depth = 0 if rel == "." else rel.count(os.sep) + 1
            if depth >= 2:
                dirs[:] = []
                continue
            if root != src_dir:
                roots.append(root)
    for root in roots:
        try:
            names = sorted(os.listdir(root))
        except OSError:
            continue
        for f in names:
            ext = os.path.splitext(f)[1].lower()
            if ext not in sub_exts:
                continue
            sp = os.path.join(root, f)
            if not os.path.isfile(sp):
                continue
            sstem = os.path.splitext(f)[0]
            sp_parse = parse_video_name(sstem, root)
            match = False
            if episode is not None:
                if sp_parse["episode"] == episode:
                    match = True
                elif sp_parse["episode"] is None and video_stem and \
                        norm(sstem).startswith(norm(video_stem)):
                    match = True
            else:
                if video_stem and (norm(sstem).startswith(norm(video_stem)) or
                                   norm(video_stem).startswith(norm(sstem))):
                    match = True
            if not match:
                continue
            lang = _sub_lang(f, default_sub)
            dst = os.path.join(dest_dir, "%s.default.chi.%s%s" % (new_stem, lang, ext))
            if move_file(sp, dst, overwrite_mode="size"):
                log.info("外挂字幕整理成功：%s -> %s" % (f, os.path.basename(dst)))
                moved += 1
    return moved


def cleanup_empty_dirs(path, incoming_root):
    """从被移走文件所在目录开始，向上删除空目录（不删 incoming 根目录）。"""
    try:
        root = os.path.abspath(incoming_root)
        cur = os.path.abspath(os.path.dirname(path))
        while cur.startswith(root) and cur != root:
            try:
                os.rmdir(cur)
                cur = os.path.dirname(cur)
            except OSError:
                break
    except Exception:  # noqa
        pass
