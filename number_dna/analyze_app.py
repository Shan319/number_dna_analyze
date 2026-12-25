# -*- coding: utf-8 -*-
"""分析器的網頁介面（頁面＋JSON API）。

以標準庫 http.server 實作。平常由主進入點（main.py）啟動，亦可單獨執行：

    py main.py                          # 建議入口，會自動開啟瀏覽器
    py number_dna/analyze_app.py        # 只啟動網頁服務

頁面只有一頁，外殼由 page_html() 產生，內容由 static/app.js 呼叫 API 後
繪製。這裡只負責 HTTP 與資料模型之間的轉換，分析見 analysis.py、存檔見
storage.py。

會處理姓名、身分證等個資且沒有登入功能，所以預設只監聽本機；要讓手機連線
需明確指定 --host 0.0.0.0。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, List
from urllib.parse import unquote, urlsplit

from pydantic import ValidationError

# 單獨執行（py number_dna/analyze_app.py）時才需要：此時 sys.path[0] 是
# number_dna/，要自己加上專案根目錄才找得到 number_dna 套件。
if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from number_dna import storage
from number_dna.analysis import analyze, fields_to_resolve, fixed_digits, generate_numbers
from number_dna.config import get_main_config
from number_dna.field_analyzer import counted_fields, load_strokes, to_items
from number_dna.interpretation import (continued_fields, dominant_fields, match_themes,
                                       name_stages, time_label)
from number_dna.log_provider import get_exception_message, get_logger, init_log
from number_dna.models import InputData, InputType, ResultData
from number_dna.number_analyzer import adjust_counts
from number_dna.paths import STATIC_DIR
from number_dna.recommendation_engine import suggested_length, unresolved
from number_dna.rules import BAD_FIELDS, FIELDS, pair_strength
from number_dna.validators import validate_all
from number_dna.webutil import is_direct_host, lan_ip, static_asset_version

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
MAX_BODY_SIZE = 64 * 1024
MAX_DISCARD_SIZE = 1024 * 1024  # 過大的內文最多讀掉多少，再多就直接中斷
MAX_NUMBER_COUNT = 20

# 不用 mimetypes：它在 Windows 讀登錄檔，.js 可能被改成 text/plain
_STATIC_TYPES = {
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
}

_log = get_logger("WebServer")

# ---------- 頁面 ----------


def _static_url(name: str) -> str:
    return f"/static/{name}?v={static_asset_version(os.path.join(STATIC_DIR, name))}"


def page_html() -> bytes:
    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>數字 DNA 分析器</title>
<link rel="icon" href="{_static_url("icon.svg")}">
<link rel="stylesheet" href="{_static_url("style.css")}">
</head>
<body>
<aside>
  <h1>數字 DNA 分析器</h1>

  <form id="form" novalidate>
    <fieldset>
      <legend>想分析什麼？</legend>
      <div class="chips" id="types"></div>
      <label class="field" for="value"><span id="value-label"></span>
        <input id="value" autocomplete="off" aria-describedby="value-hint">
      </label>
      <p class="hint" id="value-hint"></p>
    </fieldset>

    <fieldset>
      <legend>幸運數字位數</legend>
      <div class="chips" id="lengths"></div>
      <label class="field" id="custom-length-field" for="custom-length" hidden>
        <span>自訂位數（2–50）</span>
        <input id="custom-length" type="number" min="2" max="50" inputmode="numeric">
      </label>
    </fieldset>

    <details id="more">
      <summary>更多生成條件</summary>
      <fieldset>
        <legend>加入固定英數字</legend>
        <div class="chips" id="positions"></div>
        <label class="field" id="fixed-field" for="fixed" hidden><span>固定英數字</span>
          <input id="fixed" autocomplete="off">
        </label>
      </fieldset>
      <fieldset>
        <legend>抵消凶星</legend>
        <div class="chips" id="cancel"></div>
      </fieldset>
      <fieldset>
        <legend>增加吉星</legend>
        <div class="chips" id="boost"></div>
      </fieldset>
    </details>

    <div id="errors" role="alert" hidden></div>
    <button class="primary" type="submit" id="submit">開始分析</button>
    <div class="tools">
      <button type="button" id="save">儲存設定</button>
      <button type="button" id="load">載入設定</button>
      <button type="button" id="reset">重置</button>
    </div>
  </form>

  <section id="history-section">
    <h2>歷史紀錄</h2>
    <ul id="history"></ul>
  </section>
</aside>

<main id="main" tabindex="-1"></main>
<div id="toast" role="status"></div>
<script src="{_static_url("app.js")}"></script>
</body>
</html>
""".encode("utf-8")


