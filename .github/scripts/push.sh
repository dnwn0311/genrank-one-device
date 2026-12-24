#!/usr/bin/env bash
# Usage: push.sh "message" path...
# Commits the paths if they changed and pushes to main, on top of anything pushed meanwhile.
set -euo pipefail
message=$1
shift
export GIT_AUTHOR_NAME="github-actions[bot]" GIT_AUTHOR_EMAIL="41898282+github-actions[bot]@users.noreply.github.com"
export GIT_COMMITTER_NAME=$GIT_AUTHOR_NAME GIT_COMMITTER_EMAIL=$GIT_AUTHOR_EMAIL
git add -- "$@"
if git diff --cached --quiet; then
  echo "바뀐 자료가 없습니다."
  exit 0
fi
git commit -q -m "$message"
gh auth setup-git
for try in 1 2 3; do
  if git push -q origin HEAD:main; then exit 0; fi
  git fetch -q origin main
  # Only our own commit: after a force push the shallow checkout would bring the replaced commits back.
  if ! git rebase -q --onto FETCH_HEAD HEAD~1; then
    git rebase --abort
    break
  fi
done
exit 1
