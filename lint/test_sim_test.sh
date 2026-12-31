#!/usr/bin/env bash
# Tests for bin/sim-test. CI runs this under /bin/bash (3.2) and under bash on PATH in the shell-macos jobs, which skip pull requests.
# On a pull request, the ubuntu checks-rest job runs it under bash on PATH when shell_macos is set.
# SIM_TEST=PATH picks the script under test; the default is bin/sim-test in this repo. A red run points it at a stub.
# No real simulator or xcodebuild is touched. xcrun, xcodebuild, top and mkdir are PATH shims, and the tool runs under
# a temp HOME with no CLAUDE_CONFIG_DIR. Temp files follow decisions/test-temp-standard.md: one run folder <pid>-<UUID>
# under one temp root, and the first request of a run sweeps siblings older than a day.
# The tool's contract:
#  - Flags first, all double-dash: --device duo|pro (default duo), --hold, --for S. The first argument it does not know
#    starts xcodebuild's own arguments, which pass through unchanged. Any other --device value: one usage line on stderr,
#    exit 2, no lock, no boot. -h or --help before xcodebuild's own: the usage, exit 0. Any other two-dash word there:
#    the usage, exit 2. Neither takes a lock or a lease, or calls simctl or xcodebuild.
#  - A booted Duo (its name contains "iPhone Duo") is reused by UDID: no boot, no shutdown, no lease. With two, the first
#    is used. An iPad is not an iPhone. pro reuses the first booted iPhone whose name does not contain "Duo".
#  - Beside a booted phone: a duo run with the 18 Pro booted, or a pro run with a Duo booted, is allowed (record
#    sims-load-brake-only). It boots its own device, runs, and shuts down only that device.
#  - None booted, its own boot: the lease (bin/sim-lease, beside the script) grants the UDID for the role, duo slot 1 or
#    2 or the pro UDID. The tool boots that UDID, tests, and shuts that same UDID down. The lease finds each phone by its
#    name in the device list (`simctl list devices -j`); the cases give it that list from the stub's devices.json.
#  - A failed boot exits non-zero, runs no xcodebuild, and shuts nothing down.
#  - No booted-device count stops an own boot (ruling sims-load-brake-only): beside any number of booted devices it boots.
#    Its own boot still needs a lease, which checks the load.
#  - A no-op lease (sim-lease prints none: CI or GITHUB_ACTIONS true, or not Darwin): it boots nothing, runs nothing,
#    prints one stderr line saying no lease, and exits 1.
#  - --hold: no xcodebuild. It takes the lock and a device as above, prints `sim-test: holding <UDID> as pid <PID>`
#    on stdout, and exports SIM_TEST_UDID. With `-- CMD ARGS`, CMD runs as its child, the hold ends when CMD ends, with no
#    total time limit (owner: "no arbitrary time limits, only hangs"), and the exit code is CMD's. The shared hang stop
#    (decision hang-stop) ends a hung CMD with exit 124 and one line that names the hang. With no
#    CMD, it waits until S passes (exit 0) or INT, TERM or HUP arrives (exit 130), and the holding line ends `for <S>s`.
#    Then it cleans up as a test run does: it shuts down what it booted, gives the lease, and frees the lock.
#  - --for S: only with --hold. Default 300, max 900. Out of range or not an integer: exit 2, no lock, no boot. With a CMD
#    it is accepted and stops nothing.
#  - The exit code is otherwise xcodebuild's. The tool runs no top.
#  - One lock per device, the folder state/sim-test.lock.<UDID> under the config dir, held for the whole run, a hold included,
#    and freed on every exit, SIGHUP too. A run locks the device it uses, so a run on another device is not blocked. A live
#    holder of that device's lock is waited for (SIM_TEST_LOCK_WAIT seconds, then refused). A dead holder is taken over.
#    A lock folder with no pid file counts as held for 60 s, then it is taken over.
#  - Its own boot takes the lease for its role (`sim-lease take --device duo|pro --udid`) before simctl boot. At a 5-minute
#    load per CPU of 4.0 or more (the per-CPU limit, judge_cpu in hooks/guard_load_brake.py) it waits, then exits 1 with no
#    boot. The 1-minute load is not judged. The lease is released on every exit, INT and
#    TERM too. The reuse path takes no lease.
#  - Every xcodebuild call carries `-collect-test-diagnostics never`, so a failed UI test starts no simctl diagnose
#    (up to 10 minutes). A caller's own `-collect-test-diagnostics VALUE` wins: its value stays, with no second copy.
#  - A SpringBoard crash loop (3 new SpringBoard-*.ips reports during the run that name this run's UDID, or no device
#    folder) stops xcodebuild and exits non-zero. The stop line says "shut down" if it booted the simulator, else "left".
#  - A `simctl list` that fails (non-zero): exit 1, no boot, no xcodebuild. The booted list is never read as empty.
#  - A duo run that queued behind the load re-reads the booted list after its grant: an 18 Pro booted by then is not a
#    refusal, and the duo boots its own Duo beside it.
#  - `--hold --for S -- CMD` with CMD still running at S: CMD goes on to its end. A crash loop stops a hold, with or
#    without CMD.
#  - A run that waits for a held device names the holder's pid and since when it holds it (`since <time>`).
#  - TERM to the tool during the lease wait: it ends at once, not after the wait, with no boot, its queue place and the
#    lock freed. TERM during a simctl boot: the device still comes up, so it is shut down and recorded.
#  - Wallpaper store (step sim-wallpaper-store-drop): on its own-boot path, after the lease and the re-scan and before
#    `simctl boot`, the tool deletes the device's PRBPosterExtensionDataStore folder while the device is shut down. The
#    devices root is $HOME/Library/Developer/CoreSimulator/Devices, or SIM_TEST_DEVICES_DIR when that is set. Only that
#    folder goes: its siblings and another device's store stay. Reuse (also a reuse the re-scan finds after the lease), a
#    refusal and a no-op lease never touch it. An absent or empty folder is no error. A symlink at that path: its target
#    is never deleted.
#  - Own boot only: right after `simctl boot` and its record, it runs `xcrun simctl spawn UDID launchctl disable
#    user/foreground/LABEL` for each label in bin/sim-noise-services, beside the script: one label per line, `#` comments
#    and blank lines allowed. A failed spawn never fails the run and prints nothing; xcodebuild still runs. The reuse path,
#    the refusals and a failed boot run no disable call. chronod and AppIntentsLiveEntityService are never disabled.
#  - Own boot: `simctl bootstatus UDID` runs once after `simctl boot` and before the first disable call. A bootstatus that
#    fails or hangs changes no exit code and stops no spawn. A TERM or INT during it, or during a hanging disable call,
#    ends the tool at once with the same cleanup: the device shut down, the lease given, the lock freed.
#  - Own boot: the whole noise step (bootstatus, then one disable call per label) is bounded by SIM_TEST_NOISE_WAIT seconds
#    (default 90). On expiry the tool stops the step's child and goes on to xcodebuild, silently; the exit code is xcodebuild's.
#  - Pref step (sim-keys-up-pref-check): on the own-boot, reuse and hold paths, before xcodebuild or CMD, the tool runs
#    `xcrun simctl spawn UDID defaults read com.apple.keyboard.preferences AutomaticMinimizationEnabled` on the run's UDID.
#    Only when the answer is not false (not 0) it runs one `defaults write com.apple.keyboard.preferences
#    AutomaticMinimizationEnabled -bool false` on that UDID. It shares the noise step's bounded child, poll loop and
#    SIM_TEST_NOISE_WAIT bound. Best effort: a failed or hanging call changes no exit code, prints nothing, and xcodebuild
#    still runs. A refusal makes no such call. It never writes a plist on disk, the host's defaults or ConnectHardwareKeyboard.
#    On every one of those paths, bootstatus for the device runs before the first pref call (cases 118, 119, 92). Its own
#    boot is the one place the tool boots it; the reuse path waits on the already booted device the same way.
#  - Text size (step sim-text-size-reset): on the own-boot, reuse and hold paths, after bootstatus and before xcodebuild or
#    CMD, the tool runs `xcrun simctl ui UDID content_size large` and reads the size back with `xcrun simctl ui UDID
#    content_size`. A read that shows the old size is asked again within a short cap. A read that stays other than large, or
#    fails, exits 1 before xcodebuild or CMD and names the size read. A path that runs no simulator makes no such call. The
#    size found is not restored.
#  - Overlapping starts (cases 113, 117): boots go one at a time under the boot lock, the folder state/sim-test.boot with
#    the holder's pid. A run that waits for it says `waiting for the boot lock held by pid N`. It lists the devices again
#    under the lock, then boots its own.
#  - A Duo held by a live run with no lease does not stop a second duo run: it takes the free Duo 2 (case 115).
# The last line is the tally: passed and failed counts, then the failing case names.
set -uo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
script=${SIM_TEST:-$root/bin/sim-test}
sim_lease=$(dirname "$script")/sim-lease
REAL_SLEEP=$(command -v sleep)
LIMIT=20 # hard timeout per run, in seconds: a red case cannot hang the suite
fail=0; pass_n=0; fail_n=0; failed=
why=
case_pass() { echo "PASS $1"; pass_n=$((pass_n + 1)); }
case_fail() { echo "FAIL $1: $2"; fail=1; fail_n=$((fail_n + 1)); failed=${failed:+$failed, }$1; }
end_case() { if [[ -z $why ]]; then case_pass "$1"; else case_fail "$1" "$why"; fi; why=; }
# need MSG CMD...: the first failed need names the case's failure. A check may set seen to what it saw: it joins MSG.
need() { local msg=$1 seen=; shift; [[ -n $why ]] && return 0; "$@" || why=$msg${seen:+ ($seen)}; }

# ---- run folder (decisions/test-temp-standard.md) ----
tmp_root=${TMPDIR:-/tmp}/claude-settings-tests
# sweep_runs ROOT: remove sibling run folders named <pid>-<UUID> that are older than a day. Newer ones stay: a parallel run owns them.
sweep_runs() {
  local d n
  for d in "$1"/*-*; do
    [[ -d $d && ! -L $d ]] || continue
    n=${d##*/}
    [[ $n =~ ^[0-9]+-[0-9a-f-]+$ ]] || continue
    [[ -z $(find "$d" -prune -mmin +1440) ]] || rm -rf "$d"
  done
}
mkdir -p "$tmp_root" || exit 1
sweep_runs "$tmp_root"
uuid=$( (uuidgen 2>/dev/null || cat /proc/sys/kernel/random/uuid) | tr 'A-Z' 'a-z'); [[ -n $uuid ]] || exit 1
work=$tmp_root/$$-$uuid
mkdir "$work" || exit 1
trap 'rm -rf "$work"' EXIT

stubs=$work/stubs; mkdir -p "$stubs" "$work/home"
calls=$work/calls; booted_file=$work/booted
export RUN=$work PATH="$stubs:$PATH"
# sim-lease reads the Mac's compressed memory in-process, which no PATH stub reaches. Each python child of this suite loads this
# sitecustomize, which leaves that read of hooks/guard_load_brake.py unread, so no case judges this Mac's own memory.
mkdir -p "$work/py"
cat > "$work/py/sitecustomize.py" <<'PY'
import importlib.machinery
import sys


class _NoCompressedRead:
    def find_spec(self, name, path=None, target=None):
        spec = importlib.machinery.PathFinder.find_spec(name, path) if name == "guard_load_brake" else None
        if spec is not None:
            load = spec.loader.exec_module

            def exec_module(module):
                load(module)
                module._read_compressed_share = lambda: None
            spec.loader.exec_module = exec_module
        return spec


sys.meta_path.insert(0, _NoCompressedRead())
PY
export PYTHONPATH="$work/py${PYTHONPATH:+:$PYTHONPATH}"
OTHER=AAAAAAAA-0000-4000-8000-000000000001
THIRD=BBBBBBBB-0000-4000-8000-000000000002
# The fleet: the three phones a take finds by name, with fresh ids that no repo file holds. The stub's device list
# (fleet_json, below) names them, and bin/sim-lease finds each one there. No case reads an id from bin/sim-lease.
DUO1=5E7A0001-0000-4000-8000-0000000000A1   # iPhone Duo
DUO2=5E7A0002-0000-4000-8000-0000000000A2   # iPhone Duo 2
PRO=5E7A0003-0000-4000-8000-0000000000A3    # iPhone 18 Pro
TWIN=5E7A0004-0000-4000-8000-0000000000A4   # a second iPhone Duo, for the case of two devices of one name
export STUB_PRO_UDID=$PRO # the boot stub names the 18 Pro by this UDID, and a Duo by any other
export STUB_DUO2_UDID=$DUO2 # ... and the second Duo by this one: "iPhone Duo 2"
DEST="xcodebuild test -scheme X -collect-test-diagnostics never -destination platform=iOS Simulator,id="
crashdir=$work/crash
lockprefix=$work/home/.claude/state/sim-test.lock
# lockdir: the lock folder of DUO1, the Duo these cases run on. A run's lock is one folder per UDID: $lockprefix.<UDID>.
lockdir=$lockprefix.$DUO1
# The devices root of the wallpaper-store cases: start_tool passes it as SIM_TEST_DEVICES_DIR. devroot is the root those
# cases fill and read; a case that tests the default root sets no_devices_seam and devroot to the default under its HOME.
devdir=$work/devices
devroot=$devdir
link_target=$work/store_target

# xcodebuild: logs its call. When the lock folder of the UDID in its -destination exists it records the lock (lock_during,
# lock_alive, lock_pid_seen).
# With STUB_WAIT it waits, at most 15 s, for $RUN/xc_release (cases 110 to 112 write it), so a run stays in flight.
# With STUB_CRASH=N it waits 1 s, then writes N <STUB_CRASH_PREFIX or SpringBoard>-<i>.ips reports into SIM_TEST_CRASH_DIR,
# each naming the device folder of STUB_CRASH_UDID (see mkreport).
# With STUB_HANG or STUB_CRASH it marks a start file and sleeps STUB_HANG_SECS (default 30). It writes xc_finished only
# when it is not killed, so a stop shows as no xc_finished. With STUB_LAG=S it sleeps S s before it finishes (case 134:
# a tool that ends after the bound, late). Then it exits with STUB_RC.
cat > "$stubs/xcodebuild" <<'SH'
#!/bin/sh
echo "xcodebuild $*" >> "$RUN/calls"
echo "${COMPILE_QUEUE_SIM_BOOTED:-}" > "$RUN/sim_booted"
udid=$(printf '%s\n' "$*" | sed -n 's/.*id=\([0-9A-Fa-f-]*\).*/\1/p')
lock="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/state/sim-test.lock.$udid"
if [ -d "$lock" ]; then
  : > "$RUN/lock_during"
  cat "$lock/pid" > "$RUN/lock_pid_seen" 2>/dev/null
  p=$(cat "$lock/pid" 2>/dev/null)
  if [ -n "$p" ] && kill -0 "$p" 2>/dev/null; then : > "$RUN/lock_alive"; fi
fi
lease="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/state/sim-lease/leases.json"
[ -f "$lease" ] && cp "$lease" "$RUN/lease_at_xc"
if [ -n "${STUB_WAIT:-}" ]; then g=0; while [ ! -e "$RUN/xc_release" ] && [ "$g" -lt 30 ]; do sleep 0.5; g=$((g + 1)); done; fi
n=${STUB_CRASH:-0}
if [ "$n" -gt 0 ]; then
  sleep 1
  i=0
  while [ "$i" -lt "$n" ]; do
    mkreport "$SIM_TEST_CRASH_DIR/${STUB_CRASH_PREFIX:-SpringBoard}-$i.ips" "$STUB_CRASH_UDID"
    i=$((i + 1))
  done
