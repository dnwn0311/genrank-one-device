"""Cut static/pretendard.woff2 into the small files that static/plate.css loads.

Run it after adding product names or page text. Without it, new characters still show, but cost an extra file:

    uv run --with fonttools --with brotli python make_fonts.py

core.woff2 holds every character of the public pages and common.woff2 those of the licence register.
The numbered files hold the rest and load only when somebody types such a character.
The licence reserves the name Pretendard for the original, so the cut version has a name of its own.
"""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import re

import server

STATIC = server.HERE / "static"
FOLDER = STATIC / "font"
NAME = "Plate KR"
WEIGHTS = (500, 850)  # The lightest and the heaviest weight in plate.css, home.css and detail.css.
FEATURES = ["calt", "ccmp", "kern", "locl", "mark", "mkmk", "tnum"]
STEP = 400


def modules(todo):
    """The text of the scripts and of every module they can import."""
    text = {}
    while todo:
        name = todo.pop()
        if name not in text and (STATIC / name).exists():
            text[name] = (STATIC / name).read_text(encoding="utf-8")
            todo += re.findall(r"[\"']\./([\w-]+\.mjs)", text[name])
    return "".join(text.values())


def page_characters():
    pages = (server.HERE / "404.html").read_text(encoding="utf-8")
    pages += "".join(server.render_plates(path, "") for path in server.public_pages.routes(server.PLATES))
    # Some words, such as 펼치기, are written in the style sheets.
    files = set(re.findall(r'(?:href|src)="/static/([\w-]+\.(?:css|mjs))"', pages))
    # The current snapshot need not contain incomplete panels, ambiguous models
    # or other fallback states. Keep their localized text in the first font too.
    for filename in ("view_split.py", "split_audit.py", "view_continuity.py", "view_directory.py",
                     "view_scope.py", "view_trial.py", "collection_health.py"):
        pages += "".join(re.findall("[가-힣]", (server.HERE / filename).read_text(encoding="utf-8")))
    # Safari asks for the … of a cut-off name before it needs one.
    return {ord(c) for c in pages + modules(sorted(files)) + "…"} | set(range(32, 127))


def register_characters():
    return {ord(c) for file in (STATIC / "registry").glob("*.json") for c in file.read_text(encoding="utf-8")}


def rename(font):
    names = font["name"]
    for record in list(names.names):
        if record.nameID in (1, 4, 16):
            names.setName(NAME, record.nameID, record.platformID, record.platEncID, record.langID)
        elif record.nameID in (3, 6, 25):
            names.setName(NAME.replace(" ", ""), record.nameID, record.platformID, record.platEncID, record.langID)
    names.setName("Cut from Pretendard Variable 1.309", 10, 3, 1, 0x409)
    font["fvar"].instances = []  # They carry the reserved name. STAT stays: without it Safari shows one weight.


def cut(job):
    from fontTools import subset
    from fontTools.ttLib import TTFont
    source, name, codes = job
    options = subset.Options(flavor="woff2", layout_features=FEATURES, name_IDs=range(26))
    font = TTFont(source)
    cutter = subset.Subsetter(options)
    cutter.populate(unicodes=codes)
    cutter.subset(font)
    font.flavor = "woff2"
    font.save(FOLDER / f"{name}.woff2")
    return name


def ranges(codes):
    """[1, 2, 3, 7] as U+1-3,U+7"""
    out = []
    for code in sorted(codes):
        if out and out[-1][1] == code - 1:
            out[-1][1] = code
        else:
            out.append([code, code])
    return ",".join(f"U+{a:X}" + (f"-{b:X}" if b > a else "") for a, b in out)


def main():
    from tempfile import TemporaryDirectory
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer
    font = TTFont(STATIC / "pretendard.woff2")
    known = set(font.getBestCmap())
    core = page_characters() & known
    common = register_characters() & known - core
    rest = sorted(known - core - common)
    slices = [rest[i:i + STEP] for i in range(0, len(rest), STEP)]
    # A later rule wins, so the wide ranges come first and may cover characters of core and common.
    parts = [(str(i), codes, f"U+{codes[0]:X}-{codes[-1]:X}") for i, codes in enumerate(slices, 1)]
    parts += [(name, codes, ranges(codes)) for name, codes in (("common", common), ("core", core)) if codes]

    instancer.instantiateVariableFont(font, {"wght": WEIGHTS}, inplace=True)
    rename(font)
    font.flavor = None
    FOLDER.mkdir(exist_ok=True)
    for old in FOLDER.glob("*.woff2"):
        old.unlink()
    with TemporaryDirectory() as folder, ProcessPoolExecutor(4) as pool:
        font.save(Path(folder) / "all.ttf")
        list(pool.map(cut, [(Path(folder) / "all.ttf", name, codes) for name, codes, _ in parts]))

    rules = "\n".join(f'@font-face{{font-family:"{NAME}";src:url(font/{name}.woff2) format("woff2");'
                      f"font-weight:{WEIGHTS[0]} {WEIGHTS[1]};font-display:swap;unicode-range:{span}}}"
                      for name, _, span in parts)
    css = STATIC / "plate.css"
    text, found = re.subn(r"(/\* fonts:[^\n]*\n).*?(/\* end of fonts \*/)", lambda m: f"{m[1]}{rules}\n{m[2]}",
                          css.read_text(encoding="utf-8"), flags=re.S)
    if found != 1:
        raise SystemExit("plate.css has lost its font markers.")
    css.write_text(text, encoding="utf-8")
    for name, codes, _ in parts:
        print(f"{(FOLDER / f'{name}.woff2').stat().st_size:8,} bytes  {len(codes):5} characters  {name}")


if __name__ == "__main__":
    main()
