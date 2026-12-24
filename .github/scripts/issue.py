"""Keep one open GitHub issue per topic while something fails, and close it after a good run.

NEEDS is the "needs" context of the workflow as JSON: the result of each job and its output "notes".
Run: NEEDS="{...}" python3 .github/scripts/issue.py "제목"
"""
from datetime import datetime, timedelta, timezone
import json
import os
import re
import subprocess
import sys
from urllib.parse import quote

BOT = "github-actions[bot]"
FAILED = {
    "build": "사이트를 만들지 못했습니다. 지금 사이트는 이전 배포 그대로입니다.",
    "deploy": "GitHub Pages 배포가 실패했습니다. 지금 사이트는 이전 배포 그대로입니다.",
    "live": "배포한 뒤 공개 주소에서 새 자료를 확인하지 못했습니다.",
    "licences": "허가 재확인에서 확인할 것이 나왔거나 식약처 목록에 닿지 못했습니다. 사이트는 그대로입니다.",
    "registry": "식약처 허가 목록을 새로 받지 못했습니다. 저장된 목록을 그대로 씁니다.",
}


def api(method, path, **fields):
    done = subprocess.run(["gh", "api", "--method", method, path, *(["--input", "-"] if fields else [])],
                          input=json.dumps(fields), stdout=subprocess.PIPE, text=True, check=True)
    return json.loads(done.stdout or "null")


def problems(needs):
    """What a person has to know, one line each. An empty list means the run was good."""
    lines = []
    for job, state in needs.items():
        if state["result"] not in ("success", "skipped"):  # skipped: an earlier job says why
            lines.append(FAILED[job])
        for line in (state["outputs"].get("notes") or "").splitlines():
            # Only our own Korean sentences, so a traceback never gets here, and nothing shaped like a key.
            line = re.sub(r"grk_\S*", "(가림)", "".join(c for c in line if c.isprintable())).strip()
            line = line.replace("```", "'''")
            if re.search("[가-힣]", line) and line not in lines:
                lines.append(line if len(line) <= 300 else line[:300] + "…")
    return lines[:30] + ([f"그 밖에 {len(lines) - 30}줄"] if len(lines) > 30 else [])


def body(lines):
    env = os.environ
    site = f"{env['GITHUB_SERVER_URL']}/{env['GITHUB_REPOSITORY']}"
    quoted = "\n".join(lines)
    now = datetime.now(timezone.utc) + timedelta(hours=9)
    return (f"자동 작업에 확인할 것이 있습니다. 마지막 확인은 한국 시간으로 {now:%Y-%m-%d %H:%M}입니다.\n\n"
            f"```text\n{quoted}\n```\n\n"
            f"할 일은 [운영 안내]({site}/blob/main/docs/operations.md#실패-알림-읽는-법)에 있습니다. "
            f"자세한 기록은 [이 실행]({site}/actions/runs/{env['GITHUB_RUN_ID']})에서 볼 수 있습니다.\n\n"
            "다시 성공하면 이 글은 자동으로 닫힙니다. 계속 실패하면 새 글을 만들지 않고 여기를 고쳐 씁니다.")


def _same(text):
    return re.sub(r"\d+초", "초", text)  # the seconds left of a request limit differ every day


def main(title):
    env = os.environ
    issues = f"repos/{env['GITHUB_REPOSITORY']}/issues"
    lines = problems(json.loads(env["NEEDS"]))
    found = [i for i in api("GET", f"{issues}?state=open&creator={quote(BOT)}&per_page=100")
             if i["title"] == title and i["user"]["login"] == BOT and "pull_request" not in i]
    if lines and not found:
        # An assignee is told by email even when the repository is not being watched.
        api("POST", issues, title=title, body=body(lines), assignees=[env["GITHUB_REPOSITORY_OWNER"]])
        print("새 이슈를 열었습니다.")
    elif lines:
        number, before = found[0]["number"], _same(found[0]["body"] or "")
        api("PATCH", f"{issues}/{number}", body=body(lines))
        new = [line for line in lines if _same(line) not in before]
        if new:  # an edit is silent, so say it once when there is something new
            api("POST", f"{issues}/{number}/comments", body="새로 확인할 것이 있습니다.\n\n```text\n"
                + "\n".join(new) + "\n```")
        print(f"이슈 {number}번을 고쳤습니다.")
    for issue in [] if lines else found:
        api("POST", f"{issues}/{issue['number']}/comments",
            body="다음 실행이 문제 없이 끝나 닫습니다. "
                 f"[실행 기록]({env['GITHUB_SERVER_URL']}/{env['GITHUB_REPOSITORY']}/actions/runs/{env['GITHUB_RUN_ID']})")
        api("PATCH", f"{issues}/{issue['number']}", state="closed", state_reason="completed")
        print(f"이슈 {issue['number']}번을 닫았습니다.")


if __name__ == "__main__":
    main(sys.argv[1])
