import json
from pathlib import Path
import re
import unittest

import plates


def read_index(html):
    return json.loads(re.search(r'id="coanswers">(.*?)</script>', html)[1])


class ComparisonAnswerTests(unittest.TestCase):
    def test_only_successful_in_period_answers_count_and_aliases_share_one_index(self):
        a, b = dict(device="same", plate="A"), dict(device="same", plate="B")
        week = "2026-12-27"

        def answer(*names, status="ok", date=week):
            return dict(names=names, week=date, status=status, model="openai/gpt-6-luna")

        question = dict(text="</script><b>", answers=[
            answer(a, a, b), answer(a, a), answer(), answer(a, b, status="failed"),
            answer(a, b, date="2026-12-20"),
        ])
        html = plates.comparison_answers(dict(weeks=[week], questions={"q": question}))
        self.assertEqual(html.count("</script>"), 1)
        data = read_index(html)
        self.assertEqual(data["products"], [["same", "A"], ["same", "B"]])
        self.assertEqual(data["questions"], [dict(slug="q", text=question["text"], total=3,
                         samples=[dict(week=week, ai="ChatGPT", ids=[0, 1])])])

    def test_home_index_reproduces_the_actual_pair_without_relying_on_one_edition(self):
        site = plates.load(Path(__file__).resolve().parents[1] / "data")
        index = read_index(plates.body(site, "/")["html"])
        self.assertEqual(index["weeks"], site["weeks"])
        self.assertEqual(len(index["questions"]), len(site["questions"]))
        for q in index["questions"]:
            answers = [a for a in site["questions"][q["slug"]]["answers"] if a["status"] == "ok"]
            self.assertEqual(q["total"], len(answers))
            pair = {("23-690", "케어센스 에어"), ("23-690", "바로잰 Fit")}
            expected = [(a["week"], plates.ai(a)) for a in answers
                        if pair <= {(n["device"], n["plate"]) for n in a["names"]}]
            actual = [(a["week"], a["ai"]) for a in q["samples"]
                      if pair <= {tuple(index["products"][i]) for i in a["ids"]}]
            self.assertEqual(actual, expected)
