"""Offline matching tests. No external or personal data required."""

from itertools import combinations
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from matching import match_pair

CASES = json.loads((ROOT / "tests" / "fixtures" / "matching.json").read_text(encoding="utf-8"))


def entity(id, label):
    return {"id": id, **(label if isinstance(label, dict) else {"name": label})}


def pair(left, right):
    return match_pair(entity("a", left), entity("b", right))


class MatchingTests(unittest.TestCase):
    def test_snapshot_candidates_are_symmetric(self):
        data = json.loads((ROOT / "data" / "demo.json").read_text(encoding="utf-8"))
        for item in data["cases"].values():
            for a, b in combinations(item["entities"], 2):
                result = match_pair(a, b)
                self.assertEqual(result, match_pair(b, a))
                self.assertIn(result["level"], {"strong", "review"})
                self.assertTrue(result["reason"].strip())
                self.assertNotIn("\n", result["reason"])

    def test_shared_cases(self):
        """static/match.mjs reads the same file, so neither version can change alone."""
        for group, rows in CASES.items():
            for left, right, expected in rows:
                with self.subTest(group=group, left=left, right=right):
                    self.assertEqual(pair(left, right), expected)
                    self.assertEqual(pair(right, left), expected)

    def test_aliases_preserve_distinct_ids(self):
        a = {"id": "a", "name": "초록 에어", "aliases": ["Green Air"]}
        b = {"id": "b", "name": "Green Air"}
        self.assertEqual(match_pair(a, b)["level"], "review")
        self.assertIsNone(match_pair(a, a))
        self.assertIsNone(match_pair(a, dict(b, id=None)))
        self.assertIsNone(match_pair(a, dict(b, name="", slug="그린-에어")))

    def test_cache_uses_labels_instead_of_mutable_record_or_id(self):
        a = {"id": "a", "name": "ABC-123", "aliases": ["ABC123"]}
        b = {"id": "b", "name": "ABC123"}
        self.assertEqual(match_pair(a, b)["level"], "strong")
        a["aliases"].append("ABC-123T")
        self.assertIsNone(match_pair(a, b))
        a["aliases"].pop()
        self.assertEqual(match_pair(a, b)["level"], "strong")


if __name__ == "__main__":
    unittest.main()