fi
if [ -n "${STUB_HANG:-}" ] || [ "$n" -gt 0 ]; then : > "$RUN/started"; sleep "${STUB_HANG_SECS:-30}"; fi
if [ -n "${STUB_LAG:-}" ]; then sleep "$STUB_LAG"; fi
: > "$RUN/xc_finished"
exit ${STUB_RC:-0}
SH
# xcrun: simctl only. `simctl list devices booted` prints the lines of $RUN/booted (the fixture's owner-booted devices) and of
# every file in $RUN/booted.d, one file per device the tool booted, named by its UDID. $RUN/devices.json answers
# `simctl list devices --json` (the record mode's read). Each simctl call logs its
# verb and whether the lock folder of the device it names exists (lock_simctl), so a case can check the lock across boot and
# shutdown. list names no device. shutdown removes only the device's own file.
# STUB_LIST_RC makes every simctl list exit with that code. STUB_BOOT_HOLD holds a boot open: it appends the UDID to
# $RUN/boot_started, then waits (at most 20 s) for $RUN/boot_release, so a case can send a signal while the boot is in flight.
# A held boot is not listed until its boot finishes, as a device still booting is not in `list devices booted`. Each boot
# writes its device file after the hold, then appends to $RUN/boot_counts the number of devices listed then. The count comes
# after the write, so of two overlapping boots the later count sees both.
# At each boot it appends "<UDID> present" or "<UDID> absent" to $RUN/store_at_boot: whether that device's
# PRBPosterExtensionDataStore folder is there at that moment, under SIM_TEST_DEVICES_DIR or the default root.
# spawn logs its call like any verb. STUB_SPAWN_RC makes it exit with that code, after one line on stderr. Each spawn adds
# one line to $RUN/spawn_record: `recorded` when the boot record file exists by then, else `none`. STUB_SPAWN_HANG makes
# it write $RUN/spawn_started and sleep STUB_SPAWN_HANG_SECS (default 60), then write $RUN/spawn_hang_done. A hang the tool
# cuts short never reaches that write, so the marker's absence says the tool ended before the hang did. bootstatus logs its
# call, answers with STUB_BOOTSTATUS_RC (default 0), and with STUB_BOOTSTATUS_HANG writes $RUN/bootstatus_started and sleeps
# like spawn (default 60), then writes $RUN/bootstatus_hang_done.
# A defaults read of com.apple.keyboard.preferences AutomaticMinimizationEnabled prints STUB_KEYS_VALUE (default 1) on stdout.
# STUB_KEYS_RC makes that read exit with its code after one stderr line; STUB_KEYS_HANG holds it, writing $RUN/keys_started,
# for STUB_KEYS_HANG_SECS (default 60), then writes $RUN/keys_hang_done. STUB_KEYS_WRITE_RC makes the defaults write exit with that code after one stderr
# line; otherwise the write prints nothing. STUB_SPAWN_* apply to every spawn, reads included.
# `ui UDID content_size` prints accessibility-medium, the size the device kept, until `ui UDID content_size SIZE` sets
# another. STUB_SIZE_KEEP makes the set change nothing; STUB_SIZE_LAG=N shows the new size from read N+1 after the set;
# STUB_SIZE_RC makes each read exit with that code after one stderr line. STUB_SIZE_HANG holds a read: it writes
# $RUN/size_started and waits for $RUN/size_release, which no case writes, then writes $RUN/size_hang_done. A hang the tool cuts
# never reaches that write. The wait gives up after 600 turns of 0.1 s or more, so a tool that cuts nothing leaves no stub running.
cat > "$stubs/xcrun" <<'SH'
#!/bin/sh
[ "$1" = simctl ] || exit 99
shift
echo "simctl $*" >> "$RUN/calls"
lockp="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/state/sim-test.lock"
lease="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/state/sim-lease/leases.json"
# boot, shutdown, spawn and bootstatus name a device in $2: lock_simctl says whether that device's lock folder exists.
# list names no device (the tool lists before it picks one), so its record is n/a.
case "$1" in boot|shutdown|spawn|bootstatus|ui) held=no; [ -d "$lockp.$2" ] && held=yes ;; *) held=n/a ;; esac
echo "$1 $held" >> "$RUN/lock_simctl"
case "$1" in
  list) [ -n "${STUB_LIST_RC:-}" ] && exit "$STUB_LIST_RC"; case "$*" in
    *--json*|*-j*) cat "$RUN/devices.json" ;;
    *) echo "== Devices =="; echo "-- iOS 27.0 --"; cat "$RUN/booted" "$RUN"/booted.d/* 2>/dev/null ;;
  esac ;;
  boot) cp -f "$lease" "$RUN/lease_at_boot" 2>/dev/null
    s="${SIM_TEST_DEVICES_DIR:-$HOME/Library/Developer/CoreSimulator/Devices}/$2/data/Library/Application Support/PRBPosterExtensionDataStore"
    if [ -e "$s" ] || [ -L "$s" ]; then echo "$2 present"; else echo "$2 absent"; fi >> "$RUN/store_at_boot"
    [ -n "${STUB_BOOT_RC:-}" ] && exit "$STUB_BOOT_RC"
    if [ -n "${STUB_BOOT_HOLD:-}" ]; then echo "$2" >> "$RUN/boot_started"; n=0; while [ ! -e "$RUN/boot_release" ] && [ "$n" -lt 40 ]; do sleep 0.5; n=$((n + 1)); done; fi
    case $2 in "$STUB_PRO_UDID") name="iPhone 18 Pro" ;; "$STUB_DUO2_UDID") name="iPhone Duo 2" ;; *) name="iPhone Duo" ;; esac
    mkdir -p "$RUN/booted.d"; echo "    $name ($2) (Booted) " > "$RUN/booted.d/$2"
    echo "$(cat "$RUN/booted" "$RUN"/booted.d/* 2>/dev/null | grep -c '(Booted)')" >> "$RUN/boot_counts" ;;
  spawn) if [ -s "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/state/sim-boots.jsonl" ]; then echo recorded >> "$RUN/spawn_record"; else echo none >> "$RUN/spawn_record"; fi
    keys=
    case "$*" in
      *"defaults read com.apple.keyboard.preferences AutomaticMinimizationEnabled"*) keys=read ;;
      *"defaults write com.apple.keyboard.preferences AutomaticMinimizationEnabled"*) keys=write ;;
    esac
    if [ -n "${STUB_SPAWN_HANG:-}" ]; then : > "$RUN/spawn_started"; sleep "${STUB_SPAWN_HANG_SECS:-60}" && : > "$RUN/spawn_hang_done"; fi
    if [ "$keys" = read ] && [ -n "${STUB_KEYS_HANG:-}" ]; then : > "$RUN/keys_started"; sleep "${STUB_KEYS_HANG_SECS:-60}" && : > "$RUN/keys_hang_done"; fi
    if [ "$keys" = write ] && [ -n "${STUB_KEYS_WRITE_RC:-}" ]; then echo "xcrun stub: keys write refused" >&2; exit "$STUB_KEYS_WRITE_RC"; fi
    [ -n "${STUB_SPAWN_RC:-}" ] && { echo "xcrun stub: simctl spawn refused" >&2; exit "$STUB_SPAWN_RC"; }
    if [ "$keys" = read ]; then
      [ -n "${STUB_KEYS_RC:-}" ] && { echo "xcrun stub: simctl keys read refused" >&2; exit "$STUB_KEYS_RC"; }
      echo "${STUB_KEYS_VALUE:-1}"
    fi ;;
  bootstatus) if [ -n "${STUB_BOOTSTATUS_HANG:-}" ]; then : > "$RUN/bootstatus_started"; sleep "${STUB_BOOTSTATUS_HANG_SECS:-60}" && : > "$RUN/bootstatus_hang_done"; fi
    [ -n "${STUB_BOOTSTATUS_RC:-}" ] && exit "$STUB_BOOTSTATUS_RC" ;;
  shutdown) rm -f "$RUN/booted.d/$2" ;;
  ui) [ "$3" = content_size ] || exit 99
    if [ -n "${4:-}" ]; then
      [ -n "${STUB_SIZE_KEEP:-}" ] || { echo "$4" > "$RUN/size_set.$2"; echo 0 > "$RUN/size_reads.$2"; }
    else
      if [ -n "${STUB_SIZE_HANG:-}" ]; then : > "$RUN/size_started"; n=0
        while [ ! -e "$RUN/size_release" ] && [ "$n" -lt 600 ]; do sleep 0.1; n=$((n + 1)); done
        : > "$RUN/size_hang_done"; fi
      [ -n "${STUB_SIZE_RC:-}" ] && { echo "xcrun stub: simctl ui refused" >&2; exit "$STUB_SIZE_RC"; }
      n=$(cat "$RUN/size_reads.$2" 2>/dev/null); n=${n:-0}
      if [ -e "$RUN/size_set.$2" ] && [ "$n" -ge "${STUB_SIZE_LAG:-0}" ]; then cat "$RUN/size_set.$2"; else echo accessibility-medium; fi
      echo $((n + 1)) > "$RUN/size_reads.$2"
    fi ;;
esac
exit 0
SH
# mkdir and top: log their calls. The mkdir log is the call log, so the lock's mkdir can be ordered against simctl.
# mkdir runs for real; top prints an idle CPU sample.
cat > "$stubs/mkdir" <<'SH'
#!/bin/sh
echo "mkdir $*" >> "$RUN/calls"
exec /bin/mkdir "$@"
SH
cat > "$stubs/top" <<'SH'
#!/bin/sh
echo "top $*" >> "$RUN/topcalls"
echo "CPU usage: 30.00% user, 5.00% sys, 90.00% idle"
SH
# defaults: the host's own defaults. The tool makes no such call (no host plist, no ConnectHardwareKeyboard). Each call is logged
# as host-defaults and fails, so a case can count them.
cat > "$stubs/defaults" <<'SH'
#!/bin/sh
echo "host-defaults $*" >> "$RUN/calls"
exit 1
SH
# sysctl: `sysctl -n hw.ncpu` answers a fixed 8 CPUs, so the per-CPU load never reads the host: a 5-minute load of 100 is 12.50
# per CPU, over the 4.0 limit on any host. `sysctl -n vm.loadavg` is the load line sim-lease reads. A case writes $RUN/loadavg;
# with none the load is idle. Each load read is logged to $RUN/load_reads, so a case can count the polls of a waiting take.
# The CPU count is not a load read, so it is not logged.
cat > "$stubs/sysctl" <<'SH'
#!/bin/sh
case "$*" in *hw.ncpu*) echo 8; exit 0;; esac
echo read >> "$RUN/load_reads"
if [ -f "$RUN/loadavg" ]; then cat "$RUN/loadavg"; else echo "{ 0.50 0.50 0.50 }"; fi
SH
# uname: sim-lease reads `uname -s` and does nothing unless it is Darwin, so the suite runs on any host.
cat > "$stubs/uname" <<'SH'
#!/bin/sh
echo Darwin
SH
# mkreport FILE UDID: writes a SpringBoard report whose text names the device folder of UDID. UDID - names no device.
cat > "$stubs/mkreport" <<'SH'
#!/bin/sh
if [ "$2" = - ]; then
  printf '%s\n' '"procPath" : "/System/Library/CoreServices/SpringBoard.app/SpringBoard"' > "$1"
else
  printf '%s\n' "\"procPath\" : \"/Users/x/Library/Developer/CoreSimulator/Devices/$2/data/Containers/Bundle\"" > "$1"
fi
SH
chmod +x "$stubs"/*

# hold_cmd: the child of a `--hold -- CMD` case. It records SIM_TEST_UDID, its arguments and the lock it sees, then exits 7.
hold_cmd=$work/hold_cmd.sh
cat > "$hold_cmd" <<'SH'
#!/bin/sh
echo "cmd $SIM_TEST_UDID" >> "$RUN/calls"
echo "$SIM_TEST_UDID" > "$RUN/cmd_udid"
echo "$*" > "$RUN/cmd_args"
if [ -d "$HOME/.claude/state/sim-test.lock.$SIM_TEST_UDID" ]; then
  cat "$HOME/.claude/state/sim-test.lock.$SIM_TEST_UDID/pid" > "$RUN/cmd_lock_pid" 2>/dev/null
  : > "$RUN/cmd_lock_seen"
fi
exit 7
SH
chmod +x "$hold_cmd"

booted() { printf '    %s (%s) (Booted) \n' "$1" "$2" >> "$booted_file"; }
# listing_json BOOTED_UDID ROW...: the device list `simctl list devices -j` prints for ROWS, each "name|udid", on one runtime.
# The device whose UDID is BOOTED_UDID is Booted, the rest Shutdown. "" names none.
listing_json() {
  local booted_udid=$1 row name udid state out=""
  shift
  for row in "$@"; do
    name=${row%%|*}; udid=${row#*|}; state=Shutdown
    if [[ $udid == "$booted_udid" ]]; then state=Booted; fi
    out+="${out:+,}{\"udid\":\"$udid\",\"name\":\"$name\",\"state\":\"$state\",\"deviceTypeIdentifier\":\"com.apple.CoreSimulator.SimDeviceType.iPhone-Duo\",\"isAvailable\":true}"
  done
  printf '{"devices":{"com.apple.CoreSimulator.SimRuntime.iOS-27-0":[%s]}}\n' "$out"
}
# fleet_json [BOOTED_UDID]: the device list for the three phones of the fleet, each under its name.
fleet_json() { listing_json "${1:-}" "iPhone Duo|$DUO1" "iPhone Duo 2|$DUO2" "iPhone 18 Pro|$PRO"; }
# fresh: a clean fixture. It removes the lock folder, the crash dir and every observation file, so no lock or report
# leaks into the next case.
fresh() {
  : > "$calls"; : > "$booted_file"
  rm -f "$work/topcalls" "$work/started" "$work/xc_finished" "$work/watchdog_fired" "$work/lock_during" \
    "$work/lock_alive" "$work/lock_pid_seen" "$work/lock_simctl" "$work/devices.json" \
    "$work/cmd_udid" "$work/cmd_args" "$work/cmd_lock_seen" "$work/cmd_lock_pid" "$work/keys_started" \
    "$work/cmd_done" "$work/cmd_pid"
  rm -rf "$work/home/.claude" "$work/home/Library" "$crashdir" "$work/sweep_root" "$devdir" "$link_target" "$work/booted.d"
  rm -f "$work/spawn_hang_done" "$work/keys_hang_done" "$work/bootstatus_hang_done"
  rm -f "$work/lease_at_boot" "$work/lease_at_xc" "$work/loadavg" "$work/load_reads" "$work/boot_started" "$work/boot_release" \
    "$work/store_at_boot" "$work/spawn_record" "$work/spawn_started" "$work/bootstatus_started" "$work/xc_release" \
    "$work/boot_counts" "$work/sim_booted" "$work"/size_set.* "$work"/size_reads.* \
    "$work/size_started" "$work/size_hang_done"
  devroot=$devdir; no_devices_seam=
  /bin/mkdir -p "$crashdir" "$work/home"
  fleet_json > "$work/devices.json"
}
# start_tool [VAR=value...]: starts the tool in its own process group, behind a hard timeout. Its stdout and stderr go
# to run.std and run.err, or to $tool_out.std and $tool_out.err when tool_out is set (a second run in flight beside the
# first). Both files are emptied here, before the tool starts: the background child opens its redirects later, and a poll
# in between would read an earlier run's lines. Defaults: a temp HOME, no CLAUDE_CONFIG_DIR, the crash dir in the run folder, a 1 s poll and
# a 2 s lock wait, a 1 s lease poll, CI and GITHUB_ACTIONS unset (sim-lease does nothing under them), and reports that
# name DUO1, the Duo of slot 1. SIM_TEST_DEVICES_DIR is devdir, unless no_devices_seam is set (then it is unset, so the
# tool uses its default root). Sets tool_pid and wd_pid. ARGS holds the tool's own arguments.
# COMPILE_QUEUE_TASKPOLICY names no file, so no build is slowed: with CI unset, a Mac runs a slowed test as two xcodebuild
# calls, the compile and then the test (hooks/compile-shims, tested in hooks/test_compile_queue_cpu.py).
# COMPILE_QUEUE_LOAD_PER_CPU=0 stands in an idle CPU. With no 1-minute stand-in it also turns off the queue's start hold, which on
# a Mac holds a second build until the first one's load shows (tested in hooks/test_lease.py CompileStartHoldTest).
start_tool() {
  : > "$work/${tool_out:-run}.std"; : > "$work/${tool_out:-run}.err"
  set -m
  devices_env=(SIM_TEST_DEVICES_DIR="$devdir")
  [[ -n ${no_devices_seam:-} ]] && devices_env=(-u SIM_TEST_DEVICES_DIR)
  env -u CLAUDE_CONFIG_DIR -u CI -u GITHUB_ACTIONS -u SIM_TEST_NOISE_WAIT "${devices_env[@]}" HOME="$work/home" SIM_TEST_CRASH_DIR="$crashdir" SIM_TEST_POLL=1 \
    SIM_TEST_LOCK_WAIT=2 SIM_LEASE_POLL=1 COMPILE_QUEUE_MEMORY_CRITICAL=0 COMPILE_QUEUE_LOAD_PER_CPU=0 COMPILE_QUEUE_TASKPOLICY="$work/no-taskpolicy" \
    STUB_CRASH_UDID="$DUO1" "$@" \
    "$script" "${ARGS[@]}" > "$work/${tool_out:-run}.std" 2> "$work/${tool_out:-run}.err" &
  tool_pid=$!
  set +m
  ( "$REAL_SLEEP" "$LIMIT"; : > "$work/watchdog_fired"; kill -KILL -- "-$tool_pid" 2>/dev/null ) > /dev/null 2>&1 &
  wd_pid=$!
}
# finish_tool: waits for the tool (rc is its exit code), kills what is left in its group, stops the watchdog, and joins
# the two streams into run.out. A run that reached the hard timeout fails the case.
finish_tool() {
  wait "$tool_pid" 2>/dev/null; rc=$?
  kill -KILL -- "-$tool_pid" 2>/dev/null
  kill "$wd_pid" 2>/dev/null; wait "$wd_pid" 2>/dev/null
  cat "$work/${tool_out:-run}.std" "$work/${tool_out:-run}.err" > "$work/${tool_out:-run}.out" 2>/dev/null
  if [[ -e $work/watchdog_fired ]]; then why=${why:-"ran past the ${LIMIT}s hard timeout"}; fi
}
# run [VAR=value...]: the tool runs with a temp HOME and its own PATH; out and rc are the result.
# ARGS holds the tool's own arguments. A case that needs more sets it before run and puts it back after.
rc=0
ARGS=(-scheme X)
run() { start_tool "$@"; finish_tool; }
steps() { grep -E '^(simctl (boot|shutdown) |xcodebuild)' "$calls" | awk '{print ($1=="xcodebuild") ? "run" : $2}' | tr '\n' ' '; }
has_call() { grep -Fxq "$1" "$calls"; }
# no_call_names TEXT: no logged simctl or xcodebuild call holds TEXT, as a UDID or a name does.
no_call_names() { ! grep -Fq -- "$1" "$calls"; }
rc_is() { [[ $rc -eq $1 ]]; }
steps_are() {
  local got; got=$(steps); seen=
  [[ $got == "$1" ]] && return 0
  seen="steps seen: '$got'"
  return 1
}
# dest_is UDID: a logged xcodebuild call names this destination. Its other arguments are not checked.
dest_is() { grep -Fq -- "-destination platform=iOS Simulator,id=$1" "$calls"; }
# no_boot: no logged simctl boot call. The anchor takes `boot` followed by a space or the end of the line, so `simctl bootstatus`
# (the wait for a reused phone, which boots nothing) is not a boot.
no_boot() { [[ "$(grep -cE '^simctl boot( |$)' "$calls")" -eq 0 ]]; }
no_simctl() { [[ "$(grep -c '^simctl ' "$calls")" -eq 0 ]]; }
no_xcodebuild() { [[ "$(grep -c '^xcodebuild' "$calls")" -eq 0 ]]; }
# no_device_in_xcodebuild: no logged xcodebuild call carries --device. The role flag is sim-test's, not xcodebuild's.
no_device_in_xcodebuild() { [[ "$(grep '^xcodebuild' "$calls" | grep -c -- --device)" -eq 0 ]]; }
# no_lock_taken: no device's lock folder was ever made (a mkdir of one is in the call log).
no_lock_taken() { ! grep -Fq -- "mkdir $lockprefix." "$calls"; }

# diag_count: how many times the logged xcodebuild call names -collect-test-diagnostics.
diag_count() { grep '^xcodebuild' "$calls" | grep -o -e '-collect-test-diagnostics' | wc -l | tr -d ' '; }
# dead_pid: the pid of a process that has exited and been reaped.
dead_pid() { bash -c 'exit 0' & local p=$!; wait "$p"; echo "$p"; }
# hold_lock PID: a lock folder whose pid file names PID, as an earlier holder left it.
hold_lock() { /bin/mkdir -p "$lockdir" && printf '%s\n' "$1" > "$lockdir/pid"; }
# holder_ends_after SECS: sets holder_pid to a process alive now that exits in SECS. It is double-forked, so its parent
# exits at once and no zombie is left for the tool to see as alive.
holder_ends_after() { holder_pid=$(sh -c "sleep $1 > /dev/null 2>&1 & echo \$!"); }
# lock_held_by_live: the Duo's lock folder names the live holder (holder_pid) in its pid file.
lock_held_by_live() { [[ "$(cat "$lockdir/pid" 2>/dev/null)" == "$holder_pid" ]] && kill -0 "$holder_pid" 2>/dev/null; }
# poll_for TRIES CMD...: runs CMD now and then every 0.5 s, up to TRIES runs, and returns at the first success. It waits for
# a step the tool or the test has made, never for a fixed time: TRIES is a ceiling only.
poll_for() { local n=$1; shift; while [ "$n" -gt 0 ]; do "$@" && return 0; n=$((n - 1)); "$REAL_SLEEP" 0.5; done; "$@"; }
# lock checks: the stub records the lock at each xcodebuild call, and at each simctl call with yes or no.
lock_seen() { test -e "$work/lock_during"; }
lock_alive() { test -e "$work/lock_alive"; }
# lock_gone: no device's lock folder is left, a dead holder's folder included.
lock_gone() { local f; for f in "$lockprefix".*; do [ -e "$f" ] && return 1; done; return 0; }
lock_at() { grep -Fxq "$1 yes" "$work/lock_simctl"; }
# lock_at_every_simctl: each boot, shutdown, spawn and bootstatus ran with its device's lock folder held, and a boot or shutdown ran.
lock_at_every_simctl() { grep -Eq '^(boot|shutdown) yes$' "$work/lock_simctl" && ! grep -Eq '^(boot|shutdown|spawn|bootstatus) no$' "$work/lock_simctl"; }
lock_pid_is_tool() { [[ "$(cat "$work/lock_pid_seen" 2>/dev/null)" == "$tool_pid" ]]; }
# lock_pid_file_is_tool: the lock folder is held now, and its pid file names this tool.
lock_pid_file_is_tool() { [[ "$(cat "$lockdir/pid" 2>/dev/null)" == "$tool_pid" ]]; }
# lease checks: sim-lease keeps its state under this run's HOME. lease_holds FILE PID exits 0 when the JSON in FILE holds PID
# as a value anywhere (no field name is assumed), 1 when it does not or FILE is missing, 2 when FILE is not JSON. The
# compare is on the whole value, so pid 12 does not match 123.
lease_file=$work/home/.claude/state/sim-lease/leases.json
LEASE_CHECK='import json, sys
try:
    with open(sys.argv[1]) as f:
        state = json.load(f)
except FileNotFoundError:
    sys.exit(1)
except ValueError:
    sys.exit(2)
def holds(v):
    if isinstance(v, dict):
        return any(holds(x) for x in v.values())
    if isinstance(v, list):
        return any(holds(x) for x in v)
    return str(v) == sys.argv[2]
sys.exit(0 if holds(state) else 1)'
lease_holds() { python3 -I -c "$LEASE_CHECK" "$1" "$2"; }
# lease_slot FILE PID SLOT exits 0 when FILE holds a lease whose pid is PID and whose slot is SLOT (1, 2 or pro).
SLOT_CHECK='import json, sys
try:
    with open(sys.argv[1]) as f:
        state = json.load(f)
except (FileNotFoundError, ValueError):
    sys.exit(1)
held = [e for e in state.get("leases", []) if isinstance(e, dict)]
sys.exit(0 if any(str(e.get("pid")) == sys.argv[2] and str(e.get("slot")) == sys.argv[3] for e in held) else 1)'
lease_slot() { python3 -I -c "$SLOT_CHECK" "$1" "$2" "$3"; }
lease_at_boot_holds() { lease_holds "$work/lease_at_boot" "$tool_pid"; }
lease_at_boot_slot() { lease_slot "$work/lease_at_boot" "$tool_pid" "$1"; }
lease_at_xc_holds() { lease_holds "$work/lease_at_xc" "$tool_pid"; }
lease_not_held_at_xc() { ! lease_at_xc_holds; }
# lease_released: the state after the run holds no lease of this tool. Exit 1 is the only pass, so a broken file fails.
lease_released() { lease_holds "$lease_file" "$tool_pid"; [ $? -eq 1 ]; }
no_lease_file() { [ ! -e "$lease_file" ]; }
# set_load LINE: the load line the sysctl stub prints, as `sysctl -n vm.loadavg` prints it.
set_load() { printf '%s\n' "$1" > "$work/loadavg"; }
# load_polls_at_least N: the sysctl stub logs each read, so a take that waits reads the load at least N times.
load_polls_at_least() { [ "$(cat "$work/load_reads" 2>/dev/null | wc -l | tr -d ' ')" -ge "$1" ]; }
# mkdir_lock_first: one mkdir of the device's lock folder (no -p) is in the call log, before the first device call: a simctl
# boot, shutdown, spawn or bootstatus, or an xcodebuild. The tool lists the booted devices before it picks one, so a list
# call may come first.
mkdir_lock_first() {
  local m s
  m=$(grep -nFx "mkdir $lockdir" "$calls" | head -n 1 | cut -d: -f1)
  s=$(grep -nE '^(simctl (boot|shutdown|spawn|bootstatus) |xcodebuild)' "$calls" | head -n 1 | cut -d: -f1)
  [[ -n $m && -n $s && $m -lt $s ]]
}
# crash checks: the tool's stop message goes to stderr, so they read run.err.
# stop_line: the stop line is the stderr line with crash; it is copied to crash_line.
stop_line() { grep -F crash "$work/run.err" > "$work/crash_line"; }
crash_msg() { grep -Fq crash "$work/run.err"; }
no_crash_msg() { ! grep -Fq crash "$work/run.err"; }
crash_msg_count3() { stop_line && grep -Ewq 3 "$work/crash_line"; }
crash_line_has() { stop_line && grep -Fq "$1" "$work/crash_line"; }
no_shutdown() { [[ "$(grep -c '^simctl shutdown' "$calls")" -eq 0 ]]; }
# old_reports: three reports that exist before the run. They are made 1 s before it, so they are old, not just pre-run.
old_reports() {
  local n
  for n in 0 1 2; do mkreport "$crashdir/SpringBoard-old-$n.ips" "$DUO1"; done
  "$REAL_SLEEP" 1
}
# hold_slot1: a live holder takes Duo slot 1 through the real sim-lease, so the next take is granted slot 2.
# release_slot1 stops the holder; a later take then reaps it.
slot_holder=
hold_slot1() {
  sleep 600 > /dev/null 2>&1 &
  slot_holder=$!
  need "the holder is granted Duo slot 1" test "$(env -u CLAUDE_CONFIG_DIR -u CI -u GITHUB_ACTIONS HOME="$work/home" \
    "$sim_lease" take --device duo --pid "$slot_holder" --wait 1 2>/dev/null)" = 1
}
release_slot1() {
  if [[ -n $slot_holder ]]; then kill "$slot_holder" 2>/dev/null; wait "$slot_holder" 2>/dev/null; fi
  slot_holder=
}
# hold_then_term ARG...: runs the tool with ARG... (a --hold run with no CMD). It waits for the holding line, records
# whether the lock folder is held by this tool's pid (lock_hold_ok), then sends TERM to its group. The wait is for the
# line or for the tool to end, never a fixed delay.
lock_hold_ok=
hold_then_term() {
  fresh
  ARGS=("$@"); start_tool; ARGS=(-scheme X)
  for _ in $(seq 1 20); do
    grep -Fq "sim-test: holding" "$work/run.std" && break
    kill -0 "$tool_pid" 2>/dev/null || break
    "$REAL_SLEEP" 0.5
  done
  lock_hold_ok=; lock_pid_file_is_tool && lock_hold_ok=1
  kill -TERM -- "-$tool_pid" 2>/dev/null
  finish_tool
}
# for_case_ok VALUE: `--hold --for VALUE` exits 2 before any lock, simctl or xcodebuild call.
for_case_ok() {
  fresh; ARGS=(--hold --for "$1"); run; ARGS=(-scheme X)
  rc_is 2 && no_lock_taken && no_simctl && no_xcodebuild
}

fresh; booted "iPhone Duo" $DUO1; run
need "exit code" rc_is 0
need "destination is the booted Duo" dest_is "$DUO1"
need "steps are run only" steps_are "run "
need "no lease taken" lease_not_held_at_xc
need "a reused phone is marked as booted by this run" test "$(cat "$work/sim_booted")" = ""
end_case "1 booted Duo is reused by UDID: no boot, no shutdown, no lease"

fresh; booted "iPhone Duo" $DUO2; run
need "exit code" rc_is 0
need "destination is the other Duo's UDID" dest_is "$DUO2"
need "steps are run only" steps_are "run "
end_case "3 another booted Duo is used, not booted twice"

fresh; run
need "boot of the Duo the lease grants (slot 1)" has_call "simctl boot $DUO1"
need "destination is that UDID" has_call "$DEST$DUO1"
need "shutdown of that UDID" has_call "simctl shutdown $DUO1"
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "exit code" rc_is 0
need "a phone this run booted is not marked for compile-queue" test "$(cat "$work/sim_booted")" = 1
end_case "4 none booted: boots the Duo the lease grants, tests, shuts that same Duo down"

fresh; booted "iPad Pro 13-inch" $OTHER; run
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "destination is the Duo's UDID, not the iPad's" has_call "$DEST$DUO1"
end_case "5 only an iPad booted: it is not the phone sim, so the Duo is booted"

fresh; run STUB_RC=65
need "exit 65 passes through" rc_is 65
need "steps are boot run shutdown" steps_are "boot run shutdown "
end_case "6 test exit 65 passes through; booted sim still shut down"

fresh; booted "iPhone Duo" $DUO1; run STUB_RC=75
need "exit 75 passes through" rc_is 75
need "one xcodebuild call" test "$(grep -c ^xcodebuild "$calls")" -eq 1
end_case "7 test exit 75 is a result"

# Lock: step sim-machine-lock (roadmap record 55264090).
# 16 runs on a booted Duo: the reuse path takes that Duo's lock with one mkdir before its first device call, and holds it for the run.
fresh; booted "iPhone Duo" $DUO1; run
need "exit code" rc_is 0
need "no top call" test ! -e "$work/topcalls"
need "lock mkdir (no -p) before the first device call" mkdir_lock_first
need "lock held during xcodebuild" lock_seen
need "lock gone after the pass" lock_gone
end_case "16 reuse path: no top; takes the lock first, holds it, frees it"

fresh; booted "iPhone Duo" $DUO2; booted "iPhone Duo" $DUO1; run
need "destination is the first booted Duo" dest_is "$DUO2"
need "steps are run only" steps_are "run "
end_case "17 two booted Duos: the first is used"

fresh; run STUB_BOOT_RC=1
need "exit is non-zero" test $rc -ne 0
need "boot was tried on the Duo's UDID" has_call "simctl boot $DUO1"
need "no xcodebuild call" test "$(grep -c ^xcodebuild "$calls")" -eq 0
end_case "18 failed boot exits non-zero and runs no xcodebuild"

fresh; booted "Apple Watch Ultra 3" $THIRD; run
need "exit code" rc_is 0
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "destination is the Duo's UDID" has_call "$DEST$DUO1"
end_case "22 one non-iPhone booted: boots the Duo"

fresh; booted "iPad Pro 13-inch" $OTHER; booted "iPhone Duo" $DUO1; run
need "exit code" rc_is 0
need "destination is the booted Duo" dest_is "$DUO1"
need "steps are run only" steps_are "run "
end_case "23 a Duo and an iPad booted: the Duo is reused, which is not a boot"

fresh; booted "iPhone Duo" $DUO1; ARGS=(-scheme X -collect-test-diagnostics on-failure); run; ARGS=(-scheme X)
need "exit code" rc_is 0
need "the caller's value is kept, once" has_call "xcodebuild test -scheme X -collect-test-diagnostics on-failure -destination platform=iOS Simulator,id=$DUO1"
need "exactly one -collect-test-diagnostics in the call" test "$(diag_count)" = 1
end_case "24 a caller's -collect-test-diagnostics value is kept, with no second copy"

# sig_case SIGNAL: the tool boots its own simulator and waits in xcodebuild. A signal to the whole process group
# (as a terminal sends it) must still shut that simulator down.
sig_case() {
  local sig=$1
  fresh
  start_tool STUB_HANG=1 STUB_HANG_SECS=5
  for _ in $(seq 1 20); do
    [[ -e $work/started ]] && break
    "$REAL_SLEEP" 0.5
  done
  need "xcodebuild did not start" test -e "$work/started"
  kill "-$sig" -- "-$tool_pid" 2>/dev/null
  finish_tool
  need "exit is non-zero" test $rc -ne 0
  need "simulator shut down once" test "$(grep -c "^simctl shutdown $DUO1\$" "$calls")" -eq 1
}
sig_case INT; end_case "19 INT after its own boot still shuts the simulator down"
sig_case TERM; end_case "20 TERM after its own boot still shuts the simulator down"

# Lock: step sim-machine-lock (roadmap record 55264090).
fresh; hold_lock $$; run SIM_TEST_LOCK_WAIT=1
need "scope: no run names DUO2, the other Duo, so the held lock is not bypassed" no_call_names "$DUO2"
need "exit is non-zero" test $rc -ne 0
need "no simctl boot" no_boot
need "no xcodebuild call" test "$(grep -c ^xcodebuild "$calls")" -eq 0
need "stderr names the holder's pid" grep -Fq "$$" "$work/run.err"
need "lock folder kept" test -d "$lockdir"
need "holder's pid file unchanged" test "$(cat "$lockdir/pid")" = "$$"
end_case "25 live holder that never ends: refused at the wait bound, no boot, no xcodebuild, lock kept"

fresh; run
need "exit code" rc_is 0
need "lock held at every boot, spawn, bootstatus and shutdown" lock_at_every_simctl
need "lock held during xcodebuild" lock_seen
need "lock mkdir (no -p) before the first device call" mkdir_lock_first
need "pid in the lock is the tool's pid" lock_pid_is_tool
end_case "26 booted by me: one mkdir takes the device's lock before any device call; held through boot, xcodebuild, shutdown"

fresh; run
need "exit code" rc_is 0
need "lock held during xcodebuild" lock_seen
need "lock gone after a pass" lock_gone
end_case "27 lock gone after a pass"

fresh; run STUB_RC=65
need "exit 65 passes through" rc_is 65
need "lock held during xcodebuild" lock_seen
need "lock gone after an xcodebuild failure" lock_gone
end_case "28 lock gone after an xcodebuild failure"

sig_case INT
need "lock held during xcodebuild" lock_seen
need "lock gone after INT" lock_gone
end_case "29 lock gone after INT"

sig_case TERM
need "lock held during xcodebuild" lock_seen
need "lock gone after TERM" lock_gone
end_case "30 lock gone after TERM"

fresh; run STUB_BOOT_RC=1
need "exit is non-zero" test $rc -ne 0
need "boot was tried on the Duo's UDID" has_call "simctl boot $DUO1"
need "lock held at boot" lock_at boot
need "no xcodebuild call" test "$(grep -c ^xcodebuild "$calls")" -eq 0
need "lock gone after a failed boot" lock_gone
end_case "31 lock gone after a failed boot"

dead=$(dead_pid)
fresh; hold_lock "$dead"; run
need "scope: the run used DUO1, whose stale lock it took over" dest_is "$DUO1"
need "exit code" rc_is 0
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "lock held during xcodebuild" lock_seen
need "lock taken over: its holder is alive during xcodebuild" lock_alive
need "pid in the lock is the tool's pid" lock_pid_is_tool
need "lock gone after the run" lock_gone
end_case "33 stale lock (dead pid) is taken over, rewritten to the tool's pid, freed after"

fresh; holder_ends_after 60; hold_lock "$holder_pid"
start_tool SIM_TEST_LOCK_WAIT=15
# The holder ends only once the run says that it waits, so no timer races the run's start.
need "waited: stderr names the holder's pid" poll_for 30 grep -Fq "waiting for the lock held by pid $holder_pid " "$work/run.err"
need "no simctl boot while the holder lives" no_boot
need "the lock still names the live holder" lock_held_by_live
kill "$holder_pid" 2>/dev/null
finish_tool
need "scope: the run used DUO1, the Duo whose lock it waited for" dest_is "$DUO1"
need "exit code" rc_is 0
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "lock held during xcodebuild" lock_seen
need "pid in the lock is the tool's pid" lock_pid_is_tool
need "lock gone after the run" lock_gone
end_case "34 live holder that ends once the run waits for it: the run then runs normally"

# Crash loop: step sim-crash-loop-stop (roadmap record 55264090). Named incident: 7-minute simulator
# crash loop, home repo.
fresh; run STUB_CRASH=3 STUB_HANG_SECS=4
need "exit is non-zero" test $rc -ne 0
need "xcodebuild was stopped: no xc_finished" test ! -e "$work/xc_finished"
need "shutdown of the Duo it booted" has_call "simctl shutdown $DUO1"
need "stderr has crash" crash_msg
need "stderr has crash and the count 3" crash_msg_count3
need "stop line says it shut down the simulator it booted" crash_line_has "shut down"
end_case "35 crash loop on a simulator it booted: stops xcodebuild, shuts it down, exits non-zero, names crash and 3"

fresh; run STUB_CRASH=3 STUB_HANG_SECS=4
need "exit is non-zero" test $rc -ne 0
need "lock held during xcodebuild" lock_seen
need "lock gone after the crash stop" lock_gone
end_case "36 lock gone after the crash-loop stop"

fresh; run STUB_CRASH=2 STUB_RC=65 STUB_HANG_SECS=2
need "exit code is xcodebuild's" rc_is 65
need "xcodebuild finished, not stopped" test -e "$work/xc_finished"
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "no crash on stderr" no_crash_msg
end_case "37 control: 2 new SpringBoard reports do not stop the run"

fresh; old_reports; run STUB_HANG=1 STUB_HANG_SECS=2
need "exit code" rc_is 0
need "xcodebuild finished, not stopped" test -e "$work/xc_finished"
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "no crash on stderr" no_crash_msg
end_case "38 control: 3 SpringBoard reports that exist before the run do not stop it"

fresh; run STUB_CRASH=3 STUB_CRASH_PREFIX=Safari STUB_HANG_SECS=2
need "exit code" rc_is 0
need "xcodebuild finished, not stopped" test -e "$work/xc_finished"
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "no crash on stderr" no_crash_msg
end_case "39 control: 3 new reports not named SpringBoard do not stop the run"

fresh; booted "iPhone Duo" $DUO1; run STUB_CRASH=3 STUB_HANG_SECS=4
need "exit is non-zero" test $rc -ne 0
need "xcodebuild was stopped: no xc_finished" test ! -e "$work/xc_finished"
need "no simctl boot" no_boot
need "no shutdown" no_shutdown
need "stop line says it was left running" crash_line_has "left"
need "stderr has crash" crash_msg
end_case "40 crash loop on a reused Duo: exits non-zero, no shutdown"

# Lock age: a lock folder with no pid file counts as held for 60 s, then it is stale.
fresh; /bin/mkdir -p "$lockdir"; touch -t 202001010000 "$lockdir"; run
need "scope: the run used DUO1, whose lock is stale" dest_is "$DUO1"
need "exit code" rc_is 0
need "lock taken over: held during xcodebuild" lock_seen
need "lock taken over: pid in the lock is the tool's pid" lock_pid_is_tool
need "lock gone after the run" lock_gone
end_case "42 lock folder with no pid, older than 60 s: taken over"

fresh; /bin/mkdir -p "$lockdir"; run SIM_TEST_LOCK_WAIT=1
need "scope: no run names DUO2, the other Duo" no_call_names "$DUO2"
need "exit is non-zero" test $rc -ne 0
need "no simctl boot" no_boot
need "no xcodebuild call" test "$(grep -c ^xcodebuild "$calls")" -eq 0
need "lock folder kept" test -d "$lockdir"
end_case "43 lock folder with no pid, younger than 60 s: still held, refused"

# SIGHUP: like TERM, it frees the lock and shuts down the simulator the tool booted.
sig_case HUP
need "lock held during xcodebuild" lock_seen
need "lock gone after SIGHUP" lock_gone
end_case "44 SIGHUP during xcodebuild: lock gone, booted simulator shut down, like TERM"

# Crash count by UDID: a report that names another simulator does not count.
fresh; run STUB_CRASH=3 STUB_CRASH_UDID=$OTHER STUB_HANG_SECS=4
need "exit code" rc_is 0
need "xcodebuild finished, not stopped" test -e "$work/xc_finished"
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "no crash on stderr" no_crash_msg
end_case "45 control: 3 new reports naming another simulator's UDID do not stop the run"

# A report that names no device folder counts toward the crash loop.
fresh; run STUB_CRASH=3 STUB_CRASH_UDID=- STUB_HANG_SECS=4
need "exit is non-zero" test $rc -ne 0
need "xcodebuild was stopped: no xc_finished" test ! -e "$work/xc_finished"
need "shutdown of the Duo it booted" has_call "simctl shutdown $DUO1"
need "stderr has crash and the count 3" crash_msg_count3
end_case "46 3 new reports naming no device folder: stop"

# Record: after its own boot, the tool calls the hook's record mode, which appends one sim-boots.jsonl line for the
# simulator it booted. A reuse writes none. The stub ps names a launchd_sim for DUO1 (pid 4242), DUO2 (pid 4343) and the
# pro UDID (pid 4444), so a line has a real launchd_sim to name. The record call is silent, and its failure is ignored.
LSTART="Sat Oct 10 07:00:00 2026"
LAUNCHD=/Library/Developer/PrivateFrameworks/CoreSimulator.framework/Versions/A/Resources/launchd_sim
records=$work/home/.claude/state/sim-boots.jsonl
# ps_stub: a `ps` that answers the process table with a launchd_sim row for each of the three device UDIDs, and the start
# time of each pid for a `-o lstart= -p PID` call; any other pid goes to the real ps (sim-lease reads its holder's start).
# The case that needs it puts it first on PATH.
ps_stub() {
  local real_ps
  real_ps=$(command -v ps)
  /bin/mkdir -p "$work/psbin"
  cat > "$work/psbin/ps" <<SH
#!/bin/sh
case "\$*" in
  *lstart*) case "\$*" in
    *"-p 4242") echo "4242 $LSTART" ;; *"-p 4343") echo "4343 $LSTART" ;; *"-p 4444") echo "4444 $LSTART" ;;
    *) exec $real_ps "\$@" ;; esac ;;
  *) printf '%s\n' "4242 1 501 $LAUNCHD $DUO1" "4343 1 501 $LAUNCHD $DUO2" "4444 1 501 $LAUNCHD $PRO" ;;
esac
SH
  chmod +x "$work/psbin/ps"
}
# devices_json UDID: the fleet's device list after a boot of UDID: that phone is Booted, the others Shutdown.
devices_json() { fleet_json "$1" > "$work/devices.json"; }
# record_lines: how many sim-boots.jsonl lines the run wrote, 0 when it wrote no file.
record_lines() { if [[ -e $records ]]; then wc -l < "$records" | tr -d ' '; else echo 0; fi; }
record_names() { grep -Fq "\"udid\": \"$1\"" "$records" 2>/dev/null; }
no_hook_message() { ! grep -Fq sim_boot_record "$work/run.err"; }

fresh; ps_stub; devices_json "$DUO1"; run PATH="$work/psbin:$PATH"
need "exit code" rc_is 0
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "one record line" test "$(record_lines)" -eq 1
need "the line names the Duo's UDID" record_names "$DUO1"
end_case "51 boot path: the Duo it boots gets one sim-boots.jsonl line"

fresh; ps_stub; devices_json "$DUO2"; booted "iPhone Duo 2" $DUO2; run PATH="$work/psbin:$PATH"
need "exit code" rc_is 0
need "steps are run only" steps_are "run "
need "no record line" test "$(record_lines)" -eq 0
end_case "52 reuse path: the Duo it reuses gets no sim-boots.jsonl line"

# copy_tool DIR: a copy of the script under test and of sim-lease in DIR/bin, and a copy of hooks/ in DIR/hooks without
# sim_boot_record.py, so the record call finds no hook. sim-lease imports judge_cpu from hooks/guard_load_brake.py, and that
# module's imports, so the whole folder comes along. The list file beside the script is copied too, when it exists. A case
# that puts a file beside the copy's script uses it; the real bin/ is never touched. A hold's command runs under
# hang-shell, which reads verdict, so both come along.
copy_tool() {
  rm -rf "$1"
  /bin/mkdir -p "$1/bin"
  cp "$script" "$1/bin/sim-test"; cp "$sim_lease" "$1/bin/sim-lease"
  cp "$(dirname "$script")/hang-shell" "$(dirname "$script")/verdict" "$1/bin/"
  python3 -I -c 'import shutil, sys; shutil.copytree(sys.argv[1], sys.argv[2], ignore=shutil.ignore_patterns("__pycache__"))' "$root/hooks" "$1/hooks"; rm -f "$1/hooks/sim_boot_record.py"
  if [ -f "$(dirname "$script")/sim-noise-services" ]; then cp "$(dirname "$script")/sim-noise-services" "$1/bin/"; fi
  chmod +x "$1/bin/sim-test" "$1/bin/sim-lease"
}

# A copy of the tool and its sim-lease, with hooks/ minus sim_boot_record.py: the record call finds no hook. It must print nothing, and the
# run must still boot, test and shut down with xcodebuild's exit code.
fresh; ps_stub; devices_json "$DUO1"
copy_tool "$work/nohooks"
saved_script=$script; script=$work/nohooks/bin/sim-test
run PATH="$work/psbin:$PATH"
script=$saved_script
need "exit code is xcodebuild's" rc_is 0
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "no hook message on stderr" no_hook_message
end_case "53 the record call is silent, and its failure does not change the exit code"

# sweep: the run-folder sweep (decisions/test-temp-standard.md). The case reads the real sweep_runs from this file and
# runs it on a private root under the run folder.
sweep_case() {
  local sroot=$work/sweep_root old new
  sroot=$work/sweep_root
  old=$sroot/4242-0000-4000-8000-00000000000a
  new=$sroot/4243-0000-4000-8000-00000000000b
  /bin/mkdir -p "$old" "$new"
  touch -t 202001010000 "$old"
  eval "$(sed -n '/^sweep_runs() {/,/^}/p' "$0")"
  sweep_runs "$sroot"
  need "old run folder removed" test ! -e "$old"
  need "new run folder kept" test -d "$new"
}
sweep_case; end_case "41 sweep: a run folder older than a day goes, a newer one stays"

# Lease: the own-boot path takes the Duo lease from bin/sim-lease, the sibling of the script under test.
fresh; run
need "exit code" rc_is 0
need "lease held at the boot" lease_at_boot_holds
need "lease released after the run" lease_released
end_case "47 own boot: the lease is held while simctl boot runs, and released after the run"

fresh; set_load "{ 0.50 100.00 0.50 }"; run SIM_LEASE_WAIT=2
need "no boot" no_boot
need "no xcodebuild call" test "$(grep -c ^xcodebuild "$calls")" -eq 0
need "waited: the load was read at least twice" load_polls_at_least 2
need "exit code is 1" rc_is 1
need "stderr names the load" grep -Fq "5-min 100.00" "$work/run.err"
need "stderr names the per-CPU load on the stub's 8 CPUs" grep -Fq "12.50 per CPU on 8 CPUs" "$work/run.err"
end_case "48 own boot at 12.50 per CPU (a 5-minute load of 100 on 8 CPUs): waits, exits 1, no boot, no xcodebuild"

sig_case TERM
need "lease held during xcodebuild" lease_at_xc_holds
need "lease released after TERM" lease_released
end_case "49 TERM during an own-boot run: the lease is held during xcodebuild, and released after"

fresh; booted "iPhone Duo" $DUO1; run
need "exit code" rc_is 0
need "steps are run only" steps_are "run "
need "no lease held during xcodebuild" lease_not_held_at_xc
end_case "50 reuse path: takes no lease"

# Duo slot 2: a live holder has slot 1, so the real sim-lease grants this take slot 2. Its UDID is booted, tested and shut
# down. The take waits 2 s at most, so a take refused on the old code fails fast.
fresh; hold_slot1; run SIM_LEASE_WAIT=2
need "boot of slot 2's UDID" has_call "simctl boot $DUO2"
need "destination is slot 2's UDID" dest_is "$DUO2"
need "shutdown of slot 2's UDID" has_call "simctl shutdown $DUO2"
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "the lease at boot is slot 2" lease_at_boot_slot 2
need "exit code" rc_is 0
release_slot1
end_case "54 Duo slot 1 held by another: slot 2 is granted, and its UDID is booted, tested and shut down"

fresh; ARGS=(--device pro -scheme X); run; ARGS=(-scheme X)
need "boot of the pro UDID" has_call "simctl boot $PRO"
need "destination is the pro UDID" dest_is "$PRO"
need "shutdown of the pro UDID" has_call "simctl shutdown $PRO"
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "the lease at boot is the pro lease" lease_at_boot_slot pro
need "--device is not passed to xcodebuild" no_device_in_xcodebuild
need "exit code" rc_is 0
end_case "55 --device pro: boots the pro UDID under the pro lease, and xcodebuild gets no --device"

fresh; ARGS=(--device nope -scheme X); run; ARGS=(-scheme X)
need "exit 2" rc_is 2
need "one usage line on stderr" test "$(grep -c . "$work/run.err")" -eq 1
need "the usage line names --device" grep -Fq -- --device "$work/run.err"
need "no lock taken" no_lock_taken
need "no simctl call" no_simctl
need "no xcodebuild call" no_xcodebuild
end_case "56 bad --device: exit 2 with one usage line, no lock, no boot, no xcodebuild"

# A request for help, or a two-dash flag the tool does not know, is answered before any lock, lease, boot or xcodebuild.
# No phone is booted here, so a run that reads the word as xcodebuild's takes a lease and boots one.
# asked_only EXIT WORDS...: the usage and EXIT, and nothing was touched: no simctl or xcodebuild call, no lock, no state folder.
asked_only() {
  local want=$1; shift
  fresh; ARGS=("$@"); run; ARGS=(-scheme X)
  need "$*: exit $want, got $rc" rc_is "$want"
  need "$*: the usage is printed" grep -q '^usage: sim-test ' "$work/run.out"
  need "$*: no simctl call" no_simctl
  need "$*: no xcodebuild call" no_xcodebuild
  need "$*: no lock taken" no_lock_taken
  need "$*: no lock, lease or take file is left" test ! -e "$work/home/.claude/state"
}
for v in --help -h; do asked_only 0 "$v"; asked_only 0 --device pro "$v"; done
end_case "148 --help and -h: the usage and exit 0, with no lock, lease, boot or xcodebuild"
asked_only 2 --no-such-flag
asked_only 2 --device pro --no-such-flag
end_case "149 an unknown two-dash word before xcodebuild's own: the usage and exit 2, with no lock, lease, boot or xcodebuild"

# Control: xcodebuild's arguments pass through in order, and the flags and destination follow them.
fresh; booted "iPhone Duo" $DUO1; ARGS=(-scheme X -only-testing:AppUITests/Login); run; ARGS=(-scheme X)
need "exit code" rc_is 0
need "xcodebuild gets its arguments in order, then the flags and destination" has_call "xcodebuild test -scheme X -only-testing:AppUITests/Login -collect-test-diagnostics never -destination platform=iOS Simulator,id=$DUO1"
end_case "57 control: xcodebuild arguments pass through in order"

# Control: the first argument sim-test does not know ends its flags, so a later --device is xcodebuild's own.
fresh; booted "iPhone Duo" $DUO1; ARGS=(-scheme X --device pro -only-testing:AppUITests/Login); run; ARGS=(-scheme X)
need "exit code" rc_is 0
need "the Duo is reused: the role is not read after -scheme" dest_is "$DUO1"
need "--device and its value reach xcodebuild unchanged" has_call "xcodebuild test -scheme X --device pro -only-testing:AppUITests/Login -collect-test-diagnostics never -destination platform=iOS Simulator,id=$DUO1"
end_case "58 control: a flag after the first xcodebuild argument is xcodebuild's own"

fresh; booted "iPhone 18 Pro" $PRO
need "fixture: the 18 Pro is booted" grep -Fq "iPhone 18 Pro" "$booted_file"
run
need "exit code" rc_is 0
need "steps are boot run shutdown of the Duo" steps_are "boot run shutdown "
need "destination is the Duo's UDID" dest_is "$DUO1"
need "the 18 Pro gets no call" no_call_names "$PRO"
end_case "59 duo run with an 18 Pro booted: allowed, boots its Duo, runs, shuts that Duo down, and the 18 Pro gets no call"

fresh; booted "iPhone Duo" $DUO1
need "fixture: the Duo is booted" grep -Fq "iPhone Duo" "$booted_file"
ARGS=(--device pro -scheme X); run; ARGS=(-scheme X)
need "exit code" rc_is 0
need "steps are boot run shutdown of the 18 Pro" steps_are "boot run shutdown "
need "destination is the pro UDID" dest_is "$PRO"
need "the Duo gets no call" no_call_names "$DUO1"
end_case "60 pro run with a Duo booted: allowed, boots the 18 Pro, runs, shuts it down, and the Duo gets no call"

# Control: the pro role reuses the booted 18 Pro, as it did before the role flag existed.
fresh; booted "iPhone 18 Pro" $PRO; ARGS=(--device pro -scheme X); run; ARGS=(-scheme X)
need "exit code" rc_is 0
need "steps are run only" steps_are "run "
need "takes no lease" lease_not_held_at_xc
end_case "61 control: pro run with the 18 Pro booted reuses it, with no boot"

fresh; run CI=true
need "exit 1" rc_is 1
need "boots nothing" no_boot
need "runs nothing" no_xcodebuild
need "writes no lease file" no_lease_file
need "stderr says no lease" grep -Fqi "no lease" "$work/run.err"
end_case "62 no-op lease (CI=true): exit 1, boots and runs nothing, writes no lease"

fresh; ARGS=(--hold -- "$hold_cmd" alpha beta); run; ARGS=(-scheme X)
need "exit code is the child's, 7" rc_is 7
need "the child got SIM_TEST_UDID for the Duo the lease granted" test "$(cat "$work/cmd_udid" 2>/dev/null)" = "$DUO1"
need "the child got its arguments" test "$(cat "$work/cmd_args" 2>/dev/null)" = "alpha beta"
need "holding line names the Duo and this pid" grep -Fq "sim-test: holding $DUO1 as pid $tool_pid" "$work/run.std"
need "the holding line of a hold with a command claims no length" test "$(grep -cE 'holding .* for [0-9]+s' "$work/run.std")" = 0
need "boot, then shutdown of the Duo: no xcodebuild" steps_are "boot shutdown "
need "shutdown of the Duo after the child ends" has_call "simctl shutdown $DUO1"
need "lease given" lease_released
need "lock freed" lock_gone
end_case "63 --hold -- CMD: the child gets SIM_TEST_UDID and its arguments; its exit code is returned; then cleanup"

fresh; ARGS=(--hold --for 1); run; ARGS=(-scheme X)
need "exit 0 on timeout" rc_is 0
need "holding line names the Duo, this pid and 1s" grep -Fq "sim-test: holding $DUO1 as pid $tool_pid for 1s" "$work/run.std"
need "boot, then shutdown of the Duo: no xcodebuild" steps_are "boot shutdown "
need "shutdown of the Duo" has_call "simctl shutdown $DUO1"
need "lease given" lease_released
need "lock freed" lock_gone
end_case "64 --hold --for 1 with no CMD: exit 0 on timeout, shuts the Duo down, gives the lease"

hold_then_term --hold
need "holding line names the Duo, this pid and 300s" grep -Fq "sim-test: holding $DUO1 as pid $tool_pid for 300s" "$work/run.std"
need "lock held during the hold, by this tool's pid" test "$lock_hold_ok" = 1
need "exit 130 on TERM" rc_is 130
need "boot, then shutdown of the Duo" steps_are "boot shutdown "
need "shutdown of the Duo" has_call "simctl shutdown $DUO1"
need "lease given" lease_released
need "lock freed" lock_gone
end_case "65 --hold with no CMD, then TERM: exit 130, shuts the Duo down, gives the lease, frees the lock"

hold_then_term --hold --for 900
need "--for 900 is accepted: the holding line says 900s" grep -Fq "for 900s" "$work/run.std"
need "exit 130 on TERM" rc_is 130
need "shutdown of the Duo" has_call "simctl shutdown $DUO1"
# A caller that passes --for with a command (degen's UI run passes 700) stays accepted.
fresh; ARGS=(--hold --for 700 -- "$hold_cmd"); run; ARGS=(-scheme X)
need "--for 700 -- CMD is accepted: the exit code is the child's, 7" rc_is 7
end_case "66 --for 900 is the longest hold, and it is accepted"

for v in 0 901 x; do
  need "--for $v: exit 2 before any lock, simctl or xcodebuild call" for_case_ok "$v"
done
end_case "67 --for out of range or not an integer: exit 2, no lock, no boot, no xcodebuild"

fresh; ARGS=(--hold -- "$hold_cmd"); run; ARGS=(-scheme X)
need "scope: the child was given DUO1" test "$(cat "$work/cmd_udid" 2>/dev/null)" = "$DUO1"
need "the child saw DUO1's lock folder" test -e "$work/cmd_lock_seen"
need "the lock's pid is this tool's pid while the child runs" test "$(cat "$work/cmd_lock_pid" 2>/dev/null)" = "$tool_pid"
need "lock freed after the hold" lock_gone
end_case "68 lock held through a --hold run: the child sees the lock with this tool's pid, and it is freed after"

# ---- Cases 69 to 77: the queued duo run, simctl list failing, a hold past its time, a crash loop in a hold, and TERM
# during the lease wait and during a boot.
# in_lease_file: this tool's pid is in leases.json, as a lease or as a place in the queue.
in_lease_file() { lease_holds "$lease_file" "$tool_pid"; }
# tool_ended: the tool has exited. A zombie counts as exited: finish_tool reaps it.
tool_ended() { local st; st=$(ps -o stat= -p "$tool_pid" 2>/dev/null); [[ -z $st || $st == Z* ]]; }
# lease_freed_after_reap: a `sim-lease status` call drops the dead holders and places, as a later take does. Then the tool
# holds neither a lease nor a place.
lease_freed_after_reap() { env -u CLAUDE_CONFIG_DIR -u CI -u GITHUB_ACTIONS HOME="$work/home" "$sim_lease" status > /dev/null 2>&1; lease_released; }

# queued_duo_wait BOOTED [store]: a duo run queues behind the per-CPU limit (a 5-minute load of 100 on 8 CPUs, record
# sims-load-brake-only). While it waits, BOOTED is booted: yes the 18 Pro, duo a Duo of
# slot 2 (with its store folder when the second argument is store), no nothing. Then the load falls, and the granted run
# re-reads the booted list.
queued_duo_wait() {
  fresh; set_load "{ 0.50 100.00 0.50 }"
  ARGS=(-scheme X); start_tool SIM_LEASE_WAIT=60
  need "the duo run is queued behind the load" poll_for 20 in_lease_file
  if [[ $1 = yes ]]; then
    booted "iPhone 18 Pro" $PRO
    need "the 18 Pro is booted during the wait" grep -Fq "iPhone 18 Pro" "$booted_file"
  elif [[ $1 = duo ]]; then
    booted "iPhone Duo" $DUO2
    if [[ ${2:-} = store ]]; then
      mkstore "$DUO2"
      need "fixture: the Duo's store is there before the grant" store_kept "$DUO2"
    fi
  fi
  set_load "{ 0.50 0.50 0.50 }"
  finish_tool
  ARGS=(-scheme X)
}
queued_duo_wait yes
need "exit code" rc_is 0
need "steps are boot run shutdown of the Duo" steps_are "boot run shutdown "
need "destination is the Duo's UDID" dest_is "$DUO1"
need "the 18 Pro gets no call" no_call_names "$PRO"
need "lease given back" lease_released
end_case "69 a duo run queued behind the load, with the 18 Pro booted during its wait: granted, boots its Duo beside the 18 Pro, lease given back"

queued_duo_wait no
need "exit code" rc_is 0
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "destination is the Duo's UDID" dest_is "$DUO1"
end_case "70 control: nothing booted during a queued duo run's wait, and the granted run boots its Duo"

fresh; run STUB_LIST_RC=1
need "exit 1" rc_is 1
need "boots nothing" no_boot
need "runs nothing" no_xcodebuild
need "no device lock is taken: the run names no device" no_lock_taken
end_case "71 simctl list fails: exit 1, boots and runs nothing"

# past_cmd PRINT RC: works 3 s, past `--for 1`, printing a line every 0.5 s when PRINT is 1, then marks its end and
# exits RC. The silent run and the printing run differ: a stop on silence would fail only the first.
past_cmd=$work/past_cmd.sh
cat > "$past_cmd" <<'SH'
#!/bin/sh
i=0
while [ "$i" -lt 6 ]; do [ "$1" = 1 ] && echo "working $i"; sleep 0.5; i=$((i + 1)); done
: > "$RUN/cmd_done"
exit "$2"
SH
chmod +x "$past_cmd"
for row in "silent 0 5" "printing 1 6"; do
  set -- $row; label=$1; print=$2; code=$3
  fresh; ARGS=(--hold --for 1 -- "$past_cmd" "$print" "$code"); run; ARGS=(-scheme X)
  need "$label: the command ran past --for to its end" test -e "$work/cmd_done"
  need "$label: the exit code is the command's own, $code" rc_is "$code"
  if [[ $print = 1 ]]; then need "$label: its last line is there" grep -Fxq "working 5" "$work/run.std"; fi
  need "$label: steps are boot shutdown" steps_are "boot shutdown "
  need "$label: shutdown of the Duo it booted" has_call "simctl shutdown $DUO1"
  need "$label: lease given" lease_released
  need "$label: lock freed" lock_gone
done
end_case "72 --hold --for 1 -- CMD still working past 1 s, silent or printing: runs to its end with its own exit code, then cleanup"

# The CMD of case 73 writes three SpringBoard reports that name its Duo, then sleeps on until the hold stops it.
crash_cmd=$work/crash_cmd.sh
cat > "$crash_cmd" <<'SH'
#!/bin/sh
sleep 1
for i in 0 1 2; do mkreport "$SIM_TEST_CRASH_DIR/SpringBoard-hold-$i.ips" "$STUB_CRASH_UDID"; done
sleep 30
SH
chmod +x "$crash_cmd"
fresh; ARGS=(--hold -- "$crash_cmd"); run; ARGS=(-scheme X)
need "exit 1 on the crash loop" rc_is 1
need "stderr names the crash loop and the count 3" crash_msg_count3
need "the stop line says it shut down the Duo it booted" crash_line_has "shut down"
need "shutdown of the Duo it booted" has_call "simctl shutdown $DUO1"
end_case "73 crash loop during a hold with CMD: stops CMD, shuts the Duo down, exits 1"

fresh; ARGS=(--hold --for 60); start_tool; ARGS=(-scheme X)
need "the hold is up" poll_for 20 grep -Fq "sim-test: holding" "$work/run.std"
for i in 0 1 2; do mkreport "$crashdir/SpringBoard-hold-$i.ips" "$DUO1"; done
finish_tool
need "exit 1 on the crash loop" rc_is 1
need "stderr names the crash loop and the count 3" crash_msg_count3
need "the stop line says it shut down the Duo it booted" crash_line_has "shut down"
need "shutdown of the Duo it booted" has_call "simctl shutdown $DUO1"
end_case "74 crash loop during a hold with no CMD: exits 1, shuts the Duo down"

# lease_wait_term TARGET: a duo run queues behind the per-CPU limit (a 5-minute load of 100 on 8 CPUs), then TERM arrives. TARGET tool sends it to the
# tool's pid alone, as a caller's own kill does; TARGET group sends it to the whole process group, as a terminal does.
lease_wait_term() {
  fresh; set_load "{ 0.50 100.00 0.50 }"
  ARGS=(-scheme X); start_tool SIM_LEASE_WAIT=60
  need "the duo run is queued behind the load" poll_for 20 in_lease_file
  if [[ $1 = group ]]; then kill -TERM -- "-$tool_pid" 2>/dev/null; else kill -TERM "$tool_pid" 2>/dev/null; fi
  need "the tool ends within 5 s of TERM (a ceiling of 10 polls, 0.5 s apart)" poll_for 10 tool_ended
  finish_tool
  ARGS=(-scheme X)
  need "no boot" no_boot
  need "queue place and lease freed" lease_freed_after_reap
  need "lock freed" lock_gone
}
lease_wait_term tool
end_case "75 TERM to the tool alone during the lease wait: ends within 5 s, no boot, queue place and lock freed"
lease_wait_term group
end_case "76 control: TERM to the whole group during the lease wait ends within 5 s, with the same cleanup"

# Case 77: the boot is held open, TERM reaches the tool alone, and then the boot is let finish. The Duo it booted is shut
# down and recorded.
fresh; ps_stub; devices_json "$DUO1"
ARGS=(-scheme X); start_tool PATH="$work/psbin:$PATH" STUB_BOOT_HOLD=1
need "the boot is in flight" poll_for 20 test -e "$work/boot_started"
kill -TERM "$tool_pid" 2>/dev/null
: > "$work/boot_release"
finish_tool
need "shutdown of the Duo it booted, after the boot" has_call "simctl shutdown $DUO1"
need "the Duo's boot is recorded" record_names "$DUO1"
end_case "77 TERM to the tool during a slow simctl boot: the Duo still comes up, and is shut down and recorded"

# Case 78: a Duo booted during a load-queued wait: the granted duo run reuses that Duo, and gives the lease back before
# xcodebuild.
queued_duo_wait duo
need "exit code" rc_is 0
need "steps are run only" steps_are "run "
need "destination is the booted Duo" dest_is "$DUO2"
need "lease not held during xcodebuild" lease_not_held_at_xc
need "no shutdown" no_shutdown
end_case "78 a Duo booted during a load-queued wait: the granted run reuses it, and the lease goes back before xcodebuild"

# Case 79: a failed own boot shuts nothing down. The boot fails, so the tool clears its boot mark before it exits, and its
# cleanup has no simulator of its own to shut down.
fresh; run STUB_BOOT_RC=1
need "boot was tried on the Duo's UDID" has_call "simctl boot $DUO1"
need "exit is non-zero" test $rc -ne 0
need "no shutdown of a device it did not boot" no_shutdown
end_case "79 failed own boot shuts nothing down"

# Case 80: a dead holder's lock folder, and the take output that holder left, the file a holder writes during its lease take
# (bin/sim-test: state/sim-test.take.<pid>). The take over moves the lock folder whole, so no part of it may be left beside
# the lock, and the take output outside the folder must not stop the take over.
# no_dead_folder: no sim-test.lock.dead.* folder is left beside the lock folder.
no_dead_folder() { [ -z "$(ls -d "$lockdir".dead.* 2>/dev/null)" ]; }
# no_rmdir_error: the tool wrote no rmdir error to stderr.
no_rmdir_error() { ! grep -Fq rmdir "$work/run.err"; }
dead=$(dead_pid)
fresh; hold_lock "$dead"; : > "$work/home/.claude/state/sim-test.take.$dead"; run
need "exit code" rc_is 0
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "no sim-test.lock.dead.* folder is left" no_dead_folder
need "no rmdir error on stderr" no_rmdir_error
end_case "80 dead holder's lock folder, its take output in state: taken over, no dead folder left, no rmdir error"

# ---- Cases 81 to 87: the own-boot disable of the noise services, from bin/sim-noise-services beside the script ----
# NOISE_LABELS is the expected list, written out here so the suite never reads the file it checks. Case 86 holds the file to it.
NOISE_LABELS=(com.apple.assistant_cdmd com.apple.assistant_service com.apple.assistantd com.apple.corespotlightservice
  com.apple.email.maild com.apple.hybridsearchd com.apple.icloudmailagent com.apple.intelligencetasksd com.apple.searchd
  com.apple.siri.acousticsignature com.apple.siri.context.service com.apple.siriactionsd com.apple.siriinferenced
  com.apple.siriknowledged com.apple.sirittsd com.apple.spotlightknowledged com.apple.spotlightknowledged.updater)
# noise_list: the list file the tool reads, beside the script under test.
noise_list() { echo "$(dirname "$script")/sim-noise-services"; }
# disable_call LABEL: the one call the own-boot path makes for LABEL, on the booted Duo.
disable_call() { echo "simctl spawn $DUO1 launchctl disable user/foreground/$1"; }
# spawn_count: the logged launchctl disable calls, the noise step's only. The pref step's calls are counted by keys_reads and keys_writes.
spawn_count() { grep -c '^simctl spawn [^ ]* launchctl disable ' "$calls"; }
no_spawn() { [[ "$(spawn_count)" -eq 0 ]]; }
no_size_call() { ! grep -Eq '^simctl ui [^ ]+ content_size' "$calls"; }
# keys_calls: every logged defaults call on any device, the pref step's read and write alike. no_keys: none was made.
keys_calls() { grep -Ec '^simctl spawn [^ ]+ defaults ' "$calls"; }
no_keys() { [[ "$(keys_calls)" -eq 0 ]]; }
disable_once() { [[ "$(grep -Fxc "$(disable_call "$1")" "$calls")" -eq 1 ]]; }
# spawn_window: the boot call, then every disable call, then xcodebuild, in that order.
spawn_window() {
  local b first last x
  b=$(grep -n '^simctl boot ' "$calls" | head -n 1 | cut -d: -f1)
  first=$(grep -n '^simctl spawn [^ ]* launchctl disable ' "$calls" | head -n 1 | cut -d: -f1)
  last=$(grep -n '^simctl spawn [^ ]* launchctl disable ' "$calls" | tail -n 1 | cut -d: -f1)
  x=$(grep -n '^xcodebuild' "$calls" | head -n 1 | cut -d: -f1)
  [[ -n $b && -n $first && -n $last && -n $x && $b -lt $first && $last -lt $x ]]
}
# spawns_after_record: spawn_record has one line per spawn, and each says the boot record was on disk at that call.
spawns_after_record() { [[ -s $work/spawn_record ]] && ! grep -Fxq none "$work/spawn_record"; }
not_in_list() { ! grep -Fq -- "$1" "$(noise_list)" 2>/dev/null; }
not_spelled() { ! grep -Fq -- "$1" "$script"; }
# list_is_exact: the label lines of the list file are the 17 labels, and the rest of it is comments and blank lines.
list_is_exact() {
  [[ "$(grep -v -e '^#' -e '^[[:space:]]*$' "$(noise_list)" 2>/dev/null | sort)" == "$(printf '%s\n' "${NOISE_LABELS[@]}" | sort)" ]]
}
# refused_clean: exit 1 with no boot and no xcodebuild. failed_boot_clean: a boot was tried, failed, and no xcodebuild ran.
refused_clean() { rc_is 1 && no_boot && no_xcodebuild; }
failed_boot_clean() { [[ $rc -ne 0 ]] && has_call "simctl boot $DUO1" && no_xcodebuild; }
# no_spawn_output: neither stream names a spawn, launchctl, the domain, or a label of the list, whatever the text says.
no_spawn_output() {
  local l
  grep -Eq 'spawn|launchctl|user/foreground' "$work/run.std" "$work/run.err" && return 1
  for l in "${NOISE_LABELS[@]}"; do grep -Fq -- "$l" "$work/run.std" "$work/run.err" && return 1; done
  return 0
}

fresh; ps_stub; devices_json "$DUO1"; run PATH="$work/psbin:$PATH"
need "exit code" rc_is 0
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "exactly 17 disable calls" test "$(spawn_count)" -eq 17
need "each call after the boot call and before xcodebuild" spawn_window
need "each call after the boot record was written" spawns_after_record
for label in "${NOISE_LABELS[@]}"; do
  need "one disable call on the booted UDID, in user/foreground: $label" disable_once "$label"
done
end_case "81 own boot: exactly the 17 noise labels, each disabled once in user/foreground on the booted UDID, after the boot record and before xcodebuild"

fresh; run
need "17 disable calls were made" test "$(spawn_count)" -eq 17
need "the list file exists beside the script" test -f "$(noise_list)"
need "chronod is in no call" no_call_names chronod
need "AppIntentsLiveEntityService is in no call" no_call_names AppIntentsLiveEntityService
need "chronod is not in the list file" not_in_list chronod
need "AppIntentsLiveEntityService is not in the list file" not_in_list AppIntentsLiveEntityService
end_case "82 chronod and AppIntentsLiveEntityService: in no disable call, and not in the list file"

fresh; booted "iPhone Duo" $DUO1; run
need "exit code" rc_is 0
need "steps are run only" steps_are "run "
need "no disable call" no_spawn
end_case "83 control: the reuse path makes no disable call"

fresh; run STUB_LIST_RC=1
need "list failure: exit 1, no boot, no xcodebuild" refused_clean
need "list failure: no disable call" no_spawn
need "list failure: no pref call" no_keys
fresh; run CI=true
need "no-op lease: exit 1, no boot, no xcodebuild" refused_clean
need "no-op lease: no disable call" no_spawn
need "no-op lease: no pref call" no_keys
need "no-op lease: no text-size call" no_size_call
fresh; run STUB_BOOT_RC=1
need "failed boot: exit non-zero, boot tried, no xcodebuild" failed_boot_clean
need "failed boot: no disable call" no_spawn
need "failed boot: no pref call" no_keys
need "failed boot: no text-size call" no_size_call
end_case "84 control: list failure, no-op lease and a failed boot make no disable call and no pref call"

fresh; run STUB_SPAWN_RC=1 STUB_RC=65
need "scope: 17 spawns ran, each refused" test "$(spawn_count)" -eq 17
need "exit status is xcodebuild's, 65" rc_is 65
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "no spawn text on stdout or stderr" no_spawn_output
end_case "85 a failing spawn for every label: all 17 are tried, and the exit status, xcodebuild and the output are unchanged"

need "the list file exists beside the script" test -f "$(noise_list)"
need "the file holds exactly the 17 labels as its label lines" list_is_exact
for label in "${NOISE_LABELS[@]}"; do
  need "the list file has $label as a line" grep -Fxq -- "$label" "$(noise_list)"
done
for label in "${NOISE_LABELS[@]}"; do
  need "bin/sim-test spells no label: $label" not_spelled "$label"
done
end_case "86 one home: the 17 labels are the lines of bin/sim-noise-services, and bin/sim-test spells none of them"

# A list with a comment and a blank line makes a call for its label line only. The second run has a list of comments and
# blank lines alone (the empty list), which makes no call.
fresh; copy_tool "$work/noise"
printf '%s\n' '# a comment line' '' 'com.example.noise-test' > "$work/noise/bin/sim-noise-services"
saved_script=$script; script=$work/noise/bin/sim-test
run
script=$saved_script
need "exit code" rc_is 0
need "one disable call" test "$(spawn_count)" -eq 1
need "that call is for the label line" has_call "$(disable_call com.example.noise-test)"
fresh; copy_tool "$work/noise"
printf '%s\n' '# only a comment' '' > "$work/noise/bin/sim-noise-services"
script=$work/noise/bin/sim-test
run
script=$saved_script
need "exit code, with a list of comments and blanks" rc_is 0
need "no disable call for a list of comments and blanks" no_spawn
end_case "87 list file with a comment and a blank line: one label makes one call; comments and blanks alone make none"

# ---- Cases 88 to 92: a signal during a hanging disable call or bootstatus, and the bootstatus call itself ----
# pref_stub_pids: the pids of this run's xcrun stub while it runs the keyboard pref call (pgrep -f, pids only). The pattern
# names this run's stub folder, so no other process counts. no_pref_stub: no such process is left.
pref_stub_pids() { pgrep -f "$stubs/xcrun simctl spawn .*AutomaticMinimizationEnabled"; }
no_pref_stub() { [[ -z $(pref_stub_pids) ]]; }
# The outcome both hang helpers judge by, one home. A stub's hang runs 60 s (its default); it writes its DONE marker
# (<name>_hang_done, for <name>_started) only when the sleep runs out. A bound or a signal that cuts the hang first leaves
# the marker absent. So the tool must end before the hang does, not within some number of seconds. Each helper sets a local
# LIMIT of 90 s, above the hang, so the hard timeout never ends a hang that is still running. A green run ends as soon as
# the tool does; a red one ends when the hang does.
# hang_began_or_ended STARTED: a poll condition: the hang's start marker is there, or the tool ended before it began.
hang_began_or_ended() { [ -e "$work/$1" ] || tool_ended; }
# hang_settled DONE: a poll condition: the tool has ended, or the stub's hang has ended.
hang_settled() { tool_ended || [ -e "$work/$1" ]; }
# hang_cut_first DONE: the tool ended before the hang did. The tool is read first and the marker second: a marker still
# absent after the tool ended means the hang had not ended when the tool did. Read it before any kill.
hang_cut_first() { tool_ended && [ ! -e "$work/$1" ]; }
# hang_then_signal SIG VAR STARTED: an own boot whose stub hangs when VAR is set. Once $work/STARTED shows the hang began, SIG
# goes to the tool alone, as a caller's own kill does. The tool must end before the hang does (hang_cut_first).
# If it has not, the group is killed so the case can finish; the cleanup checks then fail on the held lock.
# With reuse as the fourth argument the fixture is a booted Duo: no shutdown is expected, and the Duo is left running.
# It sets pref_before (the pref stub's pids when the hang began) and pref_after (the pids still there once the tool ended).
hang_then_signal() {
  fresh
  pref_before='' pref_after=''
  local LIMIT=90 hang_done=${3%_started}_hang_done
  if [[ ${4:-} == reuse ]]; then booted "iPhone Duo" $DUO1; fi
  start_tool "$2=1"
  poll_for 130 hang_began_or_ended "$3"
  need "the hang began (marker $3)" test -e "$work/$3"
  pref_before=$(pref_stub_pids)
  kill "-$1" "$tool_pid" 2>/dev/null
  poll_for 130 hang_settled "$hang_done"
  need "the tool ends before the hang ends" hang_cut_first "$hang_done"
  if ! tool_ended; then kill -KILL -- "-$tool_pid" 2>/dev/null; fi
  # finish_tool kills the tool's whole process group, which would end a stub the tool left behind. So the pref stub is read first.
  poll_for 10 no_pref_stub
  pref_after=$(pref_stub_pids)
  [[ -n $pref_after ]] && kill -KILL $pref_after 2>/dev/null
  finish_tool
  need "the lock is freed" lock_gone
  need "no xcodebuild call" no_xcodebuild
  if [[ ${4:-} == reuse ]]; then
    need "the reused Duo is left running" no_shutdown
  else
    need "the booted Duo is shut down" has_call "simctl shutdown $DUO1"
  fi
  need "the lease is given" lease_released
}
# bootstatus_on_duo: the stub log has one bootstatus call on the booted UDID, with or without flags after it.
bootstatus_on_duo() { grep -Eq "^simctl bootstatus $DUO1( |\$)" "$calls"; }
# bootstatus_order: the boot call, then the bootstatus call on the booted UDID, then the first disable call.
bootstatus_order() {
  local b s f
  b=$(grep -n '^simctl boot ' "$calls" | head -n 1 | cut -d: -f1)
  s=$(grep -n -E "^simctl bootstatus $DUO1( |\$)" "$calls" | head -n 1 | cut -d: -f1)
  f=$(grep -n '^simctl spawn [^ ]* launchctl disable ' "$calls" | head -n 1 | cut -d: -f1)
  [[ -n $b && -n $s && -n $f && $b -lt $s && $s -lt $f ]]
}

hang_then_signal TERM STUB_SPAWN_HANG spawn_started
end_case "88 TERM during a hanging disable call: the tool ends before the hang ends, with no xcodebuild, the booted Duo shut down, the lease given and the lock freed"

hang_then_signal INT STUB_SPAWN_HANG spawn_started
end_case "89 INT during a hanging disable call: the tool ends before the hang ends, with the same cleanup"

fresh; run
need "scope: 17 disable calls were made" test "$(spawn_count)" -eq 17
need "bootstatus was called on the booted UDID" bootstatus_on_duo
need "bootstatus after the boot call and before the first disable call" bootstatus_order
end_case "90 own boot: bootstatus on the booted UDID runs after the boot and before the first disable call"

fresh; run STUB_BOOTSTATUS_RC=1
need "scope: bootstatus was called on the booted UDID" bootstatus_on_duo
need "all 17 disable calls are attempted" test "$(spawn_count)" -eq 17
need "exit code unchanged, 0" rc_is 0
need "steps are boot run shutdown" steps_are "boot run shutdown "
for label in "${NOISE_LABELS[@]}"; do
  need "one disable call on the booted UDID, in user/foreground: $label" disable_once "$label"
done
end_case "91 a failing bootstatus (rc 1): all 17 disable calls are still attempted, and the exit status and xcodebuild are unchanged"

hang_then_signal TERM STUB_BOOTSTATUS_HANG bootstatus_started
need "no pref call while bootstatus hangs" no_keys
end_case "92 TERM during a hanging bootstatus: the tool ends before the hang ends, with the same cleanup, no pref call is made, so a hanging bootstatus blocks no TERM"

# ---- Cases 93 to 95: the whole noise step is bounded by SIM_TEST_NOISE_WAIT, and a prompt step changes nothing ----
# no_noise_output: the run says nothing about the noise step: no spawn, bootstatus, launchctl, domain, bound or label.
no_noise_output() { no_spawn_output && ! grep -Eq 'bootstatus|noise' "$work/run.std" "$work/run.err"; }
# bounded_noise_case VAR SECS_VAR MARKER [reuse|hold|lag]: a run whose stub hangs when VAR is set (SECS_VAR is 60 s), with
# SIM_TEST_NOISE_WAIT=8 cutting the hang. The bound is also the text-size step's, which is healthy here, so it is far above
# what that step needs on a loaded machine. The tool must end before the hang does (hang_cut_first), with xcodebuild run,
# xcodebuild's exit code, the booted Duo shut down, the lock freed, and no output about the noise step.
# With reuse as the fourth argument the fixture is a booted Duo: no boot and no shutdown, and the Duo is left running.
# With hold as the fourth argument the run is `--hold -- CMD` on an own boot: CMD runs after the bounded step, and the tool
# ends with CMD's exit code, 7, after the same cleanup as a test run (the Duo shut down, the lock freed).
# With lag as the fourth argument the xcodebuild stub sleeps 10 s before it finishes (STUB_LAG=10): a tool that ends late,
# after the bound, still passes, because only the hang's end decides (case 134).
bounded_noise_case() {
  fresh
  local LIMIT=90 hang_done=${3%_started}_hang_done lag=0
  if [[ ${4:-} == reuse ]]; then booted "iPhone Duo" $DUO1; fi
  if [[ ${4:-} == hold ]]; then ARGS=(--hold -- "$hold_cmd"); fi
  if [[ ${4:-} == lag ]]; then lag=10; fi
  start_tool SIM_TEST_NOISE_WAIT=8 "$1=1" "$2=60" STUB_RC=65 STUB_LAG="$lag"
  ARGS=(-scheme X)
  poll_for 130 hang_began_or_ended "$3"
  need "the hang began (marker $3)" test -e "$work/$3"
  poll_for 130 hang_settled "$hang_done"
  need "the tool ends before the hang ends" hang_cut_first "$hang_done"
  if ! tool_ended; then kill -KILL -- "-$tool_pid" 2>/dev/null; fi
  finish_tool
  if [[ ${4:-} == hold ]]; then
    need "scope: the held child ran on the Duo" test "$(cat "$work/cmd_udid" 2>/dev/null)" = "$DUO1"
    need "exit code is the child's, 7" rc_is 7
    need "steps are boot shutdown: the child ran after the step, no xcodebuild" steps_are "boot shutdown "
    need "the booted Duo is shut down" has_call "simctl shutdown $DUO1"
  elif [[ ${4:-} == reuse ]]; then
    need "exit code is xcodebuild's, 65" rc_is 65
    need "steps are run only: xcodebuild ran after the step" steps_are "run "
    need "the reused Duo is left running" no_shutdown
  else
    need "exit code is xcodebuild's, 65" rc_is 65
    need "steps are boot run shutdown: xcodebuild ran after the step" steps_are "boot run shutdown "
    need "the booted Duo is shut down" has_call "simctl shutdown $DUO1"
  fi
  need "the lock is freed" lock_gone
  need "the run says nothing about the noise step" no_noise_output
}

bounded_noise_case STUB_BOOTSTATUS_HANG STUB_BOOTSTATUS_HANG_SECS bootstatus_started
end_case "93 bootstatus hangs with SIM_TEST_NOISE_WAIT=8: the tool goes on to xcodebuild and ends before the hang ends, with xcodebuild's exit code, the booted Duo shut down, and no output about the noise step"

bounded_noise_case STUB_SPAWN_HANG STUB_SPAWN_HANG_SECS spawn_started
end_case "94 a disable call hangs with SIM_TEST_NOISE_WAIT=8: the tool goes on to xcodebuild and ends before the hang ends, with xcodebuild's exit code, the booted Duo shut down, and no output about the noise step"

# Case 95 is a control: a prompt bootstatus under the default bound. The bound must change nothing here.
fresh; run
need "scope: 17 disable calls were made" test "$(spawn_count)" -eq 17
need "bootstatus on the booted UDID, after the boot and before the first disable call" bootstatus_order
for label in "${NOISE_LABELS[@]}"; do
  need "one disable call on the booted UDID, in user/foreground: $label" disable_once "$label"
done
need "exit code 0" rc_is 0
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "the run says nothing about the noise step" no_noise_output
end_case "95 control: a prompt bootstatus under the default bound: all 17 disable calls run once each after bootstatus, and the exit and xcodebuild are unchanged"

# Wallpaper store: step sim-wallpaper-store-drop. On the own-boot path, before simctl boot, the tool deletes the device's
# PRBPosterExtensionDataStore folder under devroot (devdir, or the default root in case 104). The xcrun stub records at
# each boot whether that folder is there (store_at_boot). The reuse, refusal, failed-boot and symlink cases guard against
# a build that deletes too much.
# support_of UDID: the Application Support folder of UDID under devroot.
support_of() { echo "$devroot/$1/data/Library/Application Support"; }
# store_of UDID: the store folder of UDID.
store_of() { echo "$(support_of "$1")/PRBPosterExtensionDataStore"; }
# store_there UDID: the store is a folder, not a link.
store_there() { [[ -d $(store_of "$1") && ! -L $(store_of "$1") ]]; }
# store_gone UDID: no store folder and no link at the store path.
store_gone() { local s; s=$(store_of "$1"); [[ ! -e $s && ! -L $s ]]; }
# store_kept UDID: the store's marker file is still there.
store_kept() { [[ -f $(store_of "$1")/store.sqlite ]]; }
# store_at_boot_is UDID STATE: the xcrun stub saw the store of UDID as STATE ("present" or "absent") at that boot.
store_at_boot_is() { grep -Fxq "$1 $2" "$work/store_at_boot" 2>/dev/null; }
# mkstore UDID [full|empty]: a store folder as a device of UDID left it. full: nested folders with 11 files, the marker
# file among them; empty: the folder with no entry.
mkstore() {
  local s n
  s=$(store_of "$1")
  /bin/mkdir -p "$s" || return 1
  [[ ${2:-full} == empty ]] && return 0
  /bin/mkdir -p "$s/tiles/a" "$s/tiles/b" || return 1
  for n in 1 2 3 4 5; do
    printf 'x\n' > "$s/tiles/a/t$n.dat" && printf 'x\n' > "$s/tiles/b/t$n.dat" || return 1
  done
  printf 'x\n' > "$s/store.sqlite"
}
# siblings_of UDID: the files beside the store that must stay: device.plist, a file in a sibling folder under Application
# Support, and a file under Containers.
siblings_of() {
  local d=$devroot/$1
  /bin/mkdir -p "$(support_of "$1")/Other" "$d/data/Containers/app" || return 1
  printf 'x\n' > "$d/device.plist" && printf 'x\n' > "$(support_of "$1")/Other/keep.txt" && printf 'x\n' > "$d/data/Containers/app/keep.txt"
}
# siblings_there UDID: the three files of siblings_of are there.
siblings_there() {
  local d=$devroot/$1
  [[ -f $d/device.plist && -f $(support_of "$1")/Other/keep.txt && -f $d/data/Containers/app/keep.txt ]]
}
# mklink_store UDID: the store path is a symlink to link_target, a folder outside the devices root, with files in it.
mklink_store() {
  /bin/mkdir -p "$link_target/tiles" "$(support_of "$1")" || return 1
  printf 'x\n' > "$link_target/store.sqlite" && printf 'x\n' > "$link_target/tiles/t1.dat" && ln -s "$link_target" "$(store_of "$1")"
}
# refusal_keeps_store LABEL [VAR=value...]: one refused run with the Duo's store in place. Its needs name LABEL.
refusal_keeps_store() {
  local label=$1; shift
  need "$label: the store is there before the run" store_there "$DUO1"
  run "$@"
  need "$label: exit 1" rc_is 1
  need "$label: no boot" no_boot
  need "$label: the Duo's store is kept" store_kept "$DUO1"
}

# Case 96: own boot. The store goes before simctl boot: the stub sees it absent at the boot, and the boot and xcodebuild
# still run.
fresh; mkstore "$DUO1"
need "fixture: the store is there before the run" store_there "$DUO1"
run
need "the Duo was booted" has_call "simctl boot $DUO1"
need "the store was still there when simctl boot ran" store_at_boot_is "$DUO1" absent
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "exit code" rc_is 0
end_case "96 own boot: the store folder is gone before simctl boot, and the boot and xcodebuild still happen"

# Case 97: only that one folder goes. Its siblings under Application Support and Containers, device.plist, and another
# device's store stay.
fresh; mkstore "$DUO1"; siblings_of "$DUO1"; mkstore "$DUO2"
need "fixture: the store is there before the run" store_there "$DUO1"
need "fixture: the siblings are there before the run" siblings_there "$DUO1"
need "fixture: the other device's store is there before the run" store_there "$DUO2"
run
need "the Duo was booted" has_call "simctl boot $DUO1"
need "the Duo's store was not deleted" store_gone "$DUO1"
need "the sibling folder under Application Support stays" test -f "$(support_of "$DUO1")/Other/keep.txt"
need "the Containers file stays" test -f "$devroot/$DUO1/data/Containers/app/keep.txt"
need "device.plist stays" test -f "$devroot/$DUO1/device.plist"
need "another device's store stays" store_kept "$DUO2"
end_case "97 only the Duo's store goes: its siblings and another device's store stay"

# Case 98: reuse path. A booted Duo keeps its store: no boot, no delete.
fresh; booted "iPhone Duo" $DUO1; mkstore "$DUO1"
need "fixture: the store is there before the run" store_there "$DUO1"
run
need "exit code" rc_is 0
need "no boot" no_boot
need "steps are run only" steps_are "run "
need "the Duo's store is kept" store_kept "$DUO1"
end_case "98 reuse path: a booted Duo keeps its store: no boot, no delete"

# Case 99: refusal paths. Each refusal is its own run with its own fixture; the Duo's store is kept in each.
fresh; mkstore "$DUO1"
refusal_keeps_store "simctl list failure" STUB_LIST_RC=1
fresh; mkstore "$DUO1"
refusal_keeps_store "no-op lease" CI=true
end_case "99 refusal paths (simctl list failure, no-op lease): the Duo's store is kept"

# Case 100: store absent. The boot proceeds, and nothing is printed to stderr.
fresh
need "fixture: no store folder before the run" store_gone "$DUO1"
run
need "the Duo was booted" has_call "simctl boot $DUO1"
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "exit code" rc_is 0
need "no error output on stderr" test ! -s "$work/run.err"
end_case "100 store absent: the boot proceeds, and no error is printed"

# Case 101: failed boot. Exit 1, and no xcodebuild.
fresh; mkstore "$DUO1"; run STUB_BOOT_RC=1
need "boot was tried on the Duo's UDID" has_call "simctl boot $DUO1"
need "exit 1" rc_is 1
need "no xcodebuild call" no_xcodebuild
end_case "101 failed boot: exit 1, no xcodebuild"

# Case 102: symlink at the store path. The link is never followed: its target keeps its folder and files.
fresh
need "fixture: the store path is a symlink to a folder with files" mklink_store "$DUO1"
run
need "the Duo was booted" has_call "simctl boot $DUO1"
need "the link's target folder stays" test -d "$link_target"
need "the link's target keeps its file" test -f "$link_target/store.sqlite"
need "the link's target keeps its nested file" test -f "$link_target/tiles/t1.dat"
end_case "102 symlink at the store path: its target is never deleted"

# Case 103: empty store folder. It goes too, and the boot proceeds.
fresh; mkstore "$DUO1" empty
need "fixture: the empty store folder is there before the run" store_there "$DUO1"
run
need "the Duo was booted" has_call "simctl boot $DUO1"
need "the empty store folder was still there when simctl boot ran" store_at_boot_is "$DUO1" absent
need "exit code" rc_is 0
end_case "103 empty store folder: it goes too, and the boot proceeds"

# Case 104: no SIM_TEST_DEVICES_DIR. The devices root is the default under HOME, and the store there goes too.
fresh; no_devices_seam=1; devroot=$work/home/Library/Developer/CoreSimulator/Devices; mkstore "$DUO1"
need "fixture: the store is under the default root before the run" store_there "$DUO1"
run
need "the Duo was booted" has_call "simctl boot $DUO1"
need "the default-root store was still there when simctl boot ran" store_at_boot_is "$DUO1" absent
need "exit code" rc_is 0
end_case "104 no SIM_TEST_DEVICES_DIR: the store under the default root goes too"

# Case 105: the granted run's re-scan finds a Duo booted during the wait. The run reuses it: no boot, the store stays, and
# the lease goes back before xcodebuild.
queued_duo_wait duo store
need "destination is the booted Duo" dest_is "$DUO2"
need "the Duo's store is kept" store_kept "$DUO2"
need "exit code" rc_is 0
need "steps are run only" steps_are "run "
need "lease not held during xcodebuild" lease_not_held_at_xc
end_case "105 re-scan after the lease reuses a booted Duo: no boot, its store is kept, the lease goes back"

# Case 106: a duo run beside a booted 18 Pro is allowed (ruling sims-load-brake-only). Its own boot runs in full: the store
# goes before the boot, the noise labels are disabled on the Duo, and the 18 Pro gets no call.
fresh; booted "iPhone 18 Pro" $PRO; mkstore "$DUO1"
need "fixture: the 18 Pro is booted" grep -Fq "iPhone 18 Pro" "$booted_file"
need "fixture: the Duo's store is there before the run" store_there "$DUO1"
run
need "exit code" rc_is 0
need "the Duo was booted" has_call "simctl boot $DUO1"
need "the store was gone at the Duo's boot" store_at_boot_is "$DUO1" absent
need "the noise labels are disabled on the Duo" test "$(spawn_count)" -eq 17
need "the 18 Pro gets no call" no_call_names "$PRO"
end_case "106 a duo run beside a booted 18 Pro is allowed: the Duo's own boot runs in full, and the 18 Pro gets no call"

# Case 107: two other devices booted are no limit. A duo run beside a booted 18 Pro and an iPad has no Duo to reuse: it
# boots its own Duo, and neither other device gets a call.
fresh; booted "iPhone 18 Pro" $PRO; booted "iPad Pro 13-inch" $OTHER
need "fixture: the 18 Pro and the iPad are booted" grep -Fq "iPhone 18 Pro" "$booted_file"
run
need "exit code" rc_is 0
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "boots the Duo the lease grants" has_call "simctl boot $DUO1"
need "destination is that Duo" dest_is "$DUO1"
need "the 18 Pro gets no call" no_call_names "$PRO"
need "the iPad gets no call" no_call_names "$OTHER"
end_case "107 a duo run beside a booted 18 Pro and an iPad: boots its own Duo, and the other two get no call"

# Case 108: two devices named iPhone Duo. The lease cannot tell which Duo is slot 1, so the own boot is refused before any
# boot: nothing is booted, no xcodebuild runs, and the run exits 1.
fresh; ps_stub; listing_json "" "iPhone Duo|$DUO1" "iPhone Duo|$TWIN" "iPhone Duo 2|$DUO2" "iPhone 18 Pro|$PRO" > "$work/devices.json"
run PATH="$work/psbin:$PATH"
need "exit code is 1" rc_is 1
need "no boot" no_boot
need "no xcodebuild" no_xcodebuild
end_case "108 duo own boot with two devices named iPhone Duo: refused before any boot, exit 1"

# Case 109: no device named iPhone 18 Pro. The pro own boot is refused before any boot, and runs nothing.
fresh; ps_stub; listing_json "" "iPhone Duo|$DUO1" "iPhone Duo 2|$DUO2" > "$work/devices.json"
ARGS=(--device pro -scheme X); run PATH="$work/psbin:$PATH"; ARGS=(-scheme X)
need "exit code is 1" rc_is 1
need "no boot" no_boot
need "no xcodebuild" no_xcodebuild
end_case "109 pro own boot with no device named iPhone 18 Pro: refused before any boot, exit 1"

# ---- Cases 110 to 112: two runs at once. Two Duos are up for grabs, so (1) two runs on two Duos: both are in flight.
# (2) two runs on one device: they serialize.
# (3) no --device: the Duo role, as bin/sim-test reads it now (role=duo, scan).
# release_wait: lets every xcodebuild call that STUB_WAIT holds go on.
release_wait() { : > "$work/xc_release"; }
# in_flight_on UDID: run one has booted UDID, its xcodebuild is in flight on it, and no other run has booted.
in_flight_on() { steps_are "boot run " && dest_is "$1"; }
# both_in_flight UDID: a second run has booted UDID and started its xcodebuild on it while the first is still in flight.
both_in_flight() { steps_are "boot run boot run " && has_call "simctl boot $1" && dest_is "$1"; }
# shut_own_duos: each run shut down the Duo it booted.
shut_own_duos() { has_call "simctl shutdown $DUO1" && has_call "simctl shutdown $DUO2"; }

# Case 110 (1): run one holds Duo 1 in xcodebuild. Run two must boot Duo 2 and start its own xcodebuild while run one is still
# held. Run two does not reuse Duo 1, which a live run tests on.
fresh
tool_out=one; ARGS=(--device duo -scheme X); start_tool STUB_WAIT=1; tool_out=; ARGS=(-scheme X)
one_pid=$tool_pid; one_wd=$wd_pid
need "fixture: run one is in xcodebuild on Duo 1" poll_for 20 in_flight_on "$DUO1"
ARGS=(--device duo -scheme X); start_tool STUB_WAIT=1 SIM_TEST_LOCK_WAIT=15; ARGS=(-scheme X)
need "run two boots Duo 2 and starts xcodebuild while run one is in flight" poll_for 16 both_in_flight "$DUO2"
release_wait
finish_tool; two_rc=$rc
tool_pid=$one_pid; wd_pid=$one_wd; tool_out=one; finish_tool; one_rc=$rc; tool_out=
need "run one exit 0" test "$one_rc" -eq 0
need "run two exit 0" test "$two_rc" -eq 0
need "each run shut down the Duo it booted" shut_own_duos
end_case "110 (1) two duo runs on two different Duos: run two boots and tests on Duo 2 while run one is still in flight"

# Case 111 (2): run one holds the 18 Pro in xcodebuild. Run two waits behind it, names its pid, and runs only after run one has
# shut the 18 Pro down: the two runs do not overlap.
fresh
tool_out=one; ARGS=(--device pro -scheme X); start_tool STUB_WAIT=1; tool_out=; ARGS=(-scheme X)
one_pid=$tool_pid; one_wd=$wd_pid
need "fixture: run one is in xcodebuild on the 18 Pro" poll_for 20 in_flight_on "$PRO"
ARGS=(--device pro -scheme X); start_tool STUB_WAIT=1 SIM_TEST_LOCK_WAIT=15; ARGS=(-scheme X)
need "run two waits behind run one and names its pid" poll_for 16 grep -Fq "held by pid $one_pid " "$work/run.err"
release_wait
finish_tool; two_rc=$rc
tool_pid=$one_pid; wd_pid=$one_wd; tool_out=one; finish_tool; one_rc=$rc; tool_out=
need "run one exit 0" test "$one_rc" -eq 0
need "run two exit 0" test "$two_rc" -eq 0
need "the runs do not overlap: boot run shutdown, then boot run shutdown" steps_are "boot run shutdown boot run shutdown "
end_case "111 (2) two pro runs on one device: run two waits for run one, and runs after it has shut the 18 Pro down"

# Case 112 (3): no --device is the Duo role (bin/sim-test: role=duo at line 103; scan at line 234). With the 18 Pro booted, the
# run boots its own Duo and leaves the 18 Pro alone.
fresh; booted "iPhone 18 Pro" $PRO
need "fixture: the 18 Pro is booted" grep -Fq "iPhone 18 Pro" "$booted_file"
run
need "exit code" rc_is 0
need "boots the Duo the lease grants" has_call "simctl boot $DUO1"
need "destination is that Duo" dest_is "$DUO1"
need "the 18 Pro gets no call" no_call_names "$PRO"
need "steps are boot run shutdown" steps_are "boot run shutdown "
end_case "112 (3) no --device with the 18 Pro booted: the Duo role boots its own Duo and leaves the 18 Pro alone"

# ---- Cases 113 to 117: two boots at once, and the free Duo. The boot lock makes runs that start together boot one at a
# time (113, 117). A Duo held by a live run with no lease does not hide the free Duo 2 from a second run (115, 116).
# max_booted: the largest count any boot saw (boot_counts). Zero when no boot ran.
max_booted() { local m; m=$(sort -n "$work/boot_counts" 2>/dev/null | tail -1); echo "${m:-0}"; }
# no_boot_of UDID: no logged simctl boot names UDID.
no_boot_of() { ! has_call "simctl boot $1"; }
# no_run_names TEXT: no logged simctl or xcodebuild call holds TEXT. The lock folder's mkdir calls are not counted.
no_run_names() { ! grep -E '^(simctl |xcodebuild)' "$calls" | grep -Fq -- "$1"; }
# not_booted UDID: the fixture lists no booted device with UDID.
not_booted() { ! grep -Fq "($1) (Booted)" "$booted_file"; }
# no_lease_file: no lease is on file, so no lease names the holder.
no_lease_file() { [[ ! -e $lease_file ]]; }

# Case 113: two duo runs start together with the 18 Pro booted by its owner. Run A's boot is held in flight, so run B
# waits for the boot lock and boots nothing. Once A's boot returns, B boots Duo 2.
fresh; booted "iPhone 18 Pro" $PRO
tool_out=a; ARGS=(--device duo -scheme X); start_tool STUB_BOOT_HOLD=1 STUB_WAIT=1; tool_out=; ARGS=(-scheme X)
a_pid=$tool_pid; a_wd=$wd_pid
need "fixture: run A's boot of its Duo is in flight" poll_for 20 test -e "$work/boot_started"
tool_out=b; ARGS=(--device duo -scheme X); start_tool STUB_WAIT=1 SIM_TEST_LOCK_WAIT=15 SIM_LEASE_WAIT=2; tool_out=; ARGS=(-scheme X)
b_pid=$tool_pid; b_wd=$wd_pid
need "fixture: run B waits on a lock that run A holds" poll_for 16 grep -Fq "lock held by pid $a_pid" "$work/b.err"
need "run B boots nothing while run A's boot is in flight" no_boot_of "$DUO2"
: > "$work/boot_release"
need "run B starts xcodebuild on Duo 2 once run A's boot returns" poll_for 20 dest_is "$DUO2"
need "run B booted Duo 2" has_call "simctl boot $DUO2"
release_wait
tool_pid=$b_pid; wd_pid=$b_wd; tool_out=b; finish_tool; b_rc=$rc; tool_out=
tool_pid=$a_pid; wd_pid=$a_wd; tool_out=a; finish_tool; a_rc=$rc; tool_out=
peak=$(max_booted)
need "run B exit 0" test "$b_rc" -eq 0
need "run A exit 0" test "$a_rc" -eq 0
need "three devices are booted at once: a boot saw $peak" test "$peak" -eq 3
end_case "113 two duo runs start together beside the 18 Pro: the second waits for the first boot, then boots Duo 2"

# Case 114 (control): one duo run beside the owner-booted 18 Pro boots its Duo. The boot sees 2 devices.
fresh; booted "iPhone 18 Pro" $PRO
run
need "exit code is 0" rc_is 0
need "one Duo boots beside the 18 Pro: a boot saw 2" test "$(max_booted)" -eq 2
need "boots the Duo the lease grants" has_call "simctl boot $DUO1"
end_case "114 control: one duo run beside the owner-booted 18 Pro boots its Duo, exit 0, and the count sees 2"

# Case 115: Duo 1 is booted, and a live run holds its lock with no lease (a reuse takes none). The second duo run takes the
# free Duo 2, with an iPad booted too: two booted devices do not stop it asking the lease. It does not wait on Duo 1's
# lock and exit 1. The holder is a sleep whose pid the lock's pid file names.
fresh; booted "iPhone Duo" $DUO1; booted "iPad Pro 13-inch" $OTHER
holder_ends_after 60; hold_lock "$holder_pid"
need "scope: Duo 1's lock names a live holder" lock_held_by_live
need "scope: no lease is on file, so none names the holder" no_lease_file
need "scope: Duo 2 is not booted" not_booted "$DUO2"
run
kill "$holder_pid" 2>/dev/null
need "the second run takes the free Duo 2: exit 0" rc_is 0
need "the second run boots Duo 2" has_call "simctl boot $DUO2"
need "the second run's destination is Duo 2" dest_is "$DUO2"
need "Duo 1 gets no simctl or xcodebuild call" no_run_names "$DUO1"
end_case "115 an iPad booted, and Duo 1 booted and held by a live run with no lease: a second duo run takes the free Duo 2, exit 0"

# Case 116 (control): the same Duo and holder, but the holder takes slot 1's lease first. The second run then takes slot 2
# and Duo 2. It differs from case 115 in that lease, and no iPad is booted.
fresh; booted "iPhone Duo" $DUO1
holder_ends_after 60; hold_lock "$holder_pid"
taken=$(env -u CI -u GITHUB_ACTIONS -u CLAUDE_CONFIG_DIR HOME="$work/home" "$sim_lease" take --device duo --pid "$holder_pid" --wait 0 2>/dev/null)
need "fixture: the holder takes slot 1 by lease" test "$taken" = 1
run
kill "$holder_pid" 2>/dev/null
need "the second run takes the free Duo 2: exit 0" rc_is 0
need "the second run boots Duo 2" has_call "simctl boot $DUO2"
need "the second run's destination is Duo 2" dest_is "$DUO2"
end_case "116 control: the Duo's holder holds slot 1's lease: the second duo run takes Duo 2, exit 0"

# Case 117: a pro run beside an owner-booted iPad waits for the boot lock while a duo run's boot is in flight, and its
# wait outlasts that boot. Then it boots the 18 Pro. The lock is state/sim-test.boot and the wait line names it.
fresh; booted "iPad Pro 13-inch" $OTHER
tool_out=a; ARGS=(--device duo -scheme X); start_tool STUB_BOOT_HOLD=1 STUB_WAIT=1; tool_out=; ARGS=(-scheme X)
a_pid=$tool_pid; a_wd=$wd_pid
need "fixture: run A's boot of its Duo is in flight" poll_for 20 test -e "$work/boot_started"
tool_out=b; ARGS=(--device pro -scheme X); start_tool SIM_TEST_LOCK_WAIT=15; tool_out=; ARGS=(-scheme X)
b_pid=$tool_pid; b_wd=$wd_pid
need "fixture: run B waits on a lock that run A holds" poll_for 16 grep -Fq "lock held by pid $a_pid" "$work/b.err"
need "run B boots nothing while run A's boot is in flight" no_boot_of "$PRO"
boot_holder=$(cat "$work/home/.claude/state/sim-test.boot/pid" 2>/dev/null)
: > "$work/boot_release"
need "fixture: run A finishes its boot and starts xcodebuild on Duo 1" poll_for 20 dest_is "$DUO1"
tool_pid=$b_pid; wd_pid=$b_wd; tool_out=b; finish_tool; b_rc=$rc; tool_out=
release_wait
tool_pid=$a_pid; wd_pid=$a_wd; tool_out=a; finish_tool; a_rc=$rc; tool_out=
need "run B exit 0" test "$b_rc" -eq 0
need "run B boots the 18 Pro" has_call "simctl boot $PRO"
need "run A exit 0" test "$a_rc" -eq 0
need "the wait line names the boot lock and its holder" grep -Fq "waiting for the boot lock held by pid $a_pid" "$work/b.err"
need "the boot lock folder state/sim-test.boot named run A during its boot" test "$boot_holder" = "$a_pid"
end_case "117 a pro run beside an iPad, while a duo run's boot is in flight: it waits for the boot lock, then boots the 18 Pro"

# ---- Cases 118 to 133: the keyboard minimize pref (step sim-keys-up-pref-check). Before xcodebuild or CMD, on the own-boot,
# reuse and hold paths, the tool reads com.apple.keyboard.preferences AutomaticMinimizationEnabled on the run's UDID, and
# writes it false when the answer is not false. The stub answers STUB_KEYS_VALUE (default 1, true: the state found on 01:17 CST Dec 4).
# keys_reads, keys_writes: the logged reads and writes of the pref, on any device (keys_calls is with the noise helpers).
keys_reads() { grep -Ec "^simctl spawn [^ ]+ defaults read com\.apple\.keyboard\.preferences AutomaticMinimizationEnabled\$" "$calls"; }
keys_writes() { grep -Ec "^simctl spawn [^ ]+ defaults write com\.apple\.keyboard\.preferences AutomaticMinimizationEnabled -bool false\$" "$calls"; }
# read_once_on UDID, write_once_on UDID: exactly one logged read, or one logged write, of the pref on UDID.
read_once_on() { [[ "$(grep -Fxc -- "simctl spawn $1 defaults read com.apple.keyboard.preferences AutomaticMinimizationEnabled" "$calls")" -eq 1 ]]; }
write_once_on() { [[ "$(grep -Fxc -- "simctl spawn $1 defaults write com.apple.keyboard.preferences AutomaticMinimizationEnabled -bool false" "$calls")" -eq 1 ]]; }
# first_line ERE: the number of the first logged call that matches ERE; empty when none does.
first_line() { grep -nE -- "$1" "$calls" | head -n 1 | cut -d: -f1; }
# write_before_run UDID: the write on UDID is logged before the first xcodebuild or CMD line (a hold's child logs `cmd`).
write_before_run() {
  local w r
  w=$(grep -nFx -- "simctl spawn $1 defaults write com.apple.keyboard.preferences AutomaticMinimizationEnabled -bool false" "$calls" | head -n 1 | cut -d: -f1)
  r=$(first_line '^(xcodebuild|cmd )')
  [[ -n $w && -n $r && $w -lt $r ]]
}
# read_after_boot UDID: on an own boot, the boot call is logged before the read on UDID.
read_after_boot() {
  local b r
  b=$(first_line '^simctl boot ')
  r=$(grep -nFx -- "simctl spawn $1 defaults read com.apple.keyboard.preferences AutomaticMinimizationEnabled" "$calls" | head -n 1 | cut -d: -f1)
  [[ -n $b && -n $r && $b -lt $r ]]
}
# no_keys_output: neither stream names the pref, its domain or key, or the stub's refusal line.
no_keys_output() { ! grep -Eq 'defaults|AutomaticMinimization|keyboard|keys read|stub' "$work/run.std" "$work/run.err"; }
# no_host_defaults: the host's defaults never ran (the shim logs each call), and no logged call names ConnectHardwareKeyboard.
no_host_defaults() { [[ "$(grep -c '^host-defaults ' "$calls")" -eq 0 ]] && ! grep -Fq ConnectHardwareKeyboard "$calls"; }
# no_keyboard_file: no file named for the keyboard under HOME or the devices root.
no_keyboard_file() { [[ -z "$(find "$work/home" "$devdir" -iname '*keyboard*' 2>/dev/null)" ]]; }
# bootstatus_before_pref UDID: a bootstatus call on UDID is logged, and it comes before the first pref call on any device.
# Each first line is found by first_line; a missing call makes the check false.
bootstatus_before_pref() {
  local b p
  b=$(first_line "^simctl bootstatus $1( |\$)")
  p=$(first_line '^simctl spawn [^ ]+ defaults ')
  [[ -n $b && -n $p && $b -lt $p ]]
}

# size_before_run UDID [N]: `large` is set on UDID, then read N times or more (default 1), all before the first xcodebuild or CMD.
size_before_run() {
  awk -v set="simctl ui $1 content_size large" -v get="simctl ui $1 content_size" -v want="${2:-1}" '
    $0 == set { s = 1; next }
    s && $0 == get { n++; next }
    /^(xcodebuild|cmd )/ { ran = 1; exit }
    END { exit !(ran && n >= want) }' "$calls"
}
# bootstatus_before_size UDID: a bootstatus call on UDID is logged before the first text-size call.
bootstatus_before_size() {
  local b s
  b=$(first_line "^simctl bootstatus $1( |\$)")
  s=$(first_line '^simctl ui [^ ]+ content_size')
  [[ -n $b && -n $s && $b -lt $s ]]
}
size_named() { grep -Fq accessibility-medium "$work/run.out"; }

# Case 118: own boot, answer 1. bootstatus comes first; the read comes after the boot; one write follows, before xcodebuild.
# Two pref calls in all.
fresh; run STUB_KEYS_VALUE=1
need "scope: the pref was read once on the booted UDID" read_once_on "$DUO1"
need "bootstatus came before the first pref call" bootstatus_before_pref "$DUO1"
need "the read came after the boot call" read_after_boot "$DUO1"
need "the pref was written once on the booted UDID" write_once_on "$DUO1"
need "the write came before xcodebuild" write_before_run "$DUO1"
need "exactly two pref calls: one read, one write" test "$(keys_calls)" -eq 2
need "exit code 0" rc_is 0
need "steps are boot run shutdown" steps_are "boot run shutdown "
need "text size large was set and read back before xcodebuild" size_before_run "$DUO1"
need "bootstatus came before the first text-size call" bootstatus_before_size "$DUO1"
end_case "118 own boot, pref answer 1: bootstatus first, then one read after the boot, then one write -bool false on the booted UDID, before xcodebuild"

# Case 119: reuse path, answer 1. bootstatus comes first, then one read and one write on the reused UDID, before xcodebuild; no boot.
fresh; booted "iPhone Duo" $DUO1; run STUB_KEYS_VALUE=1
need "scope: the pref was read once on the reused UDID" read_once_on "$DUO1"
need "bootstatus came before the first pref call on the reused UDID" bootstatus_before_pref "$DUO1"
need "the pref was written once on the reused UDID" write_once_on "$DUO1"
need "the write came before xcodebuild" write_before_run "$DUO1"
need "exactly two pref calls: one read, one write" test "$(keys_calls)" -eq 2
need "reuse: no boot" no_boot
need "exit code 0" rc_is 0
need "steps are run only" steps_are "run "
need "text size large was set and read back on the reused UDID before xcodebuild" size_before_run "$DUO1"
need "bootstatus came before the first text-size call" bootstatus_before_size "$DUO1"
end_case "119 reuse path, pref answer 1: bootstatus first, then one read, then one write -bool false on the reused UDID, before xcodebuild, with no boot"

# Case 120: --hold -- CMD on an own boot, answer 1. The read and the write both come before the child runs.
fresh; ARGS=(--hold -- "$hold_cmd"); run STUB_KEYS_VALUE=1; ARGS=(-scheme X)
need "scope: the child ran on the held UDID" test "$(cat "$work/cmd_udid" 2>/dev/null)" = "$DUO1"
need "the pref was read once on the held UDID" read_once_on "$DUO1"
need "the pref was written once on the held UDID" write_once_on "$DUO1"
need "the write came before the child" write_before_run "$DUO1"
need "exit code is the child's, 7" rc_is 7
need "text size large was set and read back on the held UDID before CMD" size_before_run "$DUO1"
end_case "120 --hold -- CMD, own boot, pref answer 1: one read and one write -bool false on the held UDID, both before CMD"

# Case 121: --hold -- CMD on a booted Duo, answer 1. Same claims, with no boot.
fresh; booted "iPhone Duo" $DUO1; ARGS=(--hold -- "$hold_cmd"); run STUB_KEYS_VALUE=1; ARGS=(-scheme X)
need "scope: the pref was read once on the held UDID" read_once_on "$DUO1"
need "the pref was written once on the held UDID" write_once_on "$DUO1"
need "the write came before the child" write_before_run "$DUO1"
need "reuse: no boot" no_boot
need "exit code is the child's, 7" rc_is 7
need "text size large was set and read back on the held UDID before CMD" size_before_run "$DUO1"
end_case "121 --hold -- CMD, reuse, pref answer 1: one read and one write -bool false on the held UDID, both before CMD, no boot"

# Case 122: answer 0 (false) on all three paths: one read, and no write.
fresh; run STUB_KEYS_VALUE=0
need "own boot, scope: the pref was read once on the booted UDID" read_once_on "$DUO1"
need "own boot: no write" test "$(keys_writes)" -eq 0
fresh; booted "iPhone Duo" $DUO1; run STUB_KEYS_VALUE=0
need "reuse, scope: the pref was read once on the reused UDID" read_once_on "$DUO1"
need "reuse: no write" test "$(keys_writes)" -eq 0
fresh; ARGS=(--hold -- "$hold_cmd"); run STUB_KEYS_VALUE=0; ARGS=(-scheme X)
need "hold, scope: the pref was read once on the held UDID" read_once_on "$DUO1"
need "hold: no write" test "$(keys_writes)" -eq 0
end_case "122 pref answer 0 (false): one read and no write, on the own-boot, reuse and hold paths"

# Case 123: a failed read. The exit code is xcodebuild's and xcodebuild still runs; no output names the pref.
fresh; run STUB_KEYS_RC=1 STUB_RC=65
need "scope: the pref was read once on the booted UDID" read_once_on "$DUO1"
need "exit code is xcodebuild's, 65" rc_is 65
need "steps are boot run shutdown: xcodebuild still ran" steps_are "boot run shutdown "
need "neither stream names the pref" no_keys_output
fresh; booted "iPhone Duo" $DUO1; run STUB_KEYS_RC=1 STUB_RC=65
need "reuse, scope: the pref was read once on the reused UDID" read_once_on "$DUO1"
need "reuse: exit code is xcodebuild's, 65" rc_is 65
need "reuse: steps are run only: xcodebuild still ran" steps_are "run "
need "reuse: neither stream names the pref" no_keys_output
end_case "123 a failed pref read: the exit code is xcodebuild's, 65, xcodebuild still runs, and no output names the pref (own boot and reuse)"

# Case 124: TERM during a hanging pref read on an own boot. The tool ends at once with the same cleanup; no output names the pref.
# The pref stub's process is checked as the signal lands: it must exist before TERM and be gone once the tool has ended.
hang_then_signal TERM STUB_KEYS_HANG keys_started
need "scope: the pref stub was running before TERM" test -n "$pref_before"
need "no process still runs the pref read after TERM" test -z "$pref_after"
need "no output names the pref" no_keys_output
end_case "124 TERM during a hanging pref read: the tool ends before the hang ends, with the same cleanup, no pref process is left, and no output names the pref"

# Case 125: INT during a hanging pref read on an own boot.
hang_then_signal INT STUB_KEYS_HANG keys_started
need "scope: the pref stub was running before INT" test -n "$pref_before"
need "no process still runs the pref read after INT" test -z "$pref_after"
need "no output names the pref" no_keys_output
end_case "125 INT during a hanging pref read: the tool ends before the hang ends, with the same cleanup, no pref process is left, and no output names the pref"

# Case 126: TERM during a hanging pref read on a reused Duo: the tool ends at once, and the Duo is left running.
hang_then_signal TERM STUB_KEYS_HANG keys_started reuse
need "scope: the pref stub was running before TERM, on the reused Duo" test -n "$pref_before"
need "no process still runs the pref read after TERM, on the reused Duo" test -z "$pref_after"
need "no output names the pref" no_keys_output
end_case "126 TERM during a hanging pref read on a reused Duo: the tool ends before the hang ends, no xcodebuild, the Duo left running, and no pref process is left"

# Case 127: the hanging pref read is bounded by SIM_TEST_NOISE_WAIT on an own boot: xcodebuild runs and the tool ends in time.
bounded_noise_case STUB_KEYS_HANG STUB_KEYS_HANG_SECS keys_started
need "no output names the pref" no_keys_output
end_case "127 a pref read hangs with SIM_TEST_NOISE_WAIT=8, own boot: the tool goes on to xcodebuild and ends before the hang ends, with no output about the pref"

# Case 128: the same bound on a reused Duo: no boot, xcodebuild still runs, and the tool ends in time.
bounded_noise_case STUB_KEYS_HANG STUB_KEYS_HANG_SECS keys_started reuse
need "no output names the pref" no_keys_output
end_case "128 a pref read hangs with SIM_TEST_NOISE_WAIT=8, reuse: the tool goes on to xcodebuild and ends before the hang ends, with no output about the pref"

# Case 129: the host is untouched. The write is the subject, so its scope is checked first: without it the host checks
# pass for no reason.
fresh; run STUB_KEYS_VALUE=1
need "scope: the pref was written once on the booted UDID" write_once_on "$DUO1"
need "no host defaults call, and no ConnectHardwareKeyboard in any call" no_host_defaults
need "no keyboard file under HOME or the devices root" no_keyboard_file
fresh; booted "iPhone Duo" $DUO1; run STUB_KEYS_VALUE=1
need "reuse, scope: the pref was written once on the reused UDID" write_once_on "$DUO1"
need "reuse: no host defaults call, and no ConnectHardwareKeyboard in any call" no_host_defaults
need "reuse: no keyboard file under HOME or the devices root" no_keyboard_file
end_case "129 the host is untouched: no host defaults call, no ConnectHardwareKeyboard in any call, and no keyboard file under HOME or the devices root"

# Case 130: --device pro, reuse, answer 1 (new: none covers the pref on the pro role). One read and one write -bool false, both
# on the 18 Pro, the write before xcodebuild, no boot, and no pref call on any other device.
fresh; booted "iPhone 18 Pro" $PRO; ARGS=(--device pro -scheme X); run STUB_KEYS_VALUE=1; ARGS=(-scheme X)
need "scope: the pref was read once on the reused 18 Pro" read_once_on "$PRO"
need "the pref was written once on the reused 18 Pro" write_once_on "$PRO"
need "the write came before xcodebuild" write_before_run "$PRO"
need "exactly two pref calls, both on the 18 Pro" test "$(keys_calls)" -eq 2
need "reuse: no boot" no_boot
need "exit code 0" rc_is 0
need "steps are run only" steps_are "run "
end_case "130 --device pro, reuse, pref answer 1: one read and one write -bool false on the 18 Pro, before xcodebuild, with no boot"

# Case 131: the pref write fails and the read passes (new: none covers a failed write). The write is tried once; its failure
# prints nothing and changes no exit code; xcodebuild still runs. The own-boot and reuse paths.
fresh; run STUB_KEYS_VALUE=1 STUB_KEYS_WRITE_RC=1 STUB_RC=65
need "scope: the pref write was tried once on the booted UDID" write_once_on "$DUO1"
need "the pref read passed: one read on the booted UDID" read_once_on "$DUO1"
need "exit code is xcodebuild's, 65" rc_is 65
need "steps are boot run shutdown: xcodebuild still ran" steps_are "boot run shutdown "
need "neither stream names the pref" no_keys_output
fresh; booted "iPhone Duo" $DUO1; run STUB_KEYS_VALUE=1 STUB_KEYS_WRITE_RC=1 STUB_RC=65
need "reuse, scope: the pref write was tried once on the reused UDID" write_once_on "$DUO1"
need "reuse: exit code is xcodebuild's, 65" rc_is 65
need "reuse: steps are run only: xcodebuild still ran" steps_are "run "
need "reuse: neither stream names the pref" no_keys_output
end_case "131 the pref write fails and the read passes: the write is tried once, its failure prints nothing and changes no exit code, and xcodebuild still runs (own boot and reuse)"

# Case 132: bin/sim-noise-services missing beside the script on an own boot (new: none covers a missing list). bootstatus still
# runs before the pref read, no disable call is made, and with bootstatus hanging the step is still bounded and xcodebuild runs.
fresh; copy_tool "$work/nolist"; rm -f "$work/nolist/bin/sim-noise-services"
saved_script=$script; script=$work/nolist/bin/sim-test
run
need "scope: bootstatus ran on the booted UDID" bootstatus_on_duo
need "bootstatus came before the first pref call" bootstatus_before_pref "$DUO1"
need "no disable call with no list file" no_spawn
need "the pref was read once on the booted UDID" read_once_on "$DUO1"
need "the pref was written once on the booted UDID" write_once_on "$DUO1"
need "exit code 0" rc_is 0
need "steps are boot run shutdown" steps_are "boot run shutdown "
bounded_noise_case STUB_BOOTSTATUS_HANG STUB_BOOTSTATUS_HANG_SECS bootstatus_started
script=$saved_script
end_case "132 no bin/sim-noise-services on an own boot: bootstatus still runs before the pref read, no disable call is made, and a hanging bootstatus stays bounded with xcodebuild run"

# Case 133: the hold path, own boot, a pref read that hangs with SIM_TEST_NOISE_WAIT=8 (new: none covers a hold hang). The held
# CMD still runs after the bounded step, and the tool ends before the hang ends, with CMD's exit code.
bounded_noise_case STUB_KEYS_HANG STUB_KEYS_HANG_SECS keys_started hold
need "no output names the pref" no_keys_output
end_case "133 --hold -- CMD, own boot, a pref read hangs with SIM_TEST_NOISE_WAIT=8: CMD runs after the bounded step, the tool ends before the hang ends with exit code 7, the Duo is shut down, and no output names the pref"

# Case 134: a tool slower than the bound still passes (new: none covers a tool that ends late, after the bound). The bootstatus
# hangs, SIM_TEST_NOISE_WAIT=8 cuts it, and then xcodebuild takes 10 s more (STUB_LAG). Only the hang's end decides: the tool
# ends at about 12 s, well before the 60 s hang does, so the case passes. Its cost is that 10 s of lag.
bounded_noise_case STUB_BOOTSTATUS_HANG STUB_BOOTSTATUS_HANG_SECS bootstatus_started lag
end_case "134 a slow tool after the bound: bootstatus hangs with SIM_TEST_NOISE_WAIT=8 and xcodebuild takes 10 s more; the tool still ends before the hang ends, with xcodebuild's exit code, the booted Duo shut down, and no output about the noise step"

# Case 135: the compile-slot wait has no cap (owner, 14:52 CST Dec 21 2026). A compile-queue stub beside a copy of the tool logs its
# arguments, then runs the command after `--`. With COMPILE_QUEUE_WAIT_S unset the call carries no --wait, so the 540 s default is
# gone. The control sets COMPILE_QUEUE_WAIT_S=7: that caller's own cap still goes through, as --wait 7 (the shared budget is 540 s).
# The lock and lease waits keep their limits (the lock-wait and lease-wait cases above).
cq_copy() {
  copy_tool "$work/cqtool"
  printf '%s\n' '#!/bin/sh' 'echo "$*" > "$RUN/cq_args"' 'while [ "$1" != "--" ]; do shift; done; shift' 'exec "$@"' > "$work/cqtool/bin/compile-queue"
  chmod +x "$work/cqtool/bin/compile-queue"
}
cq_wait_arg() { sed -n 's/.*--wait \([0-9]*\).*/\1/p' "$work/cq_args"; }
saved_script=$script
fresh; cq_copy; rm -f "$work/cq_args"; booted "iPhone Duo" $DUO1
script=$work/cqtool/bin/sim-test; run; script=$saved_script
need "scope: the queue stub was called" test -s "$work/cq_args"
need "exit code is xcodebuild's" rc_is 0
need "no --wait goes to compile-queue when the caller set no cap" test -z "$(cq_wait_arg)"
fresh; cq_copy; rm -f "$work/cq_args"; booted "iPhone Duo" $DUO1
script=$work/cqtool/bin/sim-test; run COMPILE_QUEUE_WAIT_S=7; script=$saved_script
need "control: the queue stub was called" test -s "$work/cq_args"
need "control: the caller's own cap 7 goes through as --wait 7" test "$(cq_wait_arg)" = 7
end_case "135 the compile-slot wait has no cap: with no COMPILE_QUEUE_WAIT_S the compile-queue call carries no --wait; a caller's own COMPILE_QUEUE_WAIT_S=7 still goes through as --wait 7"

