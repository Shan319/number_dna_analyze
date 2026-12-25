# -*- coding: utf-8 -*-
"""輸入資料與生成條件的檢查。"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, List, Union

from number_dna.models import FixDigitsPosition, InputData, InputType

# 幸運數字的位數與組數上限
MAX_DIGITS_LENGTH = 50
MAX_NUMBER_COUNT = 20

# 身分證字母對應的代碼
_ID_LETTERS = {
    "A": "10", "B": "11", "C": "12", "D": "13", "E": "14", "F": "15",
    "G": "16", "H": "17", "I": "34", "J": "18", "K": "19", "L": "20",
    "M": "21", "N": "22", "O": "35", "P": "23", "Q": "24", "R": "25",
    "S": "26", "T": "27", "U": "28", "V": "29", "W": "32", "X": "30",
    "Y": "31", "Z": "33",
}
_ID_WEIGHTS = [1, 9, 8, 7, 6, 5, 4, 3, 2, 1, 1]


def is_valid_name(s: str) -> bool:
    """檢查是否全為中文字"""
    return bool(re.fullmatch(r"[\u3400-\u4dbf\u4e00-\u9fff]+", s))


def is_valid_id(s: str) -> bool:
    """檢查身分證格式與檢查碼是否正確（台灣格式）"""
    if not re.fullmatch(r"[A-Z][12][0-9]{8}", s):
        return False
    digits = _ID_LETTERS[s[0]] + s[1:]
    return sum(int(d) * w for d, w in zip(digits, _ID_WEIGHTS)) % 10 == 0


def is_valid_phone(s: str) -> bool:
    """檢查電話是否符合格式"""
    return bool(re.fullmatch(r"09[0-9]{8}", s))


def is_valid_birth(s: str) -> bool:
    """檢查生日是否符合格式"""
    if not re.fullmatch(r"[0-9]{4}/[0-9]{2}/[0-9]{2}", s):
        return False  # 月、日需補零，否則轉換出的數字會不同
    try:
        datetime.strptime(s, "%Y/%m/%d")
        return True
    except ValueError:
        return False


def is_valid_plate(s: str) -> bool:
    """檢查車牌是否為英數字，中間可有一個連字號"""
    return bool(re.fullmatch(r"[0-9A-Za-z]+-?[0-9A-Za-z]+", s))


def is_valid_custom(s: str) -> bool:
    return s.isascii() and s.isalnum()


def is_valid_digit_length(s: Union[int, str]) -> bool:
    """檢查自訂數字位數是否為 2 ~ MAX_DIGITS_LENGTH 的整數"""
    if isinstance(s, str):
        if not (s.isascii() and s.isdigit() and len(s) <= 4):
            return False
        s = int(s)
    return 1 < s <= MAX_DIGITS_LENGTH


def is_valid_fixed_num(s: str) -> bool:
    """檢查固定英數字是否為至少 1 位的英數字"""
    return s.isascii() and s.isalnum()


def is_valid_numbers(value: Any) -> bool:
    """檢查是否為推薦過的幸運數字清單（來自瀏覽器的歷史紀錄或匯入檔）"""
    return (isinstance(value, list) and len(value) <= MAX_NUMBER_COUNT
            and all(isinstance(s, str) and is_valid_custom(s)
                    and 1 < len(s) <= MAX_DIGITS_LENGTH for s in value))


def validate_all(input_data: InputData) -> List[str]:
    """整合所有檢查，回傳錯誤訊息清單"""
    errors = []
    input_type = input_data.input_type
    input_value = input_data.input_value
    if input_type == InputType.NONE or input_value == "":
        errors.append("請至少提供一種輸入數據（姓名、身分證、生日、手機、車牌或自定義）")
    elif input_type == InputType.NAME:
        if not is_valid_name(input_value):
            errors.append("姓名格式錯誤，僅限中文字")
    elif input_type == InputType.ID:
        if not is_valid_id(input_value):
            errors.append("身分證格式錯誤，需為大寫字母 + {1/2} + 8 位數字，其中最後一碼為檢查碼")
    elif input_type == InputType.PHONE:
        if not is_valid_phone(input_value):
            errors.append("手機號碼格式錯誤，需為 09 開頭的 10 位數字")
    elif input_type == InputType.BIRTH:
        if not is_valid_birth(input_value):
            errors.append("生日格式錯誤，需為 yyyy/mm/dd")
    elif input_type == InputType.PLATE:
        if not is_valid_plate(input_value):
            errors.append("車牌格式錯誤，僅限英文字母、數字與一個連字號")
    elif input_type == InputType.CUSTOM:
        if not is_valid_custom(input_value):
            errors.append("自定義格式錯誤，僅限英文字母與數字")

    if not is_valid_digit_length(input_data.digits_length):
        errors.append(f"總位數必須是 2 到 {MAX_DIGITS_LENGTH} 的整數")
    elif input_data.fixed_digits_position != FixDigitsPosition.NONE:
        if not is_valid_fixed_num(input_data.fixed_digits_value):
            errors.append("固定英數字必須至少 1 位，且僅限英文字母與數字")
        elif len(input_data.fixed_digits_value) > int(input_data.digits_length) - 2:
            errors.append("固定英數字的長度需比總位數少 2 位以上")

    return errors
