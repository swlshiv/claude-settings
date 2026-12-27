#!/usr/bin/env bash
# The ci, hookpaths and lag lines of the six child repos, base against head of lane/fair-gates.
set -u
W=/home/user/claude-settings/.claude/worktrees
Q=/tmp/claude-0/s/536499221305/scratchpad/qs
bash "$Q/ci-six.sh" "$W/fair-base" "$Q/fair-base" > "$Q/fair-base.txt" 2>&1
bash "$Q/ci-six.sh" "$W/fair-gates" "$Q/fair-head" > "$Q/fair-head.txt" 2>&1
diff <(grep exit "$Q/fair-base.txt" | sort) <(grep exit "$Q/fair-head.txt" | sort)
for f in "$Q"/fair-head/*-ci.txt "$Q"/fair-head/*-hookpaths.txt "$Q"/fair-head/*-lag.txt; do
  n=$(basename "$f")
  diff "$Q/fair-base/$n" "$f" > "$Q/fair-diff.txt" || { echo "=== $n"; grep '^[<>]' "$Q/fair-diff.txt" | cut -c1-420; }
done
echo done
