#!/usr/bin/env bash
# Fails unless NEEDS (toJSON(needs)) is non-empty and every job's result is success.
# failure, cancelled and skipped all fail: a skipped required job must not read as green.
# SCOPE_SKIPS, when set, is one JSON object {job: [scope flag, ...]}. A skipped job passes only when it is a key of that object,
# its flag list is not empty, the scope job succeeded, and each listed flag in needs.scope.outputs is exactly "false".
# A records-only run (the scope job succeeded and its records_only_skip output is exactly "true") also passes every skipped job: the run
# started no job but the decision jobs, and a failed or cancelled job still fails it. Only a set SCOPE_SKIPS opts in.
# A ready run on a queued base whose draft run proved this head (the scope job succeeded and its draft_proven output is exactly "true") also passes every skipped job:
# it repeats no check. Only a set SCOPE_SKIPS opts in.
# A records-only short run (the scope job succeeded and its records_only_short_run output is exactly "true") passes a skipped job only when
# that job carries the short-run clause in its job-level if. The names come from the calling workflow, read by
# lint/all_jobs_passed_rules.py --short-run-jobs; a lint job never carries the clause, so its skip stays red. A read that fails stops the check.
# Unset or empty, no skip passes. A SCOPE_SKIPS that is not JSON fails the check (jq exits non-zero under set -e).
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "$NEEDS" | jq -r 'to_entries[] | "\(.key): \(.value.result)"'
if [ -z "${SCOPE_SKIPS:-}" ]; then
  echo "$NEEDS" | jq -e 'length > 0 and all(.[]; .result == "success")' >/dev/null
else
  shorts='[]'
  if [ "$(echo "$NEEDS" | jq -r '.scope.outputs.records_only_short_run // ""')" = true ]; then
    shorts="$(python3 "$here/../../lint/all_jobs_passed_rules.py" --short-run-jobs "${GITHUB_WORKSPACE:-$here/../..}/${WORKFLOW:-.github/workflows/checks.yml}")"
  fi
  echo "$NEEDS" | jq -e --argjson skips "$SCOPE_SKIPS" --argjson shorts "$shorts" '
    . as $needs
    | def named_skip($name): ($skips | type) == "object" and ($skips[$name] | type) == "array" and ($skips[$name] | length) > 0
        and $needs.scope.result == "success"
        and all($skips[$name][]; . as $flag | $needs.scope.outputs[$flag] == "false");
    def records_only: $needs.scope.result == "success" and $needs.scope.outputs.records_only_skip == "true";
    def draft_proven: $needs.scope.result == "success" and $needs.scope.outputs.draft_proven == "true";
    def short_run_skip($name): $needs.scope.result == "success" and $needs.scope.outputs.records_only_short_run == "true"
        and any($shorts[]; . == $name);
    length > 0 and all(to_entries[]; .value.result == "success" or (.value.result == "skipped" and (named_skip(.key) or records_only or draft_proven or short_run_skip(.key))))' >/dev/null
fi
