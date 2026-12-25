# shellcheck shell=bash
# Harness for the traps of a shell tool that only the tool's own process may act on. lint/test_sim_test.sh and
# lint/test_ios_ship.sh source it, and so do the harness scripts they write. A harness is a tool's own process: it sources a
# tool's functions, sets up what a run holds, and takes the tool's trap lines.

# forked_read SCRIPT DIR TRAPS: DIR/functions gets SCRIPT's top-level functions, DIR/traps its lines that match TRAPS.
forked_read() {
  mkdir -p "$2"
  awk '/^[a-z_]+\(\) \{/ { print; if ($0 !~ /\}[[:space:]]*$/) body = 1; next }
       body { print; if ($0 ~ /^\}/) body = 0 }' "$1" > "$2/functions"
  grep -e "$3" "$1" > "$2/traps"
}

# forked_child DIR: a forked child that still holds the traps of DIR/traps, as before it resets them, ends by a real TERM.
# DIR/child_rc gets its exit code.
forked_child() {
  (
    eval "$(cat "$1/traps")"
    sh -c 'kill -TERM $PPID'
    exit 0
  )
  echo $? > "$1/child_rc"
}

# forked_no_pid_read DIR: the /bin/sh that DIR/functions runs now prints nothing, as a read that fails does. DIR/no_pid_ran
# records that it ran.
forked_no_pid_read() {
  printf '%s\n' '#!/bin/sh' ": > '$1/no_pid_ran'" > "$1/no_pid"
  chmod +x "$1/no_pid"
  sed "s|/bin/sh |$1/no_pid |g" "$1/functions" > "$1/functions.tmp" && mv "$1/functions.tmp" "$1/functions"
}
