# -*- coding: utf-8 -*-
"""可以寫成資料的分析規則，從 resources/rules/ 讀取並檢查：

    field_rules.json     八大磁場的數對、強度、解讀文字，以及凶星的化解方式
    profile_rules.json   本命組合的解讀（條件的寫法見該檔開頭）

規則檔是唯一的來源，修改後重新啟動即生效；內容有誤時會停在啟動階段。
屬於算法的規則（0 與 5、虛設的 0、循環、時段）寫在 field_analyzer.py 與
interpretation.py，說明見 base_rules.json。
"""

from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any, Dict, List, NamedTuple, Optional

from pydantic import BaseModel, field_validator

from number_dna.paths import FIELD_RULES_PATH, PROFILE_RULES_PATH

FIELD_ABBREVIATIONS = {"天": "天醫", "生": "生氣", "延": "延年", "伏": "伏位",
                       "五": "五鬼", "六": "六煞", "禍": "禍害", "絕": "絕命"}

# ---------- 磁場與化解方式 ----------


class FieldRule(BaseModel):
    good: bool
    strength: List[List[str]]  # 數對，由強到弱
    keywords: str
    strengths: str
    weaknesses: str
    financial_strategy: str
    relationship_advice: str


class CancelRule(BaseModel):
    """每一組 combinations 可抵消一個 target；ordered 時須依序相鄰。"""
    target: str
    combinations: List[List[str]]
    ordered: bool = False


# ---------- 本命組合 ----------


class Condition(NamedTuple):
    """解析後的條件，全部成立才算符合。"""
    types: List[str]  # 本命須為這些型
    counts: Dict[str, int]  # 各磁場至少幾個
    sequence: List[str]  # 須依序相鄰的磁場
    digits: List[str]  # 號碼中須包含的數字


def parse_condition(text: str) -> Condition:
    """解析「伏型＋2六」「絕→天」「連3個5＋2伏」這類條件。"""
    if "→" in text:
        return Condition([], {}, [FIELD_ABBREVIATIONS[name] for name in text.split("→")], [])
    condition = Condition([], Counter(), [], [])
    for term in text.split("＋"):
        repeated = re.fullmatch(r"連(\d)個(\d)", term)
        field = re.fullmatch(r"(\d?)([天生延伏五六禍絕])(型?)", term)
        if repeated:
            condition.digits.append(repeated[2] * int(repeated[1]))
        elif field and field[3] and not field[1]:
            condition.types.append(FIELD_ABBREVIATIONS[field[2]])
        elif field and not field[3]:
            condition.counts[FIELD_ABBREVIATIONS[field[2]]] += int(field[1] or 1)
        else:
            raise ValueError(f"看不懂的條件：{text}")
    return condition


class Trait(BaseModel):
    text: str
    when: List[str]

    @field_validator("when")
    @classmethod
    def validate_when(cls, value: List[str]) -> List[str]:
        for text in value:
            try:
                parse_condition(text)
            except KeyError:
                raise ValueError(f"看不懂的條件：{text}") from None
        return value


class Theme(BaseModel):
    name: str
    traits: List[Trait]


# ---------- 讀取 ----------


def _read_json(path: str) -> Dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


_field_rules = _read_json(FIELD_RULES_PATH)

FIELDS: Dict[str, FieldRule] = {
    name: FieldRule.model_validate(rule) for name, rule in _field_rules["magnetic_fields"].items()
}
CANCEL_RULES = [CancelRule.model_validate(rule) for rule in _field_rules["cancellation_rules"]]
THEMES = [Theme.model_validate(theme) for theme in _read_json(PROFILE_RULES_PATH)["themes"]]

GOOD_FIELDS = [name for name, rule in FIELDS.items() if rule.good]
BAD_FIELDS = [name for name, rule in FIELDS.items() if not rule.good]

# 數對 -> 磁場、強度（1 最強）；不含 0 與 5，見 field_analyzer.pair_to_field
FIELD_BY_PAIR = {pair: name for name, rule in FIELDS.items()
                 for level in rule.strength for pair in level}
_STRENGTH_BY_PAIR = {pair: i for rule in FIELDS.values()
                     for i, level in enumerate(rule.strength, 1) for pair in level}


def pair_strength(pair: str) -> Optional[int]:
    """數對的強度，1 最強；0 與頭尾的 5 視同另一個數字，都沒有時為 None。"""
    digits = pair.strip("05")
    return _STRENGTH_BY_PAIR.get(digits * 2 if len(digits) == 1 else digits)
