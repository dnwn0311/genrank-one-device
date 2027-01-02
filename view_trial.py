"""A retrospective, question-matched one-week check on the archived panel."""
from html import escape
import json

from continuity import _digest
from plates import GENRANK, MODELS, SITE, question_link, answer_anchor
from preregister import experiment
from view_continuity import _trace, _date, _text

PATH = "/continuity/trial"


def _prepare(site):
    result = experiment(site)
    if result:
        names = {c["slug"]:site["questions"][c["slug"]]["text"] for c in result["cases"]}
        for c in result["cases"]:
            a = next(a for a in site["questions"][c["slug"]]["answers"]
                     if a["week"] == result["weeks"][-1] and a["model"] == c["ai"])
            c["coverage"] = [len(a["names"]),a.get("total",len(a["names"]))]
        result["stamp"] = _digest([result, names])[:12]
        # Featured historical example, never a random draw or a prospective forecast.
        result["cases"].sort(key=lambda c:(c["code"] != "HEM-7180", c["name"]))
    return result


def _ribbon(c, weeks):
    cells = "".join(f'<li><time>{_date(r)}</time><b>{r["rank"] or "–"}위</b></li>' for r in c["rows"])
    return f'<ol class="t-weeks" aria-label="주별 답변 순위">{cells}<li><time>{weeks[-1][5:].replace("-", "/")}</time><b>?</b></li></ol>'


def _name(c):
    name = c["name"]
    return name if c["code"].lower() in name.lower() else name + " · " + c["code"]


def challenge(site):
    data = _prepare(site)
    if not data:
        return ""
    c = data["cases"][0]
    href = PATH + "#" + data["stamp"] + "." + c["key"] + "."
    return f"""<a hidden class="t-return" href="/continuity/check#watch" data-brief></a><section class="t-home">
<div class="t-about"><p>의료 AI 연구용 · 한 주 가리기</p>
<h1>3주 내내 보인 기기,<br>4주째도 나올까요?</h1>
<p>매주 같은 질문과 AI로 의료기기 기록을 비교하세요. 마지막 주 답변은 잠시 가렸습니다.</p></div>
<div class="t-paper"><h2>{escape(_name(c))}</h2>
<p>{escape(site['questions'][c['slug']]['text'])} · {_text(c)}</p>
{_ribbon(c, data["weeks"])}
<p class="t-label">같은 질문과 AI에서 다시 확인될까요?</p>
<div class="t-picks"><a href="{href}yes">다시 확인</a><a href="{href}no">미확인</a></div></div>
<nav><a href="{PATH}">모델 {len(data['cases'])}개 보기</a><a href="/continuity/check#watch" data-board>여러 모델 추적</a>
<a href="#continuity">이름 바뀐 기록 잇기</a></nav>
<p class="t-origin">{data["weeks"][0][:4]}년 · 시작 주 기준 · {question_link(c['slug'], "출처: GenRank.com")}</p></section>"""


def _case(c, last):
    def row(r):
        return [r["rank"], _trace(r), r["id"], r["ai"], r["slug"], r["name"]]
    return dict(key=c["key"], code=c["code"], name=_name(c), licence=c["licence"],
                slug=c["slug"], ai=c["ai"], rows=[row(r) for r in c["rows"]],coverage=c["coverage"],
                control='/answers/'+c["slug"]+'#'+answer_anchor(last,c["ai"],""),
                found=row(c["found"]) if c["found"] else None, result=c["result"])


