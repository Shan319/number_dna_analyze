"""分析規則與網頁 API 的測試。執行：python -m unittest discover tests"""

import http.client
import json
import logging
import os
import random
import re
import shutil
import sys
import tempfile
import threading
import unittest
from collections import Counter
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from number_dna import log_provider, storage
from number_dna.analyze_app import AnalyzeHandler, QuietHTTPServer
from number_dna.field_analyzer import digits_to_pairs
from number_dna.fields import FIELD_PAIRS
from number_dna.log_provider import LogProvider, get_logger, make_file_handler
from number_dna.number_analyzer import adjust_counts
from number_dna.recommendation_engine import generate_lucky_numbers


class Client:
    """以真實 HTTP 連線呼叫測試伺服器。"""

    def __init__(self, port):
        self.port = port

    def request(self, method, url, json_body=None, headers=None, data=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = dict(headers or {})
        if json_body is not None:
            data = json.dumps(json_body)
            headers.setdefault("Content-Type", "application/json")
        connection.request(method, url, data, headers)
        response = connection.getresponse()
        body = response.read()
        connection.close()
        is_json = response.headers.get_content_type() == "application/json"
        return SimpleNamespace(status_code=response.status, headers=response.headers,
                               json=json.loads(body) if is_json else None, body=body)

    def get(self, url, headers=None):
        return self.request("GET", url, headers=headers)

    def post(self, url, json):
        return self.request("POST", url, json)

    def put(self, url, json):
        return self.request("PUT", url, json)

    def delete(self, url):
        return self.request("DELETE", url)


class AppTestCase(unittest.TestCase):

    def setUp(self):
        # 使用暫存資料夾，不碰使用者真正的歷史紀錄
        self.base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.base)
        storage.init_storage(self.base)
        # log 寫到暫存資料夾，也不印到主控台
        self.log_path = os.path.join(self.base, "test.log")
        provider = LogProvider(self.log_path, console=False)
        provider.set_level("DEBUG")
        self.addCleanup(provider.close)
        server = QuietHTTPServer(("127.0.0.1", 0), AnalyzeHandler)
        self.client = Client(server.server_port)
        threading.Thread(target=server.serve_forever, args=[0.02], daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def form(self, input_type="手機號碼", value="0912345678", **extra):
        return {"input_type": input_type, "input_values": {input_type: value}, **extra}

    def logged(self):
        with open(self.log_path, encoding="utf-8") as f:
            return f.read()

    def analyze(self, *args, **extra):
        return self.client.post("/api/analyze", json=self.form(*args, **extra))


class RuleTest(AppTestCase):

    def test_five_rules_match_rule_file(self):
        """base_rules.json 中列出的範例。"""
        def pairs(s):
            return [s[i:i + 2] for i in range(len(s) - 1)]
        for source, decoded in {
            "12567": "1267", "69854": "6984", "375589": "3789", "1255568": "1268",
            "49513": "491913", "81597": "819197", "6155987": "6191987", "3955517": "391917",
            "512": "112", "125": "122",
        }.items():
            with self.subTest(source):
                self.assertEqual(digits_to_pairs(source), pairs(decoded))

    def test_rules_never_overdraw(self):
        """調整日誌扣除的次數不可超過實際擁有的次數。"""
        rng = random.Random(1)
        for _ in range(5000):
            fields = rng.choices(list(FIELD_PAIRS), k=9)
            _, adjusted, log = adjust_counts(fields)
            counts = Counter(fields)
            for name, delta in re.findall(r"\((\S\S)([+-]\d+)\)", " ".join(log)):
                counts[name] += int(delta)
            self.assertGreaterEqual(min(counts.values()), 0, (fields, log))
            self.assertEqual({k: v for k, v in counts.items() if v}, adjusted)

    def test_conditions_affect_generation(self):
        def has(number, field):
            return any(number[i:i + 2] in FIELD_PAIRS[field] for i in range(len(number) - 1))
        boosted = generate_lucky_numbers({}, 6, 50, None, {"延年": True, "天醫": True})
        self.assertTrue(all(has(n, "延年") and has(n, "天醫") for n in boosted))
        # 抵消絕命會以天醫開頭；取消後則不限
        on = generate_lucky_numbers({"絕命": 3}, 2, 50, {"絕命": True})
        off = generate_lucky_numbers({"絕命": 3}, 2, 50, {"絕命": False})
        self.assertTrue(all(has(n, "天醫") for n in on))
        self.assertFalse(all(has(n, "天醫") for n in off))


class ApiTest(AppTestCase):

    def test_all_input_types(self):
        for input_type, value in [("姓名", "王大明"), ("身分證", "A123456789"),
                                  ("手機號碼", "0912345678"), ("生日", "1990/01/01"), ("自定義", "AB12")]:
            with self.subTest(input_type):
                response = self.analyze(input_type, value)
                self.assertEqual(response.status_code, 200, response.json)
                data = response.json
                self.assertEqual(len(data["recommendations"]), 5)
                self.assertTrue(all(s["pair"] for s in data["sequence"]))
        self.assertEqual(len(self.client.get("/api/histories").json), 5)

    def test_invalid_input(self):
        for form in [
            self.form(value=""), self.form(value="0812345678"), self.form("身分證", "A123456780"),
            self.form("身分證", "É123456789"), self.form("生日", "1990/1/1"),
            self.form("生日", "1990/02/30"),
            self.form("姓名", "abc"), self.form("自定義", "中文"), self.form("自定義", "1"),
            self.form(digits_length="1"), self.form(digits_length="99999"),
            self.form(digits_length="²"),
            self.form(fixed_digits_position="前", fixed_digits_value="123"),
        ]:
            with self.subTest(form):
                response = self.client.post("/api/analyze", json=form)
                self.assertEqual(response.status_code, 422)
                self.assertTrue(response.json["errors"])
        response = self.client.post("/api/analyze", json={"input_type": "x"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.get("/api/histories").json, [])

    def test_fixed_digits(self):
        for position, pattern in [("前", r"A8\d{4}"), ("中", r"\d\dA8\d\d"), ("後", r"\d{4}A8")]:
            data = self.analyze(digits_length="6", fixed_digits_position=position,
                                fixed_digits_value="A8").json
            for number in data["recommendations"]:
                self.assertRegex(number, f"^{pattern}$")

    def test_history_lifecycle(self):
        history_id = self.analyze().json["id"]
        url = f"/api/histories/{history_id}"
        self.assertEqual(self.client.get(url).json["input"]["input_values"]["手機號碼"], "0912345678")
        self.assertEqual(len(self.client.post(f"{url}/numbers", json={"count": 8}).json), 8)
        self.assertEqual(self.client.post(f"{url}/numbers", json={"count": 21}).status_code, 400)
        with open(os.path.join(self.base, "history", f"{history_id}.json"), encoding="utf-8") as f:
            self.assertNotIn("0912345678", f.read())
        self.assertEqual(self.client.delete(url).status_code, 200)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.delete("/api/histories/..%5Ckey").status_code, 404)

    def test_corrupt_history_is_skipped(self):
        self.analyze()
        path = os.path.join(self.base, "history", "20200101_000000.json")
        with open(path, "w") as f:
            f.write("{")
        self.assertEqual(len(self.client.get("/api/histories").json), 1)
        self.assertIn("<number_dna.Storage> [WARNING] [20200101_000000]", self.logged())
        # 直接開啟損毀的紀錄：回應 500，並記下 traceback
        self.assertEqual(self.client.get("/api/histories/20200101_000000").status_code, 500)
        self.assertIn("<number_dna.WebServer> [CRITICAL] Traceback", self.logged())

    def test_settings(self):
        form = self.form(digits_length="8", other_conditions={"天醫": True})
        self.client.put("/api/settings", json=form)
        data = self.client.get("/api/settings").json
        self.assertEqual(data["saved"]["digits_length"], "8")
        self.assertTrue(data["saved"]["other_conditions"]["天醫"])
        self.assertFalse(data["defaults"]["other_conditions"]["天醫"])
        self.assertEqual(data["defaults"]["input_values"]["手機號碼"], "")

    def test_rejects_foreign_host(self):
        response = self.client.get("/api/histories", headers={"Host": "evil.example"})
        self.assertEqual(response.status_code, 400)
        response = self.client.get("/api/histories", headers={"Host": "192.168.1.5:8765"})
        self.assertEqual(response.status_code, 200)

    def test_static_files(self):
        for url in ["/", "/static/app.js", "/static/style.css", "/static/icon.svg"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        for url in ["/static/../app.py", "/static/..%2Fapp.py", "/static/x/app.js",
                    "/data/key.key", "/nope"]:
            self.assertEqual(self.client.get(url).status_code, 404, url)

    def test_rejects_bad_body(self):
        def post(data, content_type="application/json"):
            return self.client.request("POST", "/api/analyze", data=data,
                                       headers={"Content-Type": content_type}).status_code
        self.assertEqual(post("{"), 400)
        self.assertEqual(post("[]"), 400)
        self.assertEqual(post(json.dumps(self.form()), "text/plain"), 415)
        self.assertEqual(post("x" * (64 * 1024 + 1)), 413)
        self.assertEqual(self.client.get("/api/histories").json, [])

    def test_concurrent_analyses_are_all_saved(self):
        threads = [threading.Thread(target=self.analyze) for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(len(self.client.get("/api/histories").json), 8)


class LogTest(AppTestCase):

    def test_personal_data_is_not_logged(self):
        for input_type, value in [("姓名", "王大明"), ("身分證", "A123456789"), ("手機號碼", "0912345678")]:
            self.analyze(input_type, value)
            self.client.put("/api/settings", json=self.form(input_type, value))
            self.assertNotIn(value, self.logged())
        self.assertIn("<number_dna.Analysis> [INFO] 姓名分析完成", self.logged())

    def test_levels(self):
        provider = LogProvider(self.log_path, console=False)
        self.addCleanup(provider.close)
        provider.set_level("INFO")
        provider.set_levels({"Storage": "ERROR", "number_dna.WebServer": "DEBUG"})
        self.addCleanup(provider.set_levels, {"Storage": "NOTSET", "WebServer": "NOTSET"})
        for name in ("Storage", "WebServer", "Analysis"):
            get_logger(name).debug("debug")
            get_logger(name).warning("warning")
        logging.getLogger("another").info("info")
        logging.getLogger("another").warning("warning")
        lines = [line.split(" ", 2)[2] for line in self.logged().splitlines()]
        self.assertEqual(lines[-4:], [
            "<number_dna.WebServer> [DEBUG] debug", "<number_dna.WebServer> [WARNING] warning",
            "<number_dna.Analysis> [WARNING] warning", "<another> [WARNING] warning"])

    def test_only_latest_30_rotated_files_are_kept(self):
        names = [f"test.log.2026_09{day:02d}.log" for day in range(1, 31)]
        names += ["test.log.2026_1001.log", "test.log.2026_1002.log"]
        for name in names + ["test.log.bak"]:
            open(os.path.join(self.base, name), "w").close()
        handler = make_file_handler(self.log_path)
        self.addCleanup(handler.close)
        expired = [os.path.basename(path) for path in handler.getFilesToDelete()]
        self.assertEqual(sorted(expired), names[:2])

    def test_exception_message(self):
        try:
            raise ValueError("oops")
        except ValueError as error:
            message = log_provider.get_exception_message(error)
        self.assertTrue(message.endswith("[ValueError] oops"))
        self.assertIn("test_exception_message", message)


if __name__ == "__main__":
    unittest.main()
