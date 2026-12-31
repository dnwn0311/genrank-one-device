"""Server-render the public route from real, fixed source files and the same snapshot as the home page."""
from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
import re
import textwrap
from urllib.parse import quote

from plates import GENRANK, SITE, MODELS, answer_anchor, question_link
from view_detail import _file_time
from split_sensitivity import QUESTION, OMITTED

ROOT = Path(__file__).resolve().parent
REPO = "https://github.com/dnwn0311/genrank-one-device"
RUN_ID = "52887281110"
RUN = f"{REPO}/actions/runs/{RUN_ID}"
JOB = f"{RUN}/job/163730452914"
REVISION = "7e7a1ac3b9543a37b0c36afbfc44e781433e0563"
COMMIT = f"{REPO}/commit/{REVISION}"
ARCHIVE = f"{REPO}/blob/{REVISION}"
CHECKED_LOG = "1a64909b6a4e35820ed6b16217a63e202d1c7483879e839e286cd10017386c83"
CHECKED_CODE = "d8a6fd4b175d8c11b2285e0935b17c98c01e6d34459a1a0b60ebbe1c5c5d5768"
# Frozen from that commit's data/answers.json. Never refresh this with weekly data.
CHECKED_QUESTION = "237d63ad05e2dcdeb96743a1cec65837c4dcffbf2d0749c48a79f45ddc0eb0ae"
CHECKED_PANEL = "261fa7b5b40796f8ebf94b71b9663cf1ddfae017b3a6e9cdf4f7a6bb88531a07"
CHECKED_TRACKING = "283c0eeb4141ff3153fd1e3055fa205a788c0562c590f2263ac9343a98b8e91a"


def _same_question(site):
    """Include the complete saved question, not just dates or aggregate counts."""
    payload = [QUESTION, site["weeks"], site["questions"].get(QUESTION)]
    saved = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(saved.encode()).hexdigest() == CHECKED_QUESTION


def shortcut(site):
    result = ('<span>12월 31일 · 혈압계 4주 응답 24/24건 일치</span>'
              if _same_question(site) else '<span>12월 31일 검증 당시의 기록입니다.</span>')
    return (f'<p class="api-entry"><a class="api-shortcut" href="/genrank-api">GenRank API 검증 기록</a>'
            f'{result}<a href="{RUN}" aria-label="GitHub Actions 실행 결과 · {REVISION[:7]}">GitHub Actions</a></p>')


def _files_digest(*files):
    content = b"\0".join((ROOT / f).read_bytes().replace(b"\r\n", b"\n") for f in files)
    return sha256(content).hexdigest()


def _same_code():
    return _files_digest("genrank_api.py", "collect.py", "verify_genrank.py") == CHECKED_CODE


