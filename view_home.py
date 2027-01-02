"""The home page: this week's example, the comparison form and the lists."""

from html import escape
import json
from pathlib import Path
from urllib.parse import quote, urlencode
from model_audit import audit_cases
from view_reversals import opening
from view_split import home_split
from view_continuity import preview
from view_trial import challenge
from view_api import shortcut
from plates import MODELS

from plates import (GENRANK, MFDS, SITE, day, link, question_link, fold, latest, headline, plate_of, stage,
                    device_stage, answer_list, featured, pair_count, ai, comparison_answers, model_overlap)

# Names that look alike but carry different numbers.
LOOKALIKES = [("14-897", "22-4114"), ("22-4803", "23-4845"), ("18-52", "18-51")]
# Only these questions have a separate model-level review. A licence can cover several models.
REVIEWS = {
    "health-monitors-best-glucose-2": ("baro", "바로잰 Fit"),
    "health-monitors-best-thermometer": ("hfs", "휴비딕 HFS-1000"),
    "health-contacts-best-general-2": ("alcon", "알콘 TOTAL30"),
}
WHEN = ('<p class="when">허가번호는 식약처가 의료기기를 허가할 때 주는 번호입니다. '
        '사기 전에 두 제품의 번호를 겹쳐 보세요.</p>')
WHERE = ("쇼핑몰 화면 아래 ‘상품정보 제공고시’의 허가·신고 번호 칸, 제품 상자의 옆면이나 바닥, 기기 뒷면에 있습니다. "
         "‘제허’, ‘수인’ 같은 앞 글자까지 적어 주세요.")


def side(name, label, example, key, extra="", after=""):
    """One product: a title or number, and a field for the number when the title is not enough."""
    return f"""<div class="side"><div class="row"><label for="{name}">{label}</label>{extra}<button type="button" data-clear="{name}" aria-label="{label} 지우기" hidden>지우기</button></div>
<input id="{name}" name="{name}" maxlength="400" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="{key}" list="names" placeholder="{example}">
<div class="boxno" hidden><label for="n{name}">{label}의 허가번호</label><input id="n{name}" name="n{name}" maxlength="60" autocomplete="off" enterkeyhint="go" placeholder="예: 수인 22-4114호" aria-describedby="where-{name}">
<p class="fine" id="where-{name}">{WHERE}</p></div>{after}</div>"""


