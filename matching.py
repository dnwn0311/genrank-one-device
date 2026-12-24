"""Suggest pairs for human review from registered names and aliases only."""

from functools import lru_cache
import re
from typing import NamedTuple
import unicodedata


_DASHES = re.compile(r"[\u2010-\u2015\u2212_]")
_MODEL = re.compile(
    r"(?<![a-z0-9])(?:[a-z]{1,10}[ -]*\d{2,7}|[a-z]{1,3}-?\d)"
    r"(?:-?[a-z]{1,5}\d{0,3})?(?![a-z0-9])"
)
# A hearing aid's grade (such as "AI 24") can be shared by several fittings.
_GRADE = re.compile(r"AI\d+")
_FITTING = re.compile(r"(?<![a-z])(?:iic|cic|itc|ite|ric|bte|nw|rite|minirite)(?![a-z])")
_LENS = re.compile(r"난시|토릭|멀티포컬|다초점|원데이|한달용|한 달용|\b(?:toric|astigmatism|multifocal|daily|monthly)\b")
_FAMILY = re.compile(r"/|라인업|계열|시리즈|\b(?:line|lineup|series|family|range)\b")
_PAREN_CODE = re.compile(r"\(\s*([a-z]{1,2})\s*\)")
_ACCESSORY = re.compile(
    r"검사\s*(?:지|스트립)|시험지|테스트\s*스트립|채혈|탐침|덮개|필터|커프|리필|"
    r"교체용|보호대|거치대|케이스|배터리|충전기|부속품|소모품|부품|앱$|액세서리|설명서|"
    r"세척액|보존액|세정액|습윤액|식염수|보관함|"
    r"\b(?:strips?|lancets?|covers?|filters?|cuffs?|refills?|cases?|batter(?:y|ies)|chargers?|apps?)\b"
)
_GENERIC = re.compile(
    r"가정용|개인용|자동전자|자동|전자|비접촉식?|적외선|연속|스마트|디지털|"
    r"혈당\s*측정기|혈당계|혈압\s*측정기|혈압계|귀\s*체온계|체온계|체성분|체중계|보청기|의료기기|"
    r"팔뚝형|상완형|측정기|제품|모델|브랜드|시리즈|정품|"
    r"\b(?:digital|smart|monitor|thermometer|meter|device|series|model|scale|cgm)\b"
)
# Common product suffixes and bilingual brand spellings are separate from model codes.
_TERMS = {
    "핏": "fit", "에어": "air", "플러스": "plus", "프로": "pro", "미니": "mini",
    "맥스": "max", "울트라": "ultra", "프리미어": "premier", "라이트": "lite",
    "듀얼": "dual", "인스턴트": "instant", "가이드": "guide", "액티브": "active",
    "보이스": "voice", "다이얼": "dial", "스탠다드": "standard", "베이직": "basic",
}
_VARIANTS = re.compile(r"(?<![a-z])(?:plus|pro|max|ultra|mini|lite|premier|dual|voice)(?![a-z])")
_BRANDS = {
    "인바디": "inbody", "브라운": "braun", "오므론": "omron", "옴론": "omron",
    "아큐첵": "accuchek", "아큐-첵": "accuchek", "덱스콤": "dexcom", "케어센스": "caresens",
    "샤오미": "xiaomi", "시티즌": "citizen", "아이센스": "isens", "휴비딕": "hubdic",
    "스타키": "starkey", "오티콘": "oticon", "포낙": "phonak", "시그니아": "signia",
    "알콘": "alcon", "아큐브": "acuvue", "쿠퍼비전": "coopervision",
}
_VOCABULARY = _TERMS | _BRANDS
_QUALIFIERS = frozenset(_TERMS.values())
_MAKERS = frozenset(_BRANDS.values())


