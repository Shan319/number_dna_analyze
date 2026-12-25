# -*- coding: utf-8 -*-
"""磁場序列 → 磁場計數：統計各磁場次數，再依化解規則抵消凶星。

化解規則（用什麼化、套用順序）見 resources/rules/field_rules.json。

伏位表示延續前一個磁場的狀況，「不會增加也不會減少前面 DNA 的強度」
（p.18），所以不影響計數，只在解讀時標示（見 interpretation.py）。
"""

from __future__ import annotations

from collections import Counter
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from number_dna.rules import CANCEL_RULES


def _count_combos(fields: Sequence[str], combo: Sequence[str]) -> int:
    """fields 中有幾組依序相鄰且互不重疊的 combo。"""
    n = i = 0
    while i <= len(fields) - len(combo):
        if list(fields[i:i + len(combo)]) == list(combo):
            n += 1
            i += len(combo)
        else:
            i += 1
    return n


def adjust_counts(
        fields: Sequence[str],
        carried: Optional[Mapping[str, int]] = None
) -> Tuple[Dict[str, int], Dict[str, int], List[str]]:
    """統計磁場序列，回傳（原始計數, 抵消後計數, 抵消紀錄）。

    carried 是要一起抵消的其他磁場，例如用幸運數字化解本命時，傳入本命
    抵消後剩下的計數。抵消後計數不含次數為 0 的磁場。
    """
    base = dict(Counter(fields))
    counts = Counter(base)
    counts.update(carried or {})
    log: List[str] = []

    for rule in CANCEL_RULES:
        for combo in rule.combinations:
            spent = Counter([*combo, rule.target])
            # 每種磁場都要夠用，已抵消的不能重複使用
            n = min(counts[name] // need for name, need in spent.items())
            if rule.ordered:
                n = min(n, _count_combos(fields, combo))
            if n > 0:
                counts.subtract({name: need * n for name, need in spent.items()})
                log.append(f"{'＋'.join(combo)} 化 {rule.target} ×{n}")

    return base, {name: n for name, n in counts.items() if n > 0}, log