# ---------- 資料轉換 ----------


def fields_json() -> List[Dict[str, Any]]:
    return [{"name": name, "good": rule.good, "keywords": rule.keywords, "pairs": rule.strength}
            for name, rule in FIELDS.items()]


def result_json(history_id: str, result: ResultData) -> Dict[str, Any]:
    """前端顯示一筆分析結果所需的資料。

    數對、時段與本命組合沒有存檔，由輸入重新推算；若與存檔的磁場序列不符
    （規則或筆劃修改前的紀錄），則只給存檔的磁場名稱。
    """
    input_type, value = result.input_data.input_type, result.input_data.input_value
    data = result.model_dump(mode="json", exclude={"input_data"})
    data["id"] = history_id
    data["input"] = result.input_data.model_dump(mode="json")

    items = to_items(input_type, value)
    counts, adjusted, _ = adjust_counts(counted_fields(items))
    saved_fields = (result.raw_analysis or "").split()
    is_same = [item.field for item in items] == saved_fields
    data["outdated"] = not is_same or adjusted != result.adjusted_counts
    if is_same:
        data["sequence"] = [{
            "pair": item.pair,
            "field": item.field,
            "strength": pair_strength(item.pair),
            "time": time_label(input_type, item),
            "mark": item.mark.value,
            "continues": continued,
        } for item, continued in zip(items, continued_fields(items))]
    else:
        data["sequence"] = [{"field": field} for field in saved_fields]

    if is_same and input_type == InputType.NAME:
        data["stages"] = name_stages(value)
    if is_same and input_type == InputType.ID:
        data["profile"] = {"types": dominant_fields(counts), "count": max(counts.values()),
                           "themes": match_themes(value, items, counts)}

    carried = fields_to_resolve(result.adjusted_counts, result.input_data)
    data["to_resolve"] = {name: carried[name] for name in BAD_FIELDS if name in carried}
    data["suggested_length"] = suggested_length(carried, fixed_digits(result.input_data))
    return data


def number_json(number: str, result: ResultData) -> Dict[str, Any]:
    """一組幸運數字的磁場，以及使用後還沒有化解的凶星。"""
    return {
        "sequence": [{"pair": item.pair, "field": item.field}
                     for item in to_items(InputType.CUSTOM, number)],
        "unresolved": unresolved(number, fields_to_resolve(result.adjusted_counts,
                                                           result.input_data)),
    }


# ---------- Handler ----------


class RequestError(Exception):
    """無法處理的請求；errors 會顯示給使用者。"""

    def __init__(self, status: int, *errors: str) -> None:
        super().__init__(*errors)
        self.status = status
        self.errors = list(errors)


