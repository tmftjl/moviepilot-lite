# -*- coding: utf-8 -*-
"""
二级分类 —— 直接移植自 MoviePilot：
  app/modules/themoviedb/category.py 的 CategoryHelper（get_category 匹配逻辑原样搬过来）
  config/category.yaml               原版同一份配置文件
判断电影/电视剧的二级分类名称（如 动漫 / 动画电影 / 国产剧 / 外语电影 ...）。
"""
import yaml

from .logger import get_logger

log = get_logger("category")


class CategoryHelper(object):
    """二级分类（原版 CategoryHelper 的精简移植：只保留加载与匹配）"""

    def __init__(self, category_path):
        self._category_path = category_path
        self._categorys = {}
        self._movie_categorys = {}
        self._tv_categorys = {}
        self.init()

    def init(self):
        try:
            with open(self._category_path, "r", encoding="utf-8", errors="replace") as f:
                self._categorys = yaml.safe_load(f) or {}
        except Exception as err:  # noqa
            log.warning("二级分类策略配置文件加载出错：%s" % err)
            self._categorys = {}
        if not isinstance(self._categorys, dict):
            self._categorys = {}
        if self._categorys:
            self._movie_categorys = self._categorys.get("movie") or {}
            self._tv_categorys = self._categorys.get("tv") or {}
        log.info("已加载二级分类策略 category.yaml")

    @property
    def is_movie_category(self):
        return bool(self._movie_categorys)

    @property
    def is_tv_category(self):
        return bool(self._tv_categorys)

    @property
    def movie_categorys(self):
        return list(self._movie_categorys.keys()) if self._movie_categorys else []

    @property
    def tv_categorys(self):
        return list(self._tv_categorys.keys()) if self._tv_categorys else []

    def get_movie_category(self, tmdb_info):
        """判断电影的分类"""
        return self.get_category(self._movie_categorys, tmdb_info)

    def get_tv_category(self, tmdb_info):
        """判断电视剧的分类，包括动漫"""
        return self.get_category(self._tv_categorys, tmdb_info)

    @staticmethod
    def get_category(categorys, tmdb_info):
        """根据 TMDB 信息与分类配置文件进行比较，确定所属分类（逻辑同原版）"""
        if not tmdb_info:
            return ""
        if not categorys:
            return ""
        for key, item in categorys.items():
            if not item:
                return key
            match_flag = True
            for attr, value in item.items():
                if not value:
                    continue
                if attr == "release_year":
                    info_value = tmdb_info.get("release_date") or tmdb_info.get("first_air_date")
                    if info_value:
                        info_value = str(info_value)[:4]
                else:
                    info_value = tmdb_info.get(attr)
                if not info_value:
                    match_flag = False
                    continue
                elif attr == "production_countries":
                    info_values = [str(val.get("iso_3166_1")).upper() for val in info_value]
                else:
                    if isinstance(info_value, list):
                        info_values = [str(val).upper() for val in info_value]
                    else:
                        info_values = [str(info_value).upper()]
                values = [str(val) for val in value.split(",") if val]
                expanded_values = []
                for v in values:
                    if "-" not in v:
                        expanded_values.append(v)
                        continue
                    value_begin, value_end = v.split("-", 1)
                    prefix = ""
                    if value_begin.startswith("!"):
                        prefix = "!"
                        value_begin = value_begin[1:]
                    if value_begin.isdigit() and value_end.isdigit():
                        expanded_values.extend(
                            "%s%s" % (prefix, val) for val in range(int(value_begin), int(value_end) + 1))
                    else:
                        expanded_values.extend(["%s%s" % (prefix, value_begin),
                                                "%s%s" % (prefix, value_end)])
                values = list(map(str.upper, expanded_values))
                invert_values = [val[1:] for val in values if val.startswith("!")]
                values = [val for val in values if not val.startswith("!")]
                if values and not set(values).intersection(set(info_values)):
                    match_flag = False
                if invert_values and set(invert_values).intersection(set(info_values)):
                    match_flag = False
            if match_flag:
                return key
        return ""
