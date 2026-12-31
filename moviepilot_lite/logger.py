# -*- coding: utf-8 -*-
"""
日志模块 —— 输出格式与 MoviePilot 一致：
    [2026-12-31 13:00:00] [INF] [monitor] 目录监控启动完成
日志同时写入 logs/moviepilot_lite.log（按大小轮转）和控制台。
"""
import logging
import os
import sys
from datetime import datetime
from logging.handlers import RotatingFileHandler

_LEVEL_MAP = {
    "DEBUG": "DBG",
    "INFO": "INF",
    "WARNING": "WRN",
    "ERROR": "ERR",
    "CRITICAL": "CRT",
}

_configured = False


class MpFormatter(logging.Formatter):
    def format(self, record):
        ts = datetime.fromtimestamp(record.created).strftime("%Y-%m-%d %H:%M:%S")
        lvl = _LEVEL_MAP.get(record.levelname, record.levelname[:3])
        name = record.name.rsplit(".", 1)[-1]
        return "[%s] [%s] [%s] %s" % (ts, lvl, name, record.getMessage())


def setup_logging(level="INFO", log_dir="logs", console=True,
                  max_bytes=10 * 1024 * 1024, backup_count=7):
    """初始化根 logger（幂等）。"""
    global _configured
    if _configured:
        return logging.getLogger("moviepilot_lite")
    root = logging.getLogger("moviepilot_lite")
    root.setLevel(getattr(logging, str(level).upper(), logging.INFO))
    root.propagate = False
    fmt = MpFormatter()
    os.makedirs(log_dir, exist_ok=True)
    fh = RotatingFileHandler(os.path.join(log_dir, "moviepilot_lite.log"),
                             maxBytes=int(max_bytes), backupCount=int(backup_count),
                             encoding="utf-8")
    fh.setFormatter(fmt)
    root.addHandler(fh)
    if console:
        ch = logging.StreamHandler(sys.stdout)
        ch.setFormatter(fmt)
        root.addHandler(ch)
    _configured = True
    return root


def get_logger(name):
    return logging.getLogger("moviepilot_lite." + name)