class AnalyzeHandler(BaseHTTPRequestHandler):
    # "HTTP/1.1" 才會走持久連線，前提是每個回應都有正確的 Content-Length
    protocol_version = "HTTP/1.1"
    timeout = 20

    # ---- 回應工具 ----

    def _send_bytes(self,
                    data: bytes,
                    ctype: str,
                    status: int = 200,
                    cache: str = "no-store") -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'")
        if self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, obj: Any, status: int = 200) -> None:
        payload = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._send_bytes(payload, "application/json; charset=utf-8", status)

    def _read_json(self) -> Dict[str, Any]:
        length = self.headers.get("Content-Length") or ""
        if not length.isdigit():
            raise RequestError(411, "缺少資料長度")
        if int(length) > MAX_BODY_SIZE:
            # 沒讀完就關閉連線，客戶端可能只看到連線中斷而收不到錯誤訊息
            self.rfile.read(min(int(length), MAX_DISCARD_SIZE))
            raise RequestError(413, "送出的資料過大")
        body = self.rfile.read(int(length))
        # 限定 JSON，其他網站的表單才無法跨站送出請求
        if self.headers.get_content_type() != "application/json":
            raise RequestError(415, "只接受 JSON 格式")
        try:
            data = json.loads(body)
        except ValueError:
            data = None
        if not isinstance(data, dict):
            raise RequestError(400, "送出的資料格式不正確")
        return data

    # ---- 路由 ----

    def do_GET(self) -> None:  # noqa: N802 - http.server 介面
        self._handle(self._get)

    def do_POST(self) -> None:  # noqa: N802
        self._handle(self._post)

    def do_PUT(self) -> None:  # noqa: N802
        self._handle(self._put)

    def do_DELETE(self) -> None:  # noqa: N802
        self._handle(self._delete)

    def _handle(self, route: Callable[[str], None]) -> None:
        """檢查來源後交給 route，並將各種錯誤轉成 {"errors": [...]}。"""
        try:
            try:
                if not is_direct_host(self.headers.get("Host", "")):
                    raise RequestError(400, "只接受以 localhost 或 IP 連線")
                route(unquote(urlsplit(self.path).path))
            except RequestError as error:
                # 內文可能還沒讀完，不能再沿用這條連線
                self.close_connection = True
                self._send_json({"errors": error.errors}, error.status)
            except ValidationError:
                self._send_json({"errors": ["送出的資料格式不正確"]}, 400)
        except (ConnectionError, TimeoutError):  # 客戶端中斷（關閉網頁）
            self.close_connection = True
        except Exception as exception:
            _log.critical(get_exception_message(exception, limit=-10))
            self.close_connection = True
            self._send_json({"errors": ["伺服器發生錯誤，詳情請見 log"]}, 500)

    def _get(self, path: str) -> None:
        number = re.fullmatch(r"/api/histories/(\w+)/numbers/([0-9A-Za-z]+)", path)
        history = re.fullmatch(r"/api/histories/(\w+)", path)
        if path == "/":
            self._send_bytes(page_html(), "text/html; charset=utf-8")
        elif path.startswith("/static/"):
            self._serve_static(path)
        elif path == "/api/settings":
            self._send_json({
                "saved": storage.load_settings().model_dump(mode="json"),
                "defaults": InputData().model_dump(mode="json"),
            })
        elif path == "/api/fields":
            self._send_json(fields_json())
        elif number:
            self._send_json(number_json(number[2], self._load_history(number[1])))
        elif path == "/api/histories":
            self._serve_histories()
        elif history:
            self._send_json(result_json(history[1], self._load_history(history[1])))
        else:
            raise RequestError(404, "找不到這個網址")

    def _post(self, path: str) -> None:
        numbers = re.fullmatch(r"/api/histories/(\w+)/numbers", path)
        if path == "/api/analyze":
            self._analyze()
        elif numbers:
            self._generate_numbers(numbers[1])
        else:
            raise RequestError(404, "找不到這個網址")

    def _put(self, path: str) -> None:
        if path != "/api/settings":
            raise RequestError(404, "找不到這個網址")
        storage.save_settings(InputData.model_validate(self._read_json()))
        self._send_json({"ok": True})

    def _delete(self, path: str) -> None:
        self.close_connection = True  # 沒有讀取內文，不沿用連線
        history = re.fullmatch(r"/api/histories/(\w+)", path)
        if not history or not storage.delete_history(history[1]):
            raise RequestError(404, "找不到這筆資料")
        self._send_json({"ok": True})

    # ---- 各功能 ----

    def _serve_static(self, path: str) -> None:
        """靜態檔案。網址帶有版本號（見 _static_url），可以長期快取。"""
        name = os.path.basename(path)
        full = os.path.join(STATIC_DIR, name)
        ctype = _STATIC_TYPES.get(os.path.splitext(name)[1])
        if path != f"/static/{name}" or ctype is None or not os.path.isfile(full):
            raise RequestError(404, "找不到這個網址")
        with open(full, "rb") as f:
            self._send_bytes(f.read(), ctype, cache="public, max-age=31536000")

    def _load_history(self, history_id: str) -> ResultData:
        result = storage.load_history(history_id)
        if result is None:
            raise RequestError(404, "找不到這筆資料")
        return result

    def _serve_histories(self) -> None:
        self._send_json([{
            "id": history.id,
            "date": history.date.strftime("%Y/%m/%d %H:%M"),
            "type": history.result.input_data.input_type.value,
            "value": history.result.input_data.input_value,
        } for history in storage.list_histories()])

    def _analyze(self) -> None:
        input_data = InputData.model_validate(self._read_json())
        errors = validate_all(input_data)
        if errors:
            raise RequestError(422, *errors)
        result = analyze(input_data)
        if result.errors:
            raise RequestError(422, *result.errors)
        self._send_json(result_json(storage.save_history(result), result))

    def _generate_numbers(self, history_id: str) -> None:
        count = self._read_json().get("count")
        if not isinstance(count, int) or not 1 <= count <= MAX_NUMBER_COUNT:
            raise RequestError(400, f"組數必須是 1 到 {MAX_NUMBER_COUNT} 的整數")
        result = self._load_history(history_id)
        self._send_json(generate_numbers(result.adjusted_counts, result.input_data, count))

    def log_message(self, fmt: str, *args: object) -> None:
        pass  # 保持 log 乾淨，不記錄每個請求與連線逾時


