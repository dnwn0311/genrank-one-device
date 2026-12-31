"""The first model means the earliest explicit model in one AI answer."""

from pathlib import Path
import unittest

from model_audit import audit_cases
import plates
from view_home import model_check


WEEKS = ["2026-12-06", "2026-12-13", "2026-12-20", "2026-12-27"]


def device(number, **models):
    return dict(licence=number, kind="측정기",
                plates=[dict(name=name, model=code) for name, code in models.items()])


DEVICES = {
    "a": device("제허 26-1호", a="M-1", alias="m 1", b="M-2", c="M-3", family="M-1·M-2",
                missing=None, empty="", vague="총칭", reserved=plates.MISSING, uncertain="불명"),
    "b": device("제허 26-2호", d="S-1", e="S-2"),
    "c": device(None, f="T-1", g="T-2"),
}


def answer(*names, ai="vendor/model-a", week=WEEKS[-1], status="ok"):
    rows = [dict(device=key, name=name, plate=name, rank=rank)
            for rank, name in enumerate(names, 1)
            for key, d in DEVICES.items() if any(p["name"] == name for p in d["plates"])]
    return dict(week=week, model=ai, status=status, names=rows, total=len(rows))


def cases(**questions):
    return audit_cases(dict(weeks=WEEKS, devices=DEVICES,
                            questions={k: dict(text=k + "?", answers=v) for k, v in questions.items()}))


class ModelAuditTests(unittest.TestCase):
    def test_initial_html_deduplicates_answers_and_contains_only_safe_script_data(self):
        import json
        data = cases(q=[answer("a", "b", "c", "d", "e")])
        data[0]["question"] = "</script><script>alert(1)</script>"
        html = model_check(data)
        self.assertIn("답변 <b>1건</b>에서 모델 언급 <b>3개</b>", html)
        self.assertNotIn(data[0]["question"], html)
        payload = html.split('id="model-data">', 1)[1].split("</script>", 1)[0]
        self.assertEqual(json.loads(payload)["cases"], data)
        self.assertIn("GET /api/v2/questions/{slug}/results", html)
        self.assertEqual(model_check([]), "")

    def test_rank_order_stable_ties_and_aliases_determine_which_model_is_first(self):
        row = answer("a", "c", "b", "alias", "a", "family", "missing")
        for name, rank in zip(row["names"], [3, 1, 1, 4, None, 0, None]):
            name["rank"] = rank
        row["names"][0]["name"] = "다른 표기"
        row["names"][5]["name"] = "모델군 표기"
        case, = cases(q=[row])
        self.assertEqual(case["weeks"][-1]["hits"], [dict(
            ai="vendor/model-a", models=[dict(code="M-3", names=["c"], spellings=["c"]),
                                         dict(code="M-2", names=["b"], spellings=["b"]),
                                         dict(code="M-1", names=["a", "alias"], spellings=["다른 표기", "alias"])],
            unknown=["모델군 표기", "missing"])])

    def test_versions_belong_to_question_and_week_and_unresolved_values_stay_blank(self):
        case, = cases(q=[
            answer("a", "c", week=WEEKS[0]) | dict(version="7.0"),
            answer(week=WEEKS[1]) | dict(version="7.1"),
            answer("a", "b", week=WEEKS[2]) | dict(version=None),
            answer("a", "b") | dict(version="7.3"),
            answer("a", "b", ai="other") | dict(version="7.4"),
        ])
        self.assertEqual([w["version"] for w in case["weeks"]], ["7.0", "7.1", "", ""])

    def test_not_enough_known_models_or_no_licence(self):
        self.assertEqual(cases(q=[answer("a", "alias", "family", "missing", "empty", "vague",
                                         "reserved", "uncertain", "f", "g")]), [])
        self.assertEqual(cases(q=[answer("a"), answer("b", ai="different")]), [])
        self.assertEqual(cases(q=[answer("a"), answer("b")]), [])
        self.assertEqual(audit_cases(dict(weeks=[], questions={})), [])

    def test_denominator_includes_empty_valid_answers_only_and_preserves_empty_weeks(self):
        match = answer("a", "b")
        case, = cases(q=[match, match, answer(ai="vendor/other"),
                         answer("a", "c", status="failed", ai="vendor/error"),
                         answer("a", "b", week="2026-11-29")])
        self.assertEqual(case["weeks"][:-1], [dict(week=w, version="", ok=[], hits=[]) for w in WEEKS[:-1]])
        self.assertEqual(case["weeks"][-1]["ok"], ["vendor/model-a", "vendor/other"])
        self.assertEqual(len(case["weeks"][-1]["hits"]), 1)

    def test_multiple_licences_and_questions_remain_separate_recent_then_frequent_first(self):
        old = [answer("a", "b", week=w) for w in WEEKS[:-1]]
        data = cases(older=old, newer=[answer("a", "b", "d", "e"), answer("d", "e", ai="x")])
        self.assertEqual([(c["slug"], c["device"]) for c in data],
                         [("newer", "b"), ("newer", "a"), ("older", "a")])
        self.assertEqual(data[0]["question"], "newer?")
        self.assertEqual(data[0]["licence"], "제허 26-2호")
        self.assertEqual(data[0]["kind"], "측정기")
        self.assertEqual(data[1]["weeks"][-1]["ok"], ["vendor/model-a", "x"])

    def test_saved_answers_match_each_model_difference_in_the_public_summary(self):
        # CI substitutes a fixed period for the rolling data file.
        site = plates.load(Path(__file__).resolve().parents[1] / "data")
        expected = {(slug, key, a["week"], a["model"])
                    for slug, q in site["questions"].items() for a in q["answers"]
                    if a["week"] in site["weeks"] and a["status"] == "ok"
                    for state, (key, _) in plates._model_groups(site, a) if state == "different"}
        found = [(case["slug"], case["device"], row["week"], hit["ai"])
                 for case in audit_cases(site) for row in case["weeks"] for hit in row["hits"]]
        self.assertCountEqual(found, expected)
