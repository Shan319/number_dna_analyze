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
from number_dna.field_analyzer import (counted_fields, digits_to_items, load_strokes,
                                       name_to_digits, pair_to_field, to_items)
from number_dna.interpretation import continued_fields, match_themes, name_stages, time_label
from number_dna.log_provider import LogProvider, get_logger, make_file_handler
from number_dna.models import FixDigitsPosition, InputType
from number_dna.number_analyzer import adjust_counts
from number_dna.paths import RESOURCES_DIR
from number_dna.recommendation_engine import (generate_lucky_numbers, number_fields,
                                              suggested_length, unresolved)
from number_dna.rules import (FIELD_ABBREVIATIONS, FIELD_BY_PAIR, FIELDS, GOOD_FIELDS,
                              parse_condition)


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


def fields_of(text):
    """「伏絕六」-> ["伏位", "絕命", "六煞"]"""
    return [FIELD_ABBREVIATIONS[char] for char in text]


def analyze_counts(input_type, value):
    return adjust_counts(counted_fields(to_items(input_type, value)))


class BookTest(unittest.TestCase):
    """《好命DNA》書中的例題，註解為頁碼。"""

    def test_sequences(self):
        for input_type, value, expected in [
            (InputType.ID, "A129764148", "伏伏絕六五生禍生生絕"),  # 5
            (InputType.ID, "R100795447", "五五伏伏伏五天伏六"),  # 19
            (InputType.CUSTOM, "0690870", "伏絕伏伏延伏"),  # 7
            (InputType.CUSTOM, "5123", "伏絕禍"),  # 7
            (InputType.CUSTOM, "8124793", "五絕五六五生"),  # 10
            (InputType.PHONE, "0922371495", "伏六伏禍絕禍生天伏"),  # 12
            (InputType.PHONE, "0936185674", "伏生五六五天生六"),  # 13
            (InputType.PLATE, "OK9222", "伏伏延六伏伏絕"),  # 16
            (InputType.CUSTOM, "Mcdonald's", "天伏延生伏生生伏絕五生延"),  # 22
            (InputType.CUSTOM, "Madonna", "天天生生伏生生生生"),  # 22
            (InputType.NAME, "麥當勞", "伏伏天天絕絕"),  # 25
            (InputType.NAME, "新黨", "天禍伏伏"),  # 27
            (InputType.NAME, "黃義交", "絕絕天五六"),  # 29
            (InputType.NAME, "獨家報導", "禍禍伏伏絕絕六六"),  # 29
            (InputType.NAME, "璩美鳳", "五禍延生生"),  # 30
            (InputType.NAME, "新光三越", "天五五天絕絕"),  # 32
        ]:
            with self.subTest(value):
                self.assertEqual([item.field for item in to_items(input_type, value)],
                                 fields_of(expected))

    def test_counts(self):
        for input_type, value, expected in [
            (InputType.ID, "A129764148", "生生生絕絕伏六五禍"),  # 5，虛設的 0 不算
            (InputType.ID, "R100795447", "五五五伏伏伏伏天六"),  # 19
            (InputType.PLATE, "OK9222", "伏伏伏伏延六絕"),  # 16，含循環
            (InputType.PLATE, "A-14218", "伏生五五五絕"),  # 16
        ]:
            with self.subTest(value):
                self.assertEqual(analyze_counts(input_type, value)[0],
                                 Counter(fields_of(expected)))

    def test_kangxi_strokes(self):
        self.assertEqual(load_strokes()["陳"], 16)
        for name, digits in {
            "華碩": "1414", "陳文茜": "16412", "司馬遷": "51018", "班固": "118", "羅貫中": "20114",
            "成吉思汗": "6697", "鐵木真": "21410", "法國": "911", "林森": "812", "施耐庵": "9911",
            "李敖": "711", "登輝": "1215", "臺北": "145",
        }.items():
            with self.subTest(name):
                self.assertEqual(name_to_digits(name), digits)

    def test_time_labels(self):
        def labels(input_type, value):
            return [time_label(input_type, item) for item in to_items(input_type, value)]
        self.assertEqual(labels(InputType.ID, "A129764148"), [  # 5~6
            "0–10 歲", "10–15 歲", "15–20 歲", "20–25 歲", "25–30 歲", "30–35 歲", "35–40 歲",
            "40–45 歲", "45–50 歲", "50–70 歲"])
        self.assertEqual(labels(InputType.ID, "R100795447")[5:], [  # 19，略過 5 的天醫延長
            "30–35 歲", "35–45 歲", "45–50 歲", "50–70 歲"])
        self.assertEqual(labels(InputType.PHONE, "0936185674")[4:], [  # 13
            "第 5 週", "第 6–7 週", "第 8 週", "第 9 週"])
        self.assertEqual([(s["pair"], s["field"], s["time"]) for s in name_stages("司馬遷")], [  # 31
            ("05", "伏位", "0–23 歲"), ("10", "伏位", "23–46 歲"), ("18", "五鬼", "46–70 歲")])

    def test_continuation(self):
        items = to_items(InputType.ID, "R100795447")  # 19：五鬼延續 15 年
        self.assertEqual(continued_fields(items),
                         ["", "", "五鬼", "五鬼", "五鬼", "", "", "天醫", ""])

    def test_cancellation(self):
        def left(text):
            return adjust_counts(fields_of(text))[1]
        self.assertNotIn("絕命", analyze_counts(InputType.CUSTOM, "Mcdonald's")[1])  # 22
        self.assertNotIn("禍害", analyze_counts(InputType.PLATE, "2671")[1])  # 17
        for text in ["生禍生", "延禍生", "伏禍生", "生天禍延"]:  # 28：不要求順序
            self.assertNotIn("禍害", left(text), text)
        for text in ["天禍天", "天禍延", "延禍延"]:  # 28：一定要有生氣
            self.assertIn("禍害", left(text), text)
        self.assertEqual(left("生天延五"), {})  # 33：必須依序排列
        self.assertEqual(left("生天延五五"), {"五鬼": 1})
        for text in ["天生延五", "延天生五", "生天伏延五"]:
            self.assertIn("五鬼", left(text), text)
        # 18：伏位延續前面的磁場，不增也不減
        self.assertEqual(left("五伏伏"), {"五鬼": 1, "伏位": 2})