class QuietHTTPServer(ThreadingHTTPServer):
    """客戶端中斷連線時不記錄，其餘未預期的例外記到程式的 log。"""

    # Windows 的 SO_REUSEADDR 會讓兩個程式同時占用同一個埠，需關閉
    allow_reuse_address = os.name != "nt"

    def handle_error(self, request: Any, client_address: Any) -> None:
        exception = sys.exc_info()[1]
        if exception is None or isinstance(exception, (ConnectionError, TimeoutError)):
            return
        _log.critical(get_exception_message(exception, limit=-10))


def run_server(host: str = DEFAULT_HOST,
               port: int = DEFAULT_PORT,
               open_browser: bool = False) -> None:
    storage.init_storage()
    load_strokes()  # 先載入，缺少筆劃檔時直接停在啟動階段
    try:
        server = QuietHTTPServer((host, port), AnalyzeHandler)
    except OSError as error:
        _log.critical(f"無法監聽 {host}:{port}，程式可能已在執行，或請以 --port 指定其他埠：{error}")
        sys.exit(1)

    url = f"http://localhost:{port}"
    _log.info(f"{get_main_config().project_name}已啟動，本機開啟：{url}（按 Ctrl+C 結束）")
    lan = lan_ip()
    if host == "0.0.0.0" and lan:
        _log.info(f"手機開啟：http://{lan}:{port}（需與電腦連同一個區網）")
        _log.warning("同一個區網的人都能開啟網頁並看到歷史紀錄中的個資")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        _log.info("已停止")
    finally:
        server.server_close()


def add_server_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--host", default=DEFAULT_HOST,
                        help="監聽位址，預設只有本機能連線；0.0.0.0 可讓手機連線")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="監聽埠")


if __name__ == "__main__":
    arg_parser = argparse.ArgumentParser(description="數字 DNA 分析器網頁版")
    add_server_arguments(arg_parser)
    cli_args = arg_parser.parse_args()
    init_log()
    run_server(cli_args.host, cli_args.port)
