"""Reproduce the December handoff from an unconfigured clone or ZIP, without a key."""
import argparse
from contextlib import closing
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread

ROOT = Path(__file__).resolve().parent


def check_server():
    import server

    pages = {
        "/": "HEM-7180",
        "/continuity/trial": "data-trial=",
        "/continuity/check": 'id="watch"',
        "/static/watch-data.mjs": "watchCSV",
        "/static/watch-week.json": "recent",
    }
    with TemporaryDirectory() as tmp, server.ReviewServer(("127.0.0.1", 0), server.Handler) as http:
        http.store = server.Store("", Path(tmp) / "latest.json")
        thread = Thread(target=http.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            for path, marker in pages.items():
                with closing(HTTPConnection(*http.server_address, timeout=10)) as conn:
                    conn.request("GET", path)
                    response = conn.getresponse()
                    body = response.read().decode("utf-8")
                    if response.status != 200 or marker not in body:
                        raise SystemExit(f"로컬 응답 확인 실패 · {path} · HTTP {response.status}")
                    if path.endswith(".json") and json.loads(body)["weeks"] != server.PLATES["weeks"]:
                        raise SystemExit("추적 자료와 저장 자료의 측정 주가 다릅니다.")
        finally:
            http.shutdown()
            thread.join()
    print("로컬 서버 확인 · 첫 화면, 한 주 가리기, 다음 주 추적, 추적 코드와 주차 자료", flush=True)


def main():
    parser = argparse.ArgumentParser(description="인수인계 저장본 검산 · 외부 API 호출 없음")
    parser.add_argument("--require-node", action="store_true", help="Node.js가 없으면 종료 코드 2 반환")
    args = parser.parse_args()
    if sys.version_info < (3, 12):
        raise SystemExit("Python 3.12 이상에서 실행하세요.")
    os.environ.pop("GENRANK_API_KEY", None)
    os.environ["PYTHON"] = sys.executable
    sys.dont_write_bytecode = True

    def run(*cmd):
        result = subprocess.run(cmd, cwd=ROOT)
        if result.returncode:
            raise SystemExit(result.returncode)

    python = (sys.executable, "-B", "-X", "utf8")
    run(*python, ".github/scripts/verify_trial.py")
    for suite in ("test_preregister.py", "test_view_trial.py"):
        if not (ROOT / "tests" / suite).is_file():
            raise SystemExit(f"검사 파일이 없습니다 · tests/{suite}")
        run(*python, "-m", "unittest", "discover", "-s", "tests", "-p", suite)
    check_server()
    node = shutil.which("node")
    if not node:
        print("부분 확인 · Node.js가 없어 다중 추적, CSV, 노트북 검사를 생략했습니다. "
              "Node.js 22 이상을 준비한 뒤 다시 실행하세요.", file=sys.stderr)
        return 2 if args.require_node else 0
    run(node, ".github/scripts/verify_watch.mjs")
    run(node, "--test", "tests/watch-data.test.mjs", "tests/scope-data.test.mjs", "tests/replication.test.mjs")
    print("인수인계 검산 통과 · 12월 저장본 기준 · 실시간 API는 호출하지 않았습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
