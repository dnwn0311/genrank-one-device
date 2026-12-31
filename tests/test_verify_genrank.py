"""Exercise the verifier with the real weekly parser and an in-memory transport."""
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import collect
import verify_genrank as verifier


WEEKS = ["2026-12-06", "2026-12-13", "2026-12-20", "2026-12-27"]
SLUG = verifier.QUESTION
KEY = "grk_" + "PRIVATE_test_value"


def sample():
    devices = [dict(slug=c, questions=[SLUG], licence=f"제인 26-{i}", kind="기기",
                    plates=[dict(name=c, match=[c], model=f"M-{i}")]) for i, c in enumerate("ABCDE", 1)]
    catalogue = (json.dumps(dict(devices=devices)) + "\n").encode()
    rows = []
    for model, series in [(verifier.OMITTED, ["A", "ABC", "ACD", "A"]), ("PRIVATE_AI", ["A"] * 3 + ["ABCDE"])]:
        for week, names in zip(WEEKS, series):
            rows.append(dict(week=week, status="ok", version="7.3", model=model, total=len(names),
                             names=[dict(id=c, name=c, plate=c, slug=c.lower(), device=c, rank=i)
                                    for i, c in enumerate(names, 1)]))
    question = dict(text="PRIVATE_question", category="category", answers=rows)
    return catalogue, dict(weeks=WEEKS[:], fetchedAt="2026-12-28T00:00:00Z", questions={SLUG: question},
                           licences=sha256(catalogue).hexdigest())


class VerifyTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.catalogue, self.saved = sample()
        self.enterContext(patch.object(collect, "LICENCES", folder / "licences.json"))
        self.enterContext(patch.object(collect, "ANSWERS", folder / "answers.json"))
        collect.LICENCES.write_bytes(self.catalogue.replace(b"\n", b"\r\n"))
        self.enterContext(patch.object(collect, "_today", return_value=date(2026, 12, 30)))
        self.enterContext(patch.object(collect.time, "sleep"))
        self.get = self.enterContext(patch.object(collect, "_get", side_effect=self.transport))
        self.edit = lambda data: None

    def transport(self, key, path, **query):
        self.assertEqual(key, KEY)
        if path == "runs":
            reply = dict(runs=[dict(scope="national", language="ko", status="completed", week_start=w)
                               for w in WEEKS])
        else:
            self.assertEqual(path, f"questions/{SLUG}/results")
            week = query["week"]
            rows = self.saved["questions"][SLUG]["answers"]
            replies = [dict(model_id=r["model"], week_start=week, status="ok", response_text="PRIVATE_text",
                            entities=[dict(n) for n in reversed(r["names"])])
                       for r in reversed(rows) if r["week"] == week]
            reply = dict(week_start=week, methodology_version="7.3", responses=replies,
                         question=dict(slug=SLUG, text="PRIVATE_question", categories=["category"]))
        self.edit(reply)
        return reply

    def invoke(self, *args, key=KEY):
        self.get.reset_mock()
        before = json.dumps(self.saved).encode()
        collect.ANSWERS.write_bytes(before)
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(verifier, "os") as system, redirect_stdout(stdout), redirect_stderr(stderr):
            system.environ = {"GENRANK_API_KEY": key} if key else {}
            code = verifier.main(args)
        self.assertEqual(collect.ANSWERS.read_bytes(), before)
        self.output = stdout.getvalue() + stderr.getvalue()
        self.assertNotIn("PRIVATE", self.output)
        return code

    def test_offline_no_requests_and_no_hardcoded_counts(self):
        self.assertEqual(self.invoke(key=None), 0)
        self.get.assert_not_called()
        self.assertIn("API 호출 없음", self.output)
        self.assertIn("4 → 2 → 1", self.output)
        self.assertNotIn("HTTP 200", self.output)

    def test_live_matches_reordered_results_and_windows_line_endings(self):
        self.assertEqual(self.invoke("--live", key=" " + KEY + "\n"), 0)
        self.assertEqual(self.get.call_count, 5)
        self.assertEqual(self.output.count("HTTP 200"), 5)
        self.assertIn("UTC", self.output)
        self.assertIn("AI 응답 8건", self.output)
        for week in WEEKS:
            self.assertIn("GET " + verifier.RESULTS + week, self.output)

    def test_no_secret_argument_or_key(self):
        for args in (("--live",), ("--live", KEY), ("--api-key=" + KEY,)):
            self.assertNotEqual(self.invoke(*args, key=None), 0)
            self.get.assert_not_called()

    def test_api_failure_does_not_echo_any_response(self):
        for error, expected_calls in [(collect.DataError(KEY, status=401), 2), (TimeoutError(KEY), 3)]:
            def edit(payload):
                if "responses" in payload:
                    raise error
            self.edit = edit
            self.assertEqual(self.invoke("--live"), 1)
            self.assertEqual(self.get.call_count, expected_calls)
            self.assertNotIn("실시간 일치", self.output)
            if isinstance(error, collect.DataError):
                self.assertIn("HTTP 401", self.output)

    def test_bad_or_unfinished_weeks_stop_before_results(self):
        for change in [dict(status="running"), dict(week_start="2027-01-03"), dict(language="en")]:
            self.edit = lambda p: p["runs"][-1].update(change)
            self.assertEqual(self.invoke("--live"), 1)
            self.assertEqual(self.get.call_count, 1)
        for week in ["2027-01-03", "2026-12-26", "2026-12-20", "PRIVATE_2026"]:
            self.saved["weeks"][-1] = week
            self.assertEqual(self.invoke("--live"), 1)
            self.get.assert_not_called()

    def test_no_linkage_or_invalid_catalogue_blocks_verification(self):
        for row in self.saved["questions"][SLUG]["answers"]:
            if row["week"] == WEEKS[-1]:
                row["names"] = []
        self.assertEqual(self.invoke("--live"), 1)
        self.get.assert_not_called()
        _, self.saved = sample()
        self.saved["licences"] = "PRIVATE_stale"
        self.assertEqual(self.invoke("--live"), 1)
        self.get.assert_not_called()

    def test_different_week_questions_metadata_model_or_entities_fail(self):
        for change in [
            lambda p: p.update(week_start=WEEKS[-1]),
            lambda p: p["question"].update(slug="wrong"),
            lambda p: p["question"].update(text="PRIVATE_edited"),
            lambda p: p["question"].update(categories=["other"]),
            lambda p: p.update(methodology_version="7.4"),
            lambda p: p["responses"][0].update(model_id="other"),
            lambda p: p["responses"][0].update(status="failed"),
            lambda p: p["responses"][0]["entities"].append(dict(id="q", name="other")),
            lambda p: p["responses"][0]["entities"][0].update(name="B"),
            lambda p: p["responses"][0]["entities"][0].update(id="x"),
            lambda p: p["responses"][0]["entities"][0].update(rank=99),
        ]:
            with self.subTest(change=change):
                self.edit = lambda p: change(p) if "responses" in p else None
                self.assertEqual(self.invoke("--live"), 1)
                self.assertNotIn("실시간 일치", self.output)
        self.saved["questions"][SLUG]["answers"][0]["names"][0]["device"] = "B"
        self.assertEqual(self.invoke("--live"), 1)
        self.get.assert_not_called()
