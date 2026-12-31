"""Shared by the public pages: names from GenRank answers, laid over Korean device licence numbers."""

from collections import Counter
from hashlib import sha256
from html import escape
import json
from pathlib import Path
from urllib.parse import quote

from collect import _norm

GENRANK = "https://www.genrank.com/ko-kr/"
MFDS = ("https://emedi.mfds.go.kr/search/data/list?chkList=1&nowPageNum=1&tabGubun=1&pageNum=1"
        "&searchYn=true&searchOn=Y&itemNoFullname=")
SITE = "한 기기, 두 이름"
# Same labels as static/analysis.mjs.
MODELS = {"anthropic/claude-haiku-5.5": "Claude", "google/gemini-3.5-flash-lite": "Gemini",
          "openai/gpt-6-luna": "ChatGPT", "serpapi/bing-copilot": "Bing Copilot",
          "serpapi/google-ai-mode": "구글 AI 모드", "serpapi/google-ai-overview": "구글 AI 개요",
          "serpapi/naver-ai-mode": "네이버 AI탭", "serpapi/naver-ai-overview": "네이버 AI 브리핑"}
DIFFERENT = "허가번호가 다르면 따로 허가받은 기기입니다. 소모품과 기능이 맞는지 제품마다 확인하세요."
LIMIT = "허가번호가 같다는 뜻입니다. 성능이 같다거나 센서, 소모품, 앱을 서로 바꿔 써도 된다는 뜻은 아닙니다."


