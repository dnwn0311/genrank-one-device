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
        self.assertEqual(set(urls), {self.origin + path for path in server.pages(server.DEMO)
                                     if path not in ("/history", "/search")})
        images = set()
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
                data = schema(html)
                self.assertEqual(data["url"], url)
                self.assertEqual(data["temporalCoverage"], "2026-11-29/2026-12-20")
                self.assertIn(f'property="og:title" content="{escape(data["name"])}"', html)
                self.assertIn(f'property="og:description" content="{escape(data["description"])}"', html)
                self.assertIn(f'property="og:image" content="{data["image"]}"', html)
                images.add(data["image"].removeprefix(self.origin))
                if path == "/":
                    continue
                trail = data["breadcrumb"]["itemListElement"]
                self.assertEqual(trail[0]["item"], self.origin + "/")
                self.assertEqual(trail[-1]["item"], url)
                self.assertIn('aria-current="page">' + escape(trail[-1]["name"]), html)
                for i, item in enumerate(trail, 1):
                    self.assertIn(item["item"], urls)
                    self.assertEqual(item["position"], i)
                    if item != trail[-1]:
                        self.assertIn(f'href="{item["item"].removeprefix(self.origin)}"', html)
        self.assertEqual(len(images), 5)
        for path in images:
            headers, image = self.request(path)
            self.assertEqual(headers.get_content_type(), "image/png")
            self.assertEqual(unpack(">II", image[16:24]), (1200, 630))
        headers, data = self.request("/history?view=PRIVATE_QUERY")
        self.assertIn("noindex", headers["X-Robots-Tag"])
        self.assertNotIn(b"PRIVATE_QUERY", data)
        self.assertNotIn("temporalCoverage", schema(data.decode()))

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
            for extension, mime in (("js", "text/javascript"), ("mjs", "text/javascript"), ("css", "text/css")):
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
