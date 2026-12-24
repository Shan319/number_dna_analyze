# -*- coding: utf-8 -*-
"""磁場序列 → 磁場計數：統計各磁場次數，再套用五條進階抵消／增強規則。

規則說明見 resources/rules/field_rules.json 的 advanced_rules。
"""

from __future__ import annotations

from collections import Counter
from typing import Dict, List, Sequence, Set, Tuple

# 規則 1、2：互相抵消的吉星與凶星
_CANCEL_PAIRS = [("天醫", "絕命"), ("延年", "六煞")]
# 規則 3：相鄰出現時可抵消一個禍害的組合
_ANTI_HUOHAI_PAIRS = [("生氣", "生氣"), ("生氣", "延年"), ("生氣", "伏位"), ("延年", "生氣")]
# 規則 4：相鄰出現時可抵消一個五鬼的組合
_ANTI_WUGUI_TRIPLET = ("生氣", "天醫", "延年")


def _has_enough(counts: Dict[str, int], needed: Sequence[str]) -> bool:
    """剩餘計數是否足夠扣除 needed，避免已抵消的磁場被重複使用。"""
    return all(counts.get(name, 0) >= n for name, n in Counter(needed).items())


def _spend(counts: Dict[str, int], log: List[str], spent: Sequence[str]) -> None:
    """將 spent 中的磁場各扣一次並記錄。"""
    for name in spent:
        counts[name] -= 1
    log.append(" ".join(f"({name}-1)" for name in spent))


def adjust_counts(fields: List[str]) -> Tuple[Dict[str, int], Dict[str, int], List[str]]:
    """統計磁場序列，回傳（原始計數, 調整後計數, 調整紀錄）。

    調整後計數不含次數為 0 的磁場。
    """
    base = dict(Counter(fields))
    counts = dict(base)
    log: List[str] = []

    for good, bad in _CANCEL_PAIRS:
        n = min(counts.get(good, 0), counts.get(bad, 0))
        if n > 0:
            counts[good] -= n
            counts[bad] -= n
            log += [f"({good}-{n})", f"({bad}-{n})"]

    used: Set[int] = set()  # 規則 3 用掉的位置，規則 5 不再使用
    i = 0
    while i < len(fields) - 1:
        pair = (fields[i], fields[i + 1])
        if pair in _ANTI_HUOHAI_PAIRS and _has_enough(counts, (*pair, "禍害")):
            _spend(counts, log, (*pair, "禍害"))
            used.update((i, i + 1))
            i += 2
        else:
            i += 1

    i = 0
    while i < len(fields) - 2:
        triplet = tuple(fields[i:i + 3])
        if triplet == _ANTI_WUGUI_TRIPLET and _has_enough(counts, (*triplet, "五鬼")):
            _spend(counts, log, (*triplet, "五鬼"))
            i += 3
        else:
            i += 1

    # 規則 5：磁場後面連續 n 個伏位，該磁場加 n、伏位減 n
    i = 0
    while i < len(fields) - 1:
        if i in used or fields[i] == "伏位":
            i += 1
            continue
        end = i + 1
        while end < len(fields) and fields[end] == "伏位" and end not in used:
            end += 1
        n = end - i - 1
        if n > 0 and counts.get("伏位", 0) >= n:
            counts[fields[i]] += n
            counts["伏位"] -= n
            log.append(f"({fields[i]}+{n}) (伏位-{n})")
            i = end
        else:
            i += 1

    return base, {name: n for name, n in counts.items() if n > 0}, log
