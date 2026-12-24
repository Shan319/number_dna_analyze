# -*- coding: utf-8 -*-
"""網頁用的小工具，不依賴其他 number_dna 模組。"""

from __future__ import annotations

import ipaddress
import os
import socket
from typing import Optional
from urllib.parse import urlsplit


def static_asset_version(full_path: str) -> str:
    """靜態檔案的快取版本號（取檔案的 mtime），接在網址後面。

    檔案改過網址就會跟著換，瀏覽器才能放心長期快取。
    """
    try:
        return str(int(os.path.getmtime(full_path)))
    except OSError:
        return "0"


def lan_ip() -> Optional[str]:
    """取得本機區網 IP（無法判斷時回傳 None）。"""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return None


def is_direct_host(host: str) -> bool:
    """Host 標頭是否為 localhost 或 IP。

    惡意網站可以把自己的網域指到本機來讀取資料（DNS rebinding），這種
    請求的 Host 會是網域名稱，據此擋下。
    """
    try:
        name = urlsplit(f"//{host}").hostname or ""
        if name == "localhost":
            return True
        ipaddress.ip_address(name)
        return True
    except ValueError:
        return False
