# -*- coding: utf-8 -*-
"""完整的分析流程：

    輸入 → 磁場序列（field_analyzer）→ 計數與進階規則（number_analyzer）
         → 幸運數字（recommendation_engine）＋各磁場的解讀（fields）
"""

from __future__ import annotations

from typing import Dict, List, Mapping, Tuple

from number_dna.field_analyzer import pair_to_field, to_pairs
from number_dna.fields import FIELD_INFO
from number_dna.log_provider import get_logger
from number_dna.models import FieldDetail, FixDigitsPosition, InputData, InputType, ResultData
from number_dna.number_analyzer import adjust_counts
from number_dna.recommendation_engine import generate_lucky_numbers

_log = get_logger("Analysis")


def analyze(input_data: InputData) -> ResultData:
    """分析一筆已通過檢查（見 validators.py）的輸入。

    無法分析時，原因寫在結果的 errors。
    """
    result = ResultData(input_data=input_data)
    fields = [pair_to_field(p) for p in to_pairs(input_data.input_type, input_data.input_value)]
    if not fields:
        if input_data.input_type == InputType.NAME:
            result.errors = ["姓名無法分析：含有筆劃資料未收錄的字，或筆劃數不足 2 位數"]
        else:
            result.errors = ["分析結果為空，請至少輸入 2 位英數字"]
        _log.warning(f"無法分析{input_data.input_type.value}：{result.errors[0]}")
        return result

    result.raw_analysis = " ".join(fields)
    result.counts, result.adjusted_counts, result.adjusted_log = adjust_counts(fields)
    result.recommendations = generate_numbers(result.adjusted_counts, input_data)
    result.field_details = _field_details(result.adjusted_counts)
    _log.info(f"{input_data.input_type.value}分析完成，共 {len(fields)} 個磁場")
    return result


def generate_numbers(adjusted_counts: Mapping[str, int],
                     input_data: InputData,
                     count: int = 5) -> List[str]:
    """依生成條件產生幸運數字，並插入固定英數字。"""
    length = int(input_data.digits_length)
    position = input_data.fixed_digits_position
    fixed = input_data.fixed_digits_value if position != FixDigitsPosition.NONE else ""
    length -= len(fixed)  # 總位數包含固定英數字

    split = {FixDigitsPosition.BEGIN: 0,
             FixDigitsPosition.CENTER: (length + 1) // 2}.get(position, length)
    return [number[:split] + fixed + number[split:]
            for number in generate_lucky_numbers(adjusted_counts, length, count,
                                                 input_data.default_conditions,
                                                 input_data.other_conditions)]


def describe_number(number: str) -> List[Tuple[str, str]]:
    """將一組英數字拆成（數對, 磁場）。"""
    return [(pair, pair_to_field(pair)) for pair in to_pairs(InputType.CUSTOM, number)]


def _field_details(counts: Mapping[str, int]) -> Dict[str, FieldDetail]:
    details = {}
    for name, count in counts.items():
        info = dict(FIELD_INFO.get(name, {}))
        if "keywords" in info:
            details[name] = FieldDetail(count=count, keywords=[info.pop("keywords")], **info)
        else:
            details[name] = FieldDetail(count=count)
    return details