# Case 136: start_tool empties both streams before it starts the tool, so no poll reads an earlier run's text.
# start_late is start_tool with the child held before it opens its redirects, so what is read on return is the parent's
# own work. The tool is `true`.
eval "$(declare -f start_tool | sed -e '1s/^start_tool/start_late/' -e 's/env -u CLAUDE_CONFIG_DIR/"$REAL_SLEEP" 0.5 \&\& &/')"
fresh
need "fixture: start_late holds the child" grep -Fq '"$REAL_SLEEP" 0.5 && env' <<< "$(declare -f start_late)"
real_script=$script; script=true
for tool_out in '' late; do
  stream=$work/${tool_out:-run}
  echo "earlier run" > "$stream.std"; echo "earlier run" > "$stream.err"
  start_late
  need "${stream##*/}.std is empty before the tool starts" test ! -s "$stream.std"
  need "${stream##*/}.err is empty before the tool starts" test ! -s "$stream.err"
  finish_tool
done
script=$real_script; tool_out=
end_case "136 the tool's stdout and stderr files hold no earlier run's text once start_tool returns"

# Case 137: a child the tool has forked holds the tool's traps until it resets them. A TERM in that gap (the --for stop,
# stop_child) runs `exit 130` and then cleanup in the child, while the tool still holds the simulator, the lease and the
# lock. The gap cannot be timed from outside, so the harness (lint/_test_forked.sh) takes the tool's own functions and trap
# lines, sets up what a run holds, and ends a forked child by TERM with those traps set. The control: the harness is the
# tool's own process there, so its own exit still cleans up.
. "$root/lint/_test_forked.sh"
forked=$work/forked
# forked_world: a fresh stub state and what a run holds, with the tool's functions and trap lines read.
forked_world() {
  fresh
  rm -rf "$forked"; /bin/mkdir -p "$forked/bin" "$forked/lock" "$work/booted.d"
  printf '%s\n' '#!/bin/sh' 'echo "sim-lease $*" >> "$RUN/calls"' > "$forked/bin/sim-lease"
  chmod +x "$forked/bin/sim-lease"
  forked_read "$script" "$forked" '^trap '
}
# forked_tool CHILD: run the tool's own process. With CHILD not empty, a forked child ends by TERM first.
forked_tool() { F=$forked H=$root/lint/_test_forked.sh UDID=$DUO1 CHILD=$1 /bin/bash "$forked/harness" > "$forked/out" 2>&1; }
forked_harness() {
  cat > "$forked/harness" <<'SH'
. "$H"
. "$F/functions"
self_dir=$F/bin
booted_by_me=$UDID recorded=1 have_lease=1 child= noise_step=
have_lock=1 LOCK=$F/lock have_boot_lock= BOOT_LOCK=
TAKE_OUT=$F/take
echo $$ > "$LOCK/pid"
: > "$TAKE_OUT"
if [ -n "$CHILD" ]; then
  forked_child "$F"
  cp "$RUN/calls" "$F/calls_after_child"
  [ -f "$LOCK/pid" ] && : > "$F/lock_after_child"
  [ -f "$TAKE_OUT" ] && : > "$F/take_after_child"
fi
eval "$(cat "$F/traps")"
exit 0
SH
}
forked_world; forked_harness
forked_tool child
need "scope: the tool's cleanup function was read" grep -q '^cleanup() {' "$forked/functions"
need "scope: the tool's EXIT trap was read" grep -q '^trap .* EXIT' "$forked/traps"
need "scope: TERM ran the inherited trap in the child, which exited 130" grep -Fxq 130 "$forked/child_rc"
need "the forked child shut no simulator down" test -z "$(grep '^simctl shutdown' "$forked/calls_after_child")"
need "the forked child gave no lease back" test -z "$(grep '^sim-lease give' "$forked/calls_after_child")"
need "the forked child left the device lock" test -e "$forked/lock_after_child"
need "the forked child left the take's output file" test -e "$forked/take_after_child"
need "control: the tool's own exit shuts the simulator down" has_call "simctl shutdown $DUO1"
need "control: the tool's own exit gives the lease back" grep -q '^sim-lease give --pid ' "$calls"
need "control: the tool's own exit frees the lock" test ! -e "$forked/lock"
end_case "137 a forked child of the tool that ends by TERM with the tool's traps shuts nothing down, gives no lease back and frees no lock"

