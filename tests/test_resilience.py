"""Offline fault injection. All files are synthetic and belong to a temporary directory."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Barrier, Event
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data_service as service
import genrank_api
import discovery


WEEKS = ["2026-11-29", "2026-12-06", "2026-12-13", "2026-12-20"]
KEY = "grk_mock_only"
SLUG = service._SLUGS["hfs"]


def weekly(week):
    return {
        "question": {"slug": SLUG, "text": "체온계 질문"},
        "week_start": week, "methodology_version": "7",
        "responses": [
            dict(week_start=week, model_id=model, status="ok", entities=[{"id": model}])
            for model in ("left", "right")
        ],
    }


def catalog():
    return {
        "entities": {
            eid: dict(id=eid, name=name, slug=eid, aliases=[])
            for eid, name in (("left", "휴비딕 HFS-1000"), ("right", "HFS1000"))
        },
        "questions": {SLUG: dict(text="체온계 질문", category="products-health-monitors",
                                 ids=["left", "right"])},
        "latest": {SLUG: weekly(WEEKS[-1])},
        "partial": 0, "fetchedAt": "2026-12-21T00:00:00+00:00",
    }


class RefreshResilienceTests(TestCase):
    def setUp(self):
        connection = self.enterContext(patch.object(genrank_api, "HTTPSConnection"))
        self.conn = connection.return_value

    def test_short_even_if_parseable_or_ambiguous_http_body_fails_closed(self):
        previous = {"weeks": WEEKS}
        response = self.conn.getresponse.return_value
        response.status = 200
        run = dict(week_start=WEEKS[-1], scope="national", status="completed")
        valid = json.dumps({"runs": [run]}).encode()
        duplicate = b'{"runs":[],' + valid[1:]
        for body, length in ((valid, len(valid) + 1), (duplicate, len(duplicate)),
                             (valid, genrank_api._MAX_BYTES + 1)):
            with self.subTest(length=length):
                response.getheader.side_effect = {"Content-Length": str(length)}.get
                response.read.return_value = body
                with self.assertRaises(service.DataError) as caught:
                    service.refresh(KEY, previous)
                self.assertNotIn(KEY, str(caught.exception))
        self.assertEqual(self.conn.close.call_count, 3)
        self.assertEqual(response.read.call_count, 2)

    def test_same_week_missing_model_all_failed_and_invalid_link_arrays(self):
        week = WEEKS[0]
        case = dict(entities=list(catalog()["entities"].values()), question="체온계 질문",
                    responses=[dict(week=week, model=m) for m in ("left", "right")])
        before = deepcopy(case)
        for defect in ("lost-model", "all-failed", "mapping", "string"):
            payload = weekly(week)
            rows = payload["responses"]
            if defect == "lost-model":
                rows.pop()
            elif defect == "all-failed":
                for row in rows:
                    row["status"] = "failed"
            else:
                rows[0]["entities"] = {} if defect == "mapping" else ""
            with self.subTest(defect=defect), patch.object(service, "_get", return_value=payload):
                with self.assertRaises((service.DataError, ValueError)):
                    service._read_case(KEY, [week], "hfs", case)
                self.assertEqual(case, before)

        # A real status is different from a missing row. A new week can also
        # legitimately have fewer measured models than an older one.
        first, second = weekly(week), weekly(WEEKS[1])
        first["responses"][0]["status"] = "failed"
        first["responses"][1]["status"] = "empty"
        second["responses"].pop()
        with patch.object(service, "_get", side_effect=[first, second]):
            result = service._read_case(KEY, WEEKS[:2], "hfs", case)
        self.assertEqual([row["ids"] for row in result["responses"]], [[], [], ["left"]])


class SearchResilienceTests(TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        self.api = self.enterContext(patch.object(discovery, "_get",
                                                  side_effect=AssertionError("unexpected API call")))
        self.search = discovery.Discovery(KEY, self.folder)

    def save(self, data):
        record = dict(schema=1, weeks=WEEKS, data=data)
        (self.folder / "catalog.json").write_text(json.dumps(record), encoding="utf-8")

    def test_inconsistent_catalog_is_rebuilt_once(self):
        for defect in ("duplicate-id", "text", "unknown-id", "timestamp", "partial", "key"):
            data = catalog()
            q = data["questions"][SLUG]
            if defect == "duplicate-id":
                q["ids"].append("left")
            elif defect == "text":
                q["text"] = "다른 질문"
            elif defect == "unknown-id":
                q["ids"].append("missing")
            elif defect == "timestamp":
                data["fetchedAt"] = "2026-12-21"
            elif defect == "partial":
                data["partial"] = "1"
            else:
                data["entities"]["left"]["name"] = KEY
            self.save(data)
            client = discovery.Discovery(KEY, self.folder)
            with self.subTest(defect=defect), patch.object(client, "_download", side_effect=catalog) as load:
                result = client.search("", WEEKS)
                self.assertEqual(len(result["pairs"]), 1)
                self.assertEqual(discovery.Discovery("", self.folder).search("", WEEKS), result)
                load.assert_called_once()

    def test_local_projection_never_returns_cached_extras_or_search_aliases(self):
        data = catalog()
        data["entities"]["left"].update(aliases=["PRIVATE_ALIAS"], response_text="PRIVATE_RAW")
        data["latest"][SLUG]["responses"][0]["citations"] = ["PRIVATE_URL"]
        self.save(data)
        result = self.search.search("", WEEKS)
        self.assertNotIn("PRIVATE", json.dumps([result, self.search.catalog]))
        self.api.assert_not_called()

    def test_malformed_optional_aliases_use_names_and_can_recover(self):
        self.save(catalog())
        valid = {"id": "left", "aliases": ["별칭"], "match": {"kind": "alias"}}
        self.api.side_effect = [
            {"entities": [valid, {"id": "right", "aliases": "깨짐"}]},
            {"entities": None}, ValueError("PRIVATE_DETAILS"), {"entities": [valid]},
        ]
        for _ in range(3):
            result = self.search.search("HFS", WEEKS)
            self.assertIn("등록명", result["warning"])
            self.assertNotIn("PRIVATE", result["warning"])
            self.assertEqual(len(result["pairs"]), 1)
            self.assertFalse(any(e["aliases"] for e in result["entities"]))
        recovered = self.search.search("HFS", WEEKS)
        self.assertFalse(recovered["warning"])
        self.assertIn(["별칭"], [e["aliases"] for e in recovered["entities"]])

    def test_failed_week_never_becomes_a_negative_measurement(self):
        self.save(catalog())
        pair = self.search.search("", WEEKS)["pairs"][0]["pair"]
        bad = weekly(WEEKS[0])
        for row in bad["responses"]:
            row["status"] = "failed"
        self.api.side_effect = [bad, *(weekly(w) for w in WEEKS[:-1])]
        with self.assertRaisesRegex(service.DataError, "모두 실패"):
            self.search.compare(pair, WEEKS)
        self.assertFalse(list(self.folder.glob("week-*.json")))
        self.assertEqual(len(self.search.compare(pair, WEEKS)["item"]["responses"]), 8)

    def test_one_failed_question_neither_hides_nor_contaminates_valid_siblings(self):
        good = weekly(WEEKS[-1])
        good["entities"] = list(catalog()["entities"].values())
        good["cells_4w"] = dict(from_week=WEEKS[0], to_week=WEEKS[-1],
                                cells=[dict(entity_id=e["id"], mentions=1) for e in good["entities"]])
        bad = deepcopy(good)
        bad["question"]["slug"] = "outage"
        bad["entities"][0]["name"] = "잘못된 이름"
        for row in bad["responses"]:
            row["status"] = "failed"
        self.api.side_effect = [
            *(dict(category={"key": key}, questions=[dict(slug=slug, status="active")
                                                      for slug in (SLUG, "outage")])
              for key in discovery.CATEGORIES),
            {"results": [good, bad]},
        ]
        result = self.search.search("", WEEKS)
        self.assertEqual(list(result["questions"]), [SLUG])
        self.assertIn("1개", result["warning"])
        self.assertEqual(len(result["pairs"]), 1)
        self.assertNotIn("잘못된 이름", json.dumps(result, ensure_ascii=False))

    def test_concurrent_search_does_not_reset_the_active_window(self):
        started, release = Event(), Event()

        def blocking_download():
            started.set()
            self.assertTrue(release.wait(5))
            return catalog()

        with patch.object(self.search, "_download", side_effect=blocking_download) as load:
            with ThreadPoolExecutor(max_workers=1) as pool:
                running = pool.submit(self.search.search, "", WEEKS)
                try:
                    self.assertTrue(started.wait(5))
                    with self.assertRaisesRegex(service.DataError, "처리 중"):
                        self.search.search("", WEEKS[1:] + ["2026-12-27"])
                finally:
                    release.set()
                self.assertEqual(running.result(5), self.search.search("", WEEKS))
                load.assert_called_once()

    def test_two_servers_stage_separately_and_clean_up_failed_replace(self):
        other = discovery.Discovery(KEY, self.folder)
        self.search.window = other.window = tuple(WEEKS)
        staged, ready = [], Barrier(2)
        replace = Path.replace

        def concurrent_replace(tmp, destination):
            staged.append(tmp)
            ready.wait(timeout=5)
            return replace(tmp, destination)

        with patch.object(Path, "replace", concurrent_replace), ThreadPoolExecutor(2) as pool:
            tasks = [pool.submit(client._write, "catalog.json", catalog())
                     for client in (self.search, other)]
            for task in tasks:
                task.result(timeout=6)
        self.assertEqual(len(set(staged)), 2)
        with patch.object(Path, "replace", side_effect=PermissionError):
            self.search._write("catalog.json", {"broken": True})
        self.assertEqual(self.search._read("catalog.json"), catalog())
        self.assertFalse(list(self.folder.glob("*.tmp")))

    def test_invalid_term_is_rejected_before_catalog_lookup(self):
        with self.assertRaises(service.DataError):
            self.search.search("---", WEEKS)
        self.api.assert_not_called()
