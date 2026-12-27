cat /proc/loadavg
for i in 1 2 3; do
  s=$(date +%s.%N)
  GUARD_FAMILY=sendmessage-session-id python3 hooks/test_guard.py > /tmp/claude-0/s/536499221305/scratchpad/beat-$i.log 2>&1
  rc=$?
  e=$(date +%s.%N)
  echo "run $i rc=$rc seconds=$(echo "$e - $s" | bc) $(grep -c '^PASS' /tmp/claude-0/s/536499221305/scratchpad/beat-$i.log) pass lines"
done
