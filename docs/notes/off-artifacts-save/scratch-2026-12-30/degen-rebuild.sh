set -e
S=/tmp/claude-0/s/829467147927/scratchpad/degen
cd /home/user/degen
git fetch origin main roadmap
TIP=$(git rev-parse origin/roadmap)
~/.claude/bin/merge --reviewed --json > $S/ledger.json
python3 ~/.claude/skills/roadmap/live_file.py --repo /home/user/degen --ledger $S/ledger.json --out $S/live.json
python3 $S/addlists.py
rm -rf "$S/store2"; mkdir "$S/store2"; git archive origin/roadmap waiting | tar -x -C "$S/store2"
set +e
python3 ~/.claude/skills/roadmap/build.py --repo /home/user/degen --live $S/live2.json --items-from $S/store2/waiting --status-json $S/status2.json > $S/build2.log 2>&1; echo "build exit $?"
ls -l $S/status2.json || exit 1
python3 ~/.claude/skills/waiting-page/store_write.py --branch roadmap --tip $TIP --status $S/status2.json; echo "store exit $?"
