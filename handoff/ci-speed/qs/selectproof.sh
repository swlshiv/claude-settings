#!/usr/bin/env bash
# usage: selectproof.sh <label> : the case under the CI runner's lookup order of `select`
T=StrictExceptions.test_a_listed_file_that_no_rule_names_a_test_for_is_not_narrow
out=/tmp/claude-0/s/536499221305/scratchpad/qs/selectproof-$1.txt
PYTHONPATH=/tmp/claude-0/s/536499221305/scratchpad/qs/selectproof python3 lint/test_compliance_probes.py $T > "$out" 2>&1
echo "$1 exit $?"
grep -E "^(FAILED|OK|Ran)|has no attribute 'select'" "$out" | cut -c1-160
