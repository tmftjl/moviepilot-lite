# -*- coding: utf-8 -*-
"""
原版用 Rust 扩展做加速 (app.utils.rust_accel)。精简版没有编译 Rust 扩展，
这里提供等价空实现：metainfo.py 检测到返回 None 会自动走等价的 Python 实现（_build_meta_info / _find_metainfo_python）。
"""


def parse_metainfo(*args, **kwargs):
    return None


def parse_metainfo_path(*args, **kwargs):
    return None


def find_metainfo(*args, **kwargs):
    return None


def supports_extended_media_ids():
    return False
