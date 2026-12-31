"""The scripts behind .github/workflows. No network: GitHub is a list in memory, the site a local folder."""

from contextlib import redirect_stderr, redirect_stdout
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
from unittest import TestCase, skipIf
from unittest.mock import patch

GITHUB = Path(__file__).resolve().parents[1] / ".github"
sys.path.insert(0, str(GITHUB / "scripts"))
import issue
import live_check

ENV = {"GITHUB_REPOSITORY": "o/r", "GITHUB_REPOSITORY_OWNER": "o", "GITHUB_SERVER_URL": "https://github.com",
       "GITHUB_RUN_ID": "7"}


class IssueTests(TestCase):
    def setUp(self):
        self.issues, self.writes = [], []
        self.enterContext(patch.object(issue, "api", self.api))

    def api(self, method, path, **fields):
        if method == "GET":
            self.assertIn("creator=github-actions%5Bbot%5D", path)
            return [i for i in self.issues if i.get("state") != "closed"]
        self.writes.append((method, path.removeprefix("repos/o/r/issues"), fields))
        if path.endswith("/issues"):
            self.issues.append(dict(number=len(self.issues) + 1, user={"login": issue.BOT}, **fields))
        elif not path.endswith("/comments"):
            self.issues[int(path.rsplit("/", 1)[1]) - 1].update(fields)

    def report(self, notes="", result="success", title="제목"):
        self.writes.clear()
        needs = {"build": dict(result=result, outputs={"notes": notes} if notes else {}),
                 "deploy": dict(result="skipped" if result != "success" else "success", outputs={})}
        with patch.dict(os.environ, ENV | {"NEEDS": json.dumps(needs)}), redirect_stdout(io.StringIO()):
            issue.main(title)
        return [(method, path) for method, path, _ in self.writes]

    def test_one_issue_is_opened_edited_and_closed(self):
        self.assertEqual(self.report(), [])
        self.assertEqual(self.report("질문 하나 실패"), [("POST", "")])
        self.assertEqual(self.writes[0][2]["assignees"], ["o"])
        self.assertEqual(self.report("질문 하나 실패"), [("PATCH", "/1")])  # silent
        self.assertEqual(self.report("질문 하나 실패\n한도 10초 후", "failure"), [("PATCH", "/1"), ("POST", "/1/comments")])
        self.assertNotIn("질문 하나", self.writes[1][2]["body"])
        self.assertIn("이전 배포 그대로", self.writes[1][2]["body"])
        self.assertEqual(self.report("질문 하나 실패\n한도 99초 후", "failure"), [("PATCH", "/1")])
        self.assertEqual(self.report(title="다른 제목"), [])
        self.assertEqual(self.report(), [("POST", "/1/comments"), ("PATCH", "/1")])
        self.assertEqual(self.issues[0]["state"], "closed")
        self.assertEqual(self.report("다시 실패"), [("POST", "")])

    def test_issues_of_other_people_are_left_alone(self):
        self.issues.append(dict(number=1, title="제목", body="", user={"login": "someone"}))
        self.assertEqual(self.report(), [])
        self.assertEqual(self.report("실패"), [("POST", "")])

    def test_only_our_own_sentences_reach_the_issue(self):
        key = "grk_" + "secret"
        self.report(f'Traceback (most recent call last):\n{{"body": 1}}\n키 {key} 오류\n```\n가```나\x1b\n' + "가" * 999)
        body = self.issues[0]["body"]
        for absent in (key, "Traceback", '"body"', "가```나", "\x1b", "가" * 301):
            self.assertNotIn(absent, body)
        self.assertIn("키 (가림) 오류", body)
        self.report("\n".join(f"{n}번째 줄" for n in range(99)))
        self.assertIn("그 밖에 69줄", self.issues[0]["body"])