def mine(site):
    public = [{k: d.get(k) for k in ("slug", "licence", "kind", "maker", "ended") if d.get(k)}
              | {"plates": [{k: p.get(k) for k in ("name", "model", "seller", "match")} for p in d["plates"]]}
              for d in site["devices"].values()]
    data = json.dumps(public, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    names = "".join(f'<option value="{escape(p["name"])}" label="{escape(d.get("licence") or "")}">' for d in public for p in d["plates"])
    keep = ('<label class="keep" data-script hidden><input type="checkbox" data-keep checked><span>이 제품을 이 브라우저에만 기억하기. 체크를 풀면 지웁니다.</span></label>'
            '<p class="note" role="status" data-warn hidden></p>')
    swap = '<button type="button" data-swap data-script hidden>서로 바꾸기</button>'
    # Without the register files a number outside our list is said to be unknown here, not to have failed.
    register = " data-register" if (Path(__file__).resolve().parent / "static/registry/index.json").exists() else ""
    return f"""<section id="mine" class="band"><h2>지금 보고 있는 두 제품을 겹쳐 보세요</h2>
<p>상품 제목이나 허가번호를 붙여 넣으세요. 상자를 받았다면 뒷면의 번호도 넣어 보세요. 번호가 다르면 판매처에 물어보고, 같아도 모델명까지 맞춰 보세요.</p>
<form data-compare{register} data-official="{escape(MFDS)}" action="#mine">{side("a", "첫 번째 제품", "케어센스 에어 또는 제허 23-690호", "next", after=keep)}
{side("b", "두 번째 제품", "바로잰 Fit 15일 1개", "go", swap)}
<datalist id="names">{names}</datalist><button class="main" type="submit">두 제품 비교하기</button></form>
<p class="note wait" data-wait role="status" hidden></p>
<div id="outcome"><p id="answer" role="status"></p><div id="shown"></div></div>
<template id="pair">{stage()}</template><script type="application/json" id="devices">{data}</script>
{comparison_answers(site)}<script type="module" src="/static/compare-loader.mjs"></script>
<noscript><p>이 기능은 자바스크립트가 필요합니다. 아래 허가번호 목록에서 제품을 찾아볼 수 있습니다.</p></noscript></section>"""


def lookalikes(site):
    found = [(site["devices"].get(x), site["devices"].get(y)) for x, y in LOOKALIKES]

    def row(a, b):
        names = [d["plates"][0]["name"] for d in (a, b)]
        lines = "".join(f'<p>{escape(name)} <span>{escape(d["licence"])}{f'<br>{d["ended"]} 취하' if d.get("ended") else ""}</span></p>' for name, d in zip(names, (a, b)))
        return f'<li><div>{lines}</div><a href="/?{escape(urlencode(dict(a=names[0], b=names[1])))}#answer" aria-label="{escape(", ".join(names))} 겹쳐 보기">겹쳐 보기</a></li>'
    rows = "".join(row(a, b) for a, b in found if a and b)
    return (f'<section class="band list alike"><h2>이름은 비슷한데 허가번호가 다른 기기</h2>'
            f'<p>한 글자나 한 단어 차이로 허가가 다릅니다.</p><ul>{rows}</ul></section>') if rows else ""


def directory(site):
    kinds = {}
    for d in site["devices"].values():
        kinds.setdefault(d["kind"], []).append(d)
    blocks = "".join(
        f'<details><summary>{escape(kind)} <span>{len(items)}건</span></summary><ul>' + "".join(
            f'<li><a href="/licences/{d["slug"]}">{escape(", ".join(p["name"] for p in d["plates"]))}</a>'
            f'<span>{escape(d["licence"] or "허가번호 미확인")}{" 취하" if d.get("ended") else ""}</span></li>' for d in items) + "</ul></details>"
        for kind, items in kinds.items())
    return (f'<section id="licences" class="band list"><h2>허가번호를 확인한 기기 {len(site["devices"])}건</h2>'
            f'<p>{day(site["checkedOn"])}에 식약처 목록과 맞춰 봤습니다.</p>{blocks}</section>')


def review_example(site):
    """Keep the example only while both model numbers and the alternate name are verified."""
    items = site["devices"].get("23-690", {}).get("plates", [])
    models = {p["name"]: p["model"] for p in items if p.get("model")}
    if not (models.get("케어센스 에어") and models.get("바로잰 Fit")
            and models["케어센스 에어"] != models["바로잰 Fit"]
            and any(p["name"] == "바로잰 Fit" and "바로잰 핏" in p["match"] for p in items)):
        return ""
    return ('<p class="review-example">케어센스 에어와 바로잰 Fit은 허가번호가 같아도 모델이 다르고, '
            '‘바로잰 Fit’과 ‘바로잰 핏’은 한 모델의 두 등록명입니다. '
            '<a href="/demo/baro">연구 작업대에서 바로잰 언급 수 다시 세기</a></p>')


def question_index(site):
    """Every question, the ones with overlapping licences first."""
    if not site["questions"]:
        return ""
    counted = sorted(((*pair_count(site, slug), slug, q["text"]) for slug, q in site["questions"].items()),
                     key=lambda x: (-x[0], x[3]))
    hits, answers = map(sum, zip(*(pair_count(site, slug, every_week=True) for slug in site["questions"])))
    every = [a for q in site["questions"].values() for a in q["answers"]]
    known, named = sum(len(a["names"]) for a in every), sum(a["total"] for a in every)

    ended = sum(any(site["devices"][n["device"]].get("ended") for n in a["names"]) for a in every)
    gone = f" 허가가 취하된 제품을 답한 것도 {ended}건입니다." if ended else ""
    week = site["weeks"][-1]
    stamp = f'<time datetime="{week}">{day(week)} 주</time>'

    def question_row(hit, total, slug, text):
        now = latest(site["questions"][slug], site["weeks"])
        checked = f'이름 {sum(a["total"] for a in now)}개 중 {sum(len(a["names"]) for a in now)}개 확인'
        result = "정상 답변 없음" if not total else f"AI {total}곳 중 {hit}곳" if hit else "겹침 없음"
        review = ""
        if slug in REVIEWS:
            code, model = REVIEWS[slug]
            review = link("/review/" + code, model + " 주간 언급 수 비교")
        source = GENRANK + "q/" + quote(slug, safe="")
        return (f'<li><div>{link("/answers/" + slug, text)}<small>{checked}</small>{review}</div>'
                f'<div class="question-source"><span>{result}</span>{stamp}'
                f'<a href="{source}" aria-label="GenRank 원문 · {escape(text)}">GenRank 원문</a></div></li>')

    rows = "".join(question_row(*row) for row in counted)
    return (f'<section class="band list questions"><h2>질문 {len(counted)}개를 허가번호로 다시 세기</h2>'
            f'<p>{day(site["weeks"][0])} 주부터 {day(week)} 주까지 정상 답변 {answers}건 중 {hits}건이 '
            f'허가번호가 같은 제품을 둘 이상 답했습니다.{gone} '
            f'답변에 나온 이름 {named:,}개 중 허가번호를 확인한 {known:,}개만 센 것이라, 나머지에도 겹치는 제품이 있을 수 있습니다.</p>'
            f'<ul>{rows}</ul></section>')


def model_check(cases):
    """Publish the denominators and traceable, model-level evidence, never raw answer text."""
    if not cases:
        return ""
    data = json.dumps({"cases": cases, "labels": MODELS}, ensure_ascii=False,
                      separators=(",", ":")).replace("<", r"\u003c")
    # A single answer may include several licences. Count each (question, week, AI) once.
    affected = {(c["slug"], w["week"], h["ai"]) for c in cases for w in c["weeks"] for h in w["hits"]}
    lost = sum(len(h["models"]) - 1 for c in cases for w in c["weeks"] for h in w["hits"])
    return f"""<section id="model-check" aria-labelledby="model-title">
<div class="audit-head"><h2 id="model-title">허가번호별로 첫 모델만 남기면?</h2>
<p>최근 {len(cases[0]["weeks"])}주 동안 답변 <b>{len(affected)}건</b>에서 모델 언급 <b>{lost}개</b>가 빠집니다.</p></div>
<p class="audit-help">주간 보고서를 쓰기 전에 집계 방식을 바꿔 보세요. 답변마다 모델명을 확인한 순서로 세며, 원본과 판정 기록은 그대로 둡니다.</p>
<div id="audit-live" hidden>
<div class="audit-pick"><label for="audit-case">질문과 허가번호</label>
<select id="audit-case" aria-describedby="audit-question"></select></div>
<p id="audit-question"></p>
<div class="audit-weeks" role="group" aria-label="측정 주 선택"></div>
<div id="audit-summary" aria-live="polite" aria-atomic="true"></div>
<button type="button" id="audit-toggle" aria-pressed="false" aria-controls="audit-rows">첫 모델만 남기기</button>
<div id="audit-rows"></div>
<div id="audit-change"></div>
<p class="audit-hint">질문·허가번호·기준 주 한 세트를 이 브라우저에 저장합니다. 최근 4주 안에서 비교할 수 있습니다.</p>
<div class="audit-buttons"><button type="button" id="audit-pin">다음 주와 비교</button>
<button type="button" id="audit-csv">전체 기간 CSV</button></div>
<p id="audit-status" role="status"></p>
<p class="audit-foot"><a id="audit-source">출처: GenRank.com</a>
<a id="audit-trace">답변과 등록 ID</a>
<a id="audit-licence">허가 근거</a></p></div>
<p id="audit-fallback" class="fine">실험을 열려면 자바스크립트와 연결 상태를 확인하고 새로고침하세요. 아래에서 질문별 집계는 바로 확인할 수 있습니다.</p>
<details class="audit-method"><summary>GenRank.com API 자료와 집계 방법</summary>
<p>측정이 끝난 주를 <code>GET /api/v2/runs</code>에서 찾고, <code>GET /api/v2/questions/{{slug}}/results</code>로 질문별 응답을 수집합니다. 이 화면은 저장된 자료로 계산합니다.</p>
<p>정상 답변에서 식약처 허가 자료에 연결한 등록명만 대조합니다. 한 번호 안에서 같은 모델의 여러 표기는 한 번만 셉니다. 모델이 불분명하면 제외합니다. 전체 답변 수는 질문·주·AI별로 한 번만, 빠진 모델 수는 해당 답변의 허가번호별로 셉니다.</p>
<p><a href="https://www.genrank.com/data/api">공식 API 문서</a> · <a href="/genrank-api#send">인증 요청 코드</a> · <a href="/genrank-api#records">수집한 자료</a></p></details>
<script type="application/json" id="model-data">{data}</script></section>"""


def page(site):
    week = day(site["weeks"][-1]) + " 주" if site["weeks"] else ""
    pick = featured(site)
    cases = audit_cases(site)
    intro = opening(site)
    fresh = home_split(site, jump=bool(intro))
    has_intro = bool(fresh or intro)
    if fresh:
        intro = fresh + intro.replace("<h1>", "<h2>").replace("</h1>", "</h2>")
        if 'id="new-model"' in fresh:
            lead = preview(site)
            if lead:
                trial = challenge(site)
                if trial:
                    lead = lead.replace("<h1>", "<h2>").replace("</h1>", "</h2>")
                intro = trial + lead + intro.replace("<h1>", "<h2>").replace("</h1>", "</h2>")
    else:
        intro = shortcut(site) + intro
    extra = ""
    if pick:
        f, slug, answer, key = pick
        device, group = site["devices"][key], f["rows"][key]
        a, b = (plate_of(device, name) for name in list(group)[:2])
        names = (group[a["name"]], group[b["name"]])
        q = site["questions"][slug]
        rows = latest(q, site["weeks"])

        def both(answers):
            return sum({a["name"], b["name"]} <= fold(x)["rows"].get(key, {}).keys() for x in answers)
        month = [x for x in q["answers"] if x["status"] == "ok"]
        others = "".join(f'<li>{escape(", ".join(n.values()))} <span>{escape(site["devices"][d]["licence"] or "")}</span></li>'
                         for d, n in f["rows"].items() if d != device["slug"])
        kinds = {site["devices"][d]["kind"] for d in f["rows"]}
        what = f'{escape(device["kind"])} ' if len(kinds) == 1 and not f["unknown"] else ""
        cases.sort(key=lambda c: (c["slug"], c["device"]) != (slug, key))
        hero = (f'<section class="hero"><p class="sample-source">{ai(answer)}의 {week} 답변'
                f'<span>출처: {question_link(slug, "GenRank.com")}</span></p>'
                f'<h1>같은 허가번호, 같은 모델일까요?</h1>'
                f'<p class="when">“{escape(q["text"])}”에 함께 나온 두 제품입니다.</p>'
                f'<h2 class="unseen">명판</h2>{device_stage(device, a, b, names, home=True, audit=bool(cases))}</section>')
        extra = (f'<details class="list answer-origin"><summary>AI가 답한 {what}{headline(f)}</summary>'
                 f'{WHEN}<ul class="others">{others}</ul><p class="fine">{week} {ai(answer)} · '
                 f'{question_link(slug)}</p></details>')
        week_list = (
            f'<section class="band list"><h2>같은 주, AI {len(rows)}곳 중 {both(rows)}곳이 이 두 제품을 함께 답했습니다</h2>'
            f'<p>4주 동안 정상 답변 {len(month)}건 중 {both(month)}건이 그랬습니다.</p>'
            f'<details><summary>AI {len(rows)}곳이 답한 이름과 허가번호</summary>{"".join(answer_list(site, x) for x in rows)}</details>'
            f'<p class="fine">{week} 측정 · {question_link(slug)} · <a href="/answers/{slug}">4주 답변 모두 보기</a></p></section>')
    else:
        device = next(d for d in site["devices"].values() if len(d["plates"]) > 1)
        a, b = device["plates"][:2]
        week_list = ""
        hero = (f'<section class="hero"><h1>이름은 둘, 식약처 허가번호는 하나</h1>{WHEN}'
                f'<p class="ask">AI가 따로 부르는 두 제품의 명판을 겹쳐 보세요. 같은 줄은 검게 합쳐지고, 다른 줄은 두 색으로 남습니다.</p><h2 class="unseen">명판</h2>{device_stage(device, a, b)}</section>')
    desc = (f'{a["name"]}, {b["name"]}. 식약처 허가번호는 둘 다 {device["licence"]}입니다. '
            "AI가 알려 준 의료기기 두 개를 사기 전에 명판처럼 겹쳐 같은 항목과 다른 항목을 확인하세요.")
    if has_intro:
        hero = hero.replace("<h1>", '<h2 class="plate-title">').replace("</h1>", "</h2>")
        desc = "의료 AI 연구자가 같은 답변을 모델별로 세거나 허가번호별로 묶을 때 어떤 제품의 언급이 빠지는지 검산합니다. 답변별 등록 ID와 허가 근거를 확인하고 주간 비교를 저장하세요."
    topic = "의료 AI 평가 후보에서 중복 기기 찾기" if fresh else "AI가 답한 의료기기, 허가번호로 다시 세기"
    if 'id="continuity"' in intro and 'id="weekly-follow"' in fresh:
        topic = "의료 AI 평가 후보의 4주 기록 잇기와 지난주 후보 추적"
        desc = ("GenRank.com API 답변에서 허가 자료에 연결된 등록명만 대조합니다. "
                "제품 ID가 달라진 기기의 네 주 기록을 잇고, 지난주 후보가 이번 주에도 언급됐는지 확인해 분석 세트를 저장하세요.")
    elif 'id="weekly-follow"' in fresh:
        topic = "의료 AI 평가 후보 고르기와 지난주 후보 추적"
        desc = ("의료 AI 평가에 쓸 기기를 고르고 지난주 후보를 AI가 이번 주에도 언급했는지 검산하세요. "
                "GenRank.com API 답변 중 식약처 허가 자료에 연결된 등록명만 제품 ID, 허가번호, 모델명으로 대조합니다.")
    elif fresh:
        desc = "의료 AI 평가 자료에서 처음 등장한 등록 ID를 과거 질문과 대조합니다. 허가번호와 모델명으로 중복을 찾고, 자동 판정과 동료의 검토가 일치하는 후보만 저장하세요."
    overlap = model_overlap(site, review_example(site))
    return dict(title=f"{SITE} | {topic}", description=desc,
                html=intro + hero + extra + model_check(cases) + overlap + mine(site) + week_list + question_index(site) + lookalikes(site) + directory(site),
                cover="research" if fresh else device["slug"], kind="WebSite", category="",
                sources=[GENRANK + "q/" + quote(s, safe="") for s in site["questions"]])
