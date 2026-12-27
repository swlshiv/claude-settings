set -e
R1=28961fce6100ec3d5b4482ed3b06d95e094ae07d
LIVE=09c7aeb2408f9f6714b34f5d6ac5ed61e17184f7
~/.claude/bin/merge --review-record 5721 --head $R1 --round 1:reviewer:sonnet:PASS --post
~/.claude/bin/merge --review-record 5721 --head $LIVE --round 1:reviewer:sonnet:PASS --fix-check $R1:reviewer:sonnet:PASS --post
