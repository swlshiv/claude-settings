#!/bin/sh
# Runs the probe groups the joined lane changes on the six child repos, with main's code and with the lane's, and prints what differs.
O=/tmp/claude-0/s/536499221305/scratchpad/qs/six
NEW=/home/user/claude-settings/.claude/worktrees/compliance-rows-rest
OLD=/tmp/claude-0/s/536499221305/scratchpad/qs/six/main
mkdir -p "$O/main" "$O/old" "$O/new"
cd "$NEW" || exit 9
git archive origin/main | tar -x -C "$OLD"
for d in swlshiv/banchi swlshiv/mailaudit home ios-adblock degen q_max; do
  n=$(basename $d)
  for g in ci ios lanecap excel playwright; do
    for side in old new; do
      root=$OLD; [ $side = new ] && root=$NEW
      (cd "$root" && timeout 240 python3 lint/compliance_probes.py $g /home/user/$d) > "$O/$side/$n-$g.txt" 2>&1
      echo "exit $?" >> "$O/$side/$n-$g.txt"
    done
    if ! cmp -s "$O/old/$n-$g.txt" "$O/new/$n-$g.txt"; then
      echo "== $n $g"
      diff "$O/old/$n-$g.txt" "$O/new/$n-$g.txt" | grep '^[<>]' | cut -c1-260
    fi
  done
  (cd "$NEW" && python3 lint/compliance_probes.py lag /home/user/$d) > "$O/new/$n-lag.txt" 2>&1
  echo "== $n lag: $(head -1 "$O/new/$n-lag.txt")"
done
echo done
