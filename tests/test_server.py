"""Local HTTP and cache regression checks. No credentials or upstream connection."""

from copy import deepcopy
from datetime import date, datetime, timedelta
from html import escape
from http.client import HTTPConnection
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import quote
from xml.etree import ElementTree


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server


TOKEN = "LOCAL_TEST_SENTINEL_DO_NOT_PUBLISH"


def next_snapshot():
    """Synthetic next week with the same panel, for cache rollover tests."""
    data = deepcopy(server.DEMO)
    changed = {w: (date.fromisoformat(w) + timedelta(days=7)).isoformat() for w in data["weeks"]}
    data["weeks"] = list(changed.values())
    for case in data["cases"].values():
        for row in case["responses"]:
            row["week"] = changed[row["week"]]
    data["fetchedAt"] = server.iso()
    return data


def bootstrap(html):
    return json.loads(re.search(r'<script[^>]*id="bootstrap"[^>]*>(.*?)</script>', html, re.S)[1])


def structured(html):
    return json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)[1])


def first(html):
    return html.split('<section id="first">', 1)[1].split("</main>", 1)[0]


class IsolatedStore(TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "latest.json"
        self.store = server.Store(TOKEN, self.path)
        self.store.checked = server.iso()
        self.refresh = self.enterContext(patch.object(server, "refresh", autospec=True))


class HTTPTests(IsolatedStore):
    def setUp(self):
        super().setUp()
        httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.addCleanup(httpd.server_close)
        httpd.store = self.store
        self.port = httpd.server_port
        self.origin = f"http://127.0.0.1:{self.port}"
        self.headers = {"Origin": self.origin, "X-Local-Review": "refresh"}
        thread = Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(httpd.shutdown)

    def request(self, path, status=200, method="GET", headers=None):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=4)
        try:
            conn.request(method, path, headers=headers or {})
            response = conn.getresponse()
            body = response.read()
            self.assertEqual(response.status, status, path)
            self.assertNotIn(TOKEN.encode(), body)
            self.assertNotIn(TOKEN, str(response.headers))
            self.assertNotIn("Access-Control-Allow-Origin", response.headers)
            return response.headers, body
        finally:
            conn.close()

    def test_first_html_uses_actual_counts_before_javascript(self):
        for route, code, base, union in (("/review/baro", "baro", 9, 14), ("/review/hfs", "hfs", 2, 3),
                                         ("/review/alcon", "alcon", 1, 2)):
            with self.subTest(route=route):
                headers, body = self.request(route)
                self.assertEqual(headers.get_content_type(), "text/html")
                self.assertEqual(headers["Cache-Control"], "no-store")
                self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
                self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
                html = body.decode()
                main = html.split("<main", 1)[1].split("</main>", 1)[0]
                case = server.DEMO["cases"][code]
                self.assertIn(case["question"], main)
                self.assertIn("AI 답변 26건", main)
                self.assertIn(f"기준 ID {base}건, 통합 가정 {union}건", main)
                self.assertIn("2026-11-29", main)
                self.assertIn("2026-12-20", main)
                self.assertIn("출처: GenRank.com", main)
                self.assertIn("https://www.genrank.com/ko-kr/q/" + case["slug"], main)
                for entity in case["entities"]:
                    self.assertIn(entity["name"], main)
                loaded = bootstrap(html)
                self.assertTrue(loaded["hasKey"])
                self.assertEqual(loaded["code"], code)
                self.assertEqual(loaded["snapshot"], server.DEMO)
        self.refresh.assert_not_called()

    def test_licence_pages_describe_themselves_to_search_engines(self):
        slug = next(iter(server.PLATES["devices"]))
        for route in ("/", "/about", "/licences/" + slug):
            with self.subTest(route):
                page = dict(server.plates.body(server.PLATES, route))
                for trail, sources in ((None, []), ([("/", "처음"), (route, "이름 </script>")], ["https://example.org/a"])):
                    page.pop("trail", None)
                    page.update(sources=sources, **({"trail": trail} if trail else {}))
                    with patch.object(server.plates, "body", return_value=page):
                        schema = structured(self.request(route)[1].decode())
                    self.assertEqual(schema.get("isBasedOn", []), sources)
                    self.assertEqual("isBasedOn" in schema, bool(sources))
                    items = schema.get("breadcrumb", {}).get("itemListElement", [])
                    self.assertEqual([(i["position"], i["name"], i["item"]) for i in items],
                                     [(n, label, self.origin + path) for n, (path, label) in enumerate(trail or [], 1)])

    def test_manifest_is_served_and_data_files_are_not(self):
        for method in ("GET", "HEAD"):
            headers, _ = self.request("/site.webmanifest", method=method)
            self.assertEqual(headers.get_content_type(), "application/manifest+json")
        for path in ("/data/licences.json", "/licences.json", "/static/site.webmanifest"):
            self.request(path, 404)

    def test_routes_and_search_metadata(self):
        public = {"/categories/products-health-monitors", "/categories/products-health-contacts"}
        for code, case in server.DEMO["cases"].items():
            public.update(("/review/" + code, "/questions/" + case["slug"]))
            public.update("/devices/" + entity["id"] for entity in case["entities"])
        titles, descriptions = set(), set()
        common = {"/history": "home", "/search": "home",
                  "/categories/products-health-monitors": "monitors"}
        for route in public | {"/history", "/search"}:
            with self.subTest(route=route):
                html = self.request(route)[1].decode()
                self.assertIn(f'rel="canonical" href="{self.origin}{route}"', html)
                self.assertIn(f'property="og:url" content="{self.origin}{route}"', html)
                name = common.get(route, bootstrap(html)["code"])
                schema = structured(html)
                self.assertEqual(schema["url"], self.origin + route)
                self.assertEqual(schema["image"], f"{self.origin}/static/og-{name}.png")
                self.assertIn(f'property="og:image" content="{schema["image"]}"', html)
                self.assertIn(f'<title>{escape(schema["name"])}</title>', html)
                self.assertIn(f'name="description" content="{escape(schema["description"])}"', html)
                self.assertNotIn(schema["name"], titles)
                self.assertNotIn(schema["description"], descriptions)
                titles.add(schema["name"])
                descriptions.add(schema["description"])
                self.assertEqual('content="noindex, nofollow"' in html, route == "/history")
                self.assertEqual('name="robots" content="index, follow"' in html, route in public)
                if route != "/history":
                    for source in schema["isBasedOn"]:
                        self.assertIn(f'href="{escape(source)}"', first(html))
        xml = ElementTree.fromstring(self.request("/sitemap.xml")[1])
        self.assertEqual({loc.text for loc in xml.findall(".//{*}loc")},
                         {self.origin + route for route in public | set(server.public_pages.routes(server.PLATES))})
        self.assertIn(self.origin + "/sitemap.xml", self.request("/robots.txt")[1].decode())
        headers, body = self.request("/static/mark.svg", method="HEAD")
        self.assertEqual(body, b"")
        self.assertEqual(headers.get_content_type(), "image/svg+xml")
        self.assertEqual(int(headers["Content-Length"]), len(self.request("/static/mark.svg")[1]))

    def test_home_links_every_licence_page_and_category_lists_its_own_examples(self):
        home = self.request("/")[1].decode()
        monitor = first(self.request("/categories/products-health-monitors")[1].decode())
        lenses = first(self.request("/categories/products-health-contacts")[1].decode())
        for route in server.plates.routes(server.PLATES):
            if route.startswith("/licences/"):
                self.assertIn(f'href="{route}"', home)
        self.assertIn('href="/review/baro"', home)
        for name in ("바로잰 Fit", "휴비딕 HFS-1000"):
            self.assertIn(name, monitor)
            self.assertNotIn(name, lenses)
        self.assertIn("알콘 TOTAL30", lenses)
        self.assertNotIn("알콘 TOTAL30", monitor)
        self.assertIn("중복 차감 1건", monitor)

    def test_individual_id_counts_sources_and_frozen_links(self):
        for code, expected in (("baro", [9, 5]), ("hfs", [2, 1, 1]), ("alcon", [1, 1])):
            case = server.DEMO["cases"][code]
            review = first(self.request("/review/" + code)[1].decode())
            self.assertIn(server.CONTENT[code]["link"], review)
            for entity, count in zip(case["entities"], expected, strict=True):
                path = "/devices/" + entity["id"]
                html = self.request(path + "?edition=demo")[1].decode()
                initial = first(html)
                self.assertIn(f'이 ID가 연결된 정상 답변 {count}건 / 26건', initial)
                self.assertIn(f'연결된 답변은 {count}건', structured(html)["description"])
                self.assertIn(f'<code>{entity["id"]}</code>', initial)
                self.assertIn("https://www.genrank.com/ko-kr/e/" + quote(entity["slug"], safe=""), initial)
                self.assertIn(f'href="/questions/{case["slug"]}?edition=demo"', initial)
                self.assertIn(f'href="/review/{code}?edition=demo"', initial)
                self.assertEqual(structured(html)["url"], self.origin + path)

    def test_question_weekly_rows_and_recount_when_an_answer_fails(self):
        self.store.latest = deepcopy(server.DEMO)
        item = self.store.latest["cases"]["hfs"]
        route = "/questions/" + item["slug"]
        html = first(self.request(route)[1].decode())
        self.assertEqual(html.count("<time "), 4)
        self.assertIn("2026-12-20</time> · 정상 답변 6건 중 해당 ID 1건 · 통합 가정 1건 · 중복 차감 1건", html)
        next(r for r in item["responses"] if len(r["ids"]) == 2)["status"] = "failed"
        new = first(self.request(route)[1].decode())
        self.assertIn("2026-12-20</time> · 정상 답변 5건 중 해당 ID 0건 · 통합 가정 0건 · 중복 차감 0건", new)

    def test_history_and_search_pages_do_not_publish_state_or_personal_queries(self):
        for path in ("/history", "/search"):
            html = self.request(path + "?pair=EXAMPLE_USER_STATE")[1].decode()
            self.assertNotIn("EXAMPLE_USER_STATE", html)
            self.assertNotIn("기준 ID 9건", first(html))
            self.assertEqual(structured(html)["url"], self.origin + path)
        self.assertNotIn("isBasedOn", structured(self.request("/history")[1].decode()))

    def test_alcon_review_devices_question_and_category_share_correct_sources(self):
        item = server.DEMO["cases"]["alcon"]
        routes = ["/review/alcon", "/review/alcon?edition=demo", "/categories/products-health-contacts",
                  "/questions/" + item["slug"]] + ["/devices/" + e["id"] for e in item["entities"]]
        for path in routes:
            with self.subTest(path=path):
                html = self.request(path)[1].decode()
                page = bootstrap(html)
                self.assertEqual(page["code"], "alcon")
                self.assertEqual(page["frozen"], path.endswith("?edition=demo"))
                meta = page["meta"]["alcon"]
                self.assertEqual(meta["name"], "알콘 TOTAL30")
                self.assertEqual(meta["category"], "products-health-contacts")
                self.assertEqual(meta["link"], "https://www.myalcon.com/kr/contact-lenses/monthly/total30/")
                self.assertIn("판정 보류", meta["evidence"])
                self.assertIn('/static/og-alcon.png', html)
                self.assertIn('href="https://www.genrank.com/ko-kr/c/products-health-contacts"', html)
                self.assertIn('href="https://www.genrank.com/ko-kr/q/' + item["slug"] + '"', html)
        self.assertEqual(self.store.discovery.reference_ids[item["slug"]], item["entities"][0]["id"])
        # Every public page links to the GenRank category it is about.
        for path, category in (("/licences/23-690", "products-health-monitors"), ("/licences/22-4803", "products-baby-feeding")):
            self.assertIn(f'href="https://www.genrank.com/ko-kr/c/{category}"', self.request(path)[1].decode())

    def test_first_html_recounts_after_an_answer_is_unavailable(self):
        self.store.latest = deepcopy(server.DEMO)
        rows = self.store.latest["cases"]["hfs"]["responses"]
        duplicate = next(row for row in rows if len(row["ids"]) == 2)
        duplicate.update(status="failed", ids=[])
        html = self.request("/review/hfs")[1].decode()
        main = html.split("<main", 1)[1].split("</main>", 1)[0]
        self.assertIn("AI 답변 25건", main)
        self.assertIn("기준 ID 1건, 통합 가정 2건", main)

    def test_source_files_cache_and_unknown_routes_are_private(self):
        for route in ("/server.py", "/data_service.py", "/data/demo.json", "/data/latest.json",
                      "/start.ps1", "/.env", "/static/../server.py", "/static/%2e%2e%2fserver.py",
                      "/review/unknown", "/devices/missing", "/api/refresh"):
            with self.subTest(route=route):
                self.request(route, 404)
        self.refresh.assert_not_called()

    def test_only_two_license_paths_are_served(self):
        for filename in ("pretendard.txt", "lucide.txt"):
            path = "/licenses/" + filename
            headers, body = self.request(path)
            self.assertEqual(headers.get_content_type(), "text/plain")
            self.assertEqual(body, (server.HERE / "licenses" / filename).read_bytes())
            self.assertEqual(self.request(path, method="HEAD")[1], b"")
        for path in ("/licenses/", "/licenses/other.txt", "/licenses/LUCIDE.txt",
                     "/licenses/../server.py", "/licenses/%6cucide.txt"):
            self.request(path, 404)
        self.refresh.assert_not_called()

    def test_host_and_same_origin_refresh_guard(self):
        foreign = "other.invalid"
        self.request("/", 403, headers={"Host": foreign})
        self.request("/", headers={"Host": f"localhost:{self.port}"})
        for headers in ({}, {"Origin": self.origin}, {"X-Local-Review": "refresh"},
                        {**self.headers, "Origin": "http://" + foreign},
                        {**self.headers, "Host": foreign, "Origin": "http://" + foreign}):
            with self.subTest(headers=headers):
                self.request("/api/refresh", 403, "POST", headers)
        self.request("/not-refresh", 403, "POST", self.headers)
        self.refresh.assert_not_called()

    def test_refresh_and_frozen_edition(self):
        fresh = next_snapshot()
        self.refresh.return_value = fresh
        result = json.loads(self.request("/api/refresh", 200, "POST", self.headers)[1])
        self.assertTrue(result["updated"])
        self.assertEqual(result["end"], fresh["weeks"][-1])
        current = bootstrap(self.request("/review/hfs")[1].decode())
        archive = bootstrap(self.request("/review/hfs?edition=demo")[1].decode())
        self.assertEqual(current["snapshot"], fresh)
        self.assertTrue(current["hasArchive"])
        self.assertTrue(archive["frozen"])
        self.assertEqual(archive["snapshot"], server.DEMO)
        self.request("/api/refresh", 429, "POST", self.headers)
        self.refresh.assert_called_once()

    def test_missing_key_keeps_offline_pages_available(self):
        self.store.key = ""
        result = json.loads(self.request("/api/refresh", 503, "POST", self.headers)[1])
        self.assertIn("error", result)
        boot = bootstrap(self.request("/review/baro")[1].decode())
        self.assertFalse(boot["hasKey"])
        self.assertEqual(boot["snapshot"], server.DEMO)
        self.refresh.assert_not_called()

    def test_data_in_html_cannot_close_the_json_script(self):
        self.store.latest = deepcopy(server.DEMO)
        test_text = "테스트 </script> <b>제목</b> & 안내"
        self.store.latest["cases"]["baro"]["question"] = test_text
        html = self.request("/review/baro")[1].decode()
        self.assertNotIn(test_text, html)
        self.assertIn("&lt;b&gt;제목&lt;/b&gt;", html)
        self.assertEqual(bootstrap(html)["snapshot"]["cases"]["baro"]["question"], test_text)
        item = self.store.latest["cases"]["baro"]
        question = self.request("/questions/" + item["slug"])[1].decode()
        self.assertNotIn(test_text, question)
        self.assertIn(test_text, structured(question)["name"])
        entity = item["entities"][1]
        entity.update(name=test_text, aliases=[test_text], slug='a/b" <tag>')
        device = self.request("/devices/" + entity["id"])[1].decode()
        self.assertNotIn(test_text, device)
        self.assertIn(escape(test_text), first(device))
        self.assertIn("https://www.genrank.com/ko-kr/e/a%2Fb%22%20%3Ctag%3E", first(device))
        self.assertIn(test_text, structured(device)["description"])