# Case 138: the pid read that tells the tool's own process from a child gives nothing (the sh does not start). The tool's
# own process still cleans up.
forked_world; forked_harness; forked_no_pid_read "$forked"
forked_tool ''
need "scope: the cleanup's pid read ran and printed nothing" test -e "$forked/no_pid_ran"
need "with no pid read, the tool's own exit shuts the simulator down" has_call "simctl shutdown $DUO1"
need "with no pid read, the tool's own exit gives the lease back" grep -q '^sim-lease give --pid ' "$calls"
need "with no pid read, the tool's own exit frees the lock" test ! -e "$forked/lock"
need "with no pid read, the tool's own exit removes the take's output file" test ! -e "$forked/take"
end_case "138 the pid read gives nothing: the tool's own exit still shuts down, gives the lease back and frees the lock"

# Case 139: stop_child's child drops its first TERM, as a forked child does before it resets the traps. The child here
# exits on the second. stop_child's one-second ticks are counted, not timed: the harness's sleep is one tick, and it waits
# for the child to act on the TERMs sent so far (its cap is a hang guard).
forked_world
printf '%s\n' 'n=0' "trap 'n=\$((n + 1)); echo TERM >> \"\$F/terms\"; [ \$n -lt 2 ] || exit 0' TERM" ': > "$F/ready"' \
  'i=0; while [ $i -lt 1200 ]; do "$REAL_SLEEP" 0.05; i=$((i + 1)); done' > "$forked/stubborn"
