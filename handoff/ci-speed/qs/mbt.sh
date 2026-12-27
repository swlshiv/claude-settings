#!/usr/bin/env bash
# usage: mbt.sh <label> : the classes of lane start-attaches-mailbox side by side, verdict lines only
o=/tmp/claude-0/s/536499221305/scratchpad/qs/mbt-$1
python3 hooks/test_mail.py RefusedLogin > "$o-mail.txt" 2>&1 & a=$!
python3 lint/test_lane_start.py LaneStartHelper.test_the_line_before_the_brief_tells_the_session_to_attach_the_mailbox_and_wait_for_mail > "$o-line.txt" 2>&1 & b=$!
python3 lint/test_lane_start.py SharedConstants > "$o-const.txt" 2>&1 & c=$!
wait $a; echo "mail exit $?"; wait $b; echo "line exit $?"; wait $c; echo "const exit $?"
grep -hE "^(FAIL|ERROR):|^Ran|^(FAILED|OK)|^AssertionError|^[A-Za-z]*Error" "$o-mail.txt" "$o-line.txt" "$o-const.txt" | cut -c1-230
