#!/usr/bin/env bash
# Everything a change must pass before it is published. Needs no key and no network.
# PYTHON=python3.12 chooses another interpreter than python3.
set -euo pipefail
python=${PYTHON:-python3}
cd "$(dirname "$0")/../.."

# Tests judge the code, so they always see the same answers. With the weekly file, an unusual
# week could fail a test and stop the site until someone repaired it. build.py judges that file.
copy=$(mktemp -d)
# A deleted file is still listed until the deletion is staged.
git ls-files -coz --exclude-standard | while IFS= read -r -d "" file; do [ ! -e "$file" ] || printf "%s\0" "$file"; done | tar --null -T - -cf - | tar -xf - -C "$copy"
cp tests/fixtures/answers.json "$copy/data/answers.json"
(
  cd "$copy"
  "$python" -B -X utf8 -m unittest discover -s tests -p "test_*.py"
  node --test tests/*.test.mjs
)

"$python" -B -X utf8 build.py --origin https://example.org --base /genrank-one-device/ --out "$(mktemp -d)"