def same_tracking(site):
    # A rank change in ANY question or a revised model mapping can change the cohort.
    panel = [site["weeks"], site["questions"], site["devices"]]
    saved = json.dumps(panel, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return (sha256(saved.encode()).hexdigest() == CHECKED_PANEL and
            _files_digest("plates.py", "collect.py", "model_audit.py", "split_audit.py",
                          "split_followup.py") == CHECKED_TRACKING)


def _log():
    # Checked-out SHA, live comparison and the post-run data check. Never embed a raw job log.
    log = (ROOT / f"docs/genrank-run-{RUN_ID}.txt").read_text(encoding="utf-8").strip()
    if sha256(log.encode()).hexdigest() != CHECKED_LOG or not log.startswith(f"Verified checkout {REVISION}\n"):
        raise ValueError("검증 커밋과 공개 로그 발췌를 확인하세요.")
    return log


def _history(same):
    log = _log()
    relation = ("이 화면의 혈압계 자료는 검증 당시 저장본과 같습니다." if same else
                "현재 자료가 검증 당시와 다릅니다. 이 결과는 2026년 12월 31일 검증에만 해당합니다.")
    return f"""<section id="run" aria-labelledby="run-result">
<h2 id="run-result">혈압계 4주, 응답 24건 모두 저장값 일치</h2>
<p>GitHub Actions에서 GenRank.com API로 완료 주 목록 1건과 ‘어르신에게 좋은 혈압계는?’의 주별 결과 4건을 조회했습니다. <strong>5건 모두 HTTP 200</strong>으로 응답했습니다.</p>
<p class="run-links"><a href="{RUN}">GitHub Actions 기록</a><a href="{COMMIT}" title="Git commit {REVISION}">검증 버전 {REVISION[:7]}</a><a href="{ARCHIVE}/genrank_api.py#L32-L41">인증 요청 코드</a><a href="{JOB}">원본 작업 로그</a></p>
<p class="saved">{relation} {question_link(QUESTION, "출처: GenRank.com 혈압계 질문")}</p>
<p>등록명 90회 중 61회는 ID·이름·순위와 허가 연결까지 대조했습니다. 나머지 29회는 건수만 확인했습니다. 답변 원문과 인용은 비교하지 않았습니다.</p>
<details id="run-log"><summary>검증 로그 보기 · API 요청 5건과 추적 검산 3건</summary>
<p><a href="{ARCHIVE}/.github/workflows/verify-qualification.yml#L16-L73">검증 작업</a>은 GitHub에 올린 버전과 실행한 버전이 같은지 먼저 확인했습니다. 아래는 추적 검사 13건과 세 구간 검산, API 대조 기록입니다. 마지막 행은 저장 자료가 바뀌지 않았다는 뜻입니다.</p>
<pre id="run-excerpt"><code>{escape(log)}</code></pre>
<p><a href="{ARCHIVE}/collect.py#L144-L174">주별 수집</a> · <a href="{ARCHIVE}/verify_genrank.py#L120-L138">실시간 대조</a> · <a href="{ARCHIVE}/data/answers.json">저장 응답</a> · <a href="{ARCHIVE}/data/licences.json">허가 자료</a></p>
</details>
</section>"""


def _tracking_history(site):
    """Render dated facts from the pinned log, linking to the same cases only while reproducible."""
    current = same_tracking(site)
    rows = []
    for start, end, prior, size, exact, extra, missing, held in re.findall(
            r"^(\d{4}-\d\d-\d\d) → (\d{4}-\d\d-\d\d) · 이전 (\d+)주 기준 · 후보 (\d+)개 · "
            r"같은 ID (\d+) · 다른 ID 같은 모델 (\d+) · 표본 미확인 (\d+) · 보류 (\d+)$", _log(), re.M):
        total = int(exact) + int(extra)
        if int(held) or total + int(missing) != int(size):
            raise ValueError("추적 검산 집계를 확인하세요.")
        label = f"{start[5:].replace('-', '/')} · {prior}주"
        if current:
            label = (f'<a href="/split/follow#w{start}-{prior}" '
                     f'aria-label="{start} 이전 {prior}주 기준, {end} 대조 결과">{label}</a>')
        rows.append(f'<tr><th scope="row">{label}</th><td>{exact}</td><td>+{extra}</td>'
                    f'<td><strong>{total}/{size}</strong></td><td>{missing}</td></tr>')
    if len(rows) != 3:
        raise ValueError("검증 기록의 세 구간을 확인하세요.")
    action = ('<a href="/split/follow#w2026-12-20-1.model">돌핀스 두 ID와 답변 대조하기</a>' if current else
              '현재 자료나 추적 코드가 검증 당시와 다릅니다. 아래는 당시 결과입니다. '
              '<a href="/split/follow">현재 자료로 추적하기</a>')
    return f"""<section id="follow-up" aria-labelledby="tracking-result">
<h2 id="tracking-result">같은 ID로 7개, 모델까지 보면 8개</h2>
<p>같은 Git 버전 <a href="{COMMIT}">{REVISION[:7]}</a>에서 <strong>저장된 13개 질문</strong>으로 다음 주 재등장을 검산했습니다. 실시간 조회는 혈압계 질문 1개에 한정했습니다.</p>
<div class="tracking-example">
<p>12월 20일 후보 20개 중 27일에 같은 ID로 다시 나온 기기는 7개입니다. ‘양쪽 돌핀스’와 ‘돌핀스 보청기’는 ID가 달라도 허가번호와 모델명이 같아 1개를 더 확인했습니다.</p>
<p><strong>수인 25-4225호 · JH-DW5A</strong> · {question_link("health-hearing-transactional-general", "출처: GenRank.com 보청기 질문")}</p>
<p>{action}</p></div>
<table><caption>2026년 12월 · 후보 선정 주와 이전 기간별 검산</caption>
<thead><tr><th scope="col">후보 주 · 기준</th><th scope="col">같은 ID</th><th scope="col">추가</th><th scope="col">재확인/후보</th><th scope="col">미확인</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table>
<p class="saved">‘추가’는 다른 ID로 다시 나온 같은 모델입니다. 세 구간 모두 판정 보류는 0개입니다. 기준 기간이 다른 결과는 합산하지 않습니다.</p>
<p>27일 등록명 387회 중 허가 자료와 연결된 210회에서 찾았습니다. 미확인은 이 표본에서 찾지 못했다는 뜻입니다. 측정 방법도 7.2에서 7.3으로 바뀌어 인기 변화를 판단할 수 없습니다.</p>
<p class="run-links"><a href="{ARCHIVE}/split_followup.py">재등장 판정 코드</a><a href="{ARCHIVE}/.github/workflows/verify-qualification.yml#L25-L55">세 구간 검산 코드</a><a href="#run-excerpt">실행 로그 보기</a></p>
</section>"""



def _source(filename, start, finish=None):
    # The ranges are taken from the files used for this build, never from a request.
    lines = (ROOT / filename).read_text(encoding="utf-8").splitlines()
    first = next(i for i, line in enumerate(lines) if line.strip().startswith(start))
    last = first if not finish else next(i for i in range(first, len(lines))
                                         if lines[i].strip().startswith(finish))
    sample = textwrap.dedent("\n".join(lines[first:last + 1]))
    if "grk_" in sample:
        raise ValueError("소스 발췌 범위를 확인하세요.")
    return sample, first + 1, last + 1


def _reference(filename, first, last):
    span = str(first) if first == last else f"{first}–{last}"
    label = f'{filename} · {span}행'
    ref = os.environ.get("GENRANK_SOURCE_REVISION", "")
    if re.fullmatch(r"[a-f0-9]{40}", ref):
        return f'<a href="{REPO}/blob/{ref}/{filename}#L{first}-L{last}">{label}</a>'
    return f'<span>{label}</span>'


def _code(filename, start, end, prefix=""):
    snippet, first, last = _source(filename, start, end)
    return (f'<p class="file-line">{_reference(filename,first,last)}</p>'
            f'<pre><code>{escape(prefix + snippet)}</code></pre>')


def _records(site, same=False):
    questions = site["questions"]
    if not site["weeks"] or not questions:
        return "<p>현재 저장된 질문과 측정 주가 없습니다.</p>"
    slug = QUESTION if QUESTION in questions else sorted(questions)[0]
    q = questions[slug]
    path = quote(slug, safe="")
    head = (f'<p class="api-question">{escape(q["text"])}</p>'
            f'<p>{question_link(slug, "GenRank.com 질문 원문")} · '
            f'<a href="/answers/{path}#trace">AI별 제품 ID와 순위</a></p>')
    lines = []
    for week in reversed(site["weeks"]):
        rows = [r for r in q["answers"] if r["week"] == week]
        ok = [r for r in rows if r["status"] == "ok"]
        total = sum(r["total"] for r in ok)
        linked = sum(len(r["names"]) for r in ok)
        versions = sorted({str(r["version"]) for r in rows if r.get("version")})
        method = escape(", ".join(versions) or "미확인")
        status = f'{len(ok)} / {len(rows)}' if rows else "자료 없음"
        lines.append(f'<tr><th scope="row"><a href="/answers/{path}#trace-{escape(week)}">{escape(week)}</a></th>'
                     f'<td>{method}</td><td>{status}</td><td>{linked} / {total}</td></tr>')
    caption = ("검증 당시 매주 6건씩 저장된 값이 모두 일치했습니다. " if same else "현재 저장 자료입니다. ")
    table = (f'<table><caption>{caption}시작 주를 선택하면 AI별 답변을 볼 수 있습니다.</caption>'
             '<thead><tr><th scope="col">시작 주</th><th scope="col">측정 버전</th>'
             '<th scope="col">정상 / 응답</th><th scope="col">연결 / 등록명</th></tr></thead><tbody>'
             + "".join(lines) + "</tbody></table>")
    # Use the same one-AI exclusion as the verifier. Prefer a witness that
    # disappears from all earlier weeks, then the longest history for an ID.
    week = site["weeks"][-1]
    entries = [(r, n) for r in q["answers"] if r["status"] == "ok" and r["week"] in site["weeks"]
               for n in r["names"] if n.get("id") and n.get("device") in site["devices"]]
    available = [(r, n) for r, n in entries if r["week"] == week and r["model"] != OMITTED]
    def interest(pair):
        previous = [r for r, n in entries if n["id"] == pair[1]["id"] and r["week"] < week]
        return (bool(previous) and all(r["model"] == OMITTED for r in previous),
                len({r["week"] for r in previous}))
    example = max(available, key=interest, default=None)
    detail = ""
    if example:
        r, name = example
        device = site["devices"][name["device"]]
        rank = str(name["rank"]) + "위" if name.get("rank") else "순위 없음"
        anchor = answer_anchor(week, r["model"], name["id"])
        detail = ('<h3>한 제품의 ID를 따라가 보세요</h3>'
                  f'<p><a href="/answers/{path}#{anchor}">{escape(week)} · {escape(MODELS.get(r["model"],r["model"]))} · {rank}</a></p>'
                  f'<p>{escape(name["name"])} · <a href="/licences/{quote(name["device"],safe="")}">'
                  f'{escape(device.get("licence") or "허가 자료")}</a></p><code class="entity-id">{escape(name["id"])}</code>')
        previous = [(row, n) for row, n in entries if n["id"] == name["id"] and row["week"] < week]
        if previous:
            detail += '<p>같은 ID의 이전 답변</p><ul>'
            for row, n in sorted(previous, key=lambda v: v[0]["week"]):
                day = escape(row["week"])
                rank = f'{n["rank"]}위' if n.get("rank") else "순위 없음"
                ai = escape(MODELS.get(row["model"], row["model"]))
                anchor = answer_anchor(row["week"], row["model"], n["id"])
                detail += f'<li><a href="/answers/{path}#{anchor}">{day} · {ai} · {rank}</a></li>'
            detail += '</ul>'
            if same and all(row["model"] == OMITTED for row, _ in previous):
                ai = escape(MODELS.get(OMITTED, OMITTED))
                detail += (f'<p>앞선 주에는 {ai}에만 이 ID가 나왔습니다. {ai}을 빼면 이전 기록이 사라져 '
                           '처음 나온 ID로 보입니다. <a href="/split#sensitivity">평가 후보가 어떻게 바뀌는지 검산하기</a></p>')
    return (head + f'<pre><code>GET /api/v2/questions/{path}/results?language=ko&amp;week={escape(week)}</code></pre>'
            + table + detail)


def page(site):
    name = "GenRank API 검증 기록"
    same = _same_question(site)
    example = ""
    if same:
        from split_replay import replay
        for case in replay(site):
            pair = next((x for x in case["removed"] if x["reason"] == "model"
                         and x["now"]["slug"] == x["past"]["slug"] == QUESTION), None)
            if pair:
                example = (f'<p class="counter-link"><a href="/split#past-{case["target"]}">'
                           f'{escape(pair["now"]["code"])} · 서로 다른 두 ID가 한 모델인 근거 보기</a></p>')
                break
    if site["weeks"] and site["questions"]:
        history = _history(same) + _tracking_history(site)
        outcome = """<p class="run-outcome"><strong>검증 당시 평가 후보 5개 → 2개 → 1개</strong><br>
새로 받은 혈압계 응답과 다른 12개 질문의 저장 자료를 사용했습니다. 네이버 AI탭을 제외하면 후보가 5개입니다.
12월 13일 답변에 나온 ID 3개와 20일 답변에 나온 ID 1개를 더 제외하니 1개가 남았습니다.</p>
<p class="counter-link"><a href="/split#sensitivity">현재 자료로 후보 수 검산하기</a></p>"""
        tracking_link = '<a href="#follow-up">재등장 검산</a>'
    else:
        history = f'<p><a href="{RUN}">2026년 12월 GitHub Actions 검증 기록</a> · 현재 대조할 자료가 없습니다.</p>'
        outcome = tracking_link = ""
    base = _source("genrank_api.py", "GENRANK_API_BASE =")[0]
    sender = _code("genrank_api.py", "api = urlsplit(", "res = conn.getresponse()", base + "\n\n")
    runs = _code("collect.py", 'runs = _fetch(key, "runs"', None)
    question = _code("collect.py", 'payload = _fetch(key, f"questions/', 'question = payload[')
    mapping = _code("collect.py", 'entities = row["entities"]', 'total, names = _names(')
    stamp = escape(_file_time(site.get("fetchedAt")))
    code_note = ("현재 요청·수집·대조 코드 세 파일은 검증한 버전과 같습니다." if _same_code() else
                 "현재 요청·수집·대조 코드가 검증한 버전과 다릅니다. 검증 기록은 당시 코드에만 해당합니다.")
    description = ("GenRank.com API로 혈압계 4주 응답을 대조한 기록과 같은 커밋에서 저장된 13개 질문으로 "
                   "다음 주 재등장을 검산한 결과를 확인합니다.")
    body = f"""<section id="api-proof" class="hero">
<h1>{name}</h1>
<p class="saved"><time datetime="2026-12-31T11:34:31+09:00">2026년 12월 31일 11시 34분</time> API 대조 시작 · 한국 시간 · 실시간 인증 상태는 표시하지 않습니다.</p>
<nav aria-label="API 근거 바로가기"><a href="#send">요청 코드</a>{tracking_link}<a href="#records">주별 응답</a><a href="#verify">재현 방법</a></nav>
{history}
<section id="records"><h2>저장된 응답에서 평가 후보까지</h2>
{outcome}
<p class="saved">자료 파일 갱신 {stamp} · 연결 수는 허가 자료와 대조한 등록명 수입니다.</p>
{example}
{_records(site, same)}
</section>
<section id="send"><h2>현재 버전의 HTTPS 요청 코드</h2>
<p>{code_note} 서버는 <code>GENRANK_API_KEY</code>로 인증합니다. 아래 코드는 현재 파일에서 읽어 왔습니다.</p>
<p class="code-links"><a href="{ARCHIVE}/genrank_api.py#L32-L41">genrank_api.py</a><a href="{ARCHIVE}/collect.py#L144-L174">collect.py</a><a href="{ARCHIVE}/verify_genrank.py#L120-L138">verify_genrank.py</a></p>
{sender}
<h3>완료된 주를 찾고 해당 질문을 조회합니다.</h3>
{runs}{question}
<h3>정상 답변의 제품을 허가 자료와 연결합니다.</h3>
{mapping}
<p><code>responses[].entities</code>에서 ID와 순위를 읽고 같은 답변 안의 중복 ID를 한 번만 셉니다. 허가 자료에 연결된 이름과 AI별 집계는 <code>data/answers.json</code>에 남깁니다.</p></section>
<section id="verify"><h2>현재 자료로 다시 확인하기</h2>
<p>저장소 폴더에서 Python 3.12 이상을 사용합니다. 첫 명령은 키 없이 저장 자료만 읽습니다.</p>
<pre><code>python verify_genrank.py</code></pre>
<p>서버에 키가 있다면 다음 두 명령으로 실제 API를 확인할 수 있습니다. 둘 다 기존 자료를 덮어쓰지 않습니다.</p>
<h3>최근 완료 주와 혈당측정기 응답 확인</h3><pre><code>python collect.py --check-api</code></pre>
<h3>혈압계 질문 4주와 저장 자료 대조</h3><pre><code>python verify_genrank.py --live</code></pre>
<p>최근 완료된 4주와 저장 기간이 같아야 대조할 수 있습니다. 다른 질문은 저장 자료로 계산합니다. <a href="{ARCHIVE}/verify_genrank.py#L41-L62">대조 기준</a>은 AI와 측정 주, 응답 상태, 방법론 버전, 고유 ID 수와 허가 자료에 연결된 등록명 정보입니다.</p>
<p><a href="{REPO}">GitHub 저장소</a> · <a href="https://www.genrank.com/data/api">GenRank.com API 문서</a></p>
</section></section>"""
    return dict(title=f"{name} | {SITE}", description=description, html=body,
                cover="genrank-api", kind="WebPage", category="", trail=[("/", "처음"), ("/genrank-api", name)],
                sources=[GENRANK+"q/"+quote(slug, safe="") for slug in site["questions"]])
