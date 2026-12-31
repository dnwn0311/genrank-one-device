"""Offline tests. Every refresh goes through a fake HTTPS connection."""

from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import data_service as service
import genrank_api


def snapshot():
    return json.loads((ROOT / "data" / "demo.json").read_text(encoding="utf-8"))


def weekly(case, week):
    registry = {entry["id"]: entry for entry in case["entities"]}
    rows = [row for row in case["responses"] if row["week"] == week]
    return {
        "question": {"slug": case["slug"], "text": case["question"]},
        "week_start": week,
        "methodology_version": rows[0]["version"],
        "entities": list(registry.values()),
        "responses": [
            dict(week_start=week, model_id=row["model"], status=row["status"],
                 entities=[registry[eid] for eid in row["ids"]],
                 response_text="PRIVATE_CONTENT", citations=[{"title": "PRIVATE_CONTENT"}])
            for row in rows
        ],
        "cells_4w": {"cells": [{"mentions": 999}]},
    }


class FakeResponse:
    def __init__(self, payload, status=200, headers=None):
        self.status = status
        self.headers = headers or {}
        self.body = json.dumps(payload).encode()

    def read(self, limit):
        return self.body[:limit]

    def getheader(self, name, default=None):
        return self.headers.get(name, default)


class DataTests(unittest.TestCase):
    def setUp(self):
        self.data = snapshot()
        self.key = "grk_" + "dummy_for_offline_tests"
        fake = patch.object(genrank_api, "HTTPSConnection")
        self.addCleanup(fake.stop)
        self.conn = fake.start()
        self.http = self.conn.return_value
        self.runs = [dict(week_start=week, language="ko", scope="national", status="completed")
                     for week in reversed(self.data["weeks"])]
        self.runs += [
            dict(week_start="2026-12-27", language="ko", scope="national", status="running"),
            dict(week_start="2026-12-27", language="ko", scope="regional", status="completed"),
            dict(week_start="2026-12-27", language="en", scope="national", status="completed"),
        ]

    def prepare(self, edit=None, weeks=None):
        batches = [FakeResponse({"runs": self.runs})]
        for case in self.data["cases"].values():
            for week in weeks or self.data["weeks"]:
                if week in self.data["weeks"]:
                    result = weekly(case, week)
                else:
                    result = weekly(case, self.data["weeks"][-1])
                    result["week_start"] = week
                    for row in result["responses"]:
                        row["week_start"] = week
                if edit:
                    edit(result)
                batches.append(FakeResponse(result))
        self.http.getresponse.side_effect = batches

    def test_snapshot_counts_and_overlap(self):
        self.assertTrue(datetime.fromisoformat(self.data["fetchedAt"]).tzinfo)
        self.assertEqual(self.data["weeks"], ["2026-11-29", "2026-12-06", "2026-12-13", "2026-12-20"])
        for case, counts, union in (("baro", [9, 5], 14), ("hfs", [2, 1, 1], 3), ("alcon", [1, 1], 2)):
            sample = self.data["cases"][case]
            rows = sample["responses"]
            self.assertEqual(len(rows), 26)
            self.assertEqual(len({(r["week"], r["model"]) for r in rows}), 26)
            self.assertEqual([sum(e["id"] in r["ids"] for r in rows)
                              for e in sample["entities"]], counts)
            self.assertEqual(sum(bool(r["ids"]) for r in rows), union)
            self.assertTrue(all(r["status"] == "ok" for r in rows))
        hfs = self.data["cases"]["hfs"]
        self.assertEqual([(r["week"], r["model"]) for r in hfs["responses"] if len(r["ids"]) > 1],
                         [("2026-12-20", "serpapi/google-ai-overview")])

    def test_alcon_baseline_and_unique_answers(self):
        case = self.data["cases"]["alcon"]
        self.assertEqual(case["slug"], "health-contacts-best-general-2")
        self.assertEqual([e["name"] for e in case["entities"]], ["알콘 TOTAL 30", "Alcon Total30"])
        self.assertEqual([(r["week"], r["model"], r["ids"]) for r in case["responses"] if r["ids"]], [
            ("2026-12-06", "anthropic/claude-haiku-5.5", ["5b20dae2-53ac-46a5-9009-87215c83c816"]),
            ("2026-12-20", "anthropic/claude-haiku-5.5", ["8594aef2-2f64-4191-bb30-95e90197dd76"]),
        ])

    def test_skips_unchanged_after_one_run_check(self):
        self.prepare()
        self.assertIs(service.refresh(self.key, self.data), self.data)
        self.http.request.assert_called_once()
        self.assertEqual(self.http.request.call_args.args[1], "/api/v2/runs?language=ko&scope=national&weeks=26")

    def test_force_round_trip_only_selected_fields_and_thirteen_calls(self):
        self.prepare()
        actual = service.refresh(self.key, self.data, force=True)
        self.assertEqual(actual["cases"], self.data["cases"])
        self.assertEqual(actual["weeks"], self.data["weeks"])
        self.assertEqual(self.conn.call_count, 13)
        self.assertEqual(self.http.close.call_count, 13)
        self.assertEqual([call.args[1] for call in self.http.request.call_args_list[-4:]], [
            "/api/v2/questions/health-contacts-best-general-2/results?language=ko&week=" + week
            for week in self.data["weeks"]
        ])
        for call in self.conn.call_args_list:
            self.assertEqual(call.args, ("www.genrank.com",))
        for call in self.http.request.call_args_list:
            self.assertEqual(call.args[0], "GET")
            self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer " + self.key)
            self.assertNotIn(self.key, call.args[1])
            self.assertEqual(parse_qs(urlsplit(call.args[1]).query)["language"], ["ko"])
        self.assertNotIn("PRIVATE_CONTENT", json.dumps(actual))
        self.assertNotIn(self.key, json.dumps(actual))

    def test_rolling_window_new_candidate_and_missing_answers(self):
        self.runs[4]["status"] = "completed"
        new_weeks = self.data["weeks"][1:] + ["2026-12-27"]

        def change(result):
            if result["week_start"] == new_weeks[-1]:
                records = result["responses"]
                records[0]["status"] = "empty"
                records[1]["status"] = "failed"
                candidate = dict(id="new", name="Barozen Fit", slug="barozen-fit")
                records[2]["entities"] = [candidate, candidate, dict(id="suffix", name="바로잰 Fit Pro")]

        self.prepare(change, weeks=new_weeks)
        result = service.refresh(self.key, self.data)
        self.assertEqual(result["weeks"], new_weeks)
        baro = result["cases"]["baro"]
        self.assertEqual(baro["entities"][:-1], self.data["cases"]["baro"]["entities"])
        self.assertEqual(baro["entities"][-1]["id"], "new")
        self.assertEqual(len(result["cases"]["hfs"]["entities"]), 3)
        self.assertIn(["new"], [row["ids"] for row in baro["responses"]])
        self.assertEqual([r["ids"] for r in baro["responses"] if r["status"] != "ok"], [[], []])
        self.assertEqual(snapshot(), self.data)

    def test_alcon_missing_mentions_and_new_variants(self):
        def change(result):
            if result["question"]["slug"] != "health-contacts-best-general-2":
                return
            for row in result["responses"]:
                row["entities"] = [{"id": "unrelated"}]
            if result["week_start"] == "2026-12-20":
                result["responses"][0]["entities"] = [
                    {"id": "new", "name": "Alcon TOTAL 30", "slug": "new-total30"},
                    {"id": "other", "name": "알콘 TOTAL 30 난시용", "slug": "astigmatism"},
                ]

        self.prepare(change)
        result = service.refresh(self.key, self.data, force=True)["cases"]["alcon"]
        self.assertEqual(result["entities"], self.data["cases"]["alcon"]["entities"])
        self.assertFalse(any(r["ids"] for r in result["responses"]))
        self.assertEqual(len(result["responses"]), 26)

    def test_alcon_week_unavailable_preserves_original_data(self):
        def remove(result):
            if result["question"]["slug"] == "health-contacts-best-general-2":
                result["responses"] = []

        self.prepare(remove)
        with self.assertRaises(service.DataError):
            service.refresh(self.key, self.data, force=True)
        self.assertEqual(snapshot(), self.data)

    def test_rejects_mixed_weeks_and_duplicate_services_without_mutating(self):
        for kind in ("stale", "duplicate", "wrong-question", "unknown", "empty"):
            def corrupt(result):
                rows = result["responses"]
                if kind == "stale":
                    rows[0]["week_start"] = "2020-01-05"
                if kind == "duplicate":
                    rows.append(deepcopy(rows[0]))
                if kind == "wrong-question":
                    result["question"]["slug"] = "other"
                if kind == "unknown":
                    rows[0]["status"] = "broken"
                if kind == "empty":
                    rows.clear()
            with self.subTest(kind=kind), self.assertRaises(service.DataError):
                self.prepare(corrupt)
                service.refresh(self.key, self.data, force=True)
        self.assertEqual(snapshot(), self.data)

    def test_api_errors_are_safe_and_never_follow_redirects_or_retry(self):
        for status in (301, 401, 403, 429, 503, 200, None):
            self.http.reset_mock(side_effect=True)
            if status is None:
                self.http.request.side_effect = TimeoutError(self.key)
            else:
                self.http.getresponse.return_value = FakeResponse({"error": self.key}, status, {
                    "Location": "https://example.org", "X-GenRank-Stale": "stale", "Retry-After": "47",
                })
            with self.subTest(status=status), self.assertRaises(service.DataError) as err:
                service.refresh(self.key, self.data)
            self.http.request.assert_called_once()
            self.http.close.assert_called_once()
            self.assertNotIn(self.key, str(err.exception))
            self.assertEqual(err.exception.retry_after, 47 if status in (429, 503) else None)

    def test_no_request_with_invalid_key(self):
        with self.assertRaises(service.DataError):
            service.refresh(self.key + "\r\nInjected", self.data)
        self.conn.assert_not_called()

    def test_conservative_new_name_matching(self):
        for label in ("바로잰 핏 (Fit)", "Barozen Fit", "바로잰FIT"):
            self.assertTrue(service._matches("baro", label))
        for label in ("바로잰 Fit+", "바로잰 핏 프로", "비슷한 바로잰 Fit"):
            self.assertFalse(service._matches("baro", label))
        for label in ("휴비딕 (HuBDIC) 비접촉 체온계 (HFS-1000)", "HFS‑1000"):
            self.assertTrue(service._matches("hfs", label))
        for label in ("HFS-1000B", "HFS-1000 Plus", "기타 HFS-1000", "HFS-10001"):
            self.assertFalse(service._matches("hfs", label))
        for label in ("알콘 TOTAL 30", "Alcon Total30", "알콘 토탈30", "알콘 (Alcon) Total-30",
                      "알콘 TOTAL 30 난시용", "Alcon Total30 Multifocal", "알콘 토탈30 다초점용",
                      "알콘 데일리스 토탈원 30P", "Alcon TOTAL300", "다른 브랜드 Total 30", "HFS-1000"):
            self.assertFalse(service._matches("alcon", label))
