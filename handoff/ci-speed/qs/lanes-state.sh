#!/usr/bin/env bash
# For each lane workflow: agents done, newest write, the pushed head, and each checkout with its uncommitted files.
P=/root/.claude/projects/-home-user/29cebc79-fe29-5069-be46-6547e6361bc4/subagents/workflows
date -u +%T
while read -r run lane; do
  J=$P/$run/journal.jsonl
  newest=$(ls -t "$P/$run"/agent-*.jsonl | head -1)
  echo "== $lane results=$(grep -c '"type":"result"' "$J") started=$(grep -c '"type":"started"' "$J") newest $(date -u -r "$newest" +%T) pushed $(git ls-remote origin "refs/heads/lane/$lane" | cut -c1-10)"
  git worktree list --porcelain | sed -n "s/^worktree \(.*$run-[0-9]*\)$/\1/p" | while read -r w; do
    echo "   ${w##*/} $(git --git-dir="$(cat "$w/.git" | cut -d' ' -f2)" --work-tree="$w" log -1 --format='%h %s' | cut -c1-80) | uncommitted $(cd "$w" && git status --short | wc -l)"
  done
done <<'E'
wf_cbb33dff-df4 queue-speed-2
wf_9e7ef062-940 fair-gates
wf_3a160725-a56 guard-wait-rules
wf_d638d605-7c9 guard-remedies
wf_b2e669f7-6c3 builder-js-merge
wf_1e53ea5b-afe banchi-mutation-runner
wf_904745ba-cc3 ready-checks-at-merge
E
