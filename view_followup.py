"""Week-ahead checks on a fixed cohort, readable without a key or scripts."""
from collections import Counter
from html import escape
import json
from urllib.parse import quote

from plates import GENRANK, MODELS, SITE, answer_anchor, day, question_link
from split_followup import followups, saved_pool

LABELS = {"id": "같은 ID", "model": "다른 ID · 같은 모델", "hold": "판정 보류", "missing": "표본 미확인"}


def home_link(site):
    cases = followups(site)
    if not cases or not cases[0]["items"]:
        return ""
    case = cases[0]
    counts = Counter(x["status"] for x in case["items"])
    title = (f'지난주 후보 {len(case["items"])}개 중 {counts["id"] + counts["model"]}개가 다시 나왔습니다'
             if counts["id"] + counts["model"] else '지난주 후보의 이번 주 기록 확인')
    example = next((x for x in case["items"] if x["status"] == "model"), None)
    note = (f'다른 ID, 같은 모델 · {escape(example["before"]["name"])} → {escape(example["after"]["name"])}'
            if example else f'같은 ID {counts["id"]}개 · 판정 보류 {counts["hold"]}개')
    return f"""<a href="/split/follow" id="weekly-follow"><span><strong>{title}</strong>
<small>{note}</small></span><b>{day(case["week"])} 주 · 1주 기준 대조하기</b></a>"""


def _attr(data):
    return escape(json.dumps(data, ensure_ascii=False, separators=(",", ":")), quote=True)


def _record(row):
    if not row:
        return '<div class="absent">다음 주에 허가 자료와 연결된 답변에서는 확인할 수 없었습니다.</div>'
    anchor = answer_anchor(row["week"], row["ai"], row["id"])
    slug = quote(row["slug"], safe="")
    ai = escape(MODELS.get(row["ai"], row["ai"]))
    rank = str(row["rank"]) + "위" if row.get("rank") else "순위 없음"
    return (f'<div><a href="/answers/{slug}#{anchor}">{day(row["week"])} · {ai} {rank}</a>'
            f'<strong>{escape(row["name"])}</strong><code>{escape(row["id"])}</code>'
            f'<a href="/licences/{quote(row["device"], safe="")}">{escape(row["licence"])} · '
            f'{escape(row["code"] or "모델 미확인")}</a>'
            f'<p>{question_link(row["slug"], "출처: GenRank.com")}</p></div>')


def _row(item, opened=False):
    before, after, status = item["before"], item["after"], item["status"]
    label = LABELS[status]
    reason = ""
    if status == "hold":
        reason = '<p>제품 ID나 모델 연결이 불확실해 다시 나온 기기 수에서 제외했습니다.</p>'
    return (f'<details class="follow-row" data-status="{status}" data-item="{_attr(item)}"'
            f'{" open" if opened else ""}><summary><strong>{escape(before["name"])}</strong>'
            f'<span>{label}</span></summary><div class="follow-pair">{_record(before)}{_record(after)}</div>'
            f'{reason}</details>')


def _section(case, personal=False):
    items = case["items"]
    counts = Counter(x["status"] for x in items) if not personal else Counter()
    matched = counts["model"] + counts["id"]
    length = case["length"]
    key = "saved" if personal else f'w{case["week"]}-{length}'
    meta = {k: v for k, v in case.items() if k != "items"}
    versions = " → ".join(map(escape, case["versions"]))
    alert = " · 두 주의 측정 방법이 다릅니다." if case["versions"][0] != case["versions"][1] else ""
    rows = "".join(_row(x, i == 0) for i, x in enumerate(items))
    if personal:
        rows = f'<template id="saved-pool">{rows}</template>'
    controls = "".join(f'<button type="button" data-filter="{k}" aria-pressed="false">{v}</button>'
                       for k, v in (("all", "전체"), *LABELS.items()))
    return f"""<section class="cohort" id="{key}" data-case="{_attr(meta)}"{" hidden" if personal else ""}>
<p class="dates">{case["week"]} 주 후보 · <span class="history-size">이전 {length}주 기준</span> → {case["next"]} 주 대조</p>
<h2>후보 <span class="base-count">{len(items) if not personal else ""}</span>개 중 <em>{matched}개</em> 다시 확인</h2>
<p class="tally">같은 ID {counts["id"]}개 · 다른 ID로 나온 같은 모델 {counts["model"]}개 · 판정 보류 {counts["hold"]}개 · 표본 미확인 {counts["missing"]}개</p>
<p class="sample">다음 주 등록명 {case["total"]}회 중 허가 자료와 연결된 {case["linked"]}회 대조<br>측정 버전 {versions}{alert}</p>
<div class="cohort-filter" role="group" aria-label="결과 선택" hidden>{controls}</div>
<div class="cohort-tools" hidden><span role="status"></span>
<button type="button" class="export-follow">CSV 저장</button><button type="button" class="share-follow">결과 링크 복사</button></div>
<div class="observations">{rows}</div>
</section>"""