cat > "$forked/harness" <<'SH'
. "$F/functions"
: > "$F/terms"
ticks=0
sleep() {
  local i=0 n
  ticks=$((ticks + 1))
  while [ $i -lt 40 ]; do
    n=$(grep -c . "$F/terms")
    [ "$n" -ge 1 ] && [ "$ticks" = 1 ] && break
    [ "$n" -ge 2 ] && ! kill -0 "$child" 2>/dev/null && break
    "$REAL_SLEEP" 0.05; i=$((i + 1))
  done
}
noise_step=
F=$F REAL_SLEEP=$REAL_SLEEP /bin/bash "$F/stubborn" &
child=$!
i=0; while [ ! -e "$F/ready" ] && [ $i -lt 200 ]; do "$REAL_SLEEP" 0.05; i=$((i + 1)); done
stop_child
echo $? > "$F/stop_rc"
echo "$ticks" > "$F/ticks"
SH
F=$forked REAL_SLEEP=$REAL_SLEEP /bin/bash "$forked/harness" > "$forked/out" 2>&1
need "scope: the tool's stop_child was read" grep -q '^stop_child() {' "$forked/functions"
need "scope: the child got the first TERM" grep -q TERM "$forked/terms"
need "the child ended by its own exit after a second TERM, not by KILL (exit $(cat "$forked/stop_rc"))" grep -Fxq 0 "$forked/stop_rc"
need "stop_child ended within 3 of its 10 one-second ticks (took $(cat "$forked/ticks"))" test "$(cat "$forked/ticks")" -le 3
end_case "139 stop_child's child drops the first TERM: a second TERM ends it, well before the 10 s"

