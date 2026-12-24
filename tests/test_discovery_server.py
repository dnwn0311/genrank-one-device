"""Loopback HTTP tests with a stubbed Discovery service and no upstream access."""

from http.client import HTTPConnection
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server


PAIR = "abcdef012345abcdef012345"
MANUAL = {"ids": ["item_1", "Item-2"], "slug": "health-monitors-best-thermometer"}
SENTINEL = "MOCK_ONLY_LOCAL_VALUE"


class DiscoveryHTTPTests(TestCase):
    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        service = self.enterContext(patch.object(server, "Discovery"))
        self.enterContext(patch.object(server, "refresh", side_effect=AssertionError("unexpected sync")))
        self.store = server.Store(SENTINEL, folder / "latest.json")
        service.assert_called_once_with(SENTINEL, folder / "discovery")
        self.service = service.return_value
        self.store.checked = server.iso()
        httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.addCleanup(httpd.server_close)
        httpd.store = self.store
        self.port = httpd.server_port
        self.origin = f"http://127.0.0.1:{self.port}"
        thread = Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(httpd.shutdown)

    def request(self, path, body=None, headers=None, status=200):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=3)
        try:
            conn.request("GET" if body is None else "POST", path, body, headers or {})
            response = conn.getresponse()
            data = response.read().decode()
            self.assertEqual(response.status, status, path)
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertNotIn("Access-Control-Allow-Origin", response.headers)
            self.assertNotIn(SENTINEL, data)
            self.assertNotIn(SENTINEL, str(response.headers))
            if body is None or status == 403:
                return data
            self.assertEqual(response.headers.get_content_type(), "application/json")
            result = json.loads(data)
            if status >= 400:
                self.assertIsInstance(result["error"], str)
            return result
        finally:
            conn.close()

    def post(self, action, data, status=200, **extra):
        headers = {"Origin": self.origin, "X-Local-Review": action,
                   "Content-Type": "application/json; charset=UTF-8", **extra}
        raw = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        return self.request("/api/" + action, raw, headers, status)

    def test_search_page_has_its_own_description_and_no_sitemap_entry(self):
        html = self.request("/search")
        self.assertIn("<title>의료기기 검색 | 한 기기, 두 이름</title>", html)
        self.assertIn('name="description" content="제품명이나 모델 번호', html)
        self.assertIn(f'rel="canonical" href="{self.origin}/search"', html)
        main = html.split("<main", 1)[1].split("</main>", 1)[0]
        self.assertIn("출처: GenRank.com", main)
        self.assertIn('href="https://www.genrank.com/ko-kr/c/products-health"', main)
        self.assertNotIn("기준 ID 9건", main)
        boot = json.loads(re.search(r'<script[^>]*id="bootstrap"[^>]*>(.*?)</script>', html, re.S)[1])
        self.assertEqual(boot["code"], "baro")
        self.assertEqual(boot["snapshot"], self.store.latest)
        self.assertNotIn(self.origin + "/search", self.request("/sitemap.xml"))
        for path in ("/api/search", "/api/compare", "/data/discovery/cache.json"):
            self.request(path, status=404)
        self.assertFalse(self.service.method_calls)

    def test_search_and_both_comparison_modes_use_current_weeks(self):
        weeks = ["2026-12-06", "2026-12-13", "2026-12-20", "2026-12-27"]
        self.store.latest = {**self.store.latest, "weeks": weeks}
        expected = {"items": [{"name": "체온계", "value": 0}], "matched": True}
        self.service.search.return_value = expected
        for q in ("", "혈압", "HFS-1000", "기" * 100):
            self.assertEqual(self.post("search", {"q": q}), expected)
            self.service.search.assert_called_with(q, weeks)
        self.service.compare.return_value = {"type": "pair"}
        self.assertEqual(self.post("compare", {"pair": PAIR}), {"type": "pair"})
        self.service.compare.assert_called_once_with(PAIR, weeks)
        self.service.manual.return_value = {"type": "manual"}
        self.assertEqual(self.post("compare", MANUAL), {"type": "manual"})
        self.service.manual.assert_called_once_with(MANUAL["ids"], MANUAL["slug"], weeks)

    def test_origin_host_and_action_must_match(self):
        for action, payload in (("search", {"q": ""}), ("compare", MANUAL)):
            for headers in ({"Origin": "http://other.invalid"}, {"Origin": ""},
                            {"Host": "other.invalid", "Origin": "http://other.invalid"},
                            {"X-Local-Review": "refresh"}, {"X-Local-Review": ""}):
                self.post(action, payload, 403, **headers)
            self.request("/api/" + action, b"{}", status=403)
        self.assertFalse(self.service.method_calls)

    def test_json_size_encoding_and_search_schema(self):
        self.post("search", {"q": ""}, 415, **{"Content-Type": "text/plain"})
        self.post("search", b'{"q":""}'.ljust(2049), 413)
        for payload in (b"", b"\xff", b'{"q":"","q":"foo"}', [], {}, {"q": None}, {"q": 4},
                        {"q": ["ab"]}, {"q": "한"}, {"q": "  "}, {"q": "x" * 101},
                        {"q": "a\nb"}, {"q": "", "other": 1}, {"pair": PAIR}):
            with self.subTest(payload=payload):
                self.post("search", payload, 400)
        self.assertFalse(self.service.method_calls)
        self.service.search.return_value = {}
        self.post("search", b'{"q":""}'.ljust(2048))
        self.service.search.assert_called_once_with("", self.store.latest["weeks"])

    def test_pair_and_manual_schema(self):
        for value in ("", PAIR[:-1], PAIR.upper(), "g" * 24, PAIR + "0", None, 42, [PAIR]):
            self.post("compare", {"pair": value}, 400)
        for ids in ([], ["a"], ["a", "b", "c"], ["a", "a"], ["a", 1], ["", "b"],
                    ["a", "b" * 181], ["a", "b/"], "ab", None):
            self.post("compare", {**MANUAL, "ids": ids}, 400)
        for slug in ("", "a" * 181, "한글", "a b", None, ["item"]):
            self.post("compare", {**MANUAL, "slug": slug}, 400)
        for payload in ({"q": ""}, {"ids": MANUAL["ids"]}, {**MANUAL, "pair": PAIR},
                        {"pair": PAIR, "q": ""}, {**MANUAL, "extra": True}):
            self.post("compare", payload, 400)
        self.assertFalse(self.service.method_calls)

    def test_errors_preserve_useful_messages_without_exposing_internals(self):
        self.service.search.side_effect = server.DataError("잠시 후 다시 시도하세요.", retry_after=60)
        self.assertEqual(self.post("search", {"q": ""}, 429)["error"], "잠시 후 다시 시도하세요.")
        self.service.compare.side_effect = server.DataError(SENTINEL)
        self.post("compare", {"pair": PAIR}, 503)
        self.service.manual.side_effect = RuntimeError("private_detail " + SENTINEL)
        self.assertNotIn("private_detail", self.post("compare", MANUAL, 500)["error"])
        self.service.search.side_effect = None
        self.service.search.return_value = {"unexpected": SENTINEL}
        self.post("search", {"q": ""}, 500)
