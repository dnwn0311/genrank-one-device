"""Static links to the question, category, licence and model behind each observation."""
from collections import defaultdict
from hashlib import sha256
from html import escape
from pathlib import Path
import re
from urllib.parse import quote

from plates import GENRANK, SITE, ai, answer_anchor, link, question_link, registry

TOPICS = {
    "products-health-monitors": "혈당·혈압·체온 측정기",
    "products-health-hearing": "보청기",
    "products-health-contacts": "콘택트렌즈와 컬러렌즈",
    "products-baby-feeding": "유축기",
    "products-health-massage": "온열기·전위 발생기·진동기",
}


def topics(site):
    observed = {r.get("category") for group in ("devices", "questions") for r in site[group].values()}
    return {k: label for k, label in TOPICS.items() if k in observed}


def model_path(slug, code):
    """Keep the full licence identity even when the same model is used elsewhere."""
    if not code:
        return ""
    text = code.strip().casefold()
    part = re.sub("[^a-z0-9]+", "-", text).strip("-") or "model"
    if part != text:
        part += "-" + sha256(text.encode()).hexdigest()[:10]
    return f"/models/{slug}/{part}"


def model_cover(slug, code):
    return "device-" + slug + "-" + sha256(code.encode()).hexdigest()[:12]


def _cover(name, fallback):
    return name if (Path(__file__).parent / "static" / f"og-{name}.png").is_file() else fallback


def model_routes(devices):
    return {model_path(slug, p["model"]): (slug, p["model"]) for slug, d in devices.items()
            for p in d["plates"] if p.get("model")}


def trail(category=None):
    items = [("/", "처음"), ("/directory", "기기와 질문")]
    if category in TOPICS:
        items.append(("/topics/" + category, TOPICS[category]))
    return items


def tools(label, category=None):
    """Copy only the dedicated page URL. Search terms and observation anchors stay private."""
    if label == "목록":
        links = '<a href="#question-list">질문별 답변</a><a href="#device-list">기기별 허가</a>'
    elif category in TOPICS:
        links = link("/topics/" + category, TOPICS[category])
    else:
        links = link("/directory", "전체 분류")
    return f"""<nav class="record-links" aria-label="자료 찾기">{links}
<button type="button" data-copy-record hidden>{escape(label)} 주소 복사</button></nav>
<script type="module" src="/static/record-links.mjs"></script>"""


def model_links(device):
    codes = dict.fromkeys(p["model"] for p in device["plates"] if p.get("model"))
    return "".join(link(model_path(device["slug"], code), code) for code in codes)


def _licence_row(device):
    names = ", ".join(p["name"] for p in device["plates"])
    aliases = " ".join(dict.fromkeys(name for p in device["plates"] for name in p.get("match", [])))
    company = " ".join(dict.fromkeys(p["seller"] for p in device["plates"] if p.get("seller")))
    other = " ".join([device.get("maker") or "", company, aliases])
    number = device["licence"] + (" 취하" if device.get("ended") else "")
    models = model_links(device)
    return (f'<li data-record="{escape(other)}"><a class="record-name" href="/licences/{escape(device["slug"])}">'
            f'<b>{escape(names)}</b><span>{escape(device["kind"])} · {escape(number)}</span></a>'
            + (f'<div class="model-links">{models}</div>' if models else "") + '</li>')


def _topic_nav(site):
    rows = []
    for key, name in topics(site).items():
        total = sum(d["category"] == key for d in site["devices"].values())
        rows.append(f'<a href="/topics/{key}"><strong>{name}</strong><span>허가 {total}건</span></a>')
    return '<nav class="topic-index" aria-label="분류별 기기와 질문">' + "".join(rows) + "</nav>"


def page(site, target=None):
    def select(group):
        return {k: row for k, row in site[group].items() if not target or row["category"] == target}
    devices, questions = select("devices"), select("questions")
    label = TOPICS[target] if target else "의료기기"
    title = "의료기기와 AI 질문 찾기" if not target else f"{label} · 허가 정보와 AI 질문"
    count = f'허가 {len(devices)}건 · 모델 {len(model_routes(devices))}개 · 질문 {len(questions)}개'
    week = escape(site["weeks"][-1]) + " 주 측정" if site["weeks"] else "측정 자료 대기 중"
    rows = [
        f'<li data-record="{escape(TOPICS.get(q["category"], ""))}"><a href="/answers/{escape(slug)}">'
        f'{escape(q["text"])}</a>{question_link(slug, "GenRank.com")}</li>'
        for slug, q in questions.items()]
    order = sorted(devices.values(), key=lambda d: (d["kind"], d["plates"][0]["name"]))
    licences = "".join(_licence_row(d) for d in order)
    sources = [GENRANK + "q/" + quote(slug, safe="") for slug in questions]
    if target:
        sources.insert(0, GENRANK + "c/" + target)
    nav = _topic_nav(site) if not target else link(sources[0], "GenRank.com 분류 원문")
    html = f"""{tools("분류" if target else "목록")}
<div class="record-index">
<h1>{escape(title)}</h1>
<p class="record-period">{count}</p>
<div hidden class="record-search" role="search">
<label for="lookup">이름, 모델명, 허가번호 또는 질문</label>
<input type="search" id="lookup" autocomplete="off" enterkeyhint="search" placeholder="찾을 단어 입력">
<span role="status"></span>
<button type="button" hidden>검색 지우기</button>
</div>
<div class="record-browse">{nav}</div>
<div class="record-sections">
<section id="question-list"><h2>질문별 답변</h2>
<p class="fine">{week} · 출처: GenRank.com</p>
<ul>{"".join(rows)}</ul>{"" if rows else "<p>아직 받은 답변이 없습니다.</p>"}</section>
<section id="device-list"><h2>기기별 허가번호와 모델명</h2>
<p class="fine">제품 이름은 허가 정보로, 모델명은 그 모델의 답변 기록으로 연결됩니다.</p>
<ul>{licences}</ul></section>
</div>
<a class="record-up" href="#main">목록 처음으로</a>
</div>"""
    # Use a representative question from the same topic for its social preview.
    cover = _cover("topic-" + target if target else "directory",
                   "q-" + next(iter(questions)) if target and questions else "plates")
    return dict(title=f"{title} | {SITE}", html=html, kind="CollectionPage", category=target,
                description=f"{label}의 제품 이름과 허가번호, 모델명으로 주별 AI 답변과 GenRank.com 원문을 찾습니다. "
                            + count + "의 개별 주소를 동료와 공유하세요.",
                cover=cover, trail=trail(target), sources=sources)