def _body(site, data):
    all_cases = data["cases"]
    weeks = data["weeks"]
    pool = [c for c in all_cases if c["result"] != "hold"]
    n = len(pool)
    fixed = sum(c["result"] in ("same","alias") for c in pool)
    one_q = sum(c["result"] == "other" and c["found"]["slug"] == c["slug"] for c in pool)
    diff = sum(c["result"] == "other" for c in pool)
    summary = (f'같은 질문·AI에서 {fixed}/{n}개, 전체 답변에서 {fixed+diff}/{n}개를 확인했습니다. '
               f'범위를 넓힌 차이는 {100*diff/n:.1f}%p입니다.' if n else "비교할 수 있는 모델이 없습니다.")
    linked = [c for c in pool if c["coverage"][0]]
    sensitivity = ""
    if len(linked)<n:
        msg = f'고정 답변에 허가 자료와 연결된 등록명이 하나도 없는 모델이 {n-len(linked)}개입니다. 예상 판정은 보류합니다.'
        if linked:
            m = len(linked)
            broad = sum(c["result"] != "missing" for c in linked)
            msg += f' 이 모델을 빼면 같은 질문·AI에서 {fixed}/{m}개, 전체 답변에서 {broad}/{m}개입니다.'
        sensitivity = f'<p class="t-coverage">{msg}</p>'
    payload = dict(weeks=weeks, stamp=data["stamp"], cases=[_case(c,weeks[-1]) for c in all_cases],
                   ai=MODELS, questions={k:q["text"] for k,q in site["questions"].items()})
    options = "".join(f'<option value="{c["key"]}">{escape(_name(c))}</option>' for c in all_cases)
    first = all_cases[0]
    raw = escape(json.dumps(payload, ensure_ascii=False, separators=(",", ":")),quote=True)
    return f"""<div id="trial" class="t-page c-book" data-trial="{raw}">
<nav><a href="/" aria-label="첫 화면으로">처음으로</a><a data-source href="{GENRANK}q/{first["slug"]}">GenRank 원문</a><a href="/continuity/check#watch" data-board>여러 모델 추적</a></nav>
<h1>4주째도 나올까요?</h1>
<p class="t-sub">{weeks[0]} ~ {weeks[-1]} 시작 주</p>
<p data-notice role="status">모델 선택을 준비 중입니다. 아래에서 전체 결과를 볼 수 있습니다.</p>
<div class="t-paper">
<label for="t-model">앞 3주 연속 확인한 모델 {len(all_cases)}개</label>
<select id="t-model" disabled>{options}</select>
<p data-prompt>{escape(site["questions"][first["slug"]]["text"])} · {_text(first)}</p>
{_ribbon(first,weeks)}
<div data-covered hidden><p class="t-label">같은 질문과 AI에서 다시 확인될까요?</p>
<div class="t-picks"><button data-guess="yes">다시 확인</button><button data-guess="no">미확인</button></div></div>
<div data-outcome hidden>
<p data-pred></p><h2 tabindex="-1"></h2><p data-why></p>
<p data-coverage></p>
<div class="t-ref"></div>
<div class="t-picks"><button data-trial-pin>다음 주 추적</button><button data-replay>결과 링크 복사</button></div>
</div></div>
<div class="t-switch" hidden><button data-next-case>다른 모델 보기</button><button data-reset>다시 가리기</button></div>
<details class="t-audit" hidden><summary>4주 근거와 등록명 대조</summary><div></div></details>
<section class="t-peers" hidden>
<h2>같은 조건의 모델 비교</h2><p data-peer-title></p>
<div data-peers></div><button data-pin-selected>선택한 모델 추적</button>
<p data-stored role="status"></p>
</section>
<section class="t-result" hidden><h2>조건을 풀면 몇 개가 더 보일까요?</h2>
<div class="t-sums">{''.join(f'<p><span>{label}</span><b>{v}개</b></p>' for label,v in
[("같은 질문·AI",fixed), ("AI 제한 해제",fixed+one_q), ("모든 답변",fixed+diff)])}</div>
<p>{summary}</p>{sensitivity}
<div data-exceptions></div>
<button data-export>전체 검산 CSV</button></section>
<details class="t-notes"><summary>전체 결과와 선정 방법</summary>
<p>{summary} 보류 {len(all_cases)-n}개는 분모에서 제외했습니다.</p>{sensitivity}
<p>허가번호와 모델명이 같은 등록 제품을 묶고 앞 3주 내내 나타난 질문과 AI 한 쌍을 고정했습니다. 여러 쌍이면 ID가 유지된 조합을 우선하고 질문 주소, AI 식별자, 제품 ID 순으로 골랐습니다.</p>
<p>네 번째 주는 선정 뒤에 대조합니다. 미확인은 허가 자료와 연결된 제품에 한합니다. 이름이 다르거나 ID가 바뀌어도 같은 모델로 세므로 세부 제품의 동일성은 별도로 확인하세요.</p>
<p>지난 자료를 이용한 연습입니다. 미래 예측 성능이나 의료기기 성능을 평가하지 않습니다. 순위는 각 AI 답변 안에서의 순서입니다.</p>
{question_link(first["slug"], "첫 사례 출처: GenRank.com")} · <a href="/genrank-api">API 검증 기록</a></details>
<script type="module" src="/static/trial.mjs"></script></div>"""


def page(site):
    data = _prepare(site)
    html = _body(site,data) if data else ('<div class="c-book"><h1>한 주 가리고 검산</h1>'
            '<p>연속된 답변이나 비교할 모델이 부족합니다.</p><a href="/continuity">4주 기록 보기</a></div>')
    return dict(html=html, title=f"의료 AI 답변 한 주 가리고 재등장 검산 | {SITE}",
                description="앞 3주에 나온 의료기기를 다음 주에도 같은 질문과 AI에서 찾을 수 있는지 예상하고, 실제 답변과 비교하세요.",
                cover="trial",category="",kind="WebPage",trail=[("/", "처음"),("/continuity","4주 검토"),(PATH,"한 주 가리기")],
                sources=[GENRANK+"q/"+s for s in site.get("questions",{})])
