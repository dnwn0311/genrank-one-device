#!/usr/bin/env bash
# Usage: notes.sh ["one more line"...]
# Shows $RUNNER_TEMP/notes in the log and the summary, and hands it to the report job as the output "notes".
set -euo pipefail
notes=$RUNNER_TEMP/notes
touch "$notes"
for line in "$@"; do
  if [ -n "$line" ]; then echo "$line" >> "$notes"; fi
done
tee -a "$GITHUB_STEP_SUMMARY" < "$notes"
{ echo "notes<<END_OF_NOTES"; cat "$notes"; echo; echo "END_OF_NOTES"; } >> "$GITHUB_OUTPUT"
