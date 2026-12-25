# -*- coding: utf-8 -*-
"""跨模組共用的資料模型：輸入與生成條件、分析結果、歷史紀錄。

這裡只有資料的定義，不含讀寫檔案（見 storage.py）與檢查規則
（見 validators.py）。input_values 在記憶體中是明文，存檔時才加密。
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Dict, List, NamedTuple, Optional, Union

from pydantic import BaseModel, ConfigDict, Field


class InputType(str, Enum):
    """輸入類型。值同時作為畫面上顯示的標籤與 input_values 的鍵。"""
    NONE = "未知類型"
    NAME = "姓名"
    ID = "身分證"
    PHONE = "手機號碼"
    BIRTH = "生日"
    PLATE = "車牌"
    CUSTOM = "自定義"


class FixDigitsPosition(str, Enum):
    """固定英數字要插入的位置。"""
    NONE = "不添加"
    BEGIN = "前"
    CENTER = "中"
    END = "後"


class PairMark(str, Enum):
    """不是直接由輸入相鄰兩碼組成的數對。值即畫面上顯示的標籤。"""
    NONE = ""
    VIRTUAL = "虛設"  # 身分證 A~I 開頭虛設的 0，只用來對齊時段，不計次數
    CYCLIC = "循環"  # 姓名、車牌的末碼接回首碼


class FieldItem(NamedTuple):
    """磁場序列中的一個數對。

    start、end 是數對的兩個數字在原字串中的位置，中間略過的 5 也算在內，
    所以 end - start 就是這個磁場占幾個時間單位。
    """
    pair: str
    field: str
    start: int
    end: int
    mark: PairMark = PairMark.NONE


def _default_input_values() -> Dict[str, str]:
    return {t.value: "" for t in InputType if t != InputType.NONE}


def _default_cancel_conditions() -> Dict[str, bool]:
    return {name: True for name in ["絕命", "五鬼", "六煞", "禍害"]}


def _default_boost_conditions() -> Dict[str, bool]:
    return {name: False for name in ["延年", "天醫", "生氣", "伏位"]}


class InputData(BaseModel):
    """使用者的輸入與幸運數字的生成條件。"""

    model_config = ConfigDict(str_strip_whitespace=True)

    input_type: InputType = InputType.NAME
    input_values: Dict[str, str] = Field(default_factory=_default_input_values)
    is_custom_digits_length: bool = False
    digits_length: Union[int, str] = "4"
    fixed_digits_position: FixDigitsPosition = FixDigitsPosition.NONE
    fixed_digits_value: str = ""
    # 要抵消的凶星（預設全開）與要增加的吉星（預設全關）
    default_conditions: Dict[str, bool] = Field(default_factory=_default_cancel_conditions)
    other_conditions: Dict[str, bool] = Field(default_factory=_default_boost_conditions)

    @property
    def input_value(self) -> str:
        """目前選定的輸入類型所對應的輸入值。"""
        return self.input_values.get(self.input_type.value, "")


class FieldDetail(BaseModel):
    """單一磁場的詳細資訊。"""
    count: int
    keywords: List[str] = ["未知關鍵字"]
    strengths: str = "無資料"
    weaknesses: str = "無資料"
    financial_strategy: str = "無資料"
    relationship_advice: str = "無資料"


class ResultData(BaseModel):
    """一次分析的完整結果。"""

    input_data: InputData
    raw_analysis: Optional[str] = None  # 原始磁場序列（以空白分隔）
    counts: Dict[str, int] = {}  # 原始磁場計數（不含虛設的數對）
    adjusted_counts: Dict[str, int] = {}  # 吉凶抵消後的磁場計數
    adjusted_log: List[str] = []  # 套用了哪些化解規則
    recommendations: List[str] = []  # 推薦的幸運數字
    field_details: Dict[str, FieldDetail] = {}
    errors: List[str] = []  # 無法分析的原因


class HistoryData(BaseModel):
    """單筆歷史紀錄。id 即檔名（不含副檔名），由儲存時間組成。"""
    id: str
    date: datetime
    result: ResultData
