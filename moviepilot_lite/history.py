# -*- coding: utf-8 -*-
"""
整理历史 —— 以 JSON Lines 形式记录每次入库（对应原版 MoviePilot 的「整理历史」），
保存于 logs/history.jsonl。
"""
import json
import os
import time


class History(object):
    def __init__(self, log_dir):
        self.path = os.path.join(log_dir, "history.jsonl")

    def add(self, record):
        rec = dict(record)
        rec.setdefault("time", time.strftime("%Y-%m-%d %H:%M:%S"))
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except Exception:  # noqa
            pass

    def tail(self, n=20):
        try:
            with open(self.path, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
        except OSError:
            return []
        out = []
        for line in lines[-n:]:
            try:
                out.append(json.loads(line))
            except Exception:  # noqa
                continue
        return out
