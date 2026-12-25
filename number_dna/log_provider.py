# -*- coding: utf-8 -*-
"""程式的 log，做法同 JHT_GlueDispensing/backend/aoi 的 LogProvider。

handler 都掛在 root logger 上：整個程式（number_dna）與底下各部分
（例如 number_dna.Analysis）的 logger 寫到同一個檔案與主控台，每行都帶有
logger 的名稱，看得出是哪個部分記的。各模組這樣取得自己的 logger：

    _log = get_logger("Analysis")
"""

from __future__ import annotations

import datetime
import logging
import os
import re
import sys
import traceback
from logging import handlers
from typing import List, Mapping, Optional, Union

from number_dna.config import get_main_config
from number_dna.paths import to_absolute_path

try:
    from colorama import Fore, Style, just_fix_windows_console
    just_fix_windows_console()
except ImportError:
    os.system("")  # 讓 Windows 的主控台認得 ANSI 色碼

    class Fore:  # type: ignore[no-redef]
        LIGHTBLACK_EX = "\x1b[90m"
        LIGHTYELLOW_EX = "\x1b[93m"
        RED = "\x1b[31m"
        LIGHTRED_EX = "\x1b[91m"
        RESET = "\x1b[39m"

    class Style:  # type: ignore[no-redef]
        BRIGHT = "\x1b[1m"
        RESET_ALL = "\x1b[0m"


LEVEL = logging.DEBUG
FORMAT = "%(asctime)s <%(name)s> [%(levelname)s] %(message)s"
# 其他函式庫的 logger 只受 root logger 管，僅記錄警告以上
ROOT_LEVEL = logging.WARNING
# 午夜輪替後，加在原檔名與「.」之後的日期
ROTATED_SUFFIX = "%Y_%m%d.log"
# 對應 ROTATED_SUFFIX 的檔名，超過 backupCount 的舊檔才找得到、刪得掉。
# 有些 Python 版本以「.」切開檔名後逐段比對，所以 .log 要是可有可無
ROTATED_MATCH = re.compile(r"^\d{4}_\d{4}(\.log)?$")
BACKUP_COUNT = 30

# ---------- 格式 ----------


class FileFormatter(logging.Formatter):
    """時間的毫秒用「.」而不是 logging 預設的「,」分隔。"""

    def formatTime(  # noqa: N802 - logging 介面
            self, record: logging.LogRecord, datefmt: Optional[str] = None) -> str:
        time = datetime.datetime.fromtimestamp(record.created)
        if datefmt:
            return time.strftime(datefmt)
        return f"{time:%Y-%m-%d %H:%M:%S}.{int(record.msecs):03d}"


class ConsoleFormatter(logging.Formatter):
    """依等級上色。"""

    def __init__(self, fmt: str) -> None:
        super().__init__(fmt)
        colored_formats = {
            logging.DEBUG: Fore.LIGHTBLACK_EX + fmt + Fore.RESET,
            logging.INFO: fmt,
            logging.WARNING: Fore.LIGHTYELLOW_EX + fmt + Fore.RESET,
            logging.ERROR: Fore.RED + fmt + Fore.RESET,
            logging.CRITICAL: (Fore.LIGHTRED_EX + Style.BRIGHT + fmt + Fore.RESET +
                               Style.RESET_ALL),
        }
        self._formatters = {level: FileFormatter(f) for level, f in colored_formats.items()}

    def format(self, record: logging.LogRecord) -> str:
        formatter = self._formatters.get(record.levelno, self._formatters[logging.INFO])
        return formatter.format(record)


# ---------- Handler ----------


def get_file_path() -> str:
    """目前寫入的 log 檔；輪替後的舊檔放在同一個資料夾。"""
    config = get_main_config()
    directory = to_absolute_path(config.log.url)
    os.makedirs(directory, exist_ok=True)
    return os.path.join(directory, f"{config.service_name}.log")


def make_file_handler(file_path: str) -> handlers.TimedRotatingFileHandler:
    """一天一個檔案，午夜輪替，保留最新的 30 個舊檔。"""
    # 指定 utf-8：Windows 預設的 cp950 有些字寫不進去
    handler = handlers.TimedRotatingFileHandler(file_path,
                                                when="midnight",
                                                backupCount=BACKUP_COUNT,
                                                encoding="utf-8")
    handler.suffix = ROTATED_SUFFIX
    handler.extMatch = ROTATED_MATCH
    handler.setLevel(LEVEL)
    handler.setFormatter(FileFormatter(FORMAT))
    return handler


def make_console_handler() -> logging.Handler:
    handler = logging.StreamHandler()
    handler.setLevel(LEVEL)
    handler.setFormatter(ConsoleFormatter(FORMAT))
    return handler


# ---------- Logger ----------


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """不給名稱時是整個程式的 logger，否則是其下該部分的 logger。

    名稱可省略前面的服務名：Analysis 與 number_dna.Analysis 是同一個。
    """
    service = get_main_config().service_name
    if name is None or name == service or name.startswith(f"{service}."):
        return logging.getLogger(name or service)
    return logging.getLogger(service).getChild(name)


class LogProvider:
    """建立程式的 log：把 handler 掛上 root logger，並設定各等級。"""

    # 目前掛在 root logger 上的 handler；重新建立時先取下，整個程式只會有一份 log
    _handlers: List[logging.Handler] = []

    def __init__(self, file_path: Optional[str] = None, console: bool = True) -> None:
        """file_path：log 檔的路徑，不給就不寫檔案。"""
        self.close()
        logging.getLogger().setLevel(ROOT_LEVEL)
        if file_path is not None:
            self.add_handler(make_file_handler(file_path))
        if console:
            self.add_handler(make_console_handler())

    def add_handler(self, handler: logging.Handler) -> None:
        logging.getLogger().addHandler(handler)
        LogProvider._handlers.append(handler)

    def set_level(self, level: Union[int, str]) -> None:
        """整個程式的等級，沒有自己等級的部分都依此。"""
        get_logger().setLevel(level)

    def set_levels(self, levels: Mapping[str, Union[int, str]]) -> None:
        """個別部分自己的等級（config.yml 的 log.levels）。"""
        for name, level in levels.items():
            get_logger(name).setLevel(level)

    def close(self) -> None:
        """取下並關閉所有 handler。"""
        for handler in LogProvider._handlers:
            logging.getLogger().removeHandler(handler)
            handler.close()
        LogProvider._handlers = []


def init_log() -> LogProvider:
    """依 config.yml 建立 log，並記下這次啟動的設定。程式啟動時呼叫一次。"""
    config = get_main_config()
    provider = LogProvider(get_file_path())
    provider.set_level(config.log.level)
    provider.set_levels(config.log.levels)
    get_logger().info("\n".join([
        "", "=== [Environment] ===", f"argv: {sys.argv}", f"python: {sys.version}",
        "=== [Config] ===", repr(config), "=" * 32
    ]))
    return provider


def get_exception_message(exception: BaseException, limit: int = -5) -> str:
    """例外的類型、訊息與最後幾層呼叫位置；需在 except 區塊中呼叫。"""
    detail = exception.args[0] if exception.args else None
    message = "Traceback (most recent call last):"
    for call in traceback.extract_tb(sys.exc_info()[2], limit=limit):
        message += f"\n  File \"{call.filename}\", line {call.lineno}, in {call.name}"
        message += f"\n    {call.line}"
    return f"{message}\n[{type(exception).__name__}] {detail}"
