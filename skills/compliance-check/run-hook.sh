#!/bin/sh
# Runs one hook script of the checkout that the current folder is in: run-hook.sh <script> [args].
# A child repo keeps this file at scripts/run-hook.sh, and `.claude/settings.json` names it through
# "$CLAUDE_PROJECT_DIR", so a session in a subfolder still finds it. It runs scripts/<script> of the current checkout,
# because $CLAUDE_PROJECT_DIR stays the launch tree when a session moves to a worktree, and a hook that reads the tree it
# sits in would then read the wrong one. Outside any such checkout it runs the copy beside this file. No extra process:
# the walk is shell built-ins.
name=$1
shift
top=$PWD
while [ -n "$top" ] && [ ! -x "$top/scripts/$name" ]; do top=${top%/*}; done
[ -n "$top" ] || top=${0%/scripts/*}
exec "$top/scripts/$name" "$@"
