"""Week-ahead checks on a fixed cohort, readable without a key or scripts."""
from collections import Counter
from html import escape
import json
from urllib.parse import quote

from plates import GENRANK, MODELS, SITE, answer_anchor, day, question_link
from split_followup import followups, saved_pool
from follow_evidence import evidence
from view_api import same_tracking

LABELS = {"id": "같은 ID", "model": "다른 ID · 같은 모델", "hold": "판정 보류", "missing": "표본 미확인"}


def home_link(site):
    cases = followups(site)
    if not cases or not cases[0]["items"]:
        return ""
    case = cases[0]
    counts = Counter(x["status"] for x in case["items"])
    title = (f'지난주 후보 {len(case["items"])}개 중 {counts["id"] + counts["model"]}개 재확인'
             if counts["id"] + counts["model"] else '지난주 후보의 이번 주 기록 확인')
    example = next((x for x in case["items"] if x["status"] == "model"), None)
    note = (f'같은 ID {counts["id"]}개 + 다른 ID의 같은 모델 {counts["model"]}개'
            if example else f'같은 ID {counts["id"]}개 · 판정 보류 {counts["hold"]}개')
    action = (f'{escape(example["before"]["name"])} 두 ID 대조하기' if example else
              f'{day(case["week"])} 주 · 1주 기준 대조하기')
    single = sum(len(rows) == 1 for rows in evidence(site, case)["by_id"].values())
    link = (f'<a class="weekly-check" href="/split/follow#w{case["week"]}-{case["length"]}.single">'
            f'AI 한 곳에만 나온 {single}개 검토하기</a>' if single else "")
    return f"""<a href="/split/follow" id="weekly-follow"><span><strong>{title}</strong>
<small>{note}</small></span><b>{action}</b></a>{link}"""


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


def _support(sources):
    if len(sources) < 2:
        return ""
    n = len(sources)
    title = f'다음 주 답변 근거 · AI {n}곳'
    links = []
    for row in sources:
        anchor = answer_anchor(row["week"], row["ai"], row["id"])
        text = escape(MODELS.get(row["ai"], row["ai"]))
        rank = str(row["rank"]) + "위" if row.get("rank") else "순위 없음"
        slug = quote(row["slug"], safe="")
        links.append(f'<a href="/answers/{slug}#{anchor}">{text} · {rank}</a>')
    return (f'<div class="ai-evidence"><strong>{title}</strong>'
            f'<div>{"".join(links)}</div></div>')


def _row(item, sources, opened=False):
    before, after, status = item["before"], item["after"], item["status"]
    label = LABELS[status]
    reason = ""
    if status == "hold":
        reason = '<p>제품 ID나 모델 연결이 불확실해 다시 나온 기기 수에서 제외했습니다.</p>'
    return (f'<details class="follow-row" data-status="{status}" data-sources="{_attr(sources)}" data-item="{_attr(item)}"'
            f'{" open" if opened else ""}><summary><strong>{escape(before["name"])}</strong>'
            f'<span>{label}{" · AI "+str(len(sources))+"곳" if sources else ""}</span></summary>'
            f'{_support(sources)}<div class="follow-pair">{_record(before)}{_record(after)}</div>'
            f'{reason}</details>')


def _section(site, case, personal=False):
    items = case["items"]
    counts = Counter(x["status"] for x in items) if not personal else Counter()
    matched = counts["model"] + counts["id"]
    length = case["length"]
    key = "saved" if personal else f'w{case["week"]}-{length}'
    meta = {k: v for k, v in case.items() if k != "items"}
    versions = " → ".join(map(escape, case["versions"]))
    alert = " · 두 주의 측정 방법이 다릅니다." if case["versions"][0] != case["versions"][1] else ""
    proof = evidence(site, case)
    sources = proof["by_id"]
    rows = "".join(_row(x, sources.get(x["before"]["id"], []), i == 0) for i, x in enumerate(items))
    check = ""
    if proof["ais"] and sources:
        single = sum(len(rs) == 1 for rs in sources.values())
        multi = len(sources) - single
        options = "".join(f'<option value="{escape(ai)}">{escape(MODELS.get(ai,ai))}</option>'
                          for ai in proof["ais"])
        check = f"""<div class="ai-check" id="{key}.single"{" hidden" if personal else ""}>
<p class="ai-finding" id="{key}.multi">다음 주에 AI 한 곳에서만 확인한 후보는 <strong>{single}개</strong>, 두 곳 이상은 <strong>{multi}개</strong>입니다.</p>
<div class="ai-options" hidden>
<div role="group" aria-label="다음 주에 언급한 AI 수"><button type="button" data-filter="single"></button>
<button type="button" data-filter="multi"></button></div>
<label>다음 주 답변에서 <select aria-label="다음 주에서 제외할 AI"><option value="">AI 한 곳 빼 보기</option>{options}</select></label>
</div>
<p class="ai-delta" role="status"></p>
</div>"""
    if personal:
        rows = f'<template id="saved-pool">{rows}</template>'
    controls = "".join(f'<button type="button" data-filter="{k}" aria-pressed="false">{v}</button>'
                       for k, v in (("all", "전체"), *LABELS.items()))
    model_anchor = f' id="{key}.model"' if counts["model"] else ""
    return f"""<section class="cohort" id="{key}" data-case="{_attr(meta)}"{" hidden" if personal else ""}>
<p class="dates"{model_anchor}>{case["week"]} 주 후보 · <span class="history-size">이전 {length}주 기준</span> → {case["next"]} 주 대조</p>
<h2>후보 <span class="base-count">{len(items) if not personal else ""}</span>개 중 <em>{matched}개</em> 다시 확인</h2>
<p class="tally">같은 ID {counts["id"]}개 · 다른 ID로 나온 같은 모델 {counts["model"]}개 · 판정 보류 {counts["hold"]}개 · 표본 미확인 {counts["missing"]}개</p>
<p class="sample">다음 주 허가 연결 {case["linked"]}회 / 등록명 {case["total"]}회<br>측정 버전 {versions}{alert}</p>
{check}
<div class="cohort-filter" role="group" aria-label="제품 ID 대조 결과" hidden>{controls}</div>
<div class="cohort-tools" hidden><span role="status"></span>
<button type="button" class="export-follow">CSV 저장</button><button type="button" class="share-follow">결과 링크 복사</button></div>
<div class="observations">{rows}</div>
</section>"""


