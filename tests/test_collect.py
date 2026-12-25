"""Offline tests. No request leaves the machine: the getter or the connection is fake."""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from datetime import date, datetime, timezone
from hashlib import sha256
from http.client import RemoteDisconnected
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import collect
import data_service
from data_service import DataError


KEY = "grk_" + "dummy_for_offline_tests"
CGM, OTHER = "health-monitors-best-glucose-2", "health-monitors-best-thermometer"
WEEKS = ["2026-11-29", "2026-12-06", "2026-12-13", "2026-12-20"]
LICENCES = {"checkedOn": "2026-12-24", "devices": [{
    "slug": "cgm-23-690", "licence": "제허 23-690호", "kind": "개인용 체내 연속 혈당 측정 시스템",
    "maker": "아이센스", "questions": [CGM, OTHER], "plates": [
        {"name": "케어센스 에어", "model": "CGM-ST-002", "seller": "아이센스",
         "match": ["케어센스 에어", "케어센스 Air"], "sources": []},
        {"name": "바로잰 Fit", "model": "CGM-ST-003", "seller": "한독",
         "match": ["바로잰 Fit", "바로잰 핏"], "sources": []}]}]}


def entity(name, rank, eid=None):
    return dict(id=eid or "id-" + name, slug=name.replace(" ", "-"), name=name, rank=rank, role="answer")


AIR, FIT, LIBRE = entity("케어센스 에어", 2), entity("바로잰 Fit", 3), entity("프리스타일 리브레 2", 1)


def results(slug, week):
    """The documented shape of GET /questions/{slug}/results."""
    def row(model, status, *entities):
        return dict(model_id=model, measured_at=week + "T01:00:00Z", week_start=week, route="direct",
                    search_location=None, response_text="PRIVATE_CONTENT", entities=list(entities),
                    citations=[dict(url="https://example.com/PRIVATE_CONTENT", domain="example.com",
                                    title="PRIVATE_CONTENT", type=None)], status=status)
    return {
        "question": dict(id="q", slug=slug, text="연속혈당측정기 어떤 제품이 좋아?", status="active",
                         replaced_by=None, region_id=None, intent=None, topic=None,
                         categories=["health-monitors", "second"]),
        "week_start": week, "methodology_version": "4.3",
        "models": [dict(model_id="a", name="A", provider="p", weight=1, web_search=True, collection="api")],
        "responses": [row("both", "ok", LIBRE, AIR, FIT), row("one", "ok", AIR),
                      row("empty", "empty"), row("failed", "failed")],
        "cells_4w": {"from_week": WEEKS[0], "to_week": week, "cells": [dict(mentions=999)]},
        "entities": [dict(id="x", slug="x", name="PRIVATE_CONTENT")], "meta": {},
    }


