# -*- coding: utf-8 -*-
"""輸入 → 數對 → 磁場：依易經數字學的規則將各種輸入換成磁場序列。

規則說明與書中頁碼見 resources/rules/base_rules.json。
"""

from __future__ import annotations

from functools import lru_cache
from typing import Dict, List

from number_dna.log_provider import get_logger
from number_dna.models import FieldItem, InputType, PairMark
from number_dna.paths import CHARACTERS_PATH, KANGXI_PATH
from number_dna.rules import FIELD_BY_PAIR

_log = get_logger("FieldAnalyzer")

UNKNOWN_FIELD = "未知"

# ---------- 輸入 → 數字字串 ----------


@lru_cache(maxsize=None)
def load_strokes() -> Dict[str, int]:
    """讀取中文字的康熙筆劃數（只讀一次）。"""
    strokes: Dict[str, int] = {}
    with open(CHARACTERS_PATH, encoding="cp950", errors="ignore") as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 2 and parts[-1].isdigit():
                strokes[parts[0]] = int(parts[-1])
    # 部首改以原字計算，例如「陳」的阝是阜，11 -> 16 劃
    with open(KANGXI_PATH, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            _, extra, chars = line.split()
            for char in chars:
                strokes[char] += int(extra)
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
    """英文字母換成 1~26，保留數字並忽略其他字元。"""
    result = ""
    for char in text.upper():
        if "A" <= char <= "Z":
            result += str(ord(char) - ord("A") + 1)
        elif char.isdigit():
            result += char
    return result


# ---------- 數字字串 → 磁場 ----------


def pair_to_field(pair: str) -> str:
    """數對對應的磁場。碰到 0，或是頭尾的 5，都視同與另一個數字相同（伏位）。"""
    if "0" in pair or pair.count("5") == 1:
        return "伏位"
    return FIELD_BY_PAIR.get(pair, UNKNOWN_FIELD)


def digits_to_items(digits: str, offset: int = 0) -> List[FieldItem]:
    """將數字字串兩兩配對。offset 是第一個數字的位置（見 FieldItem）。"""
    last = len(digits) - 1
    # 中間的 5 不論幾個都略過，只留頭尾的 5
    kept = [(i, digit) for i, digit in enumerate(digits) if digit != "5" or i in (0, last)]
    items = []
    for (start, a), (end, b) in zip(kept, kept[1:]):
        pairs = [a + b]
        if end - start > 1 and {a, b} == {"1", "9"}:
            pairs = [a + b, b + a, a + b]  # 5 被 1、9 夾擊，前後重複一次：159 -> 1919
        items += [FieldItem(pair, pair_to_field(pair), start + offset, end + offset)
                  for pair in pairs]
    return items


def _with_cycle(digits: str) -> List[FieldItem]:
    """最後再加上末碼接回首碼的數對；頭尾都是 5 時 55 沒有對應的磁場，不加。"""
    items = digits_to_items(digits)
    pair = digits[-1:] + digits[:1]
    if items and pair != "55":
        items.append(FieldItem(pair, pair_to_field(pair), len(digits) - 1, len(digits),
                               PairMark.CYCLIC))
    return items


def to_items(input_type: InputType, value: str) -> List[FieldItem]:
    """將輸入換成磁場序列；無法轉換時回傳空列表。"""
    if input_type == InputType.NAME:
        return _with_cycle(name_to_digits(value))
    digits = letters_to_digits(value)
    if input_type == InputType.PLATE:
        return _with_cycle(digits)
    if input_type == InputType.ID and len(digits) == 10:
        # 字母 J~Z 是兩位數、A~I 只有一位，前面虛設 0 讓每個人的時段一致
        pair = "0" + digits[0]
        first = FieldItem(pair, pair_to_field(pair), 0, 1, PairMark.VIRTUAL)
        return [first, *digits_to_items(digits, offset=1)]
    return digits_to_items(digits)


def counted_fields(items: List[FieldItem]) -> List[str]:
    """要列入計算的磁場；虛設的不算。"""
    return [item.field for item in items if item.mark != PairMark.VIRTUAL]