def page(site):
    cases = followups(site)
    pool = saved_pool(site) if cases else None
    proof = ("세 구간 검산 기록" if cases and same_tracking(site) else "12월 31일 검산 기록")
    proof_path = "/genrank-api#follow-up" if site["weeks"] and site["questions"] else "/genrank-api"
    markup = '<p>연속 4주 자료와 같은 AI 구성이 필요합니다. 빠진 답변이 있으면 대조를 보류합니다.</p>'
    if cases:
        links = "".join(f'<a href="#w{c["week"]}-{c["length"]}" aria-label="{day(c["week"])} · 이전 {c["length"]}주">'
                        f'{c["week"][5:].replace("-", "/")} · {c["length"]}주</a>'
                        for c in cases)
        markup = (f'<nav class="cohort-menu" aria-label="후보를 고른 주와 대조 기간">{links}'
                  '<a href="#saved" hidden>내가 저장한 후보</a></nav>'
                  '<p id="follow-message" role="status" data-wait></p>'
                  '<noscript><p>세 기간의 저장 결과입니다. AI 선택과 CSV 저장은 자바스크립트를 켜면 사용할 수 있습니다.</p></noscript>'
                  + "".join(_section(site, c) for c in cases) + (_section(site, pool, True) if pool else "")
                  + f'<script id="ai-labels" type="application/json">{json.dumps(MODELS,ensure_ascii=False).replace("<", "&lt;")}</script>'
                  + '<script type="module" src="/static/followup.mjs"></script>')
    sources = "".join(f'<li>{question_link(slug, q["text"])}</li>' for slug, q in sorted(site["questions"].items()))
    body = f"""<section id="follow" class="hero">
<div class="follow-links"><a class="go-home" href="/#window-check">이번 주 후보 고르기</a>
<a href="{proof_path}">{proof}</a></div>
<h1>지난주 후보가 다시 나왔을까?</h1>
<p class="lead">후보를 고정하고 다음 주 답변에서 AI 한 곳을 빼 보세요. 추가 확인이 필요한 기기만 남습니다.</p>
{markup}
<section id="scope"><h2>어떻게 세었나요?</h2>
<p>다음 주에 같은 허가번호와 모델명을 언급한 AI 서비스를 셉니다. 한 서비스가 여러 질문이나 다른 이름으로 같은 모델을 언급해도 한 곳으로 셉니다. AI별로 대표 답변 한 건씩 연결합니다.</p>
<p>AI 한 곳을 빼는 실험은 후보와 허가 연결을 고정하고 다음 주의 해당 서비스만 제외합니다. 두 곳 이상에 나온 기기는 어느 한 곳을 빼도 남습니다. 서비스 수는 의학적 근거나 제품 성능을 나타내지 않습니다.</p>
<p>같은 제품 ID를 먼저 찾고, 다른 ID도 허가번호와 모델명이 모두 일치하면 같은 모델로 봅니다. 여러 번 나타나도 후보별로 한 번만 세고 대표 답변을 보여 줍니다.</p>
<p>표본 미확인은 연결된 자료에서 다시 확인하지 못했다는 뜻입니다. 실제 출시나 판매, 인기 변화를 뜻하지 않습니다.</p>
<p>이 화면은 GenRank.com API로 받은 저장 자료를 사용합니다. 12월 31일 실시간 대조 범위는 혈압계 질문 1개입니다. AI별 재등장 비교는 그 뒤에 저장 자료로 추가 계산했습니다.</p>
<p>최근 4주의 답변과 현재 허가 자료를 사용합니다. 이전 3주를 기준으로 고른 후보는 첫 화면에서 미리 저장해 두면 바로 다음 주에 대조할 수 있습니다.</p>
<details><summary>출처: GenRank.com 질문 {len(site["questions"])}개</summary><ul>{sources}</ul></details>
<a href="/genrank-api">GenRank API 검증 기록</a> · <a href="/split">평가 세트 점검</a></section></section>"""
    title = "의료 AI 평가 후보의 다음 주 재등장"
    return dict(title=f"{title} | {SITE}", html=body,
                description="지난주 의료기기 후보가 다음 주에 다시 나온 근거를 확인하세요. 다른 ID도 허가번호와 모델명으로 찾고, AI 한 곳을 빼면 빠지는 후보를 검토합니다.",
                cover="follow", kind="WebPage", category="", trail=[("/", "처음"), ("/split/follow", title)],
                sources=[GENRANK+"q/"+quote(slug, safe="") for slug in site["questions"]])
