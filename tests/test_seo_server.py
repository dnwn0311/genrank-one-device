"""Read the first HTTP response without running the app or contacting GenRank."""

from contextlib import closing
from copy import deepcopy
from http.client import HTTPConnection
from html import escape
import json
from pathlib import Path
import re
from struct import unpack
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from unittest.mock import patch
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server


def schema(html):
    return json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)[1])


def bootstrap(html):
    return json.loads(re.search(r'id="bootstrap">(.*?)</script>', html, re.S)[1])


class SearchExposureTests(TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.object(server, "Discovery"))
        self.enterContext(patch.object(server, "refresh", side_effect=AssertionError("offline only")))
        self.store = server.Store("", self.folder / "absent.json")
        httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.addCleanup(httpd.server_close)
        httpd.store = self.store
        self.port = httpd.server_port
        self.origin = f"http://127.0.0.1:{self.port}"
        worker = Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        worker.start()
        self.addCleanup(worker.join, 2)
        self.addCleanup(httpd.shutdown)

    def request(self, path, status=200, method="GET", headers=None, body=None):
        with closing(HTTPConnection("127.0.0.1", self.port, timeout=4)) as conn:
            conn.request(method, path, body=body, headers=headers or {})
            response = conn.getresponse()
            data = response.read()
            self.assertEqual(response.status, status, path)
            if status >= 400:
                self.assertIn("noindex", response.headers["X-Robots-Tag"])
                self.assertEqual(response.headers["Cache-Control"], "no-store")
            return response.headers, data

    def test_initial_summary_recomputes_majority_from_snapshot(self):
        path = "/questions/health-monitors-best-glucose-2"
        def initial():
            return self.request(path)[1].decode().split('<section id="first">', 1)[1]
        self.assertIn("2026-12-20 시작 주를 빼면 10/20건", initial())
        self.store.latest = deepcopy(server.DEMO)
        for row in self.store.latest["cases"]["baro"]["responses"]:
            if row["week"] == "2026-12-20":
                row["ids"] = []
        self.assertNotIn("시작 주를 빼면", initial())

    def test_canonical_and_og_agree_with_sitemap_even_with_local_alias_and_query(self):
        alias = {"Host": f"localhost:{self.port}"}
        robots = self.request("/robots.txt", headers=alias)[1].decode()
        self.assertIn("Allow: /\n", robots)
        self.assertIn("Sitemap: " + self.origin + "/sitemap.xml", robots)
        xml = ElementTree.fromstring(self.request("/sitemap.xml", headers=alias)[1])
        urls = [loc.text for loc in xml.findall(".//{*}loc")]
        self.assertEqual(len(urls), len(set(urls)))
        private = {"/history", "/search"} | {"/demo/" + code for code in server.CONTENT}
        self.assertEqual(set(urls), {self.origin + path for path in server.pages(self.store.latest)
                                     if path not in private})
        titles, images = set(), set()
        for url in urls:
            with self.subTest(url=url):
                path = url.removeprefix(self.origin)
                headers, body = self.request(path + "?view=PRIVATE_QUERY", headers=alias)
                html = body.decode()
                self.assertNotIn("PRIVATE_QUERY", html)
                self.assertNotIn("noindex", headers.get("X-Robots-Tag", ""))
                self.assertIn('name="robots" content="index, follow"', html)
                self.assertIn(f'rel="canonical" href="{url}"', html)
                self.assertIn(f'property="og:url" content="{url}"', html)
                self.assertEqual(html.count("<h1>"), 1)
                data = schema(html)
                self.assertEqual(data["url"], url)
                self.assertIn(f'property="og:title" content="{escape(data["name"])}"', html)
                self.assertIn(f'property="og:description" content="{escape(data["description"])}"', html)
                self.assertIn(f'property="og:image" content="{data["image"]}"', html)
                titles.add(data["name"])
                images.add(data["image"].removeprefix(self.origin))
        self.assertEqual(len(titles), len(urls))
        for path in images:
            headers, image = self.request(path)
            self.assertEqual(headers.get_content_type(), "image/png")
            self.assertEqual(unpack(">II", image[16:24]), (1200, 630))
        headers, data = self.request("/history?view=PRIVATE_QUERY")
        self.assertIn("noindex", headers["X-Robots-Tag"])
        self.assertNotIn(b"PRIVATE_QUERY", data)
        self.assertNotIn("temporalCoverage", schema(data.decode()))

    def test_review_explains_weekly_comparison_before_javascript(self):
        for code, meta in server.CONTENT.items():
            html = self.request("/review/" + code)[1].decode()
            data = schema(html)
            initial = html.split("<main", 1)[1].split("</main>", 1)[0]
            self.assertIn(meta["name"] + " AI 언급 주간 비교", data["name"])
            self.assertIn("GenRank.com API", data["description"])
            self.assertIn("공통 AI", initial)
            self.assertIn("GenRank.com API", initial)
            self.assertIn('href="/demo/' + code + '"', initial)
            if code == "baro":
                self.assertIn("2026-12-06 → 2026-12-13 · 공통 AI 6곳 중 언급 3곳 → 3곳 "
                              "· 새 언급 1곳 · 언급 사라짐 1곳 · 두 주 모두 언급했지만 연결 ID가 바뀐 AI 2곳", initial)
        self.assertIn('name="robots" content="noindex, follow"', self.request("/search")[1].decode())

    def test_category_lists_only_its_own_cases_and_device_pages_show_individual_model_counts(self):
        category = self.request("/categories/products-health-monitors")[1].decode()
        meta = schema(category)
        self.assertEqual(meta["@type"], "CollectionPage")
        self.assertIn("질문 2개", meta["description"])
        self.assertIn("등록명 5개", meta["description"])
        self.assertEqual([row["url"] for row in meta["mainEntity"]["itemListElement"]],
                         [self.origin + "/review/baro", self.origin + "/review/hfs"])
        item = server.DEMO["cases"]["hfs"]["entities"][0]
        path = "/devices/" + item["id"]
        html = self.request(path)[1].decode()
        about = schema(html)["about"]
        self.assertEqual(about["identifier"], item["id"])
        self.assertEqual(about["name"], item["name"])
        self.assertIn(item["aliases"][-1], about["alternateName"])
        initial = html.split("<main", 1)[1].split("</main>", 1)[0]
        self.assertIn("이 ID만 연결된 답변 1건 · 다른 ID와 함께 연결된 답변 1건", initial)
        self.assertIn("Gemini · 정상 답변 4건 중 1건", initial)
        self.assertIn("구글 AI 개요 · 정상 답변 4건 중 1건", initial)

    def test_question_id_breakdown_and_consumer_licence_list_have_distinct_canonicals(self):
        for code, case in server.DEMO["cases"].items():
            by_id, by_licence = "/questions/" + case["slug"], "/answers/" + case["slug"]
            research = self.request(by_id)[1].decode()
            self.assertIn('rel="canonical" href="' + self.origin + by_id + '"', research)
            self.assertIn("등록 ID별 답변 집계", schema(research)["name"])
            self.assertEqual(schema(research)["about"]["name"], case["question"])
            if code == "hfs":
                self.assertIn("기준 ID만 1건 · 비교 ID만 1건 · 기준과 비교 ID 모두 1건 "
                              "· 어떤 ID도 연결되지 않은 답변 23건", research.split("<main", 1)[1])
            if case["slug"] in server.PLATES["questions"]:
                consumer = self.request(by_licence)[1].decode()
                self.assertIn('rel="canonical" href="' + self.origin + by_licence + '"', consumer)
                self.assertIn("허가번호", schema(consumer)["name"])
                self.assertIn(f'href="{by_licence}"', research)

    def test_frozen_queries_keep_their_canonical_but_stay_out_of_search(self):
        case = server.DEMO["cases"]["baro"]
        for path in ("/categories/products-health-monitors", "/questions/" + case["slug"],
                     "/devices/" + case["entities"][0]["id"]):
            html = self.request(path + "?edition=demo")[1].decode()
            self.assertIn('name="robots" content="noindex, follow"', html)
            self.assertEqual(schema(html)["url"], self.origin + path)
            self.assertTrue(bootstrap(html)["frozen"])

    def test_demo_uses_the_frozen_snapshot_even_when_the_store_changes(self):
        self.store.latest = deepcopy(server.DEMO)
        self.store.checked, self.store.note = "2027-01-09T00:00:00+00:00", "LATEST_ONLY"
        self.store.key = "local"
        for case in self.store.latest["cases"].values():
            for row in case["responses"]:
                row["ids"] = []
        for code in server.CONTENT:
            for path in ("/demo/" + code, "/review/" + code + "?edition=demo"):
                with self.subTest(path=path), patch.object(self.store, "stale") as stale:
                    html = self.request(path)[1].decode()
                    boot = bootstrap(html)
                    self.assertEqual(boot["snapshot"], server.DEMO)
                    self.assertEqual(boot["code"], code)
                    self.assertTrue(boot["frozen"])
                    self.assertFalse(boot["hasKey"])
                    self.assertEqual(boot["checked"], server.DEMO["fetchedAt"])
                    self.assertNotIn("LATEST_ONLY", html)
                    self.assertIn('name="robots" content="noindex, follow"', html)
                    self.assertIn("고정 시연", schema(html)["name"])
                    self.assertIn("고정 자료", schema(html)["description"])
                    self.assertIn("고정 시연", html.split("<h1>", 1)[1].split("</h1>", 1)[0])
                    if code == "baro":
                        self.assertIn("정상 AI 답변 26건 중 기준 ID 9건, 통합 가정 14건", html.split("<main", 1)[1])
                    stale.assert_not_called()
        with patch.object(self.store, "stale", return_value=False):
            live = self.request("/review/baro")[1].decode()
            self.assertIn("기준 ID 0건, 통합 가정 0건", live.split("<main", 1)[1])
        self.request("/demo/hubdic", 404)

    def test_review_distinguishes_missing_answers_from_no_mentions_without_javascript(self):
        self.store.latest = deepcopy(server.DEMO)
        latest = self.store.latest["weeks"][-1]
        case = self.store.latest["cases"]["hfs"]
        unavailable = [r for r in case["responses"] if r["week"] == latest]
        for i, row in enumerate(unavailable):
            row.update(status="empty" if i == 0 else "failed", ids=[])
        html = self.request("/review/hfs")[1].decode().split("<main", 1)[1].split("</main>", 1)[0]
        self.assertEqual(html.count("<time "), 4)
        self.assertIn(f"{latest}</time> · 정상 답변이 없어 언급 여부를 확인할 수 없습니다.", html)
        self.assertIn(f"→ {latest} · 두 주에 모두 정상 응답한 AI가 없어 비교할 수 없습니다.", html)
        self.assertIn("집계에서 제외한 빈 답변 1건 · 실패한 답변 5건", html)
        self.assertIn("https://www.genrank.com/ko-kr/q/" + case["slug"], html)

    def test_frozen_and_head_requests_do_not_launch_background_sync(self):
        with patch.object(self.store, "stale") as stale:
            self.request("/review/baro", method="HEAD")
            entity = server.DEMO["cases"]["baro"]["entities"][0]
            html = self.request("/devices/" + entity["id"] + "?edition=demo")[1].decode()
            self.assertIn('href="/categories/products-health-monitors?edition=demo"', html)
            self.assertNotIn("?edition=", json.dumps(schema(html)))
            stale.assert_not_called()

    def test_asset_types_revalidate_without_caching_personal_pages(self):
        with patch.object(server, "HERE", self.folder):
            folder = self.folder / "static" / "ui"
            folder.mkdir(parents=True)
            for extension, mime in (("js", "text/javascript"), ("mjs", "text/javascript"), ("css", "text/css"),
                                    ("json", "application/json")):
                file = folder / ("app.min." + extension)
                file.write_bytes(b"/* v1 */")
                url = "/static/ui/" + file.name + "?version=1"
                headers, data = self.request(url)
                self.assertEqual(headers.get_content_type(), mime)
                self.assertEqual(headers["Cache-Control"], "no-cache")
                self.assertEqual(data, file.read_bytes())
                tag = headers["ETag"]
                conditional = {"If-None-Match": "W/" + tag}
                cached, body = self.request(url, 304, headers=conditional)
                self.assertEqual(cached["ETag"], tag)
                self.assertEqual(body, b"")
                file.write_bytes(b"/* v2 */")
                fresh, body = self.request(url, headers=conditional)
                self.assertNotEqual(fresh["ETag"], tag)
                self.assertEqual(body, file.read_bytes())
            headers, _ = self.request("/", headers={"If-None-Match": "*"})
            self.assertNotIn("ETag", headers)
            self.assertEqual(headers["Cache-Control"], "no-store")

    def test_invalid_targets_and_http_failures_do_not_echo_private_details(self):
        for path in ("/static/%6dark.svg", "/static/ui/../mark.svg", "/static/.private.js",
                     "/%72eview/baro", "/static/style.css.map", "/static/ui/not.js"):
            self.request(path, 404)
        self.request(self.origin + "/review/baro", 400)
        self.request("//review/baro", 400)
        _, body = self.request("/", 501, method="UNKNOWN_PRIVATE_METHOD")
        self.assertNotIn(b"UNKNOWN_PRIVATE_METHOD", body)
        with patch.object(Path, "read_bytes", side_effect=PermissionError("PRIVATE_PATH")):
            _, body = self.request("/static/mark.svg", 503)
            self.assertNotIn(b"PRIVATE_PATH", body)
        with patch.object(server, "render", side_effect=RuntimeError("PRIVATE_RENDER_DETAIL")):
            _, body = self.request("/review/baro", 500)
            self.assertNotIn(b"PRIVATE_RENDER_DETAIL", body)
            self.assertEqual(self.request("/review/baro", 500, "HEAD")[1], b"")
        self.request("/review/baro")

    def test_refresh_rejects_bodies_and_conveys_retry_after(self):
        headers = {"Origin": self.origin, "X-Local-Review": "refresh"}
        with patch.object(self.store, "sync", side_effect=server.DataError("잠시 후", retry_after=45)) as sync:
            self.request("/api/refresh", 400, "POST", headers, b"{}")
            sync.assert_not_called()
            reply, body = self.request("/api/refresh", 429, "POST", headers)
            self.assertEqual(reply["Retry-After"], "45")
            self.assertEqual(json.loads(body)["error"], "잠시 후")
