#!/usr/bin/env bash
# pytest を実行し、成否にかかわらず結果を tests/results/ に残す。
# 使い方: scripts/record_test.sh <ラベル> <pytest の引数...>
set -uo pipefail
cd "$(dirname "$0")/.."
label="$1"; shift
out="tests/results/$(date +%Y%m%d-%H%M%S)_${label}.txt"
{
  echo "label: ${label}"
  echo "started: $(date --iso-8601=seconds)"
  echo "command: uv run pytest $*"
  echo "---"
} > "$out"
uv run pytest "$@" 2>&1 | tee -a "$out"
code=${PIPESTATUS[0]}
{ echo "---"; echo "exit_code: ${code}"; } >> "$out"
echo "結果: ${out} (exit ${code})"
exit "$code"
