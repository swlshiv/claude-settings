for m in desktop-statusline plain-diff session-board start-lane token-weather; do
  v=$(git show origin/main:mods/$m/.claude-plugin/plugin.json | python3 -c 'import json,sys;print(json.load(sys.stdin).get("version"))')
  echo "$m main=$v installed=$(ls ~/.claude/plugins/cache/claude-settings/$m | tr '\n' ' ')"
done
for p in $(pgrep -x claude) $(pgrep -x node); do echo "$p $(ps -o comm= -p $p) started $(ps -o lstart= -p $p)"; done | head
echo "-- transcript signs"
T=/root/.claude/projects/-home-user/29cebc79-fe29-5069-be46-6547e6361bc4.jsonl
grep -oE 'start_lane|/board|/plain-diff|/safe-stop|token-weather' $T | sort | uniq -c
echo "-- docs"
grep -niE "cloud|desktop app|reload|restart" mods/*/README.md mods/README.md 2>/dev/null | cut -c1-240 | head -24
claude --version
ls mods/session-board mods/session-board/hooks | head -30
