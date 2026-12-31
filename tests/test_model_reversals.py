"""Counterfactuals compare the same successful answers and keep first-registration evidence."""

from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
from unittest import TestCase

from model_reversals import reversals
from view_reversals import opening
import plates


WEEK = "2026-12-20"


def item(name, rank, spelling=None, device="x"):
    return dict(device=device, plate=name, name=spelling or name, rank=rank, id=f"id-{name}-{rank}")


def answer(ai, *entries, week=WEEK, status="ok", version="7.2"):
    return dict(model=ai, names=list(entries), week=week, status=status, version=version)


def site(*answers):
    models = {"a": "A-1", "alias": "a 1", "b": "B", "c": "C", "family": "D·E",
              "missing": None, "generic": "총칭"}
    device = dict(licence="허가 123", plates=[dict(name=k, model=v) for k, v in models.items()])
    return dict(weeks=[WEEK], devices={"x": device, "y": dict(device, licence="허가 456")},
                questions={"q": dict(text="어떤 기기?", answers=list(answers))})


def sample():
    return [answer("one", item("b", 1), item("a", 2)),
            answer("two", item("b", 1), item("a", 2)),
            answer("three", item("a", 1))]


class ReversalTests(TestCase):
    def test_single_model_and_empty_successes_count_and_each_ai_has_one_vote(self):
        answers = sample()
        data = site(*answers, answers[0], answer("four"), answer("five", status="failed"),
                    answer("six", status="empty"), answer("seven", week="2026-12-06"))
        case, = reversals(data)
        self.assertEqual((case["week"], case["version"], case["total"]), (WEEK, "7.2", 4))
        self.assertEqual(case["winner"], dict(code="A-1", name="a", before=3, after=1))
        self.assertEqual(case["other"], dict(code="B", name="b", before=2, after=2))
        self.assertEqual({r["ai"]: len(r["models"]) for r in case["rows"]},
                         {"one": 2, "two": 2, "three": 1, "four": 0})

    def test_registration_order_by_rank_and_aliases_collapse_with_original_id(self):
        data = site(*sample())
        entries = data["questions"]["q"]["answers"][0]["names"]
        entries[:] = [item("a", 7), item("alias", 6), item("b", 1, "첫 표기"),
                      item("a", 2, "두 번째 표기"), item("b", 8)]
        saved = deepcopy(data)
        case, = reversals(data)
        row = next(r for r in case["rows"] if r["ai"] == "one")
        self.assertEqual(row["models"], [
            dict(code="B", name="b", spelling="첫 표기", rank=1, id="id-b-1"),
            dict(code="A-1", name="a", spelling="두 번째 표기", rank=2, id="id-a-2"),
        ])
        self.assertEqual(case["winner"]["before"], 3)
        self.assertEqual(data, saved)

    def test_no_ties_before_after_or_ambiguous_first_model(self):
        first, second, third = sample()
        self.assertEqual(reversals(site(first, second)), [])  # 2 vs 2
        self.assertEqual(reversals(site(first, third)), [])   # 1 vs 1 after grouping
        for rank in (1, None):
            with self.subTest(rank=rank):
                ambiguous = answer("one", item("b", 1), item("a", rank))
                self.assertEqual(reversals(site(ambiguous, second, third)), [])

    def test_ignore_family_names_missing_models_and_missing_licences(self):
        for plate in ("family", "missing", "generic"):
            rows = [answer(ai, item(plate, 1), item("a", 2)) for ai in ("one", "two")]
            self.assertEqual(reversals(site(*rows, answer("three", item("a", 1)))), [])
        data = site(*sample())
        data["devices"]["x"]["licence"] = None
        self.assertEqual(reversals(data), [])
        self.assertEqual(reversals(site()), [])

    def test_never_combine_different_licences_questions_or_weeks(self):
        first, second, third = sample()
        different_device = answer("three", item("a", 1, device="y"))
        self.assertEqual(reversals(site(first, second, different_device)), [])
        another = site(first, second)
        another["questions"]["different"] = dict(text="다른 질문", answers=[third])
        self.assertEqual(reversals(another), [])
        different_week = site(first, second, dict(third, week="2026-12-13"))
        different_week["weeks"].append("2026-12-13")
        self.assertEqual(reversals(different_week), [])

    def test_all_pairs_are_compared_even_when_a_third_model_comes_first(self):
        rows = [answer(ai, item("b", 1), item("a", 2)) for ai in ("one", "two")]
        rows += [answer(ai, item("c", 1), item("a", 2)) for ai in ("three", "four")]
        cases = reversals(site(*rows))
        self.assertEqual([(c["winner"]["code"], c["other"]["code"]) for c in cases],
                         [("A-1", "B"), ("A-1", "C")])

    def test_opening_never_claims_a_reversal_when_there_is_none(self):
        self.assertEqual(opening(site(answer('none'))), '')

    def test_initial_html_and_restoration_evidence_come_from_same_rows(self):
        from re import findall
        root = Path(__file__).resolve().parents[1]
        data = plates.load(root / "data")
        saved = json.loads((root / "tests/fixtures/answers.json").read_text(encoding="utf-8"))
        data.update(weeks=saved["weeks"], questions=saved["questions"])
        slug = "health-monitors-best-glucose"
        data["questions"][slug]["text"] = "</script><script>bad</script>"
        html = opening(data)
        self.assertNotIn("<script>bad", html)
        self.assertIn(f'/answers/{slug}#trace-{WEEK}', html)
        bundles = findall(r'class="trial-evidence" type="application/json">(.*?)</script>', html)
        self.assertEqual(len(bundles), 3)
        runs = lambda: findall(r'data-run="([a-f0-9]{20})"', opening(data))
        original = runs()
        self.assertEqual(len(set(original)), 3)
        data["questions"][slug]["text"] = "수정한 질문"
        self.assertNotEqual(runs()[0], original[0])
        self.assertEqual(runs()[1:], original[1:])
        for bundle in bundles:
            rows = json.loads(bundle)
            self.assertEqual(len(rows), 6)
            before = Counter(m["side"] for r in rows for m in r["models"])
            after = Counter(m["side"] for r in rows for m in r["models"][:1])
            self.assertEqual((before[0],before[1],after[0],after[1]), (3,2,1,2))

    def test_fixed_question_evidence_reproduces_actual_braun_reversal(self):
        root = Path(__file__).resolve().parents[1]
        data = plates.load(root / "data")
        saved = json.loads((root / "tests/fixtures/answers.json").read_text(encoding="utf-8"))
        data.update(weeks=saved["weeks"], questions=saved["questions"])
        results = reversals(data)
        case, = [c for c in results if c["week"] == WEEK and c["slug"] == "health-monitors-best-thermometer"]
        self.assertEqual((case["licence"], case["version"], case["total"]), ("수인 14-2460호", "7.2", 6))
        self.assertEqual(case["winner"], dict(code="IRT6520", name="브라운 IRT6520", before=3, after=1))
        self.assertEqual(case["other"], dict(code="IRT6030", name="브라운 IRT6030", before=2, after=2))
        for case in results:
            before = Counter(m["code"] for r in case["rows"] for m in r["models"])
            after = Counter(m["code"] for r in case["rows"] for m in r["models"][:1])
            for side in (case["winner"], case["other"]):
                self.assertEqual((side["before"], side["after"]), (before[side["code"]], after[side["code"]]))
