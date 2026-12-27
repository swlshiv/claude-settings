V=~/.claude/bin/verdict
for c in "python3 lint/check_record_slugs.py" "python3 lint/check_glossary.py" "python3 lint/check_agent_models.py" "bin/ste-changed 557ca3d5ec4da166520bb60754fe8fd01d159609" "python3 merge/test_merge_lane_pass.py ReplacedDocs"; do echo "## $c"; $V $c 2>&1 | tail -14 | cut -c1-300; done
