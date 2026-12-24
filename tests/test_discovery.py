"""Exercise candidate screening and four-week evidence entirely in a temporary cache."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import discovery
from data_service import DataError
from pair_evidence import MissingEvidence


KEY = "OFFLINE_TEST_SENTINEL"
WEEKS = ["2026-11-29", "2026-12-06", "2026-12-13", "2026-12-20"]
THERMO = "test-thermometer"
SECOND = "test-second"
NAMES = {
    "left": "휴비딕 비접촉 체온계 HFS-1000",
    "right": "HFS1000",
    "another": "휴비딕 FS-300",
    "elsewhere": "HFS-1000",
    "zero": "휴비딕 HFS-1000",
}


class DiscoveryTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "catalog"
        self.service = discovery.Discovery(KEY, self.folder)
        self.weeks = list(WEEKS)
        self.outage = None
        self.hits = []
        self.links = [["left"], ["right", "another"], [], ["right", "left", "right"]]
        self.api = self.enterContext(patch.object(discovery, "_get", side_effect=self.fetch))

    def row(self, slug, week):
        i = self.weeks.index(week)
        first = slug == THERMO
        candidates = ["left", "right", "another", "zero"] if first else ["another", "elsewhere"]
        links = self.links[i] if first else ["another", "elsewhere"]
        return {
            "question": {"slug": slug, "text": f"{slug} 질문", "region_id": None, "status": "active"},
            "week_start": week, "methodology_version": f"7.{i}",
            "entities": [dict(id=eid, name=NAMES[eid], slug="device-" + eid) for eid in candidates],
            "cells_4w": {
                "from_week": self.weeks[0], "to_week": self.weeks[-1],
                "cells": [dict(model_id="m", entity_id=eid, mentions=0 if eid == "zero" else 3)
                          for eid in candidates],
            },
            "responses": [
                dict(week_start=week, model_id="m", status="ok",
                     entities=[{"id": eid} for eid in links],
                     response_text="PRIVATE_ANSWER", citations=[{"title": "PRIVATE_CITATION"}]),
                dict(week_start=week, model_id="n", status="failed", entities=[]),
            ],
        }

    def fetch(self, key, path, **params):
        self.assertEqual(key, KEY)
        if self.outage:
            raise self.outage
        if path.startswith("categories/"):
            category = path.split("/")[1]
            self.assertIn(category, discovery.CATEGORIES)
            self.assertEqual(params, {"limit": 200})
            # Duplicates across categories, a retired question and a regional one.
            questions = [
                dict(slug=THERMO, status="active"), dict(slug="retired", status="retired"),
                dict(slug="local", status="active", region_id="region"),
            ]
            if category == "products-health-monitors":
                questions.extend([dict(slug=SECOND, status="active"), dict(slug="stale", status="active")])
            return dict(category={"key": category}, questions=questions)
        if path == "questions/results":
            slugs = params["slugs"].split(",")
            self.assertEqual(set(slugs), {THERMO, SECOND, "stale"})
            self.assertEqual(len(slugs), 3)
            rows = [self.row(slug, self.weeks[-1]) for slug in slugs]
            for row in rows:
                if row["question"]["slug"] == "stale":
                    row["cells_4w"]["from_week"] = "2026-10-25"
            return {"results": rows}
        if path == "entities/search":
            self.assertEqual(params["limit"], 20)
            return {"entities": self.hits}
        if path in (f"questions/{THERMO}/results", f"questions/{SECOND}/results"):
            return self.row(path.split("/")[1], params["week"])
        self.fail(f"Unexpected API route: {path}")

    def test_search_screens_by_same_question_window_and_positive_mentions(self):
        result = self.service.search("", self.weeks)
        self.assertEqual(set(result["questions"]), {THERMO, SECOND})
        self.assertEqual(result["size"], 4)
        by_id = {item["id"]: item for item in result["entities"]}
        self.assertEqual(set(by_id), {"left", "right", "another", "elsewhere"})
        self.assertEqual(set(by_id["another"]["questions"]), {THERMO, SECOND})
        self.assertTrue(result["warning"])
        pair, = result["pairs"]
        self.assertEqual((pair["slug"], pair["ids"], pair["level"]),
                         (THERMO, ["left", "right"], "strong"))
        self.assertEqual(self.api.call_count, len(discovery.CATEGORIES) + 1)
        self.assertEqual(self.service.search("", self.weeks)["pairs"], [pair])
        self.assertEqual(self.api.call_count, len(discovery.CATEGORIES) + 1)

    def test_search_alias_direct_and_related_results(self):
        self.hits = [
            dict(id="left", aliases=["별칭 하나"], match={"kind": "alias"}),
            dict(id="another", aliases=[], match={"kind": "semantic"}),
            dict(id="outside", aliases=[], match={"kind": "exact"}),
        ]
        result = self.service.search("별칭 하나", self.weeks)
        self.assertEqual({e["id"]: e["direct"] for e in result["entities"]},
                         {"left": True, "right": False})
        count = self.api.call_count
        self.service.search("별칭 하나", self.weeks)
        self.assertEqual(self.api.call_count, count)
        self.hits = []
        normalized = self.service.search("ＨＦＳ－１０００", self.weeks)
        self.assertEqual({e["id"] for e in normalized["entities"] if e["direct"]},
                         {"left", "right", "elsewhere"})
        self.assertEqual(self.service.search("없는기기", self.weeks)["pairs"], [])

    def test_search_reference_and_isolation(self):
        self.service.reference_ids = {THERMO:"right"}
        self.hits = [dict(id="left", aliases=["특정 별칭"], match={"kind":"alias"})]
        result = self.service.search("특정 별칭", self.weeks)
        self.assertEqual(result["pairs"][0]["ids"], ["right", "left"])
        default = self.service.search("", self.weeks)
        self.assertFalse(any(e["aliases"] for e in default["entities"]))

    def test_compare_deduplicates_links_and_reuses_latest_and_disk_cache(self):
        pair = self.service.search("", self.weeks)["pairs"][0]["pair"]
        self.api.reset_mock()
        result = self.service.compare(pair, self.weeks)
        self.assertEqual(self.api.call_count, 3)
        self.assertEqual([c.kwargs["week"] for c in self.api.call_args_list], self.weeks[:-1])
        self.assertEqual(result["weeks"], self.weeks)
        self.assertEqual(result["category"], "products-health-monitors")
        rows = result["item"]["responses"]
        self.assertEqual(len(rows), 8)
        self.assertEqual([r["ids"] for r in rows if r["status"] == "ok"],
                         [["left"], ["right"], [], ["left", "right"]])
        self.assertTrue(all(not r["ids"] for r in rows if r["status"] == "failed"))
        self.assertEqual(self.service.compare(pair, self.weeks), result)
        self.assertEqual(self.api.call_count, 3)
        for file in self.folder.glob("*.json"):
            text = file.read_text(encoding="utf-8")
            self.assertNotIn(KEY, text)
            self.assertNotIn("PRIVATE_ANSWER", text)
            self.assertNotIn("PRIVATE_CITATION", text)
        self.api.reset_mock()
        offline = discovery.Discovery("", self.folder)
        cached = offline.search("HFS1000", self.weeks)
        self.assertTrue(cached["warning"])
        self.assertEqual(cached["pairs"][0]["pair"], pair)
        self.assertEqual(offline.compare(pair, self.weeks), result)
        self.api.assert_not_called()

    def test_manual_requires_both_ids_in_one_question_and_preserves_selection(self):
        self.service.search("", self.weeks)
        self.api.reset_mock()
        for ids, slug in ((["left", "left"], THERMO), (["left", "elsewhere"], THERMO),
                          (["left", "right"], SECOND), (["left"], THERMO),
                          (["left", "right"], "unknown"), (["left", "zero"], THERMO)):
            with self.subTest(ids=ids, slug=slug), self.assertRaises(DataError):
                self.service.manual(ids, slug, self.weeks)
        self.api.assert_not_called()
        manual = self.service.manual(["another", "left"], THERMO, self.weeks)
        self.assertEqual(manual["level"], "manual")
        self.assertEqual([e["id"] for e in manual["item"]["entities"]], ["another", "left"])
        reversed_pair = self.service.manual(["right", "left"], THERMO, self.weeks)
        self.assertEqual(reversed_pair["level"], "strong")
        self.assertIn(["right", "left"], [r["ids"] for r in reversed_pair["item"]["responses"]])
        self.assertEqual(self.api.call_count, 3)

    def test_catalog_hit_without_four_week_links_is_not_a_comparison(self):
        self.links = [["left"], [], ["left"], []]
        pair = self.service.search("", self.weeks)["pairs"][0]["pair"]
        with self.assertRaises(MissingEvidence) as err:
            self.service.compare(pair, self.weeks)
        self.assertEqual(err.exception.missing_ids, ("right",))
        with self.assertRaises(MissingEvidence):
            self.service.manual(["right", "left"], THERMO, self.weeks)

    def test_new_window_invalidates_search_tokens_rows_and_query_cache(self):
        old = self.service.search("HFS", self.weeks)["pairs"][0]["pair"]
        self.service.compare(old, self.weeks)
        self.weeks = self.weeks[1:] + ["2026-12-27"]
        self.api.reset_mock()
        with self.assertRaises(DataError):
            self.service.compare(old, self.weeks)
        self.api.assert_not_called()
        new = self.service.search("HFS", self.weeks)["pairs"][0]["pair"]
        self.assertNotEqual(new, old)
        rows = self.service.compare(new, self.weeks)["item"]["responses"]
        self.assertEqual({r["week"] for r in rows}, set(self.weeks))
        self.assertEqual(self.api.call_count, len(discovery.CATEGORIES) + 1 + 1 + 3)

    def test_invalid_input_concurrent_request_and_no_key(self):
        for query in (None, "x", "x"*101, "ab\ncd"):
            with self.subTest(query=query), self.assertRaises(DataError):
                self.service.search(query, self.weeks)
        with self.service.lock, self.assertRaises(DataError):
            self.service.search("", self.weeks)
        with self.assertRaises(DataError):
            discovery.Discovery("", self.folder).search("", self.weeks)
        with self.assertRaises(DataError):
            self.service.compare("missing", self.weeks)
        self.api.assert_not_called()

    def test_rate_limit_and_local_search_fallback(self):
        self.service.search("", self.weeks)
        self.api.reset_mock()
        self.outage = DataError("한도 초과", retry_after=90)
        with patch.object(discovery.time, "monotonic", return_value=100):
            result = self.service.search("HFS", self.weeks)
            self.assertTrue(result["warning"])
            self.assertTrue(result["pairs"])
            with self.assertRaises(DataError) as err:
                self.service.compare(result["pairs"][0]["pair"], self.weeks)
            self.assertGreaterEqual(err.exception.retry_after, 90)
            self.api.assert_called_once()
        self.outage = None
        with patch.object(discovery.time, "monotonic", return_value=191):
            self.assertEqual(self.service.compare(result["pairs"][0]["pair"], self.weeks)["weeks"], self.weeks)

    def test_corrupt_cache_files_are_replaced(self):
        self.folder.mkdir()
        catalog = self.folder / "catalog.json"
        catalog.write_text("{", encoding="utf-8")
        pair = self.service.search("", self.weeks)["pairs"][0]["pair"]
        self.assertEqual(json.loads(catalog.read_text(encoding="utf-8"))["weeks"], self.weeks)
        bad_week = self.folder / f"week-{THERMO}-{self.weeks[0]}.json"
        bad_week.write_text(json.dumps({"schema": 1, "weeks": self.weeks,
                                        "data": self.row(SECOND, self.weeks[0])}), encoding="utf-8")
        self.service.compare(pair, self.weeks)
        self.assertEqual(json.loads(bad_week.read_text(encoding="utf-8"))["data"]["question"]["slug"], THERMO)

    def test_invalid_latest_in_catalog_forces_rebuild(self):
        self.service.search("", self.weeks)
        catalog = self.folder / "catalog.json"
        record = json.loads(catalog.read_text(encoding="utf-8"))
        latest = record["data"]["latest"][THERMO]
        latest["responses"][0]["entities"] = None
        catalog.write_text(json.dumps(record), encoding="utf-8")
        self.api.reset_mock()
        reopened = discovery.Discovery(KEY, self.folder)
        result = reopened.search("", self.weeks)
        self.assertTrue(result["pairs"])
        self.assertEqual(self.api.call_count, len(discovery.CATEGORIES) + 1)
        fresh = json.loads(catalog.read_text(encoding="utf-8"))["data"]["latest"][THERMO]
        self.assertTrue(fresh["responses"][0]["entities"])

    def test_bad_historical_rows_are_fetched_again(self):
        pair = self.service.search("", self.weeks)["pairs"][0]["pair"]
        self.service.compare(pair, self.weeks)
        week = self.weeks[0]
        path = self.folder / f"week-{THERMO}-{week}.json"
        good = path.read_text(encoding="utf-8")
        for defect in ("missing", "null", "duplicate", "mixed-week", "unknown-status"):
            with self.subTest(defect=defect):
                record = json.loads(good)
                rows = record["data"]["responses"]
                if defect == "missing":
                    del rows[0]["entities"]
                elif defect == "null":
                    rows[0]["entities"] = None
                elif defect == "duplicate":
                    rows.append(rows[0])
                elif defect == "mixed-week":
                    rows[0]["week_start"] = self.weeks[1]
                else:
                    rows[0]["status"] = "pending"
                path.write_text(json.dumps(record), encoding="utf-8")
                self.api.reset_mock()
                reopened = discovery.Discovery(KEY, self.folder)
                reopened.search("", self.weeks)
                item = reopened.compare(pair, self.weeks)["item"]
                self.api.assert_called_once_with(KEY, f"questions/{THERMO}/results", week=week)
                self.assertEqual(item["responses"][0]["ids"], ["left"])

    def test_invalid_fresh_response_is_not_cached_as_a_negative(self):
        pair = self.service.search("", self.weeks)["pairs"][0]["pair"]
        week = self.weeks[0]
        invalid = self.row(THERMO, week)
        del invalid["responses"][0]["entities"]
        self.api.side_effect = None
        self.api.return_value = invalid
        with self.assertRaises(DataError):
            self.service.compare(pair, self.weeks)
        self.assertFalse((self.folder / f"week-{THERMO}-{week}.json").exists())
        self.api.reset_mock()
        self.api.side_effect = self.fetch
        item = self.service.compare(pair, self.weeks)["item"]
        self.assertEqual(self.api.call_count, 3)
        self.assertEqual(item["responses"][0]["ids"], ["left"])

    def test_read_only_install_and_safe_failure_recovery(self):
        self.outage = OSError("private transport details")
        with self.assertRaises(DataError) as err:
            self.service.search("", self.weeks)
        self.assertNotIn("private transport details", str(err.exception))
        self.outage = None
        with patch.object(Path, "replace", side_effect=PermissionError):
            pair = self.service.search("", self.weeks)["pairs"][0]["pair"]
            result = self.service.compare(pair, self.weeks)
        self.api.reset_mock()
        self.assertEqual(self.service.compare(pair, self.weeks), result)
        self.api.assert_not_called()