class LiveCheckTests(TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        folder = self.folder

        class Files(SimpleHTTPRequestHandler):
            def __init__(self, *args):
                super().__init__(*args, directory=folder)

            def log_message(self, *args):
                pass

            def list_directory(self, path):
                self.send_error(404)
        server = self.enterContext(ThreadingHTTPServer(("127.0.0.1", 0), Files))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.home = f"http://127.0.0.1:{server.server_port}/one/"
        self.sleep = self.enterContext(patch.object(live_check.time, "sleep"))
        self.build = "2026-12-20 " + "a" * 64
        page = '<body data-week="2026-12-20"><h1>x</h1><form><script src="/one/a.mjs">'
        for name, text in {"index.html": page, "licences/1/index.html": page, "answers/q/index.html": page,
                           "a.mjs": "", "build.txt": self.build + "\n", "sitemap.xml": "".join(
                               f"<loc>{self.home}{p}</loc>" for p in ("", "licences/1/", "answers/q/"))}.items():
            self.write(name, text)

    def write(self, name, text):
        file = self.folder / "one" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")

    def check(self, *expected):
        self.err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(self.err):
            return live_check.main(self.home, *expected)

    def test_waits_for_the_new_build(self):
        self.assertEqual(self.check(self.build), 0)
        self.sleep.assert_not_called()
        new = "2026-12-27 " + "b" * 64
        self.assertEqual(self.check(new), 1)
        self.assertEqual(self.sleep.call_count, live_check.TRIES - 1)
        self.assertIn("이전 배포(2026-12-20", self.err.getvalue())

        def arrives(_):
            self.write("build.txt", new)
            for name in ("index", "licences/1/index", "answers/q/index"):
                self.write(name + ".html", '<body data-week="2026-12-27"><h1>x</h1><form>')
        self.sleep.side_effect = arrives
        self.assertEqual(self.check(new), 0)

    def test_each_broken_part_is_named(self):
        for name, text, message in (("answers/q/index.html", '<h1 data-week="2026-12-13">', "answers/q/ 쪽의 내용이"),
                                    ("index.html", '<body data-week="2026-12-20">', "쪽의 내용이"),
                                    ("a.mjs", None, "a.mjs 파일이"), ("licences/1/index.html", None, "HTTP 404"),
                                    ("sitemap.xml", "", "licences/ 쪽이 없습니다"), ("build.txt", "<html>", "build.txt")):
            with self.subTest(name):
                file = self.folder / "one" / name
                before = file.read_text(encoding="utf-8")
                file.unlink() if text is None else self.write(name, text)
                self.assertEqual(self.check(), 1)
                self.assertIn(message, self.err.getvalue())
                self.write(name, before)
        self.assertEqual(self.check(), 0)


@skipIf(os.name == "nt", "the workflow runs on Linux")
class ShellTests(TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        (self.folder / "gh").write_text("#!/bin/sh\n")
        (self.folder / "gh").chmod(0o755)
        self.env = {"PATH": f"{self.folder}:{os.environ['PATH']}", "HOME": str(self.folder),
                    "GIT_CONFIG_NOSYSTEM": "1", "RUNNER_TEMP": str(self.folder),
                    **{name: str(self.folder / name) for name in ("GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY")}}

    def run_in(self, where, *command, code=0):
        done = subprocess.run(command, cwd=self.folder / where, env=self.env, capture_output=True, text=True)
        self.assertEqual(done.returncode, code, done.stderr)
        return done.stdout

    def commit(self, where, text, file="data.json"):
        (self.folder / where / file).write_text(text)
        self.run_in(where, "git", "add", "-A")
        self.run_in(where, "git", "-c", "user.name=o", "-c", "user.email=o", "commit", "-qm", "owner")
        self.run_in(where, "git", "push", "-q", "origin", "HEAD:main")

    def push(self, text, code=0):
        (self.folder / "job/data.json").write_text(text)
        self.run_in("job", "bash", str(GITHUB / "scripts/push.sh"), "새 자료", "data.json", code=code)
        return self.run_in("origin.git", "git", "log", "--format=%s", "main").split("\n")[:-1]

    def test_push_keeps_what_others_pushed_meanwhile(self):
        self.run_in(".", "git", "init", "-q", "--bare", "-b", "main", "origin.git")
        self.run_in(".", "git", "clone", "-q", "origin.git", "owner")
        self.commit("owner", "1\n")
        self.run_in(".", "git", "clone", "-q", "--depth", "1", f"file://{self.folder}/origin.git", "job")
        self.assertEqual(self.push("1\n"), ["owner"])  # unchanged: no commit
        self.commit("owner", "x", "README")
        self.assertEqual(self.push("2\n"), ["새 자료", "owner", "owner"])
        self.run_in("owner", "git", "pull", "-q")
        self.commit("owner", "owner's 3\n")
        self.assertEqual(self.push("bot's 3\n", code=1)[0], "owner")

    def test_notes_reach_the_next_job(self):
        self.run_in(".", "bash", str(GITHUB / "scripts/notes.sh"), "", "첫 줄", "둘째 줄")
        self.assertEqual((self.folder / "GITHUB_OUTPUT").read_text(),
                         "notes<<END_OF_NOTES\n첫 줄\n둘째 줄\n\nEND_OF_NOTES\n")


class WorkflowTests(TestCase):
    def test_genrank_proof_does_not_deploy_or_publish_answers(self):
        source = (GITHUB / "workflows" / "verify-genrank.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", source)
        self.assertIn("github.ref == 'refs/heads/main'", source)
        self.assertIn("contents: read", source)
        self.assertIn("verify_genrank.py --live", source)
        self.assertEqual(source.count("secrets.GENRANK_API_KEY"), 1)
        for operation in ("pull_request", "push:", "schedule:", "deploy-pages", "git push", "upload-artifact", ": write"):
            self.assertNotIn(operation, source)

    def test_workflows_stay_within_their_limits(self):
        for file in (GITHUB / "workflows").glob("*.yml"):
            text = file.read_text(encoding="utf-8")
            with self.subTest(file.name):
                for use in re.findall(r"uses: (.*)", text):
                    self.assertRegex(use, r"^[\w-]+/[\w-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+$")
                self.assertEqual(text.count("runs-on:"), len(re.findall(r"^    timeout-minutes: \d+$", text, re.M)))
                self.assertEqual(text.count("actions/checkout@"), text.count("persist-credentials: false"))
                self.assertRegex(text, r"(?m)^permissions:( \{\}|\n  contents: read)$")
                self.assertNotIn("pull_request_target", text)
                if "pull_request:" in text:
                    self.assertNotRegex(text, r"secrets\.|github\.token|: write")