# Case 140: a text size that stays other than large, or that cannot be read, runs no test and no CMD (new: none covers the
# text size). The run still cleans up what it took.
fresh; run STUB_SIZE_KEEP=1
need "own boot: exit 1" rc_is 1
need "own boot: no xcodebuild" no_xcodebuild
need "own boot: the booted Duo is shut down" steps_are "boot shutdown "
need "own boot: the output names the size read" size_named
need "own boot: the lease is released" lease_released
need "own boot: the lock is gone" lock_gone
fresh; booted "iPhone Duo" $DUO1; run STUB_SIZE_KEEP=1
need "reuse: exit 1" rc_is 1
need "reuse: no xcodebuild" no_xcodebuild
need "reuse: the Duo is left running" no_shutdown
need "reuse: the output names the size read" size_named
need "reuse: the lock is gone" lock_gone
fresh; booted "iPhone Duo" $DUO1; ARGS=(--hold -- "$hold_cmd"); run STUB_SIZE_KEEP=1; ARGS=(-scheme X)
need "hold: exit 1" rc_is 1
need "hold: CMD did not run" test ! -e "$work/cmd_udid"
fresh; run STUB_SIZE_RC=1
need "own boot, failed read: exit 1" rc_is 1
need "own boot, failed read: no xcodebuild" no_xcodebuild
need "own boot, failed read: the booted Duo is shut down" steps_are "boot shutdown "
fresh; booted "iPhone Duo" $DUO1; run STUB_SIZE_RC=1
need "reuse, failed read: exit 1" rc_is 1
need "reuse, failed read: no xcodebuild" no_xcodebuild
# A read that never returns. The bound leaves the healthy calls before the read far more time than they need.
fresh
LIMIT=90
run SIM_TEST_NOISE_WAIT=8 STUB_SIZE_HANG=1
LIMIT=20
need "scope: the size read was held" test -e "$work/size_started"
need "the tool cut the held read: it did not run to its own end" test ! -e "$work/size_hang_done"
need "exit 1" rc_is 1
need "no xcodebuild" no_xcodebuild
need "the output says that the size was not read in time" grep -Fq "was not read within" "$work/run.out"
need "the booted Duo is shut down" steps_are "boot shutdown "
need "the lease is released" lease_released
need "the lock is gone" lock_gone
end_case "140 a text size that does not read large, or cannot be read, or whose read hangs past SIM_TEST_NOISE_WAIT: exit 1 before xcodebuild or CMD, with the size named (own boot, reuse, hold)"