class RuleTest(AppTestCase):

    def test_five_rules_match_rule_file(self):
        """base_rules.json 中的每一個解碼範例。"""
        with open(os.path.join(RESOURCES_DIR, "rules", "base_rules.json"), encoding="utf-8") as f:
            examples = re.findall(r"例如：([\d ]+?)解碼為([\d ]+)", f.read())
        self.assertGreaterEqual(len(examples), 10)
        for source, decoded in examples:
            source, decoded = source.replace(" ", ""), decoded.replace(" ", "")
            with self.subTest(source):
                self.assertEqual([item.pair for item in digits_to_items(source)],
                                 [decoded[i:i + 2] for i in range(len(decoded) - 1)])

    def test_pairs_cover_every_combination(self):
        digits = "12346789"
        self.assertEqual({a + b for a in digits for b in digits}, set(FIELD_BY_PAIR))
        self.assertEqual(sum(len(level) for r in FIELDS.values() for level in r.strength), 64)
        for pair in ["00", "07", "70", "50", "51", "95"]:
            self.assertEqual(pair_to_field(pair), "伏位")

    def test_cycle_skips_55(self):
        """E=5，頭尾都是 5 時接起來是 55，沒有對應的磁場。"""
        items = to_items(InputType.PLATE, "EAA-1235")
        self.assertEqual([item.pair for item in items], ["51", "11", "11", "12", "23", "35"])

    def test_id_timeline_always_ends_at_70(self):
        rng = random.Random(1)
        for _ in range(2000):
            value = rng.choice("ABEIJOZ") + "".join(rng.choices("0159", k=9))
            items = to_items(InputType.ID, value)
            self.assertEqual((items[0].start, items[-1].end), (0, 10), value)
            for previous, item in zip(items, items[1:]):  # 159 換成的三個數對共用時段
                self.assertIn(item.start, (previous.start, previous.end), value)

    def test_rules_never_overdraw(self):
        """抵消後的次數不可為負，也不可比原本多。"""
        rng = random.Random(1)
        for _ in range(5000):
            fields = rng.choices(list(FIELDS), k=9)
            base, adjusted, log = adjust_counts(fields)
            self.assertEqual(base, Counter(fields))
            self.assertTrue(all(0 < n <= base[name] for name, n in adjusted.items()), fields)
            self.assertEqual(base == adjusted, not log)

    def test_conditions(self):
        parsed = parse_condition("伏型＋2六＋生＋生")
        self.assertEqual((parsed.types, parsed.counts), (["伏位"], {"六煞": 2, "生氣": 2}))
        self.assertEqual(parse_condition("五→生→天→延").sequence, fields_of("五生天延"))
        self.assertEqual(parse_condition("連3個5＋2伏").digits, ["555"])
        for text in ["伏形", "2伏型", "", "伏+六"]:
            self.assertRaises(ValueError, parse_condition, text)

    def test_profile(self):
        def traits(value):
            items = to_items(InputType.ID, value)
            counts = adjust_counts(counted_fields(items))[0]
            return {trait["text"]: trait["when"] for theme in match_themes(value, items, counts)
                    for trait in theme["traits"]}
        found = traits("A129764148")  # 生氣型：3 生 2 絕 1 伏 1 六 1 五 1 禍
        self.assertEqual(found["能化敵為友"], ["生型"])
        self.assertEqual(found["步步高昇，可能接近層峰"], ["2生"])
        self.assertEqual(found["絕命後接六煞，冒險的結果容易反映在婚姻失和"], ["絕→六"])
        self.assertNotIn("時常被加薪", found)  # 沒有天醫
        self.assertNotIn("比別人更容易被挖角", found)
        self.assertIn("比一般人更深沉、更有耐性", traits("A101555678"))  # 18


