"""Offline matching tests. No external or personal data required."""

from itertools import combinations
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from matching import match_pair


def pair(left, right):
    return match_pair({"id": "a", "name": left}, {"id": "b", "name": right})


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

    def test_exact_models(self):
        for left, right in [
            ("오므론 HEM-7121J", "Omron HEM-7121J"),
            ("브라운 써모스캔7 IRT6520", "IRT-6520"),
            ("BNT400", "브라운 비접촉식 체온계 BNT400"),
            ("휴비딕 (HuBDIC) 비접촉 체온계 (HFS-1000)", "HFS-1000"),
            ("인바디 다이얼 H20N", "InBody H20N"),
            ("ＭＤ－２５４０", "카스 자동 전자 혈압계 MD2540"),
            ("Alcon Total30", "알콘 TOTAL 30"),
        ]:
            with self.subTest(left=left, right=right):
                self.assertEqual(pair(left, right)["level"], "strong")

    def test_short_codes_and_transliterated_names_need_review(self):
        for left, right in [
            ("InBody H2", "인바디 다이얼 H2"),
            ("아큐첵 인스턴트", "Accu-Chek Instant"),
            ("케어센스 에어", "케어센스 Air"),
            ("바로잰 Fit", "바로잰 핏"),
            ("튜브 (Tube) 프로", "Tube Pro"),
            ("N 프리미어 블루투스", "N Premier 블루투스"),
            ("메디위 BE-22", "골전도 음성증폭기 BE-22"),
            ("VA20", "대경플러스 원음 VA20"),
        ]:
            with self.subTest(left=left, right=right):
                self.assertEqual(pair(left, right)["level"], "review")

    def test_aliases_preserve_distinct_ids(self):
        a = {"id": "a", "name": "초록 에어", "aliases": ["Green Air"]}
        b = {"id": "b", "name": "Green Air"}
        self.assertEqual(match_pair(a, b)["level"], "review")
        self.assertIsNone(match_pair(a, a))
        self.assertIsNone(match_pair(a, dict(b, id=None)))
        self.assertIsNone(match_pair(a, dict(b, name="", slug="그린-에어")))

    def test_distinguishes_generations_accessories_and_ambiguous_names(self):
        for left, right in [
            ("HEM-7156", "HEM-7156T"),
            ("HEM-7156", "HEM-7156 T"),
            ("모델 AB-1234", "AB-1234 2세대"),
            ("오므론 HEM-7121", "Omron HEM-7121J"),
            ("브라운 IRT6525", "브라운 써모스캔 IRT6525KO"),
            ("브라운 귀체온계 (IRT-6030 / IRT-6510 / IRT-6520)", "IRT-6520"),
            ("H20N", "H20NWi"),
            ("InBody H2", "H2"),
            ("인바디 H2", "오므론 H2"),
            ("케어센스 에어", "케어센스 에어 2"),
            ("케어센스 에어", "케어센스 에어 검사지"),
            ("HEM-7121", "오므론 HEM-7121 커프"),
            ("BNT400", "BNT400 보호 케이스"),
            ("오므론", "오므론 (Omron)"),
            ("휴비딕 체온계", "휴비딕 비접촉 체온계"),
            ("브라운 귀 체온계", "브라운(Braun) 적외선 귀 체온계"),
            ("혈압계", "자동 전자 혈압계"),
            ("InBody", "인바디"),
        ]:
            with self.subTest(left=left, right=right):
                self.assertIsNone(pair(left, right))

    def test_conflicting_models_veto_shared_alias(self):
        a = {"id": "a", "name": "ABC-123", "aliases": ["Sample Air"]}
        b = {"id": "b", "name": "ABC-123T", "aliases": ["Sample Air"]}
        self.assertIsNone(match_pair(a, b))

    def test_hearing_grades_fittings_and_family_names_are_not_model_ids(self):
        for left, right in [
            ("스타키 Genesis AI 16", "스타키 제네시스 AI 16 IIC NW"),
            ("스타키 제네시스 AI 24 IIC NW", "정부지원보청기 제네시스AI 24 IIC NW"),
            ("Starkey Genesis AI 20", "Starkey Evolv AI 20"),
            ("오티콘 F300", "Oticon F300 / Zircon hearing-aid entry-level line"),
            ("오티콘 F300", "Oticon F300 계열"),
            ("올리브에어", "올리브 에어 (BK)"),
            ("ABC300 CIC", "ABC300 IIC"),
            ("ABC300 IIC", "ABC300 IIC NW"),
            ("오티콘 F500", "오티콘 F500 C"),
        ]:
            with self.subTest(left=left, right=right):
                self.assertIsNone(pair(left, right))
                self.assertIsNone(pair(right, left))

    def test_lens_variants_and_care_products_are_separate(self):
        for variant in ["토릭", "다초점", "for Astigmatism", "Multifocal", "세척액", "보존액"]:
            with self.subTest(variant=variant):
                self.assertIsNone(pair("알콘 TOTAL 30", "Alcon Total30 " + variant))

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
