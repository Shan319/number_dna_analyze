# -*- coding: utf-8 -*-
"""磁場序列的解讀：每個磁場的時段、伏位的延續、本命型與組合。

    身分證    第一組 0~10 歲，之後每 5 年一組，最後一組到 70 歲（p.5~6）
    手機號碼  每組一週，走完再循環（p.13）
    姓名      70 歲平均分給每個字，用該字的筆劃看磁場（p.31）

書中其他輸入沒有明確的時段，不顯示。本命指身分證字號（p.5）。
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence

from number_dna.field_analyzer import (counted_fields, letters_to_digits, load_strokes,
                                       pair_to_field)
from number_dna.models import FieldItem, InputType
from number_dna.rules import THEMES, pair_strength, parse_condition

_LIFESPAN = 70

# ---------- 時段 ----------


def _age(position: int) -> int:
    """身分證（換成 11 個數字）第 position 個位置對應的年齡。"""
    return {0: 0, 10: _LIFESPAN}.get(position, 5 + 5 * position)


def time_label(input_type: InputType, item: FieldItem) -> str:
    """一個磁場的時段；沒有對應的時段時為空字串。"""
    if input_type == InputType.ID:
        return f"{_age(item.start)}–{_age(item.end)} 歲"
    if input_type == InputType.PHONE:
        first, last = item.start + 1, item.end
        return f"第 {last} 週" if first == last else f"第 {first}–{last} 週"
    return ""


def name_stages(name: str) -> List[Dict[str, Any]]:
    """姓名每個字的人生階段。"""
    stages = []
    for i, char in enumerate(name):
        pair = f"{load_strokes()[char]:02d}"
        start, end = (_LIFESPAN * n // len(name) for n in (i, i + 1))
        stages.append({"label": char, "pair": pair, "field": pair_to_field(pair),
                       "strength": pair_strength(pair), "time": f"{start}–{end} 歲"})
    return stages


# ---------- 伏位的延續 ----------


def continued_fields(items: Sequence[FieldItem]) -> List[str]:
    """每個伏位延續的磁場（前面最近的非伏位）；不是伏位或前面沒有時為空字串。"""
    result, previous = [], ""
    for item in items:
        if item.field != "伏位":
            previous = item.field
        result.append(previous if item.field == "伏位" else "")
    return result


# ---------- 本命型與組合 ----------


def dominant_fields(counts: Mapping[str, int]) -> List[str]:
    """組數最多的磁場，即本命型；同樣多時都算。"""
    return [name for name, n in counts.items() if n == max(counts.values())]


def _matches(condition_text: str, counts: Mapping[str, int], fields: Sequence[str],
             digits: str) -> bool:
    condition = parse_condition(condition_text)
    size = len(condition.sequence)
    return (set(condition.types) <= set(dominant_fields(counts))
            and all(counts.get(name, 0) >= n for name, n in condition.counts.items())
            and all(text in digits for text in condition.digits)
            and (not size or any(list(fields[i:i + size]) == condition.sequence
                                 for i in range(len(fields) - size + 1))))


def match_themes(value: str, items: List[FieldItem],
                 counts: Mapping[str, int]) -> List[Dict[str, Any]]:
    """身分證 value 符合的本命組合，依主題分組；沒有符合的主題不列出。"""
    digits = letters_to_digits(value)
    fields = counted_fields(items)
    themes = []
    for theme in THEMES:
        traits = []
        for trait in theme.traits:
            matched = [text for text in trait.when if _matches(text, counts, fields, digits)]
            if matched:
                traits.append({"text": trait.text, "when": matched})
        if traits:
            themes.append({"name": theme.name, "traits": traits})
    return themes
