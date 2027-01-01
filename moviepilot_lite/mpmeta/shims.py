# -*- coding: utf-8 -*-
"""
原版 MetaVideo / MetaAnime / metainfo / WordsMatcher 依赖的最小垫片。
精简版没有 MoviePilot 的数据库、配置中心与日志体系，这里提供同名实现：
  * SystemConfigOper —— 等价于原版 app.db.systemconfig_oper：自定义识别词 / 自定义占位符 /
    自定义制作组从 Lite 自己的 config.yaml（settings.custom_identifiers / settings.customization /
    settings.custom_release_groups）读取，其他配置项返回 None（等同原版未配置）
  * settings        —— 提供 MetaVideo / metainfo 用到的 RMT_MEDIAEXT / RMT_SUBEXT / RMT_AUDIOEXT
  * logger          —— 转发到 moviepilot_lite 的日志
  * zhconv_convert  —— 原版 app/utils/zhconv.py 的简繁转换（缺失 zhconv_rs 时原样返回）
"""
import yaml

from ..logger import get_logger

logger = get_logger("mpmeta")

# 由 Engine 启动时调用 configure(config_path) 设置
_config_path = None
_KEY_MAP = {
    "CustomIdentifiers": "custom_identifiers",
    "Customization": "customization",
    "CustomReleaseGroups": "custom_release_groups",
}


def configure(config_path):
    """设置 Lite 配置文件路径（config.yaml），供 SystemConfigOper 读取自定义识别配置。"""
    global _config_path
    _config_path = config_path


def _read_settings():
    if not _config_path:
        return {}
    try:
        with open(_config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        return data.get("settings") or {}
    except Exception:
        return {}


class SystemConfigOper(object):
    """等价于原版 SystemConfigOper（仅实现读取，数据源为 Lite 的 config.yaml）。"""

    def __init__(self, *args, **kwargs):
        pass

    def get(self, key=None, default=None):
        k = getattr(key, "value", key)
        k = str(k or "")
        field = _KEY_MAP.get(k)
        if not field:
            return default
        val = _read_settings().get(field)
        if isinstance(val, str):
            val = [x.strip() for x in val.splitlines() if x.strip()]
        return val if val else default

    def set(self, key, value=None):
        return True


class _Settings(object):
    # 对应原版 app/core/config.py 的默认值
    RMT_MEDIAEXT = ['.mp4', '.mkv', '.ts', '.iso', '.rmvb', '.avi', '.mov', '.mpeg', '.mpg', '.wmv',
                    '.3gp', '.asf', '.m4v', '.flv', '.m2ts', '.strm', '.tp', '.f4v']
    RMT_SUBEXT = ['.srt', '.ass', '.ssa', '.sup']
    RMT_AUDIOEXT = ['.aac', '.ac3', '.amr', '.caf', '.cda', '.dsf', '.dff', '.kar', '.m4a', '.mp1', '.mp2',
                    '.mp3', '.mid', '.mod', '.mka', '.mpc', '.nsf', '.ogg', '.pcm', '.rmi', '.s3m', '.snd',
                    '.spx', '.tak', '.tta', '.vqf', '.wav', '.wma', '.aifc', '.aiff', '.alac', '.adif',
                    '.adts', '.flac', '.midi', '.opus', '.sfalc']


settings = _Settings()


def zhconv_convert(text, target):
    """原版 app/utils/zhconv.py：用 zhconv-rs 做中文简繁转换。"""
    try:
        from zhconv_rs import zhconv as _zhconv
        return _zhconv(text, target)
    except Exception:
        return text
