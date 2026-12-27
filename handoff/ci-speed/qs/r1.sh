Q=/tmp/claude-0/s/536499221305/scratchpad/qs
python3 $Q/edit/round1b.py
grep -n "ALIGNED_SKILL_FILES" lint/test_compliance_probes.py | cut -c1-160
python3 $Q/macform.py
python3 $Q/snipcheck.py
