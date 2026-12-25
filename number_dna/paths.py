# -*- coding: utf-8 -*-
"""共用路徑常數，其餘模組一律從這裡 import，不要各自重算。

data/（設定、歷史紀錄、金鑰）與 resources/（筆劃檔、規則檔）是執行期
讀寫／讀取的資料，不是程式邏輯，所以留在 number_dna/ 外層，跟 main.py
同一層。
"""
import os

_PKG_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(_PKG_DIR)

DATA_DIR = os.path.join(PROJECT_ROOT, "data")
RESOURCES_DIR = os.path.join(PROJECT_ROOT, "resources")
STATIC_DIR = os.path.join(_PKG_DIR, "static")

CONFIG_PATH = os.path.join(_PKG_DIR, "config.yml")
CHARACTERS_PATH = os.path.join(RESOURCES_DIR, "characters.txt")
KANGXI_PATH = os.path.join(RESOURCES_DIR, "kangxi_strokes.txt")
FIELD_RULES_PATH = os.path.join(RESOURCES_DIR, "rules", "field_rules.json")
PROFILE_RULES_PATH = os.path.join(RESOURCES_DIR, "rules", "profile_rules.json")


def to_absolute_path(path: str) -> str:
    """相對路徑以專案根目錄為準；絕對路徑與「~」開頭的路徑照原意解讀。"""
    return os.path.join(PROJECT_ROOT, os.path.expanduser(path))