class CollectTests(unittest.TestCase):
    real_today = staticmethod(collect._today)

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.licences, self.answers = self.folder / "licences.json", self.folder / "answers.json"
        self.save(LICENCES)
        self.weeks, self.calls, self.edit = WEEKS, [], lambda payload: None
        self.get = patch.object(collect, "_get", self.fake_get)
        self.get.start()
        self.addCleanup(self.get.stop)
        self.today = date(2026, 12, 29)
        for target, name, value in ((collect, "LICENCES", self.licences),
                                    (collect, "ANSWERS", self.answers),
                                    (collect, "_today", lambda: self.today)):
            change = patch.object(target, name, value)
            change.start()
            self.addCleanup(change.stop)
        sleep = patch.object(collect.time, "sleep")
        self.sleep = sleep.start()
        self.addCleanup(sleep.stop)

    def save(self, licences):
        self.licences.write_text(json.dumps(licences, ensure_ascii=False), encoding="utf-8")

    def fake_get(self, key, path, **params):
        self.assertEqual(key, KEY)
        self.calls.append((path, params))
        if path == "runs":
            return {"meta": {}, "runs": [
                dict(id=w, week_start=w, scope="national", language="ko", status="completed")
                for w in self.weeks] + [
                dict(id="r", week_start="2027-01-03", scope="national", language="ko", status="running")]}
        payload = deepcopy(results(path.split("/")[1], params["week"]))
        self.edit(payload)
        return payload

    def run_main(self, *argv, key=KEY):
        self.calls.clear()
        self.sleep.reset_mock()
        out, err = io.StringIO(), io.StringIO()
        with patch.dict(os.environ, {"GENRANK_API_KEY": key} if key else {}), \
                redirect_stdout(out), redirect_stderr(err):
            if not key:
                os.environ.pop("GENRANK_API_KEY", None)
            code = collect.main(argv)
            self.assertNotIn("GENRANK_API_KEY", os.environ)
        self.out, self.err = out.getvalue(), err.getvalue()
        self.assertNotIn(KEY, self.out + self.err)
        self.assertNotIn("PRIVATE_CONTENT", self.out + self.err)
        return code

    def stored(self):
        return json.loads(self.answers.read_text(encoding="utf-8"))

    def assert_untouched(self, before):
        self.assertEqual(self.answers.read_bytes(), before)
        self.assertEqual({p.name for p in self.folder.iterdir()}, {"licences.json", "answers.json"})

    def one_failing(self, slug=OTHER):
        def edit(payload):
            if payload["question"]["slug"] == slug:
                raise DataError("GenRank.com에서 해당 주의 자료를 가져오지 못했습니다.")
        return edit

    def test_output_shape_two_plates_and_summary(self):
        self.assertEqual(self.run_main(), 0)
        data = self.stored()
        self.assertEqual(list(data), ["weeks", "fetchedAt", "licences", "questions"])
        self.assertEqual(data["licences"], sha256(self.licences.read_bytes()).hexdigest())
        self.assertEqual(data["weeks"], WEEKS)
        self.assertEqual(list(data["questions"]), [CGM, OTHER])
        question = data["questions"][CGM]
        self.assertEqual({k: v for k, v in question.items() if k != "answers"},
                         {"text": "연속혈당측정기 어떤 제품이 좋아?", "category": "health-monitors"})
        self.assertEqual(len(question["answers"]), 16)
        plate = dict(device="cgm-23-690", slug="케어센스-에어", id="id-케어센스 에어",
                     name="케어센스 에어", rank=2, plate="케어센스 에어")
        self.assertEqual(question["answers"][0], dict(
            week=WEEKS[0], model="both", status="ok", version="4.3", total=3, names=[
                plate, dict(device="cgm-23-690", slug="바로잰-Fit", id="id-바로잰 Fit",
                            name="바로잰 Fit", rank=3, plate="바로잰 Fit")]))
        text = self.answers.read_text(encoding="utf-8")
        for absent in ("PRIVATE_CONTENT", "리브레", "999", KEY):
            self.assertNotIn(absent, text)
        # Two questions, each with two ok answers in the latest week.
        self.assertIn("정상 답변 4건 중 2건이 두 이름 이상을 언급\n", self.out)

    def test_requests_are_announced_and_paced(self):
        self.run_main()
        self.assertEqual(self.calls[0], ("runs", dict(scope="national", weeks=26)))
        self.assertEqual(self.calls[1:], [(f"questions/{slug}/results", dict(week=week))
                                          for slug in (CGM, OTHER) for week in reversed(WEEKS)])
        self.assertIn("8회", self.out)
        self.assertEqual(self.sleep.call_count, 8)
        self.assertGreater(self.sleep.call_args.args[0], 6)

    def test_names_match_whole_after_normalizing(self):
        plates = collect._licences()[2]
        for name, plate in (("케어센스Air", "케어센스 에어"), ("케어센스 ＡＩＲ", "케어센스 에어"),
                            ("바로잰-Fit", "바로잰 Fit"), ("바로잰 (FIT)", "바로잰 Fit"),
                            ("바로잰［핏］", "바로잰 Fit"), ("바로잰 Fit Pro", None), ("바로잰", None),
                            ("케어센스 에어 2", None), ("케어센스 에어 (CareSens Air)", None)):
            with self.subTest(name):
                total, names = collect._names([entity(name, 1)], plates)
                self.assertEqual((total, [n["plate"] for n in names]), (1, [plate] if plate else []))

    def test_entity_id_may_change_between_weeks(self):
        def edit(payload):
            payload["responses"][0]["entities"] = [entity("바로잰 Fit", 1, "id-" + payload["week_start"])]
        self.edit = edit
        self.assertEqual(self.run_main(), 0)
        rows = [r for r in self.stored()["questions"][CGM]["answers"] if r["model"] == "both"]
        self.assertEqual([r["names"][0]["id"] for r in rows], ["id-" + week for week in WEEKS])
        self.assertEqual({r["names"][0]["plate"] for r in rows}, {"바로잰 Fit"})

    def test_duplicate_entity_counts_once_with_best_rank(self):
        plates = collect._licences()[2]
        total, names = collect._names([FIT, entity("바로잰 Fit", None), entity("바로잰 Fit", 1), LIBRE], plates)
        self.assertEqual((total, [n["rank"] for n in names]), (2, [1]))
        # Two registered names of one plate are two entities but still one product name.
        def edit(payload):
            payload["responses"][0]["entities"] = [entity("바로잰 Fit", 1), entity("바로잰 핏", 2)]
        self.edit = edit
        self.run_main()
        self.assertEqual(self.stored()["questions"][CGM]["answers"][0]["total"], 2)
        self.assertIn("정상 답변 4건 중 0건", self.out)

    def test_empty_and_failed_answers(self):
        def edit(payload):
            payload["responses"][3]["entities"] = None
        self.edit = edit
        self.assertEqual(self.run_main(), 0)
        rows = {r["model"]: r for r in self.stored()["questions"][CGM]["answers"][:4]}
        for status in ("empty", "failed"):
            self.assertEqual((rows[status]["status"], rows[status]["total"], rows[status]["names"]),
                             (status, 0, []))

    def test_missing_slug_and_rank_are_null(self):
        total, names = collect._names([dict(id="x", slug=None, name="바로잰 핏", rank=None)],
                                      collect._licences()[2])
        self.assertEqual((names[0]["slug"], names[0]["rank"]), (None, None))
        for rank in (0, "1", True, 1.5):
            with self.subTest(rank), self.assertRaises(ValueError):
                collect._names([entity("바로잰 핏", rank)], {})

    def test_bad_responses_are_rejected(self):
        def change(path, value):
            def edit(payload):
                target = payload
                for step in path[:-1]:
                    target = target[step]
                target[path[-1]] = value
            return edit

        def duplicate(payload):
            payload["responses"].append(payload["responses"][0])

        def all_failed(payload):
            if payload["week_start"] == WEEKS[-1]:
                for row in payload["responses"]:
                    row["status"] = "failed"
        self.run_main()
        before = self.answers.read_bytes()
        for name, edit in (("week", change(["week_start"], "2026-11-22")),
                           ("row week", change(["responses", 0, "week_start"], "2026-11-22")),
                           ("question", change(["question", "slug"], "another")),
                           ("status", change(["responses", 0, "status"], "partial")),
                           ("empty list", change(["responses"], [])),
                           ("missing field", change(["responses", 0, "entities"], None)),
                           ("duplicate model", duplicate), ("all failed", all_failed)):
            with self.subTest(name):
                self.edit = edit
                self.assertEqual(self.run_main("--force"), 1)
                self.assert_untouched(before)

    def test_one_question_without_answers_does_not_stop_the_others(self):
        def edit(payload):
            if payload["question"]["slug"] == OTHER and payload["week_start"] == WEEKS[-1]:
                for row in payload["responses"]:
                    row["status"] = "failed"
        self.edit = edit
        self.assertEqual(self.run_main(), 0)
        rows = [r for r in self.stored()["questions"][OTHER]["answers"] if r["week"] == WEEKS[-1]]
        self.assertEqual({r["status"] for r in rows}, {"failed"})

    def test_no_change_makes_one_request(self):
        self.run_main()
        before = self.answers.read_bytes()
        self.assertEqual(self.run_main(), 0)
        self.assertEqual([path for path, _ in self.calls], ["runs"])
        self.assert_untouched(before)
        self.assertEqual(self.run_main("--force"), 0)
        self.assertEqual(len(self.calls), 9)

    def test_new_week_or_licence_change_fetches_again(self):
        self.run_main()
        self.weeks = WEEKS + ["2026-12-27"]
        self.run_main()
        # The three weeks already stored are not asked for again.
        self.assertEqual([call[1]["week"] for call in self.calls[1:]], ["2026-12-27"] * 2)
        self.assertEqual(self.stored()["weeks"], WEEKS[1:] + ["2026-12-27"])
        for question in self.stored()["questions"].values():
            self.assertEqual([row["week"] for row in question["answers"]],
                             [week for week in WEEKS[1:] + ["2026-12-27"] for _ in range(4)])
            self.assertEqual(set(question), {"text", "category", "answers"})
        fewer = deepcopy(LICENCES)
        fewer["devices"][0]["questions"] = [CGM]
        self.save(fewer)
        self.run_main()
        self.assertEqual(len(self.calls), 5)
        self.assertEqual(list(self.stored()["questions"]), [CGM])

    def test_licence_changes_are_found_by_content_not_file_time(self):
        self.run_main()
        os.utime(self.licences, (4102444800, 4102444800))
        self.run_main()
        self.assertEqual(len(self.calls), 1)
        corrected = deepcopy(LICENCES)
        corrected["devices"][0]["plates"][0]["match"].append("케어센스 에어2")
        self.save(corrected)
        os.utime(self.licences, (1, 1))
        self.run_main()
        self.assertEqual(len(self.calls), 9)
        self.run_main()
        self.assertEqual(len(self.calls), 1)

    def test_stored_file_without_licence_hash_counts_as_changed(self):
        self.run_main()
        old = self.stored()
        del old["licences"]
        self.answers.write_text(json.dumps(old), encoding="utf-8")
        # A kept question must not be marked as checked against the current licences.
        self.edit = self.one_failing()
        self.assertEqual(self.run_main(), 0)
        self.assertIsNone(self.stored()["questions"][OTHER]["licences"])
        self.edit = lambda payload: None
        self.assertEqual(self.run_main(), 0)
        self.assertEqual({path for path, _ in self.calls[1:]}, {f"questions/{OTHER}/results"})
        self.assertEqual(len(self.calls), 5)
        self.assertNotIn("licences", self.stored()["questions"][OTHER])
        self.assertEqual(self.stored()["licences"], sha256(self.licences.read_bytes()).hexdigest())

    def test_earlier_week_that_completes_late_is_picked_up(self):
        self.weeks = ["2026-11-22", WEEKS[0], WEEKS[2], WEEKS[3]]
        self.run_main()
        self.weeks = ["2026-11-22", *WEEKS]
        self.assertEqual(self.run_main(), 0)
        self.assertEqual(self.stored()["weeks"], WEEKS)

    def test_older_weeks_never_replace_newer_ones(self):
        self.run_main()
        before = self.answers.read_bytes()
        self.weeks = ["2026-11-22", *WEEKS[:3]]
        for argv in ((), ("--force",)):
            with self.subTest(argv):
                self.assertEqual(self.run_main(*argv), 1)
                self.assertEqual(len(self.calls), 1)
                self.assertIn(WEEKS[2], self.err)
                self.assertIn(WEEKS[3], self.err)
                self.assert_untouched(before)

    def test_unreadable_stored_file_is_not_overwritten(self):
        for text in ("<<<<<<< HEAD", "[]", '{"weeks": []}', '{"weeks": ["x"], "questions": {}}'):
            with self.subTest(text):
                self.answers.write_text(text, encoding="utf-8")
                self.assertEqual(self.run_main("--force"), 1)
                self.assertEqual(self.calls, [])
                self.assertIn("answers.json", self.err)
                self.assert_untouched(text.encode())

    def test_failing_question_is_left_out_and_retried(self):
        self.edit = self.one_failing()
        self.assertEqual(self.run_main(), 0)
        self.assertEqual(list(self.stored()["questions"]), [CGM])
        self.assertIn(OTHER, self.err)
        self.edit = lambda payload: None
        self.run_main()
        self.assertEqual(list(self.stored()["questions"]), [CGM, OTHER])

    def test_failing_question_does_not_freeze_the_others(self):
        """The same question fails for five weeks while the other one keeps moving."""
        self.run_main()
        first = self.stored()["questions"][OTHER]["answers"]
        weeks, self.edit = list(WEEKS), self.one_failing()
        for number, day in enumerate(("2026-12-27", "2027-01-03", "2027-01-10", "2027-01-17", "2027-01-24"), 1):
            with self.subTest(day):
                weeks.append(day)
                self.weeks, self.today = weeks, date.fromisoformat(day)
                self.assertEqual(self.run_main(), 0)
                self.assertEqual(len(self.calls), 3)
                self.assertIn(f"질문 {OTHER} {day} 주 실패", self.err)
                data = self.stored()
                self.assertEqual(data["weeks"], weeks[-4:])
                self.assertNotIn("missing", data["questions"][CGM])
                self.assertEqual(data["questions"][CGM]["answers"][-1]["week"], day)
                if number < 4:
                    self.assertEqual(data["questions"][OTHER]["answers"], first[4 * number:])
                    self.assertEqual(data["questions"][OTHER]["missing"], weeks[-number:])
                else:  # nothing of the last four weeks is left to show
                    self.assertNotIn(OTHER, data["questions"])
                # The next day costs one more request, and nothing is written.
                before = self.answers.read_bytes()
                self.assertEqual(self.run_main(), 0)
                self.assertIn(f"질문 {OTHER} {day} 주 실패", self.err)
                self.assertEqual(len(self.calls), 2)
                self.assert_untouched(before)
        self.edit = lambda payload: None
        self.assertEqual(self.run_main(), 0)
        self.assertEqual(len(self.calls), 5)
        self.assertNotIn("missing", self.stored()["questions"][OTHER])

    def test_new_week_waits_until_half_of_the_questions_have_it(self):
        third = "health-hearing-best-general-3"
        more = deepcopy(LICENCES)
        more["devices"][0]["questions"].append(third)
        self.save(more)
        self.run_main()
        before = self.answers.read_bytes()
        self.weeks = WEEKS + ["2026-12-27"]

        def edit(payload):
            if payload["question"]["slug"] != CGM:
                raise DataError("GenRank.com에서 해당 주의 자료를 가져오지 못했습니다.")
        self.edit = edit
        self.assertEqual(self.run_main(), 1)
        self.assertIn("절반", self.err)
        self.assert_untouched(before)
        self.edit = self.one_failing()
        self.assertEqual(self.run_main(), 0)
        self.assertEqual(self.stored()["weeks"], self.weeks[1:])

    def test_run_cut_short_by_the_limit_goes_on_the_next_day(self):
        self.run_main()
        changed = deepcopy(LICENCES)
        changed["devices"][0]["plates"][1]["match"].append("바로잰핏 15일")
        self.save(changed)
        left = [5]

        def limited(payload):
            left[0] -= 1
            if left[0] < 0:
                raise DataError("GenRank.com API 요청 한도에 도달했습니다.", retry_after=43200, status=429)
        self.edit = limited
        self.assertEqual(self.run_main(), 0)
        self.assertEqual(len(self.calls), 7)  # the run stops at the first refused request
        self.assertIn("한도", self.err)
        self.assertNotIn("licences", self.stored()["questions"][CGM])
        self.assertIn("licences", self.stored()["questions"][OTHER])
        self.edit = lambda payload: None
        self.assertEqual(self.run_main(), 0)
        self.assertEqual({path for path, _ in self.calls[1:]}, {f"questions/{OTHER}/results"})
        self.assertNotIn("licences", self.stored()["questions"][OTHER])
        self.run_main()
        self.assertEqual(len(self.calls), 1)

    def test_retired_question_names_its_replacement(self):
        self.run_main()
        self.weeks = WEEKS + ["2026-12-27"]
        for new, text in (("health-monitors-best-thermometer-2", "health-monitors-best-thermometer-2(으)로"),
                          (None, "빼 주세요"), ("PRIVATE_CONTENT", "빼 주세요")):
            with self.subTest(new):
                def edit(payload):
                    if payload["question"]["slug"] == OTHER:
                        payload["question"].update(status="retired", replaced_by=new)
                        payload["responses"] = []
                self.edit = edit
                self.run_main()
                self.assertIn(text, self.err)
                self.assertEqual(self.stored()["questions"][OTHER]["missing"], ["2026-12-27"])

    def test_renamed_product_is_reported_until_the_licence_file_lists_it(self):
        self.run_main()
        self.weeks = WEEKS + ["2026-12-27"]

        def edit(payload):
            for row in payload["responses"]:
                for item in row["entities"]:
                    if item["id"] == "id-바로잰 Fit":
                        item["name"] = "PRIVATE_CONTENT"
        self.edit = edit
        for calls in (3, 1):  # also on the days without a new week
            self.assertEqual(self.run_main(), 0)
            self.assertEqual(len(self.calls), calls)
            self.assertIn("'바로잰 Fit'의 등록명", self.err)
            self.assertNotIn("케어센스", self.err)
        self.assertEqual(self.stored()["questions"][CGM]["renamed"], ["바로잰 Fit"])
        fixed = deepcopy(LICENCES)
        fixed["devices"][0]["plates"][1]["match"].append("PRIVATE_CONTENT")
        self.save(fixed)
        self.assertEqual(self.run_main(), 0)
        self.assertEqual(self.err, "")
        self.assertNotIn("renamed", self.stored()["questions"][CGM])

    def test_answers_that_disappear_from_a_stored_week_are_kept(self):
        self.run_main()
        before = self.answers.read_bytes()

        def edit(payload):
            payload["responses"].pop(0)
        self.edit = edit
        self.assertEqual(self.run_main("--force"), 1)
        self.assertIn("빠졌습니다", self.err)
        self.assert_untouched(before)

    def test_weeks_follow_the_korean_calendar(self):
        # Measured from 00:10 on Sunday in Korea, which is Saturday 15:10 in UTC.
        self.get.stop()
        for now, day in (("2026-12-26T14:59:00", "2026-12-26"), ("2026-12-26T15:10:00", "2026-12-27")):
            with patch.object(collect, "datetime") as clock:
                clock.now.return_value = datetime.fromisoformat(now).replace(tzinfo=timezone.utc)
                self.assertEqual(self.real_today().isoformat(), day)
        self.get.start()
        self.run_main()
        before = self.answers.read_bytes()
        self.weeks, self.today = WEEKS + ["2026-12-27"], date(2026, 12, 26)
        self.assertEqual(self.run_main(), 0)
        self.assert_untouched(before)
        self.today = date(2026, 12, 27)
        self.assertEqual(self.run_main(), 0)
        self.assertEqual(self.stored()["weeks"][-1], "2026-12-27")

    def test_long_silence_from_genrank_is_reported(self):
        self.run_main()
        for day, silent in ((date(2027, 1, 2), False), (date(2027, 1, 3), True)):
            self.today = day
            self.assertEqual(self.run_main(), 0)
            self.assertEqual("새 측정이 없습니다" in self.err, silent)

    def test_question_never_stored_does_not_block_a_new_week(self):
        self.edit = self.one_failing()
        self.run_main()
        self.weeks = WEEKS + ["2026-12-27"]
        self.assertEqual(self.run_main(), 0)
        self.assertEqual(self.stored()["weeks"], self.weeks[1:])
        self.assertEqual(list(self.stored()["questions"]), [CGM])

    def test_failing_question_keeps_data_of_the_same_weeks(self):
        self.run_main()
        old_hash = self.stored()["licences"]
        renamed = deepcopy(LICENCES)
        renamed["devices"][0]["plates"].pop()
        self.save(renamed)
        self.edit = self.one_failing()
        self.assertEqual(self.run_main(), 0)
        kept = self.stored()
        # Kept answers follow the current licence file and are marked for another try.
        self.assertEqual([n["plate"] for n in kept["questions"][OTHER]["answers"][0]["names"]],
                         ["케어센스 에어"])
        self.assertEqual(kept["questions"][OTHER]["answers"][0]["total"], 3)
        self.assertEqual(kept["questions"][OTHER]["licences"], old_hash)
        self.assertNotIn("missing", kept["questions"][OTHER])

    def test_all_questions_failing_keeps_the_file(self):
        self.run_main()
        before = self.answers.read_bytes()
        for error in (DataError("실패"), TimeoutError("PRIVATE_CONTENT"), OSError("PRIVATE_CONTENT"),
                      ValueError("PRIVATE_CONTENT")):
            with self.subTest(type(error).__name__):
                def edit(payload):
                    raise error
                self.edit = edit
                self.assertEqual(self.run_main("--force"), 1)
                self.assert_untouched(before)

    def test_broken_connection_is_retried_once(self):
        real, failures = self.fake_get, []

        def flaky(key, path, **params):
            payload = real(key, path, **params)
            if failures:
                raise failures.pop()
            return payload
        with patch.object(collect, "_get", flaky):
            for error in (TimeoutError("PRIVATE_CONTENT"), ConnectionResetError("PRIVATE_CONTENT"),
                          RemoteDisconnected("PRIVATE_CONTENT"), DataError("응답 오류", status=502)):
                with self.subTest(type(error).__name__):
                    failures[:] = [error]
                    self.assertEqual(self.run_main("--force"), 0)
                    self.assertEqual([path for path, _ in self.calls[:2]], ["runs", "runs"])
                    self.assertEqual(len(self.calls), 10)
                    self.assertEqual(self.sleep.call_count, 9)
                    failures[:] = [error, error]
                    before = self.answers.read_bytes()
                    self.assertEqual(self.run_main("--force"), 1)
                    self.assertEqual(len(self.calls), 2)
                    self.assert_untouched(before)

    def test_a_refused_question_does_not_stop_the_next_one(self):
        def edit(payload):
            if payload["question"]["slug"] == CGM:
                raise DataError("GenRank.com API 키와 조회 권한을 확인해 주세요.", status=403)
        self.edit = edit
        self.assertEqual(self.run_main(), 0)
        self.assertEqual(list(self.stored()["questions"]), [OTHER])
        self.assertEqual(len(self.calls), 6)  # not repeated: a refusal does not go away by itself

    def test_short_retry_after_is_honoured_once(self):
        def limited(times):
            left = [times]

            def edit(payload):
                if left[0]:
                    left[0] -= 1
                    raise DataError("GenRank.com API 요청 한도에 도달했습니다.", retry_after=30, status=429)
            return edit
        self.edit = limited(1)
        self.assertEqual(self.run_main(), 0)
        self.assertEqual(len(self.calls), 10)
        self.assertIn(30, [call.args[0] for call in self.sleep.call_args_list])
        before = self.answers.read_bytes()
        self.edit = limited(2)
        self.assertEqual(self.run_main("--force"), 1)
        self.assertEqual(len(self.calls), 3)
        self.assert_untouched(before)

    def test_429_without_a_short_retry_after_stops_the_run(self):
        self.run_main()
        before = self.answers.read_bytes()
        self.get.stop()  # the real getter, so its 429 message stays recognizable
        for header in ("43200", None, "Wed, 30 Dec 2026 00:00:00 GMT"):
            with self.subTest(header), patch.object(data_service, "HTTPSConnection") as conn:
                runs = io.BytesIO(json.dumps(self.fake_get(KEY, "runs")).encode())
                conn.return_value.getresponse.side_effect = [
                    Mock(status=200, read=runs.read, getheader=lambda *a: None),
                    Mock(status=429, getheader=lambda *a: header)]
                self.assertEqual(self.run_main("--force"), 1)
                self.assertEqual(conn.return_value.request.call_count, 2)
                self.assertIn("한도", self.err)
                self.assert_untouched(before)
        self.get.start()

    def test_key_is_required_and_never_stored(self):
        self.assertEqual(self.run_main(key=None), 1)
        self.assertIn("GENRANK_API_KEY", self.err)
        self.assertEqual(self.run_main(key="wrong"), 1)
        self.assertNotIn("wrong", self.err)
        self.assertEqual(self.calls, [])

        def edit(payload):
            payload["question"]["text"] = "질문 " + KEY
        self.edit = edit
        self.assertEqual(self.run_main(), 1)
        self.assertFalse(self.answers.exists())

    def test_write_is_atomic(self):
        self.run_main()
        before = self.answers.read_bytes()
        for method in ("write_text", "replace"):
            with self.subTest(method), patch.object(Path, method, side_effect=OSError("PRIVATE_CONTENT")):
                self.assertEqual(self.run_main("--force"), 1)
                self.assertIn("저장하지 못했습니다", self.err)
            self.assert_untouched(before)

    def test_licence_file_problems_stop_before_any_request(self):
        ambiguous = deepcopy(LICENCES)
        ambiguous["devices"][0]["plates"][1]["match"].append("케어센스-에어")
        unsafe = deepcopy(LICENCES)
        unsafe["devices"][0]["questions"] = ["../runs"]
        blank = deepcopy(LICENCES)
        blank["devices"][0]["plates"][0]["match"] = ["()"]
        for licences in (ambiguous, unsafe, blank, {}, []):
            self.save(licences)
            self.assertEqual(self.run_main(), 1)
            self.assertEqual(self.calls, [])
            self.assertIn("licences.json", self.err)
        self.save(ambiguous)
        self.run_main()
        self.assertIn("케어센스-에어", self.err)

    def test_fewer_than_four_weeks_is_an_error(self):
        self.weeks = WEEKS[:3]
        self.assertEqual(self.run_main(), 1)
        self.assertEqual(len(self.calls), 1)
        self.assertFalse(self.answers.exists())


if __name__ == "__main__":
    unittest.main()
