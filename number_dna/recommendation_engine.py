# -*- coding: utf-8 -*-
"""磁場計數 → 幸運數字：先排出能化解凶星的磁場組合，再用「磁場接龍」
（前一數對的末碼接下一數對的首碼）串成數字。

每個吉星對任一個首碼都剛好有一個數對，所以排好磁場、選定第一碼，數字就
確定了。這裡隨機產生一批候選，實際套用化解規則評分後取最好的幾組；固定
英數字與銜接處也一起計算。
"""

from __future__ import annotations

import random
from collections import Counter
from typing import Dict, List, Mapping, Sequence, Tuple

from number_dna.field_analyzer import to_items
from number_dna.models import FixDigitsPosition, InputType
from number_dna.number_analyzer import adjust_counts
from number_dna.rules import BAD_FIELDS, CANCEL_RULES, FIELDS, GOOD_FIELDS, pair_strength

_ATTEMPTS = 300
_START_DIGITS = "12346789"  # 不用 0 與 5
# 有空位時補上的磁場；伏位只是延續，「切記不要選用太多的伏位」（p.13）
_FILLERS = ["天醫", "生氣", "延年"]
# 吉星 -> 首碼 -> 末碼
_NEXT_DIGIT = {name: {pair[0]: pair[1] for level in FIELDS[name].strength for pair in level}
               for name in GOOD_FIELDS}


def number_fields(number: str) -> List[str]:
    return [item.field for item in to_items(InputType.CUSTOM, number)]


def unresolved(number: str, carried: Mapping[str, int]) -> Dict[str, int]:
    """使用 number 後，carried 與 number 本身的凶星還剩下哪些沒有化解。"""
    _, counts, _ = adjust_counts(number_fields(number), carried)
    return {name: counts[name] for name in BAD_FIELDS if name in counts}


def _solutions(carried: Mapping[str, int], fixed: str) -> List[List[List[str]]]:
    """每一個待化解的凶星（含固定英數字自己的）可用的組合。"""
    bad = Counter(number_fields(fixed))
    bad.update(carried)
    return [rule.combinations for rule in CANCEL_RULES for _ in range(bad[rule.target])]


def suggested_length(carried: Mapping[str, int], fixed: str = "") -> int:
    """大約要幾位數才放得下所有化解組合。"""
    return len(fixed) + 1 + sum(len(combos[0]) for combos in _solutions(carried, fixed))


def _plan(solutions: List[List[List[str]]], boost: Sequence[str],
          sizes: Sequence[int]) -> List[List[str]]:
    """隨機安排各段數字的磁場，每段 size 個；放不下的組合就捨棄。"""
    blocks = [random.choice(combos) for combos in solutions] + [[name] for name in boost]
    random.shuffle(blocks)
    plans: List[List[List[str]]] = [[] for _ in sizes]
    free = list(sizes)
    for block in blocks:
        for i, plan in enumerate(plans):
            if len(block) <= free[i]:
                plan.append(block)
                free[i] -= len(block)
                break
    for plan, n in zip(plans, free):
        plan += [[random.choice(_FILLERS)] for _ in range(n)]
        random.shuffle(plan)
    return [[name for block in plan for name in block] for plan in plans]


def _make_chain(fields: Sequence[str]) -> str:
    number = random.choice(_START_DIGITS)
    for name in fields:
        number += _NEXT_DIGIT[name][number[-1]]
    return number


Score = Tuple[int, int, int, float]


def _score(number: str, carried: Mapping[str, int], boost: Sequence[str]) -> Score:
    """越小越好，依序比較：缺少幾種想增加的吉星、還剩幾個凶星沒化解、數字本身
    帶有幾個凶星（化解得掉也不如沒有，p.11）、強度（略帶隨機以保持變化）。
    """
    fields = number_fields(number)
    levels = [pair_strength(a + b) or 4 for a, b in zip(number, number[1:])]
    return (sum(name not in fields for name in boost),
            sum(unresolved(number, carried).values()),
            sum(name in BAD_FIELDS for name in fields),
            sum(levels) / len(levels) + random.uniform(0, 2))


def generate_lucky_numbers(carried: Mapping[str, int],
                           length: int,
                           count: int,
                           fixed: str = "",
                           position: FixDigitsPosition = FixDigitsPosition.NONE,
                           boost: Sequence[str] = ()) -> List[str]:
    """產生最多 count 組不重複的幸運數字，由好到壞。

    carried 是要化解的本命計數；length 包含固定英數字 fixed；boost 是想
    增加的吉星，位數足夠時每組都會包含。
    """
    free = length - len(fixed)
    front = {FixDigitsPosition.BEGIN: 0,
             FixDigitsPosition.CENTER: (free + 1) // 2}.get(position, free)
    sizes = [size for size in (front, free - front) if size > 0]
    solutions = _solutions(carried, fixed)

    scores: Dict[str, Score] = {}
    for _ in range(_ATTEMPTS):
        digits = "".join(map(_make_chain, _plan(solutions, boost, [size - 1 for size in sizes])))
        number = digits[:front] + fixed + digits[front:]
        if number not in scores:
            scores[number] = _score(number, carried, boost)
    return sorted(scores, key=scores.__getitem__)[:count]
