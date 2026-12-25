#!/bin/sh
# Runs one hook script of the checkout that the current folder is in: run-hook.sh <script> [args].
# A child repo keeps this file at scripts/run-hook.sh, and `.claude/settings.json` names it through
# "$CLAUDE_PROJECT_DIR", so a session in a subfolder still finds it. $CLAUDE_PROJECT_DIR stays the launch tree when a
# session moves to a worktree, and a hook that reads the tree it sits in would then read the wrong one. So it runs
# scripts/<script> of the current checkout, but only when that checkout is the launch repo or one of its worktrees. In
# every other case, another repo too, it runs the copy beside this file. No extra process: shell built-ins only.
name=$1
shift
home=${0%/scripts/*}

# Sets $common, the git folder that the checkout at $1 shares with its worktrees.
common_of() {
  common=$1/.git
  [ -f "$common" ] || return 0
  read -r link < "$common"
  link=${link#gitdir: }
  case $link in /* | ?:*) common=$link ;; *) common=$1/$link ;; esac
  [ -f "$common/commondir" ] || return 0
  read -r up < "$common/commondir"
  case $up in /* | ?:*) common=$up ;; *) common=$common/$up ;; esac
}

top=$PWD
found=
while [ -n "$top" ]; do
  [ -n "$found" ] || [ ! -x "$top/scripts/$name" ] || found=$top
  [ ! -e "$top/.git" ] || break
  top=${top%/*}
done
if [ -n "$top" ] && [ -n "$found" ]; then
  root=$home
  while [ -n "$root" ] && [ ! -e "$root/.git" ]; do
    case $root in */*) root=${root%/*} ;; *) root= ;; esac
  done
  if [ -n "$root" ]; then
    common_of "$top"
    here=$common
    common_of "$root"
    [ ! "$here" -ef "$common" ] || home=$found
  fi
fi
exec "$home/scripts/$name" "$@"