class CacheTests(IsolatedStore):
    def test_reject_private_content_from_cache_and_sync_before_render(self):
        data = next_snapshot()
        data["cases"]["baro"]["question"] = TOKEN
        self.path.write_text(json.dumps({"checked": server.iso(), "snapshot": data}), encoding="utf-8")
        restored = server.Store(TOKEN, self.path)
        self.assertIs(restored.latest, server.DEMO)
        self.refresh.return_value = data
        with self.assertRaises(server.DataError):
            restored.sync()
        self.assertIs(restored.latest, server.DEMO)
        self.assertNotIn(TOKEN, server.render(restored, "/", "http://localhost:8765"))
    def test_same_window_legacy_cache_adds_lens_data_only_in_memory(self):
        old = deepcopy(server.DEMO)
        del old["cases"]["alcon"]
        old["cases"]["hfs"]["question"] = "기존에 저장한 질문"
        record = {"checked": server.iso(), "snapshot": old}
        self.path.write_text(json.dumps(record), encoding="utf-8")
        original = self.path.read_bytes()
        restored = server.Store("", self.path)
        self.assertEqual(restored.note, "")
        self.assertEqual(restored.latest["cases"]["hfs"], old["cases"]["hfs"])
        self.assertEqual(restored.latest["cases"]["alcon"], server.DEMO["cases"]["alcon"])
        self.assertIsNot(restored.latest["cases"]["alcon"], server.DEMO["cases"]["alcon"])
        self.assertEqual(self.path.read_bytes(), original)

    def test_legacy_cache_cannot_combine_weeks_from_different_windows(self):
        old = next_snapshot()
        del old["cases"]["alcon"]
        self.path.write_text(json.dumps({"checked": server.iso(), "snapshot": old}), encoding="utf-8")
        original = self.path.read_bytes()
        restored = server.Store("", self.path)
        self.assertTrue(restored.note)
        self.assertIs(restored.latest, server.DEMO)
        self.assertEqual(self.path.read_bytes(), original)

    def test_auto_check_keeps_the_same_snapshot_when_unchanged(self):
        self.store.checked = "2026-01-01T00:00:00+00:00"
        self.refresh.return_value = self.store.latest
        now = datetime.fromisoformat(self.store.checked).timestamp()
        with patch.object(server.time, "time", return_value=now + 3600):
            self.store.auto()
            self.refresh.assert_not_called()
        with patch.object(server.time, "time", return_value=now + 24 * 3600):
            self.store.auto()
            self.store.auto()
        self.refresh.assert_called_once()
        self.assertIs(self.store.latest, server.DEMO)
        self.assertEqual(server.Store("", self.path).checked, self.store.checked)

    def test_failed_update_preserves_previous_snapshot_and_cooldown(self):
        newer = next_snapshot()
        self.refresh.return_value = newer
        self.assertTrue(self.store.sync())
        saved = self.path.read_bytes()
        self.assertNotIn(TOKEN.encode(), saved)
        checked = self.store.checked
        self.store.retry = 0
        self.refresh.side_effect = server.DataError("일시적인 오류", retry_after=120)
        with self.assertRaises(server.DataError):
            self.store.sync()
        self.assertIs(self.store.latest, newer)
        self.assertEqual(self.store.checked, checked)
        self.assertEqual(self.path.read_bytes(), saved)
        self.assertFalse(self.store.lock.locked())
        self.assertEqual(server.Store("", self.path).latest, newer)
        with self.assertRaises(server.DataError) as err:
            self.store.sync()
        self.assertGreater(err.exception.retry_after, 60)
        self.assertEqual(self.refresh.call_count, 2)

    def test_older_data_and_failed_disk_write_cannot_replace_cache(self):
        fresh = next_snapshot()
        self.refresh.return_value = fresh
        self.store.sync()
        original = self.path.read_bytes()
        self.store.retry = 0
        self.refresh.return_value = server.DEMO
        with self.assertRaises(server.DataError):
            self.store.sync()
        self.assertIs(self.store.latest, fresh)
        self.store.retry = 0
        self.refresh.return_value = deepcopy(fresh)
        with patch.object(Path, "replace", side_effect=PermissionError), self.assertRaises(server.DataError):
            self.store.sync()
        self.assertIs(self.store.latest, fresh)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertFalse(self.store.lock.locked())

    def test_truncated_cache_falls_back_to_demo(self):
        self.path.write_text('{"checked":', encoding="utf-8")
        restored = server.Store("", self.path)
        self.assertIs(restored.latest, server.DEMO)
        self.assertTrue(restored.note)

    def test_invalid_timestamp_or_snapshot_restores_entire_demo(self):
        for issue in ("timestamp", "no-timezone", "bad-week", "unknown-id", "duplicate",
                      "missing-field", "missing-week", "empty-devices", "unexpected-field"):
            with self.subTest(issue=issue):
                data = next_snapshot()
                record = {"checked": server.iso(), "snapshot": data}
                case = data["cases"]["baro"]
                rows = case["responses"]
                if issue == "timestamp":
                    record["checked"] = "broken"
                elif issue == "no-timezone":
                    data["fetchedAt"] = "2026-12-21T00:00:00"
                elif issue == "bad-week":
                    data["weeks"][-1] = "2026-13-99"
                elif issue == "unknown-id":
                    rows[0]["ids"] = ["unknown"]
                elif issue == "duplicate":
                    rows.append(rows[0])
                elif issue == "missing-field":
                    del rows[0]["status"]
                elif issue == "missing-week":
                    case["responses"] = [r for r in rows if r["week"] != data["weeks"][0]]
                elif issue == "empty-devices":
                    case["entities"] = []
                else:
                    rows[0]["response_text"] = "should not reach the browser"
                self.path.write_text(json.dumps(record), encoding="utf-8")
                restored = server.Store(TOKEN, self.path)
                self.assertIs(restored.latest, server.DEMO)
                self.assertEqual(restored.checked, server.DEMO["fetchedAt"])
                self.assertIsInstance(restored.stale(), bool)
                self.assertTrue(restored.note)

    def test_concurrent_sync_does_not_start_second_request(self):
        with self.store.lock, self.assertRaises(server.DataError):
            self.store.sync()
        self.refresh.assert_not_called()