class RecommendationTest(unittest.TestCase):

    def test_resolves_everything_when_long_enough(self):
        rng = random.Random(1)
        for _ in range(60):
            carried = {name: rng.randint(0, 2) for name in ["絕命", "六煞", "禍害", "五鬼"]}
            length = max(2, suggested_length(carried))
            for number in generate_lucky_numbers(carried, length, 3):
                self.assertEqual(len(number), length)
                self.assertEqual(unresolved(number, carried), {}, (carried, number))
                self.assertFalse(set("05") & set(number))

    def test_five_ghosts_need_ordered_triplet(self):
        for number in generate_lucky_numbers({"五鬼": 1}, 4, 5):
            self.assertEqual(number_fields(number), ["生氣", "天醫", "延年"])

    def test_numbers_are_unique(self):
        numbers = generate_lucky_numbers({}, 4, 20)
        self.assertEqual(len(set(numbers)), 20)
        self.assertLessEqual(len(generate_lucky_numbers({"絕命": 1}, 2, 20)), 20)

    def test_boost(self):
        for number in generate_lucky_numbers({"絕命": 3}, 6, 20, boost=["延年", "伏位"]):
            self.assertLessEqual({"延年", "伏位"}, set(number_fields(number)))

    def test_fixed_digits_are_included(self):
        """固定英數字與銜接處的凶星也要化解：A8 本身是 18 五鬼。"""
        for position in [FixDigitsPosition.BEGIN, FixDigitsPosition.END]:
            for number in generate_lucky_numbers({}, 6, 4, "A8", position):  # 剛好 4 種
                self.assertEqual(unresolved(number, {}), {}, number)
        # 有不含凶星的組合時優先使用
        for number in generate_lucky_numbers({}, 6, 5, "GG", FixDigitsPosition.CENTER):
            self.assertLessEqual(set(number_fields(number)), set(GOOD_FIELDS), number)


class ApiTest(AppTestCase):

    def test_all_input_types(self):
        for input_type, value in [("姓名", "王大明"), ("身分證", "A123456789"),
                                  ("手機號碼", "0912345678"), ("生日", "1990/01/01"), ("車牌", "ABC-1234"),
                                  ("自定義", "AB12")]:
            with self.subTest(input_type):
                response = self.analyze(input_type, value)
                self.assertEqual(response.status_code, 200, response.json)
                data = response.json
                self.assertEqual(len(data["recommendations"]), 5)
                self.assertTrue(all(s["pair"] for s in data["sequence"]))
                self.assertFalse(data["outdated"])
                self.assertEqual("profile" in data, input_type == "身分證")
                self.assertEqual("stages" in data, input_type == "姓名")
        self.assertEqual(len(self.client.get("/api/histories").json), 6)

    def test_old_rule_history_is_marked(self):
        """規則修改前的紀錄仍顯示當時的結果，並標示為舊規則。"""
        history_id = self.analyze("姓名", "陳大明").json["id"]
        path = os.path.join(self.base, "history", f"{history_id}.json")
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
        raw.update(raw_analysis="伏位 天醫 天醫", adjusted_counts={"天醫": 3})
        with open(path, "w", encoding="utf-8") as f:
            json.dump(raw, f)
        data = self.client.get(f"/api/histories/{history_id}").json
        self.assertTrue(data["outdated"])
        self.assertEqual(data["sequence"], [{"field": f} for f in ["伏位", "天醫", "天醫"]])
        self.assertNotIn("stages", data)

    def test_number_detail(self):
        data = self.analyze("自定義", "18", digits_length="6").json
        self.assertEqual(data["to_resolve"], {"五鬼": 1})
        self.assertEqual(data["suggested_length"], 4)
        url = f"/api/histories/{data['id']}/numbers"
        good = self.client.get(f"{url}/4134").json
        self.assertEqual([p["field"] for p in good["sequence"]], ["生氣", "天醫", "延年"])
        self.assertEqual(good["unresolved"], {})
        self.assertEqual(self.client.get(f"{url}/1313").json["unresolved"], {"五鬼": 1})
        missing = self.client.get("/api/histories/20200101_000000/numbers/13")
        self.assertEqual(missing.status_code, 404)

    def test_fields(self):
        fields = self.client.get("/api/fields").json
        self.assertEqual([f["name"] for f in fields], list(FIELDS))

    def test_invalid_input(self):
        for form in [
            self.form(value=""), self.form(value="0812345678"), self.form("身分證", "A123456780"),
            self.form("身分證", "É123456789"), self.form("生日", "1990/1/1"),
            self.form("生日", "1990/02/30"),
            self.form("姓名", "abc"), self.form("自定義", "中文"), self.form("自定義", "1"),
            self.form("車牌", "ABC-"), self.form("車牌", "A--1"),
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

    def test_requests_are_not_logged(self):
        """等級是 DEBUG 時，log 也不會被逐筆請求洗版。"""
        self.client.get("/api/histories")
        self.client.get("/nope")
        self.assertEqual(self.logged(), "")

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
