# -*- coding: utf-8 -*-
"""磁場計數 → 幸運數字：算出抵消凶星所需的吉星，再以「磁場接龍」
（前一數對的末碼接下一數對的首碼）串成指定長度的數字。
"""

from __future__ import annotations

import random
from typing import Dict, List, Mapping, Optional, Tuple

from number_dna.fields import FIELD_PAIRS, GOOD_FIELDS

# 抵消五鬼需要的組合，接龍時從中任選一種磁場
_COMBO = "天醫+生氣+延年"
# 為了包含指定吉星，每組數字最多重新接龍的次數
_MAX_ATTEMPTS = 200


def needed_fields(counts: Mapping[str, int]) -> Dict[str, int]:
    """抵消 counts 中的凶星所需的各吉星數量。"""
    needed = {"天醫": 0, "生氣": 0, "伏位": 0, "延年": 0, _COMBO: 0}
    needed["天醫"] += counts.get("絕命", 0)
    needed["延年"] += counts.get("六煞", 0)
    needed[_COMBO] += counts.get("五鬼", 0)
    for _ in range(counts.get("禍害", 0)):
        needed["生氣"] += 1
        needed[random.choice(["生氣", "伏位", "延年"])] += 1
    return needed


def _pick_first(remaining: Dict[str, int]) -> str:
    """選第一個數對：優先用還需要的磁場，都不需要時任選。"""
    candidates = [name for name, n in remaining.items() if n > 0]
    if not candidates:
        return random.choice(FIELD_PAIRS[random.choice(GOOD_FIELDS)])
    name = random.choice(candidates)
    remaining[name] -= 1
    return random.choice(FIELD_PAIRS[random.choice(name.split("+"))])


def _pick_next(remaining: Dict[str, int], first_digit: str) -> str:
    """選下一個以 first_digit 開頭的數對：優先用還需要的磁場。"""
    candidates: List[Tuple[Optional[str], str]] = [
        (name, pair) for name, n in remaining.items() if n > 0
        for part in name.split("+") for pair in FIELD_PAIRS[part] if pair[0] == first_digit
    ]
    if not candidates:
        candidates = [(None, pair) for name in GOOD_FIELDS for pair in FIELD_PAIRS[name]
                      if pair[0] == first_digit]
    chosen, pair = random.choice(candidates)
    if chosen is not None:
        remaining[chosen] -= 1
    return pair


def _make_chain(needed: Dict[str, int], length: int) -> str:
    """以接龍方式產生一組 length 位的數字。"""
    remaining = dict(needed)
    number = _pick_first(remaining)
    while len(number) < length:
        number += _pick_next(remaining, number[-1])[1]
    return number


def _count_missing(number: str, wanted: List[str]) -> int:
    """number 中缺少幾種 wanted 磁場。"""
    pairs = {a + b for a, b in zip(number, number[1:])}
    return sum(pairs.isdisjoint(FIELD_PAIRS[name]) for name in wanted)


def generate_lucky_numbers(counts: Mapping[str, int],
                           length: int,
                           count: int,
                           cancel_conditions: Optional[Mapping[str, bool]] = None,
                           boost_conditions: Optional[Mapping[str, bool]] = None) -> List[str]:
    """產生 count 組 length 位的幸運數字。

    cancel_conditions 是各凶星要不要抵消，未列出者視為要；
    boost_conditions 是各吉星要不要增加，位數足夠時每組都會盡量包含。
    """
    cancel_conditions = cancel_conditions or {}
    wanted = [name for name, enabled in (boost_conditions or {}).items()
              if enabled and name in GOOD_FIELDS]

    needed = needed_fields({name: n for name, n in counts.items()
                            if cancel_conditions.get(name, True)})
    for name in wanted:
        needed[name] += 1

    numbers = []
    for _ in range(count):
        # 接龍是隨機的，未必會用到想增加的吉星，因此多試幾次取最符合的一組
        best = _make_chain(needed, length)
        for _ in range(_MAX_ATTEMPTS):
            if _count_missing(best, wanted) == 0:
                break
            best = min(best, _make_chain(needed, length),
                       key=lambda number: _count_missing(number, wanted))
        numbers.append(best)
    return numbers