def page(site):
    cases = followups(site)
    pool = saved_pool(site) if cases else None
    markup = '<p>연속 4주 자료와 같은 AI 구성이 필요합니다. 빠진 답변이 있으면 대조를 보류합니다.</p>'
    if cases:
        links = "".join(f'<a href="#w{c["week"]}-{c["length"]}">{day(c["week"])} · 이전 {c["length"]}주</a>'
                        for c in cases)
        markup = (f'<nav class="cohort-menu" aria-label="후보를 고른 주와 대조 기간">{links}'
                  '<a href="#saved" hidden>내가 저장한 후보</a></nav>'
                  '<p id="follow-message" role="status"></p>'
                  + "".join(_section(c) for c in cases) + (_section(pool, True) if pool else "")
                  + f'<script id="ai-labels" type="application/json">{json.dumps(MODELS,ensure_ascii=False).replace("<", "&lt;")}</script>'
                  + '<script type="module" src="/static/followup.mjs"></script>')
    sources = "".join(f'<li>{question_link(slug, q["text"])}</li>' for slug, q in sorted(site["questions"].items()))
    body = f"""<section id="follow" class="hero">
<a class="go-home" href="/#window-check">이번 주 후보 고르기</a>
<h1>지난주 평가 후보가<br>다음 주에도 나왔을까?</h1>
<p class="lead">다음 주 전체 질문에서 같은 ID를 먼저 찾고, ID가 달라지면 허가번호와 모델명을 대조합니다.</p>
{markup}
<section id="scope"><h2>어떻게 세었나요?</h2>
<p>같은 제품 ID를 먼저 찾고, 다른 ID도 허가번호와 모델명이 모두 일치하면 같은 모델로 봅니다. 여러 번 나타나도 후보별로 한 번만 세고 대표 답변을 보여 줍니다.</p>
<p>표본 미확인은 연결된 자료에서 다시 확인하지 못했다는 뜻입니다. 실제 출시나 판매, 인기 변화를 뜻하지 않습니다.</p>
<p>이 화면은 GenRank.com API로 받은 저장 자료를 사용합니다. 12월 31일 실시간 대조 범위는 혈압계 질문 1개입니다.</p>
<p>최근 4주의 답변과 현재 허가 자료를 사용합니다. 이전 3주를 기준으로 고른 후보는 첫 화면에서 미리 저장해 두면 바로 다음 주에 대조할 수 있습니다.</p>
<details><summary>출처: GenRank.com 질문 {len(site["questions"])}개</summary><ul>{sources}</ul></details>
<a href="/genrank-api">GenRank API 검증 기록</a> · <a href="/split">평가 세트 점검</a></section></section>"""
    title = "의료 AI 평가 후보의 다음 주 재등장"
    return dict(title=f"{title} | {SITE}", html=body,
                description="지난주 의료기기 후보를 다음 주 AI 답변에서 찾습니다. 제품 ID가 바뀌어도 허가번호와 모델명을 대조하고 두 답변의 순위와 출처를 확인하세요.",
                cover="follow", kind="WebPage", category="", trail=[("/", "처음"), ("/split/follow", title)],
                sources=[GENRANK+"q/"+quote(slug, safe="") for slug in site["questions"]])