def _normal(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    text = _DASHES.sub("-", text).replace("+", " plus ")
    return " ".join(text.split())


def _terms(text):
    for korean, english in _VOCABULARY.items():
        text = text.replace(korean, f" {english} ")
    return text


def _codes(names):
    return frozenset(re.sub("[ -]", "", code).upper() for name in names for code in _MODEL.findall(name))


def _variants(text):
    """Keep both alternative spellings in '브랜드 (Brand) 모델'."""
    yield text
    for match in re.finditer(r"([가-힣]+|[a-z]+)\s*\(([^()]+)\)", text):
        first, other = match.groups()
        if not re.fullmatch("[가-힣]+|[a-z]+", other):
            continue
        if first.isascii() == other.isascii():
            continue
        for word in (first, other):
            yield text[:match.start()] + word + text[match.end():]


def _keys(names):
    keys = set()
    for name in names:
        for form in _variants(name):
            text = _terms(_GENERIC.sub(" ", form))
            parts = re.findall(r"[가-힣]+|[a-z]+|\d+", text)
            # Require a product qualifier in addition to the maker or general device class.
            if len(parts) < 2 or set(parts) <= _QUALIFIERS or set(parts) <= _MAKERS:
                continue
            if not re.search(r"\d", text) and not set(parts) & _QUALIFIERS:
                continue
            key = "".join(parts)
            if len(key) >= 4:
                keys.add(key)
    return frozenset(keys)


class _Profile(NamedTuple):
    codes: frozenset
    makers: frozenset
    qualifiers: frozenset
    suffixes: frozenset
    numbers: tuple
    generation: tuple
    fittings: frozenset
    lens_features: frozenset
    parenthetical: frozenset
    keys: frozenset


@lru_cache(maxsize=2048)
def _profile(labels):
    """One parse per distinct label set, even when the catalog is compared pairwise."""
    if not labels:
        return None
    names = tuple(_normal(s) for s in labels)
    title = names[0]
    if _ACCESSORY.search(title) or _FAMILY.search(title):
        return None
    codes = _codes(names)
    if len(codes) > 1:
        return None
    text = _terms(title)
    match = _MODEL.search(text)
    tail = text[match.end():] if match else ""
    if re.search(r"[,·]\s*\d", tail) or re.match(r"\s+[a-z]\d?\b", tail):
        return None
    return _Profile(
        codes=codes,
        makers=_MAKERS.intersection(re.findall("[a-z]+", text)),
        qualifiers=frozenset(_VARIANTS.findall(text)),
        suffixes=frozenset(_VARIANTS.findall(tail)),
        numbers=tuple(re.findall(r"\d+", title)),
        generation=tuple(re.findall(r"\d+\s*세대|gen(?:eration)?\s*\d+|(?<=\s)v\d+", title)),
        fittings=frozenset(_FITTING.findall(title)),
        lens_features=frozenset(_LENS.findall(title)),
        parenthetical=frozenset(_PAREN_CODE.findall(title)),
        keys=_keys(names) if not codes else frozenset(),
    )


def _labels(entity):
    labels = [entity.get("name"), *(entity.get("aliases") or [])]
    return tuple(s for s in labels if isinstance(s, str) and s.strip())


def match_pair(a, b):
    """Return a candidate and a human-readable reason, never a merge decision."""
    if not a.get("id") or not b.get("id") or a["id"] == b["id"]:
        return None
    left, right = _profile(_labels(a)), _profile(_labels(b))
    if not left or not right or left.generation != right.generation:
        return None
    if left.fittings != right.fittings or left.lens_features != right.lens_features:
        return None
    if left.parenthetical != right.parenthetical:
        return None
    if left.makers and right.makers and left.makers.isdisjoint(right.makers):
        return None

    # Never bridge a model conflict via a shared generic alias.
    if left.codes != right.codes or left.suffixes != right.suffixes:
        return None
    if left.codes:
        code = next(iter(left.codes))
        if _GRADE.fullmatch(code):
            return None
        if len(code) < 4:
            if not left.makers & right.makers or left.qualifiers != right.qualifiers:
                return None
            return {"level": "review", "reason": f"브랜드가 같고 짧은 모델 코드({code})도 같습니다. 세부 모델을 확인하세요."}
        if left.qualifiers != right.qualifiers:
            return {"level": "review", "reason": f"모델 코드({code})는 같지만 제품군 수식어가 달라 확인이 필요합니다."}
        if len(code) == 4 and not left.makers & right.makers:
            return {"level": "review", "reason": f"짧은 모델 코드({code})가 같습니다. 제조사와 세부 모델을 확인하세요."}
        return {"level": "strong", "reason": f"두 등록명 또는 별칭에 같은 모델 코드({code})가 있습니다."}

    if left.numbers != right.numbers or left.qualifiers != right.qualifiers:
        return None
    if left.keys & right.keys:
        return {"level": "review", "reason": "등록명이나 별칭의 한영 표기와 띄어쓰기를 맞추면 제품명이 일치합니다."}
    return None
