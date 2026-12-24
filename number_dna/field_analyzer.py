# -*- coding: utf-8 -*-
"""輸入 → 數對 → 磁場：依易經數字學的規則將各種輸入換成磁場序列。

0 與 5 的處理規則說明見 resources/rules/base_rules.json。
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Dict, List

from number_dna.fields import FIELD_PAIRS
from number_dna.log_provider import get_logger
from number_dna.models import InputType
from number_dna.paths import CHARACTERS_PATH

_log = get_logger("FieldAnalyzer")

UNKNOWN_FIELD = "未知"
_FIELD_BY_PAIR = {pair: name for name, pairs in FIELD_PAIRS.items() for pair in pairs}

# ---------- 輸入 → 數字字串 ----------


@lru_cache(maxsize=None)
def load_strokes() -> Dict[str, int]:
    """讀取中文字的筆劃數（只讀一次）。"""
    strokes: Dict[str, int] = {}
    with open(CHARACTERS_PATH, encoding="cp950", errors="ignore") as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 2 and parts[-1].isdigit():
                strokes[parts[0]] = int(parts[-1])
    _log.info(f"已讀取 {len(strokes)} 個字的筆劃數")
    return strokes


def name_to_digits(name: str) -> str:
    """姓名換成筆劃數相連的字串；有未收錄的字時回傳空字串。"""
    strokes = load_strokes()
    for char in name:
        if char not in strokes:
            _log.warning(f"筆劃資料未收錄「{char}」，可加入 {CHARACTERS_PATH}")
            return ""
    return "".join(str(strokes[char]) for char in name)


def letters_to_digits(text: str) -> str:
    """英文字母換成 01~26，保留數字並忽略其他字元。"""
    result = ""
    for char in text.upper():
        if "A" <= char <= "Z":
            result += f"{ord(char) - ord('A') + 1:02d}"
        elif char.isdigit():
            result += char
    return result


# ---------- 數字字串 → 數對 ----------


def digits_to_pairs(digits: str) -> List[str]:
    """將數字字串兩兩配對，並處理 0 與 5 的特殊規則。"""
    # 5（不論幾個）夾在 1、9 之間：去掉 5 後前後數字重複一次，159 -> 1919
    digits = re.sub(r"15+9|95+1", lambda m: (m[0][0] + m[0][-1]) * 2, digits)

    # 其餘夾在中間的 5 一律跳過
    if len(digits) > 2:
        digits = digits[0] + digits[1:-1].replace("5", "") + digits[-1]

    # 頭尾的 5 視為伏位，即與相鄰數字相同，512 -> 112、125 -> 122
    if len(digits) >= 2:
        if digits[0] == "5":
            digits = digits[1] + digits[1:]
        if digits[-1] == "5":
            digits = digits[:-1] + digits[-2]

    # 0 與相鄰數字相同，30 -> 33；兩個都是 0 時為 00
    pairs = []
    for a, b in zip(digits, digits[1:]):
        if a == "0":
            a = b
        elif b == "0":
            b = a
        pairs.append(a + b)
    return pairs


def to_pairs(input_type: InputType, value: str) -> List[str]:
    """將輸入換成數對；無法轉換時回傳空列表。"""
    if input_type == InputType.NAME:
        return digits_to_pairs(name_to_digits(value))
    return digits_to_pairs(letters_to_digits(value))


# ---------- 數對 → 磁場 ----------


def pair_to_field(pair: str) -> str:
    return _FIELD_BY_PAIR.get(pair, UNKNOWN_FIELD)
