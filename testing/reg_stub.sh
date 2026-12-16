# shellcheck shell=sh
# testing/reg_stub.sh: the reg.exe stub that the install suites share. install.sh writes the user PATH through reg.exe
# when its uname is Windows (MINGW, MSYS or CYGWIN), so a run on a real Windows uname must never reach the real tool. Source
# it near the top of a suite:
#   . "$REPO_ROOT/testing/reg_stub.sh"
#   reg_stub_make <dir>        writes <dir>/reg and <dir>/reg.exe, for one fake uname or one suite
#   reg_stub_suite <dir>       reg_stub_make <dir>, then puts <dir> first on PATH for every child of the suite, and sets
#                              REG_STUB_ENV, the environment override an install run needs (see below)
#   reg_stub_default_key_calls <dir>   prints each call in <dir>/calls that names the default user Environment key
#
# The stub's registry is <dir>/state, one folder per key (<key with \ and : as _>, holding kind and data, and error when
# a read must fail after it printed the value). Each call's argv is one line of <dir>/calls: the MSYS2_ARG_CONV_EXCL value,
# then each argument, tab-separated. Output and exit codes are reg.exe's: CRLF lines, and exit 1 with an ERROR line for a
# value that is missing. A key with an error file prints its value, then the error on stderr, and exits 1.
#
# REG_STUB_ENV is the override: `CLAUDE_SETTINGS_USER_ENV_KEY=` with a key that no one reads. A case puts "$REG_STUB_ENV" in
# its `env -i` line, because env -i drops the caller's environment, and so drops the override too.

reg_stub_make() {
  mkdir -p "$1/state"
  cat > "$1/reg" <<'STUB'
#!/bin/sh
d=${0%/*}
call="MSYS2_ARG_CONV_EXCL=${MSYS2_ARG_CONV_EXCL-unset}"
for a in "$@"; do call="$call$(printf '\t')$a"; done
printf '%s\n' "$call" >> "$d/calls"
op=$1; key=$2
st="$d/state/$(printf '%s' "$key" | tr '\\:' '__')"
case "$op" in
  query)
    if [ ! -f "$st/data" ]; then
      printf '\r\n\r\n'
      printf 'ERROR: The system was unable to find the specified registry key or value.\r\n' >&2
      exit 1
    fi
    printf '\r\n%s\r\n    Path    %s    %s\r\n' "$key" "$(cat "$st/kind")" "$(cat "$st/data")"
    if [ -f "$st/error" ]; then
      printf 'ERROR: %s\r\n' "$(cat "$st/error")" >&2
      exit 1
    fi
    ;;
  add)
    t=; dd=
    shift 2
    while [ $# -gt 0 ]; do
      case "$1" in
        /t) t=$2; shift ;;
        /d) dd=$2; shift ;;
      esac
      shift
    done
    mkdir -p "$st"
    printf '%s' "$t" > "$st/kind"
    printf '%s' "$dd" > "$st/data"
    printf 'The operation completed successfully.\r\n'
    ;;
  *) exit 2 ;;
esac
STUB
  cp "$1/reg" "$1/reg.exe"
  chmod +x "$1/reg" "$1/reg.exe"
}

reg_stub_suite() {
  reg_stub_make "$1"
  PATH="$1:$PATH"; export PATH
  REG_STUB_ENV='CLAUDE_SETTINGS_USER_ENV_KEY=HKCU:\Software\claude-settings-test\stub'; export REG_STUB_ENV
  unset CLAUDE_SETTINGS_USER_ENV_KEY
}

# The calls that name the default key, HKCU\Environment, the one an install writes with no override. Keys are
# case-insensitive, and install.sh writes the HKCU\ form, so the match folds case and takes either colon form.
reg_stub_default_key_calls() {
  [ -f "$1/calls" ] || return 0
  awk -F '\t' 'tolower($3) ~ /^hkcu:?\\environment$/' "$1/calls"
}
