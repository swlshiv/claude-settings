for r in 51643829403 51645017946 51647037857 51647795982 51647886461 51655929340 51655930866 51655933441 51655935186; do
 for p in 1 2; do gh api "repos/swlshiv/claude-settings/actions/runs/$r/jobs?per_page=100&page=$p" --jq '.jobs[]|select(.name|test("janitor sweep \\("))|.name as $n|.steps[]|select(.name|test("fixture suite"))|"'$r' \($n) \(((.completed_at|fromdate)-(.started_at|fromdate))) s"'; done &
done; wait
