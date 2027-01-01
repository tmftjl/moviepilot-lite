# -*- coding: utf-8 -*-
"""
原版 MoviePilot（jxxghp/MoviePilot，GPL-3.0）的媒体名称识别模块原样搬运：
    core/metainfo.py        MetaInfo() / is_anime() / find_metainfo()  —— 识别入口（含自定义识别词）
    core/meta/metabase.py   MetaBase
    core/meta/metavideo.py  MetaVideo   （电影/电视剧：SxxExx、Show.EP05、Show - 01 等）
    core/meta/metaanime.py  MetaAnime   （动漫：anitopy 解析字幕组方括号命名）
    core/meta/words.py      WordsMatcher（自定义识别词：屏蔽 / 替换 / 集偏移）
    core/meta/infopath.py   从路径推断季/集
    core/meta/{customization,releasegroup,streamingplatform}.py
    utils/{string,tokens,singleton}.py、schemas/types.py
只改写了 import 路径（app.x → mpmeta 内部相对导入）并加了最小依赖垫片 shims.py / rust_accel.py
（Rust 加速缺失时 metainfo.py 自动走等价的 Python 实现），识别逻辑本身与原版一致。
依赖：anitopy、cn2an、regex、dateparser、python-dateutil、pytz、tzlocal、six、zhconv-rs
（Pinyin2Hanzi 缺失时会自动降级，不影响主要识别）。
"""
from .metabase import MetaBase
from .metavideo import MetaVideo
from .metaanime import MetaAnime
from .metainfo import MetaInfo, MetaInfoPath, is_anime, find_metainfo
from .words import WordsMatcher
from .shims import configure, SystemConfigOper

__all__ = ["MetaBase", "MetaVideo", "MetaAnime", "MetaInfo", "MetaInfoPath",
           "is_anime", "find_metainfo", "WordsMatcher", "configure", "SystemConfigOper"]
