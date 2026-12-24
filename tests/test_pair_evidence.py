"""All responses are synthetic. No API key, network, or server required."""

from copy import deepcopy
from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import Mock, call

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from data_service import DataError
from pair_evidence import MissingEvidence, build_case


class PairTests(TestCase):
    def setUp(self):
        self.weeks = ["2026-11-29", "2026-12-06", "2026-12-13", "2026-12-20"]
        self.devices = [
            dict(id="b", name="등록명 B", slug="device-b", aliases=["이름 B"]),
            dict(id="a", name="등록명 A", slug="device-a", aliases=[]),
        ]
        self.payloads = {}
        for index, week in enumerate(self.weeks):
            links = (["a", "a", "b", "other"], ["b"], [], ["a"])[index]
            self.payloads[week] = dict(
                week_start=week,
                question=dict(slug="some-question", text=f"질문 {index}"),
                methodology_version=f"7.{index}",
                entities=self.devices,
                cells_4w=dict(cells=[dict(entity_id="a", mentions=999)]),
                responses=[
                    dict(model_id="z", week_start=week, status="ok", response_text="등록명 A",
                         entities=[dict(id=eid) for eid in links]),
                    dict(model_id="m", week_start=week, status="empty", entities=None),
                    dict(model_id="n", week_start=week, status="failed", entities=self.devices),
                ],
            )
        self.fetch = Mock(side_effect=lambda path, week: self.payloads[week])

    def build(self):
        return build_case(self.fetch, self.weeks, "some-question", self.devices)

    def test_weekly_links_only_with_stable_input_order_and_no_raw_text(self):
        before = deepcopy(self.payloads)
        case = self.build()
        self.assertEqual(self.fetch.call_args_list, [
            call("questions/some-question/results", week=w) for w in self.weeks
        ])
        self.assertEqual(set(case), {"slug", "question", "entities", "responses"})
        self.assertEqual(case["question"], "질문 3")
        self.assertEqual(case["entities"], self.devices)
        self.assertEqual(len(case["responses"]), 12)
        ok = [r for r in case["responses"] if r["status"] == "ok"]
        self.assertEqual([r["ids"] for r in ok], [["b", "a"], ["b"], [], ["a"]])
        self.assertEqual([r["week"] for r in ok], self.weeks)
        self.assertEqual([r["version"] for r in ok], ["7.0", "7.1", "7.2", "7.3"])
        for row in case["responses"]:
            self.assertEqual(set(row), {"week", "model", "ids", "status", "version"})
            if row["status"] != "ok":
                self.assertEqual(row["ids"], [])
        case["entities"][0]["aliases"].append("temporary")
        self.assertEqual(self.payloads, before)

    def test_catalog_cells_and_failed_rows_do_not_prove_a_link(self):
        for linked, missing in ((["b"], ("a",)), (["a"], ("b",)), ([], ("b", "a"))):
            for payload in self.payloads.values():
                payload["responses"][0]["entities"] = [{"id": eid} for eid in linked]
            with self.subTest(linked=linked), self.assertRaises(MissingEvidence) as exc:
                self.build()
            self.assertEqual(exc.exception.missing_ids, missing)
            self.assertIn("4주", str(exc.exception))

    def test_bad_inputs_cause_no_calls(self):
        for weeks, slug, devices in (
            (self.weeks[:3], "valid", self.devices),
            (self.weeks[:1] * 4, "valid", self.devices),
            (self.weeks[:3] + ["2026-12-21"], "valid", self.devices),
            (self.weeks, "../bad", self.devices),
            (self.weeks, "valid", self.devices[:1]),
            (self.weeks, "valid", self.devices[:1] * 2),
            (self.weeks, "valid", [self.devices[0], dict(self.devices[1], aliases="wrong")]),
        ):
            with self.subTest(slug=slug), self.assertRaises(DataError):
                build_case(self.fetch, weeks, slug, devices)
        self.fetch.assert_not_called()

    def test_invalid_weekly_shape_is_rejected_before_more_calls(self):
        first = self.weeks[0]
        valid = self.payloads[first]
        for change in (dict(week_start=self.weeks[-1]), dict(question={"slug": "other"}),
                       dict(methodology_version=None), dict(responses=[]), dict(responses={}),
                       dict(responses=valid["responses"] * 2)):
            self.payloads[first] = {**valid, **change}
            self.fetch.reset_mock()
            with self.subTest(change=list(change)), self.assertRaises(DataError):
                self.build()
            self.fetch.assert_called_once()

    def test_invalid_response_is_rejected(self):
        rows = self.payloads[self.weeks[0]]["responses"]
        valid = rows[0]
        for change in (dict(model_id=""), dict(status="waiting"), dict(entities=None),
                       dict(entities=[{}]), dict(entities=[{"id": ""}]),
                       dict(week_start=self.weeks[-1])):
            rows[0] = {**valid, **change}
            with self.subTest(change=change), self.assertRaises(DataError):
                self.build()

    def test_preserves_retry_and_hides_transport_details(self):
        self.fetch.side_effect = DataError("제한", retry_after=123)
        with self.assertRaises(DataError) as exc:
            self.build()
        self.assertEqual(exc.exception.retry_after, 123)
        self.fetch.side_effect = TimeoutError("sensitive details")
        with self.assertRaises(DataError) as exc:
            self.build()
        self.assertNotIn("sensitive details", str(exc.exception))
