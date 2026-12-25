# -*- coding: utf-8 -*-
"""完整的分析流程：

    輸入 → 磁場序列（field_analyzer）→ 計數與化解規則（number_analyzer）
         → 幸運數字（recommendation_engine）＋各磁場的解讀（rules）
"""

from __future__ import annotations

from typing import Dict, List, Mapping, Optional

from number_dna.field_analyzer import counted_fields, to_items
from number_dna.log_provider import get_logger
from number_dna.models import FieldDetail, FixDigitsPosition, InputData, InputType, ResultData
from number_dna.number_analyzer import adjust_counts
from number_dna.recommendation_engine import generate_lucky_numbers
from number_dna.rules import BAD_FIELDS, FIELDS, GOOD_FIELDS

_log = get_logger("Analysis")


def analyze(input_data: InputData, numbers: Optional[List[str]] = None) -> ResultData:
    """分析一筆已通過檢查（見 validators.py）的輸入。

    numbers 是歷史紀錄中已推薦過的幸運數字，沒有給就重新產生。無法分析時，
    原因寫在結果的 errors。
    """
    result = ResultData(input_data=input_data)
    items = to_items(input_data.input_type, input_data.input_value)
    if not items:
        if input_data.input_type == InputType.NAME:
            result.errors = ["姓名無法分析：含有筆劃資料未收錄的字，或筆劃數不足 2 位數"]
        else:
            result.errors = ["分析結果為空，請至少輸入 2 位英數字"]
        _log.warning(f"無法分析{input_data.input_type.value}：{result.errors[0]}")
        return result

    result.items = items
    result.counts, result.adjusted_counts, result.adjusted_log = adjust_counts(
        counted_fields(items))
    result.numbers = (generate_numbers(result.adjusted_counts, input_data)
                      if numbers is None else numbers)
    result.field_details = _field_details(result.adjusted_counts)
    _log.info(f"{input_data.input_type.value}分析完成，共 {len(items)} 個磁場")
    return result


def fixed_digits(input_data: InputData) -> str:
    """要加入幸運數字的固定英數字；不添加時為空字串。"""
    if input_data.fixed_digits_position == FixDigitsPosition.NONE:
        return ""
    return input_data.fixed_digits_value


def fields_to_resolve(adjusted_counts: Mapping[str, int], input_data: InputData) -> Dict[str, int]:
    """幸運數字要面對的本命計數，不含使用者選擇不抵消的凶星。"""
    return {name: n for name, n in adjusted_counts.items()
            if name not in BAD_FIELDS or input_data.default_conditions.get(name, True)}


def generate_numbers(adjusted_counts: Mapping[str, int],
                     input_data: InputData,
                     count: int = 5) -> List[str]:
    """依生成條件產生幸運數字。"""
    return generate_lucky_numbers(
        fields_to_resolve(adjusted_counts, input_data),
        int(input_data.digits_length),
        count,
        fixed_digits(input_data),
        input_data.fixed_digits_position,
        [name for name in GOOD_FIELDS if input_data.other_conditions.get(name)])


def _field_details(counts: Mapping[str, int]) -> Dict[str, FieldDetail]:
    details = {}
    for name, count in counts.items():
        if name in FIELDS:
            info = FIELDS[name].model_dump(exclude={"good", "strength", "keywords"})
            details[name] = FieldDetail(count=count, keywords=[FIELDS[name].keywords], **info)
        else:
            details[name] = FieldDetail(count=count)
    return details