def load(folder):
    """The licence file is reviewed by hand. Answers are optional until the first API run."""
    licences = json.loads((Path(folder) / "licences.json").read_text(encoding="utf-8"))
    try:
        answers = json.loads((Path(folder) / "answers.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        answers = {"weeks": [], "questions": {}}
    devices = {d["slug"]: d for d in licences["devices"]}
    # A corrected licence file must win over matches stored earlier. Names without a match count as unknown.
    known = {_norm(m): dict(device=d["slug"], plate=p["name"])
             for d in licences["devices"] for p in d["plates"] for m in p["match"]}
    for question in answers["questions"].values():
        for answer in question["answers"]:
            answer["names"] = [n | known[_norm(n["name"])] for n in answer["names"] if _norm(n["name"]) in known]
    return dict(checkedOn=licences["checkedOn"], fetchedAt=answers.get("fetchedAt"),
                devices=devices, weeks=answers["weeks"],
                questions=answers["questions"])


def ai(answer):
    return escape(MODELS.get(answer["model"], answer["model"]))


def day(value):
    _, month, date = value.split("-")
    return f"{int(month)}월 {int(date)}일"


def link(url, text):
    return f'<a href="{escape(url)}">{escape(text)}</a>'


def registry(device, text="식약처에서 번호 확인"):
    """The official record. The register only finds numbers written without spaces."""
    return link(MFDS + quote(device["licence"].replace(" ", "")), text)


def question_link(slug, text="GenRank.com에서 이 질문 보기"):
    return link(GENRANK + "q/" + quote(slug, safe=""), text)


def answer_anchor(week, model, entity_id):
    """Stable within a question page, even after order or rank corrections."""
    record = json.dumps([week, model, entity_id], ensure_ascii=False)
    return "obs-" + sha256(record.encode()).hexdigest()[:20]


def comparison_answers(site):
    """Keep each answer separate. Two names in different answers are never a match."""
    products, questions = {}, []
    for slug, question in site["questions"].items():
        answers = [a for a in question["answers"] if a["status"] == "ok" and a["week"] in site["weeks"]]
        samples = []
        for answer in answers:
            ids = {products.setdefault((n["device"], n["plate"]), len(products)) for n in answer["names"]}
            if len(ids) >= 2:
                samples.append(dict(week=answer["week"], ai=MODELS.get(answer["model"], answer["model"]),
                                    ids=sorted(ids)))
        # The denominator includes successful answers without any identified product.
        questions.append(dict(slug=slug, text=question["text"], total=len(answers), samples=samples))
    payload = dict(products=list(products), questions=questions, weeks=site["weeks"])
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return f'<script type="application/json" id="coanswers">{data}</script>'


def fold(answer):
    """Group one answer by licence as {device: {plate: name}}, in the order the AI gave them.

    GenRank can register two spellings of one product. They are one name here, or the count would be false.
    """
    rows = {}
    for name in sorted(answer["names"], key=lambda n: (n["rank"] is None, n["rank"])):
        rows.setdefault(name["device"], {}).setdefault(name["plate"], name["name"])
    return dict(names=sum(map(len, rows.values())), licences=len(rows), rows=rows,
                unknown=answer["total"] - len(answer["names"]),
                shared=[d for d, group in rows.items() if len(group) > 1])


def latest(question, weeks):
    return [a for a in question["answers"] if weeks and a["week"] == weeks[-1] and a["status"] == "ok"]


def headline(f):
    total, shared = f["names"] + f["unknown"], f["shared"]
    if not total:
        return "GenRank.com 자료에 연결된 제품 이름이 없습니다"
    if not f["names"]:
        return f"이름 {total}개, 허가번호를 확인한 이름은 없습니다"
    if not f["unknown"]:
        return f'이름 {total}개, 허가번호로 세면 {f["licences"]}개'
    if not shared:
        return f'이름 {total}개 중 {f["names"]}개의 허가번호를 확인했습니다'
    count = sum(len(f["rows"][d]) for d in shared)
    return f'이름 {total}개 중 {count}개는 허가번호' + ("가 같습니다" if len(shared) == 1 else f" {len(shared)}개를 나눠 씁니다")


def plate_of(device, name):
    return next(p for p in device["plates"] if p["name"] == name)


FIELDS = ("모델명", "허가번호", "만든 곳", "파는 곳")
MISSING = "확인하지 못함"
NONE = "확인된 것이 없습니다"


def values(device, item):
    return (item.get("model") or MISSING, device["licence"] or MISSING,
            device.get("maker") or MISSING, item.get("seller") or MISSING)


def plate(ink, name="", row=("",) * 4, other=None):
    """A drawing of a rating plate. Row order is fixed so two plates line up when overlaid."""
    cells = "".join(f'<div{"" if other is None or v == o != MISSING else " class=diff"}><dt>{k}</dt><dd>{escape(v)}</dd></div>'
                    for k, v, o in zip(FIELDS, row, other or row))
    return f'<article class="plate {ink}"><h3>{escape(name)}</h3><dl>{cells}</dl></article>'


def stage(left=("", ("",) * 4), right=("", ("",) * 4), path="", sources="", official="", limit=LIMIT,
          *, home=False, audit=False):
    """Works without a script: both plates and the written result are in the first HTML."""
    rows = list(zip(FIELDS, left[1], right[1]))
    same = [f"{k} {a}" for k, a, b in rows if a == b != MISSING]
    diff = [f"{k} {a} / {b}" for k, a, b in rows if a != b and MISSING not in (a, b)]
    blank = [k for k, a, b in rows if MISSING in (a, b)]
    toggle = '<button class="main" data-overlay hidden>명판 겹쳐 보기</button>'
    if home:
        limit = "같은 허가번호만으로 두 제품의 성능이나 센서·소모품·앱의 호환성을 판단할 수 없습니다."
        jump = '<a href="#model-check">주별 누락 실험</a>' if audit else ''
        toggle = f'<div class="plate-tools">{toggle}{jump}</div>'
    return f"""<div class="pair" data-pair data-path="{escape(path)}"><div class="stage">{plate("red", *left, right[1])}{plate("cyan", *right, left[1])}</div>
{toggle}
<dl class="result"><div><dt>같은 것</dt><dd data-same>{escape(", ".join(same) or NONE)}</dd></div>
<div><dt>다른 것</dt><dd data-diff>{escape(", ".join(diff) or NONE)}</dd></div>
<div{"" if blank else " hidden"}><dt>모르는 것</dt><dd data-blank>{", ".join(blank)}. 상자나 상품정보에서 확인하세요.</dd></div></dl>
<p class="limit" data-limit>{limit}</p>
<div class="acts"><button data-ask hidden>판매처에 물을 말 복사</button><button data-send hidden>가족에게 보내기</button>
{official}</div>
<p class="fine" data-sources>명판은 허가 정보를 라벨 모양으로 옮긴 그림입니다.{" 확인한 자료: " + sources if sources else ""}</p></div>"""


def evidence(*pairs):
    """The official record first, then the pages that print the number for each name."""
    records = {d["slug"]: registry(d, "식약처 " + d["licence"]) for d, _ in pairs}
    pages = [link(s["url"], s["title"]) for _, p in pairs for s in p["sources"]]
    return " · ".join([*records.values(), *pages])


def device_stage(device, a, b, names=(None, None), other=None, **options):
    second = other or device
    return stage((names[0] or a["name"], values(device, a)), (names[1] or b["name"], values(second, b)),
                 "" if other else "/licences/" + device["slug"], evidence((device, a), (second, b)),
                 "" if other else registry(device), DIFFERENT if other else LIMIT, **options)


def answer_list(site, answer):
    """One AI answer as the shopping list it gave. Rows with one licence share a bracket."""
    f = fold(answer)
    rows = []
    for device_slug, group in f["rows"].items():
        device = site["devices"][device_slug]
        labels = [f"<span>{escape(name)}</span>" for name in group.values()]
        rows.append(f'<li class="{"shared" if len(group) > 1 else ""}"><div>{"".join(labels)}</div>'
                    f'<a href="/licences/{device_slug}">{escape(device["licence"] or "허가번호 미확인")}{" 취하" if device.get("ended") else ""}</a></li>')
    if f["unknown"]:
        rows.append(f'<li class="unknown"><div><span>허가번호를 확인하지 못한 이름 {f["unknown"]}개</span></div></li>')
    return (f'<section class="answer"><h3><b>{ai(answer)}</b> {headline(f)}</h3>'
            + (f'<ol>{"".join(rows)}</ol>' if rows else "") + "</section>")


def featured(site):
    """The example on the home page: newest week, every licence verified, the most common pair, a short list."""
    found = [(fold(a), slug, a) for slug, q in site["questions"].items() for a in latest(q, site["weeks"])]
    found = [(f, slug, a, d) for f, slug, a in found for d in f["shared"]]
    often = Counter((slug, d) for _, slug, _, d in found)

    def one_seller(f, device):
        return len({p["seller"] for p in site["devices"][device]["plates"] if p["name"] in f["rows"][device]}) < 2
    return min(found, key=lambda x: (x[0]["unknown"], one_seller(x[0], x[3]), -often[x[1], x[3]],
                                     x[0]["names"], x[1], x[2]["model"], x[3]), default=None)


def pair_count(site, slug, every_week=False):
    """Answers that name two products of one licence, in the newest week or in all four."""
    question = site["questions"][slug]
    rows = [a for a in question["answers"] if a["status"] == "ok"] if every_week else latest(question, site["weeks"])
    return sum(bool(fold(a)["shared"]) for a in rows), len(rows)


def _model_groups(site, answer):
    """Compare only reviewed model codes within one licence in one answer."""
    from model_audit import group_models
    folded = fold(answer)
    for slug in folded["shared"]:
        device = site["devices"][slug]
        if not device.get("licence"):
            continue
        models, missing = group_models(device, folded["rows"][slug])
        state = "different" if len(models) > 1 else "unknown" if missing else "same"
        labels = sorted((m["code"] for m in models), key=_norm)
        if missing:
            labels.append("모델명 미확인")
        yield state, (slug, " / ".join(labels))


def model_overlap(site, example=""):
    """One vote per answer. A proven difference wins, then incomplete data, then agreement."""
    weeks = site["weeks"]
    total, counts, rows = 0, Counter(), []
    for slug, question in site["questions"].items():
        per_question, evidence = Counter(), set()
        for answer in question["answers"]:
            if answer["status"] != "ok" or answer["week"] not in weeks:
                continue
            total += 1
            states = set()
            for state, proof in _model_groups(site, answer):
                states.add(state)
                evidence.add(proof)
            if states:
                result = next(key for key in ("different", "unknown", "same") if key in states)
                per_question[result] += 1
        if not per_question:
            continue
        counts.update(per_question)
        source = question_link(slug, question["text"] + " · GenRank 원문")
        numbers = " · ".join(f"{label} {per_question[key]}건" for key, label in (
            ("different", "모델명 다름"), ("same", "모델명 같음"), ("unknown", "확인 부족")) if per_question[key])
        models = "".join(
            f'<p>{link("/licences/" + key, site["devices"][key]["licence"])} · {escape(labels)}</p>'
            for key, labels in sorted(evidence))
        rows.append(f'<li><div>{source}<small>허가번호 겹침 {per_question.total()}건 · {numbers}</small>{models}</div></li>')
    if not counts:
        return example
    period = f'{weeks[0][:4]}년 {day(weeks[0])} 주'
    if len(weeks) > 1:
        year = f'{weeks[-1][:4]}년 ' if weeks[-1][:4] != weeks[0][:4] else ""
        period += f'부터 {year}{day(weeks[-1])} 주까지'
    title = (f'허가번호가 같은 제품이 함께 나온 AI 답변 {counts.total()}건 중 '
             f'{counts["different"]}건에서 모델명이 다릅니다' if counts["different"] else
             f'허가번호가 같은 제품이 함께 나온 AI 답변 {counts.total()}건')
    return (f'<section class="model-overlap list"><h2>{title}</h2>'
            f'<p class="fine">{period} 측정</p>{example}'
            '<details><summary>질문별 답변 수와 모델명 · 출처: GenRank.com</summary>'
            f'<p>모델명 다름 {counts["different"]}건 · 같음 {counts["same"]}건 · 확인 부족 {counts["unknown"]}건</p>'
            f'<p class="fine">정상 답변 {total:,}건에서 허가번호를 확인한 이름만 비교했습니다. '
            '한 답변에 여러 번호가 겹쳐도 한 번만 셉니다. 같은 번호 안에서 모델명이 하나라도 다르면 '
            '‘다름’으로, 모든 모델명을 확인하고 번호마다 모델명이 하나일 때만 ‘같음’으로 셌습니다.</p>'
            f'<ul>{"".join(rows)}</ul></details></section>')


def routes(site):
    out = {"/": None, "/about": None, "/split": None, "/split/blind": None, "/split/follow": None, "/genrank-api": None}
    out.update({"/licences/" + slug: slug for slug in site["devices"]})
    out.update({"/answers/" + slug: slug for slug in site["questions"]})
    return out


def body(site, path):
    """Return a page as (title, description, html, sources, cover, kind, category), or None."""
    import view_detail
    import view_home
    target = routes(site).get(path, False)
    if target is False:
        return None
    if path == "/":
        return view_home.page(site)
    if path == "/about":
        return view_detail.about(site)
    if path == "/genrank-api":
        import view_api
        return view_api.page(site)
    if path == "/split/follow":
        import view_followup
        return view_followup.page(site)
    if path in ("/split", "/split/blind"):
        import view_split
        return view_split.page(site, blind=path.endswith("/blind"))
    return (view_detail.licence if path.startswith("/licences/") else view_detail.answers)(site, target)


def main():
    """Print the counts shown on the site, so anyone can check them against data/."""
    site = load(Path(__file__).resolve().parent / "data")
    print("측정 주:", ", ".join(site["weeks"]) or "아직 받은 답변이 없습니다")
    pairs, hits, answers = Counter(), 0, 0
    for slug, question in site["questions"].items():
        hit, total = pair_count(site, slug, every_week=True)
        hits, answers = hits + hit, answers + total
        print(f"{hit:3}/{total}  {question['text']}")
        for answer in question["answers"]:
            f = fold(answer)
            for device in f["shared"]:
                pairs[site["devices"][device]["licence"], " + ".join(sorted(f["rows"][device]))] += 1
    print(f"합계 {hits}/{answers}\n")
    for (licence, named), count in pairs.most_common():
        print(f"{count:3}  {licence}  {named}")


if __name__ == "__main__":
    main()
