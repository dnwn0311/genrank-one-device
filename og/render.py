"""Share pictures for the licence and question pages. Needs a Mac with Xcode's command line tools.

    python3.12 og/render.py          render what is missing or outdated, remove pictures of pages that are gone
    python3.12 og/render.py --check  only list them, and exit with 1 if there are any

The site never runs this. A page without a picture of its own shows static/og-plates.png.
og/pictures.json remembers what each picture was made from. Question pictures carry no counts,
because the weekly job that changes the counts runs where no picture can be rendered.
"""

import base64
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STATIC = ROOT / "static"
MADE = HERE / "pictures.json"
LIMIT_KB = 40
sys.path.insert(0, str(ROOT))
import plates
from view_detail import opening_pair


def card(main, line):
    return f'{main}<p><span>{escape(line)}</span><span>{plates.SITE}</span></p>'


def stage(device):
    pair = opening_pair(device["plates"])
    rows = [plates.values(device, p) for p in pair]
    if len(pair) == 1:
        return f'<div class="stage">{plates.plate("black", pair[0]["name"], rows[0])}</div>'
    return (f'<div class="stage over">{plates.plate("red", pair[0]["name"], rows[0], rows[1])}'
            f'{plates.plate("cyan", pair[1]["name"], rows[1], rows[0])}</div>')


def licence_line(device):
    count = len(device["plates"])
    if device.get("ended"):
        return f'{device["ended"]} 취하된 허가'
    return f"이름 {count}개, 허가번호는 하나" if count > 1 else f'{device["kind"]} 허가번호'


def cards(site):
    out = {slug: card(stage(d), licence_line(d)) for slug, d in site["devices"].items()}
    out |= {"q-" + slug: card(f'<div class="plate"><h1>{escape(q["text"])}</h1></div>', "AI가 답한 이름을 허가번호로 다시 세기")
            for slug, q in site["questions"].items()}
    example = site["devices"].get("23-690") or next(iter(site["devices"].values()))
    out["plates"] = card(stage(example), "AI가 답한 이름, 허가번호로 다시 세기")
    return out


def research_cards():
    # Static titles only. A new measurement week must not invalidate a shared preview.
    labels = {
        "research": ("의료 AI 평가 후보", "이미 나온 기기일까?", "이전 답변과 허가 자료 대조"),
        "follow": ("지난주 평가 후보", "다른 이름으로 돌아왔을까?", "다음 주 AI 답변에서 같은 모델 찾기"),
        "split": ("처음 본 제품 ID", "처음 본 모델일까?", "의료 AI 평가 세트 점검"),
        "blind": ("두 사람의 모델 판정", "어디서 달라졌을까?", "자동 판정을 가리고 독립 검토하기"),
        "genrank-api": ("GenRank.com API", "응답에서 평가 후보까지", "실제 요청 코드와 혈압계 검증 기록"),
    }
    return {name: card('<div class="plate" style="border-color:#006863">'
                       f'<h1 style="color:#112f37;font-size:76px">{first}<br>'
                       f'<span style="color:#006863">{second}</span></h1></div>', footer)
            for name, (first, second, footer) in labels.items()}


def picture(name):
    return STATIC / f"og-{name}.png"


def main():
    style = (HERE / "card.css").read_text(encoding="utf-8")
    wanted = cards(plates.load(ROOT / "data")) | research_cards()
    made = json.loads(MADE.read_text(encoding="utf-8")) if MADE.exists() else {}
    marks = {name: sha256((style + html).encode()).hexdigest()[:16] for name, html in wanted.items()}
    due = [name for name in wanted if made.get(name) != marks[name] or not picture(name).exists()]
    # Only pictures this script made are ever removed.
    gone = [name for name in made if name not in wanted]
    print(f"그림 {len(wanted)}장 중 새로 만들 것 {len(due)}장, 지울 것 {len(gone)}장")
    if "--check" in sys.argv[1:]:
        print("\n".join([*due, *gone]))
        return 1 if due or gone else 0
    if due:
        font = base64.b64encode((STATIC / "pretendard.woff2").read_bytes()).decode()
        with TemporaryDirectory() as folder:
            page, jobs = Path(folder, "page.html"), Path(folder, "jobs.json")
            page.write_text('<!doctype html><html lang="ko"><head><meta charset="utf-8"><style>@font-face{font-family:Card;font-weight:100 900;'
                            f'src:url(data:font/woff2;base64,{font})}}{style}</style></head><body></body></html>', encoding="utf-8")
            jobs.write_text(json.dumps([[wanted[name], str(picture(name))] for name in due]), encoding="utf-8")
            subprocess.run(["swift", "-O", str(HERE / "shot.swift"), str(page), str(jobs)], check=True)
    for name in gone:
        picture(name).unlink(missing_ok=True)
    MADE.write_text(json.dumps(marks, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    heavy = [name for name in due if picture(name).stat().st_size > LIMIT_KB * 1024]
    if heavy:
        print(f"{LIMIT_KB} KB를 넘은 그림: " + ", ".join(heavy))
    return 1 if heavy else 0


if __name__ == "__main__":
    sys.exit(main())