# Case 141: the old size on the first read, large on the second: the run goes on.
fresh; run STUB_SIZE_LAG=1
need "own boot: exit code 0" rc_is 0
need "own boot: large was read on a second read before xcodebuild" size_before_run "$DUO1" 2
need "own boot: steps are boot run shutdown" steps_are "boot run shutdown "
fresh; booted "iPhone Duo" $DUO1; run STUB_SIZE_LAG=1
need "reuse: exit code 0" rc_is 0
need "reuse: large was read on a second read before xcodebuild" size_before_run "$DUO1" 2
need "reuse: steps are run only" steps_are "run "
end_case "141 a text size that shows large on the second read: the run passes (own boot and reuse)"

# Case 142: a waiter learns who holds the device and since when (new: none covers since when).
fresh
tool_out=a; ARGS=(--device pro --hold -- "$REAL_SLEEP" 30); start_tool; tool_out=; ARGS=(-scheme X)
a_pid=$tool_pid; a_wd=$wd_pid
need "fixture: the hold is up" poll_for 30 grep -Fq "sim-test: holding $PRO" "$work/a.std"
ARGS=(--device pro -scheme X); run; ARGS=(-scheme X)
need "the waiter gives up at its own wait bound" rc_is 1
need "the waiter names the holder's pid" grep -Fq "held by pid $a_pid " "$work/run.err"
need "the waiter says since when the holder has it" grep -Eq "held by pid $a_pid .*since .*[0-9]{1,2}:[0-9]{2}" "$work/run.err"
kill -TERM "$a_pid" 2>/dev/null
tool_pid=$a_pid; wd_pid=$a_wd; tool_out=a; finish_tool; tool_out=
end_case "142 a waiter for a held device names the holder's pid and since when it holds it"