def _observation(site, question, answer, item):
    week = answer["week"]
    anchor = answer_anchor(week, answer["model"], item["id"]) if item.get("id") else "trace-" + week
    href = "/answers/" + quote(question, safe="") + "#" + anchor
    rank = f'{item["rank"]}위' if item.get("rank") else "순위 미확인"
    return (f'<li><a href="{href}"><strong>{escape(item["name"])}</strong> · {ai(answer)} {rank}'
            f'<span>{escape(site["questions"][question]["text"])}</span></a>'
            f'{question_link(question, "출처: GenRank.com")}</li>')


def model(site, slug, code):
    """Only count names mapped to this licence AND this model in a saved answer."""
    device = site["devices"][slug]
    selected = [p for p in device["plates"] if p.get("model") == code]
    name_set = {p["name"] for p in selected}
    names = ", ".join(dict.fromkeys(p["name"] for p in selected))
    number = device["licence"]
    category = device["category"]
    sources = {s["url"]: s["title"] for p in selected for s in p["sources"]}
    refs = " · ".join(link(url, name) for url, name in sources.items())
    by_week = defaultdict(list)
    ids = defaultdict(set)
    for key, q in site["questions"].items():
        for answer in q["answers"]:
            if answer["week"] not in site["weeks"] or answer["status"] != "ok":
                continue
            for item in answer["names"]:
                if item["device"] == slug and item["plate"] in name_set:
                    by_week[answer["week"]].append(_observation(site, key, answer, item))
                    if item.get("id"):
                        ids[answer["week"]].add(item["id"])
                    sources[GENRANK + "q/" + quote(key, safe="")] = q["text"]
    period = []
    for week in reversed(site["weeks"]):
        found = by_week[week]
        text = f'<ul>{"".join(found)}</ul>' if found else "<p>연결된 등록명 없음</p>"
        period.append(f'<section><h3>{escape(week)} 주 · {len(found)}회</h3>{text}</section>')
    status = f'<strong> · {escape(device["ended"])} 취하</strong>' if device.get("ended") else ""
    compare = link("/licences/" + slug, number + " 명판 보기")
    review = ""
    if len(ids) == 4 and not set.intersection(*ids.values()):
        from continuity import continuity
        cohort = continuity(site)
        if cohort:
            candidate = next((x for x in cohort["items"] if x["device"] == slug and x["code"] == code), None)
            if candidate:
                review = (f'<a class="model-review" href="/continuity#case-{candidate["key"]}">'
                          '한 ID로는 4주가 이어지지 않습니다. 기록을 묶을지 검토하기</a>')
    html = f"""{tools("모델", category)}
<div class="record-model">
<h1>{escape(names)} <span>{escape(code)}</span></h1>
<p class="record-period">{escape(device["kind"])} · 허가 정보 {escape(site["checkedOn"])} 확인{status}</p>
<div class="model-sources">{compare} {registry(device)}</div>
{f'<p class="fine">{refs}</p>' if refs else ""}
{review}
<h2>이 모델이 나온 AI 답변</h2>
<p class="ask">허가번호와 모델명이 모두 맞는 등록명을 셉니다. 같은 답변 안의 다른 이름도 각각 한 번씩 셉니다. 확인한 자료에 없다고 해서 실제 언급이 없었다고 볼 수 없습니다.</p>
{"".join(period) or "<p>아직 받은 답변이 없습니다.</p>"}
<a class="record-up" href="#main">모델 정보로 돌아가기</a>
</div>"""
    return dict(title=f"{names} · {code} 주별 AI 답변 | {number} | {SITE}",
                description=f"허가번호 {number}에 연결된 {names}의 모델 {code}만 골랐습니다. "
                            "측정 주별 등록명과 AI 순위, 질문별 답변 근거를 확인하세요.",
                html=html, kind="WebPage", category=category, cover=_cover(model_cover(slug, code), slug),
                trail=trail(category) + [("/licences/" + slug, number), (model_path(slug, code), code)],
                sources=list(sources))
