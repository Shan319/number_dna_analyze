# -*- coding: utf-8 -*-
"""設定與歷史紀錄的讀寫，全部存在 data/ 底下的 JSON 檔。

    data/key.key                       加密金鑰，第一次啟動時產生
    data/settings/settings.json        上次儲存的設定
    data/history/YYYYmmdd_HHMMSS.json  一次分析一個檔案

輸入值（姓名、身分證等個資）存檔時以 Fernet（AES）加密，讀回時解密，
呼叫端拿到的都是明文。使用前需先呼叫一次 init_storage()。
"""

from __future__ import annotations

import json
import os
import re
import threading
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from cryptography.fernet import Fernet

from number_dna.log_provider import get_logger
from number_dna.models import HistoryData, InputData, ResultData
from number_dna.paths import DATA_DIR

_log = get_logger("Storage")

_ID_FORMAT = "%Y%m%d_%H%M%S"
_ID_PATTERN = re.compile(r"[0-9]{8}_[0-9]{6}")

_settings_path = ""
_history_dir = ""
_fernet: Optional[Fernet] = None
_history_lock = threading.Lock()  # 避免同時儲存的紀錄取得相同檔名


def init_storage(data_dir: str = DATA_DIR) -> None:
    """建立需要的資料夾並載入金鑰；重複呼叫沒有副作用。"""
    global _settings_path, _history_dir, _fernet
    settings_dir = os.path.join(data_dir, "settings")
    _settings_path = os.path.join(settings_dir, "settings.json")
    _history_dir = os.path.join(data_dir, "history")
    os.makedirs(settings_dir, exist_ok=True)
    os.makedirs(_history_dir, exist_ok=True)

    key_path = os.path.join(data_dir, "key.key")
    if not os.path.exists(key_path):
        with open(key_path, "wb") as f:
            f.write(Fernet.generate_key())
        _log.info(f"已產生加密金鑰：{key_path}")
    with open(key_path, "rb") as f:
        _fernet = Fernet(f.read())


# ---------- 輸入資料的加解密 ----------


def _get_fernet() -> Fernet:
    if _fernet is None:
        raise RuntimeError("尚未呼叫 init_storage()")
    return _fernet


def _encrypt_input(raw: Dict[str, Any]) -> None:
    """將 raw（InputData 的內容）中的輸入值就地換成密文。"""
    plain = json.dumps(raw["input_values"])
    raw["input_values"] = _get_fernet().encrypt(plain.encode()).decode()


def _decrypt_input(raw: Dict[str, Any]) -> None:
    plain = _get_fernet().decrypt(raw["input_values"].encode())
    raw["input_values"] = json.loads(plain)


def _write_json(path: str, data: Dict[str, Any]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


def _read_json(path: str) -> Dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ---------- 設定 ----------


def load_settings() -> InputData:
    """讀取上次儲存的設定；沒有存過或檔案無法讀取時回傳預設值。"""
    if not os.path.exists(_settings_path):
        return InputData()
    try:
        raw = _read_json(_settings_path)
        _decrypt_input(raw)
        return InputData.model_validate(raw)
    except Exception as exception:
        # 只記類型：例外的內容可能帶有使用者輸入的個資
        _log.warning(f"設定檔無法讀取，改用預設值：{type(exception).__name__}")
        return InputData()


def save_settings(input_data: InputData) -> None:
    raw = input_data.model_dump(mode="json")
    _encrypt_input(raw)
    _write_json(_settings_path, raw)
    _log.info("設定已儲存")


# ---------- 歷史紀錄 ----------


def _history_path(history_id: str) -> Optional[str]:
    """紀錄的檔案路徑；id 格式不符或檔案不存在時回傳 None。"""
    if not _ID_PATTERN.fullmatch(history_id):
        return None
    path = os.path.join(_history_dir, f"{history_id}.json")
    return path if os.path.isfile(path) else None


def _read_result(path: str) -> ResultData:
    raw = _read_json(path)
    _decrypt_input(raw["input_data"])
    return ResultData.model_validate(raw)


def save_history(result: ResultData) -> str:
    """儲存一筆分析結果，回傳紀錄的 id。"""
    raw = result.model_dump(mode="json")
    _encrypt_input(raw["input_data"])
    with _history_lock:
        date = datetime.now()
        history_id = date.strftime(_ID_FORMAT)
        # 檔名只精確到秒，同一秒內的多筆紀錄往後順延，避免互相覆蓋
        while _history_path(history_id):
            date += timedelta(seconds=1)
            history_id = date.strftime(_ID_FORMAT)
        _write_json(os.path.join(_history_dir, f"{history_id}.json"), raw)
    _log.info(f"[{history_id}] 分析結果已儲存")
    return history_id


def load_history(history_id: str) -> Optional[ResultData]:
    """讀取一筆分析結果；找不到時回傳 None。"""
    path = _history_path(history_id)
    return _read_result(path) if path else None


def list_histories() -> List[HistoryData]:
    """所有歷史紀錄，由新到舊；損毀或無法解密的檔案會略過。"""
    histories: List[HistoryData] = []
    for file_name in sorted(os.listdir(_history_dir), reverse=True):
        history_id, ext = os.path.splitext(file_name)
        path = _history_path(history_id)
        if ext != ".json" or path is None:
            continue
        try:
            date = datetime.strptime(history_id, _ID_FORMAT)
            histories.append(HistoryData(id=history_id, date=date, result=_read_result(path)))
        except Exception as exception:
            _log.warning(f"[{history_id}] 略過無法讀取的歷史紀錄：{type(exception).__name__}")
    return histories


def delete_history(history_id: str) -> bool:
    """刪除一筆紀錄，回傳是否存在。"""
    path = _history_path(history_id)
    if path is None:
        return False
    os.remove(path)
    _log.info(f"[{history_id}] 歷史紀錄已刪除")
    return True