# Case 143: a TERM to a hold with a command stops the command and gives the device back (case 65 has no command).
long_cmd=$work/long_cmd.sh
cat > "$long_cmd" <<'SH'
#!/bin/sh
echo $$ > "$RUN/cmd_pid"
exec sleep 30
SH
chmod +x "$long_cmd"
cmd_gone() { local p; p=$(cat "$work/cmd_pid" 2>/dev/null); [[ -n $p ]] && ! kill -0 "$p" 2>/dev/null; }
fresh; ARGS=(--hold --for 700 -- "$long_cmd"); start_tool; ARGS=(-scheme X)
need "scope: the command runs" poll_for 30 test -s "$work/cmd_pid"
kill -TERM "$tool_pid" 2>/dev/null
need "the tool ends on TERM" poll_for 30 tool_ended
need "the command is stopped" cmd_gone
finish_tool
need "exit 130 on TERM" rc_is 130
need "shutdown of the Duo it booted" has_call "simctl shutdown $DUO1"
need "lease given" lease_released
need "lock freed" lock_gone
end_case "143 TERM to a hold with a command: stops the command, shuts the Duo down, gives the lease, frees the lock"

# Cases 144 to 146: a hung command of a hold ends by the hang stop (decision hang-stop); a working one does not.
# VERDICT_HANG_SECONDS shortens the shared window.
hang_lines() { [[ "$(grep -c 'no output or CPU for' "$work/run.out")" -eq 1 ]]; }
silent_cmd=$work/silent_cmd.sh
cat > "$silent_cmd" <<'SH'
#!/bin/sh
echo $$ > "$RUN/cmd_pid"
exec sleep 60
SH
busy_cmd=$work/busy_cmd.sh
cat > "$busy_cmd" <<'SH'
#!/bin/bash
# No output and no child process: only this shell's own CPU, well past the 4 s window.
end=$((SECONDS + 10))
while [ "$SECONDS" -lt "$end" ]; do :; done
: > "$RUN/cmd_done"
exit 9
SH
talk_cmd=$work/talk_cmd.sh
cat > "$talk_cmd" <<'SH'
#!/bin/sh
echo "early out"
echo "early err" >&2
n=0; while [ ! -e "$RUN/xc_release" ] && [ "$n" -lt 30 ]; do sleep 0.5; n=$((n + 1)); done
: > "$RUN/cmd_done"
exit 4
SH
chmod +x "$silent_cmd" "$busy_cmd" "$talk_cmd"

fresh; ARGS=(--hold -- "$silent_cmd"); start_tool VERDICT_HANG_SECONDS=4; ARGS=(-scheme X)
need "scope: the command runs" poll_for 30 test -s "$work/cmd_pid"
need "a command with no output and no CPU is ended by the hang stop" poll_for 30 tool_ended
finish_tool
need "the hang exit code" rc_is 124
need "one line names the hang" hang_lines
need "the command is stopped" cmd_gone
need "shutdown of the Duo it booted" has_call "simctl shutdown $DUO1"
need "lease given" lease_released
need "lock freed" lock_gone
end_case "144 a hung command of a hold: ended by the hang stop, exit 124, one line names the hang, the Duo given back"

fresh; ARGS=(--hold -- "$busy_cmd"); run VERDICT_HANG_SECONDS=4; ARGS=(-scheme X)
need "the command ran to its end" test -e "$work/cmd_done"
need "its own exit code" rc_is 9
need "shutdown of the Duo it booted" has_call "simctl shutdown $DUO1"
end_case "145 a quiet command that uses CPU past the hang window runs to its end with its own exit code"

fresh; ARGS=(--hold -- "$talk_cmd"); start_tool VERDICT_HANG_SECONDS=60; ARGS=(-scheme X)
need "stdout shows while the command runs" poll_for 30 grep -Fxq "early out" "$work/run.std"
need "stderr shows while the command runs" poll_for 30 grep -Fxq "early err" "$work/run.err"
need "scope: the command still ran when both lines showed" test ! -e "$work/cmd_done"
: > "$work/xc_release"
finish_tool
need "its own exit code" rc_is 4
end_case "146 the output of a hold's command streams while it runs"

# Case 147: a TERM to the tool signals the command alone, so it can clean up with its own children; what still runs after
# the 9 s grace is killed, the command's children too.
tidy_cmd=$work/tidy_cmd.sh
cat > "$tidy_cmd" <<'SH'
#!/bin/bash
sleep 60 & kid=$!
echo "$kid" > "$RUN/kid_pid"
trap 'kill -0 "$kid" 2>/dev/null && : > "$RUN/kid_alive_at_term"; : > "$RUN/cmd_termed"' TERM
echo $$ > "$RUN/cmd_pid"
while :; do wait "$kid" || sleep 1; done
SH
chmod +x "$tidy_cmd"
# pid_live FILE: the pid in FILE is a process that still runs (a zombie does not).
pid_live() { local st; st=$(ps -o stat= -p "$(cat "$1" 2>/dev/null)" 2>/dev/null); [[ -n $st && $st != Z* ]]; }
pid_ended() { ! pid_live "$1"; }
fresh; rm -f "$work/kid_pid" "$work/kid_alive_at_term" "$work/cmd_termed"
saved_limit=$LIMIT; LIMIT=40 # the grace alone is 9 s
ARGS=(--hold -- "$tidy_cmd"); start_tool; ARGS=(-scheme X); LIMIT=$saved_limit
need "scope: the command runs" poll_for 30 test -s "$work/cmd_pid"
kill -TERM "$tool_pid" 2>/dev/null
need "the command gets the TERM" poll_for 30 test -e "$work/cmd_termed"
need "the command's child is not signalled with it" test -e "$work/kid_alive_at_term"
"$REAL_SLEEP" 3 # well inside the grace
need "the command's child still runs inside the grace" pid_live "$work/kid_pid"
need "the tool ends" poll_for 30 tool_ended
need "the command is killed once the grace has passed" poll_for 4 pid_ended "$work/cmd_pid"
need "the command's child is killed once the grace has passed" poll_for 4 pid_ended "$work/kid_pid"
finish_tool
need "exit 130 on TERM" rc_is 130
need "shutdown of the Duo it booted" has_call "simctl shutdown $DUO1"
need "lease given" lease_released
need "lock freed" lock_gone
end_case "147 TERM to a hold: the command alone is signalled, its children are killed after the grace, the Duo is given back"

echo "sim-test suite: $pass_n passed, $fail_n failed${failed:+: $failed}"
exit $fail
