"""The one home of the names the guard and the config watch share. Standard library only.

The config watch's fast exit reads this before the guard loads, so nothing here may import the
guard or any sibling hook.
"""

import os
import re
import shlex
import string
import sys
from typing import Any, Mapping, Optional

# The two lines the merge tool prints for a pull request that is merged: the merge it made ({n} the pull request, {commit} the
# first nine characters of the merge commit), and the after-merge run on a pull request the queue merged. merge/merge.py
# prints them; lint/report_guard.py reads them in a tool result as the turn's landing (rule output-landing-turn-ends-with-report).
MERGE_DEV_FLAG = "--dev"  # the launcher's own flag (merge/launch.py): it runs the checkout's tree and strips the flag before merge.py parses the rest
MERGED_AS_LINE = "merge: #{n} merged as {commit}."
MERGED_BY_QUEUE_LINE = "merge: #{n} was merged by the queue as {commit}. Running the after-merge steps only."
# The first sentence of the line the merge tool prints when it enqueues a pull request and merges nothing (merge/merge_queue.py builds QUEUED_LINE from it).
# hooks/stall_watch.py reads it in a bin/merge result: an enqueue hands no check-in to the cancel line.
MERGE_ENQUEUED_LINE = "merge: enqueued, not merged."
# The line before it, which names the pull request ({n}) and its head's first nine characters ({sha}). merge/merge_queue.py
# prints it, and hooks/stall_watch.py reads it in any tool result.
MERGE_ENQUEUED_AT_LINE = "merge: #{n} enqueued at {sha}."
# The line of a `merge N --confirm` that pushed a claim commit and merged nothing: PR {n}, its branch, and the claim's full sha.
# merge/merge_confirm.py prints it. hooks/ci_wake.py starts the watch of that sha from it, hooks/stall_watch.py reads it as not
# merged, and bin/verdict keeps it by its prefix. MERGE_CLAIM_PUSHED_READ finds it at a line start: group 1 the PR, group 2 the sha.
MERGE_CLAIM_PUSHED_PREFIX = "merge: the claim of #"
MERGE_CLAIM_PUSHED_LINE = (MERGE_CLAIM_PUSHED_PREFIX + "{n} is pushed to {branch} at {sha}. Nothing was merged. "
                           "Run --confirm again when the new head is green.")
MERGE_CLAIM_PUSHED_READ = "^" + re.escape(MERGE_CLAIM_PUSHED_PREFIX) + r"(\d+) is pushed to \S+ at ([0-9a-f]{40})\. Nothing was merged\."

# The head of an integration branch. CI reads a batch by the head ref `batch-*`: merge/merge_freeze.py names the branch with it, and
# hooks/compile_queue.py keeps a test run local on it, since its draft run selects no tests.
BATCH_PREFIX = "batch-"

def is_cloud(env: Optional[Mapping[str, str]] = None) -> bool:
    """True in a Claude Code cloud session: CLAUDE_CODE_REMOTE is exactly "true", in `env` or else in the environment, read
    at each call. Shell and JavaScript cannot import this and read the variable themselves; `tier_line` in
    hooks/session_start.sh also takes CLAUDE_CODE_REMOTE_SESSION_ID, to ask another question: can a parent record exist."""
    return (os.environ if env is None else env).get("CLAUDE_CODE_REMOTE") == "true"


# The tools that run a shell command line. A rule that reads a command reads it from each of them.
SHELL_TOOLS = ("Bash", "PowerShell")
# The desktop app's terminal. guard.py judges its `command` as a background Bash command (decision agent-no-remote-tools).
TERMINAL_RUN_TOOL = "mcp__terminal__run_in_terminal"
# The iOS Simulator `control` actions that boot a device that is off. guard.py and sim_boot_record.py read them.
SIM_BOOT_ACTIONS = ("launch", "attach")

# The project's own settings files, with the leading slash the guard matches a path suffix on.
PROJECT_FROZEN_FILES = ("/.claude/settings.json", "/.claude/settings.local.json")

# The root files that state a tool's version. The tool-versions probe of lint/compliance_probes.py reads them, and
# skills/ci-hygiene/pick_check.py names that probe as their check.
VERSION_HOME_FILES = (".nvmrc", ".node-version", ".python-version", ".tool-versions")

# The package managers' lock files. skills/ci-hygiene/pick_check.py asks no test of one, and lint/find_copies.py calls none a copy.
LOCK_FILES = ("package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "uv.lock", "poetry.lock", "Cargo.lock",
              "Package.resolved")

# THE LIVE PIN'S NAMES (decision merge-reinstalls-from-main). The pin is `<clone>-live`, and each move leaves a stamped
# worktree `<clone>-live-<12 hex>`. merge/install_from_main.sh builds the same name (`pin="$clone-live"`) and must stay
# equal to LIVE_PIN_SUFFIX; the guard (guard_frozen.py) and the stale-install hook (stale_install.py) read these.
LIVE_PIN_SUFFIX = "-live"
# Group `clone` is the clone's name, group `stamp` the worktree's `-<12 hex>` or None for the pin link itself.
PIN_TREE = re.compile(r"(?P<clone>.+)" + re.escape(LIVE_PIN_SUFFIX) + r"(?P<stamp>-[0-9a-f]{12})?")
# The script a clone holds that makes the pin. A folder counts as a pin only when the clone beside it holds this file.
PIN_SCRIPT = os.path.join("merge", "install_from_main.sh")

# The rule of the Stop check that asks a session to queue its own ready, green pull request that it has not queued
# (hooks/stall_watch.py). lint/rule_audit.py lists it, so the owner's `override green-unqueued 2h` grants.
GREEN_UNQUEUED_RULE = "green-unqueued"
# What hooks/ci_wake.py adds to the green line of a ready pull request (%s is its number): the next step.
# hooks/stall_watch.py reads it back.
NEXT_STEP_SUFFIX = "; run merge %s --confirm"
# The head the CI ran on, which a lane's confirm needs (merge.py CONFIRM_NEEDS_HEAD): %s is the full sha, after the next step.
NEXT_STEP_HEAD = " --head %s"
# The owner's repos outside SETTINGS_ORG (decision standing-merge-grant): a repo of any other owner is not the owner's.
# lint/children.py and hooks/stall_watch.py read it.
OWN_OUTSIDE_ORG = ("compassdc/q_max",)

# The one home of the claude-code-remote server name (rule agent-no-remote-tools). The guard imports it by name;
# lint/check_agent_models.py reads it from the guard.
REMOTE_SERVER = "mcp__claude-code-remote"
# The claude-code-remote tools that start, message, tag or archive sessions, set scheduled tasks or attach repos
# and computers. An agent never calls one; the session that spawned it does. settings.json's guard matcher
# must name each (lint/test_settings_matcher.py reads this tuple).
REMOTE_OUTWARD_TOOLS = tuple(REMOTE_SERVER + "__" + short for short in (
    "create_session", "send_message", "archive_session", "unarchive_session", "interrupt_session",
    "set_session_tags", "set_session_title", "create_trigger", "update_trigger", "delete_trigger",
    "fire_trigger", "send_later", "watch_url", "unwatch_url", "subscribe_pr_activity",
    "unsubscribe_pr_activity", "add_repo", "register_repo_root", "confirm_repository_trust",
    "request_computer_folder"))

# WHAT KIND OF MCP CALL AN AGENT MAY MAKE (rule agent-mcp-kind, hooks/guard_agent_tools.py). A read passes on any server:
# its short name opens with a read verb and holds no `and` or `or`, or it is one of the exact names below.
AGENT_READ_SHAPE = r"^(?:ha_(?:config_)?|teams_)?(?:get|list|search|read|describe)(?:_|$)"
AGENT_READ_COMPOUND = r"_(?:and|or)(?:_|$)"
AGENT_READ_NAMES = (
    "outlook_email_search", "outlook_calendar_search", "chat_message_search", "sharepoint_search",
    "sharepoint_folder_search", "find_meeting_availability", "outlook_find_available_time", "docs", "whoami",
    "inspect", "find", "screenshot")
# A short name with the shape of a read that returns a usable credential, refused on any server.
AGENT_REFUSED_READS = (
    "get_connection_string", "get_realtime_secret", "get_secret_scanning_alert", "list_secret_scanning_alerts")
# The acts an agent may make, by server. A tool that raises a card or waits on the person is never listed.
_BROWSER_ACTS = (
    "browser_batch", "computer", "find", "form_input", "get_page_text", "javascript_tool", "navigate",
    "preview_click", "preview_console_logs", "preview_eval", "preview_fill", "preview_inspect", "preview_list",
    "preview_logs", "preview_network", "preview_resize", "preview_screenshot", "preview_snapshot", "preview_start",
    "preview_stop", "read_console_messages", "read_network_requests", "read_page", "resize_window", "tabs_close",
    "tabs_context", "tabs_create", "tabs_select")
_DOCS_ACTS = ("batch", "create", "update", "read", "guide", "query", "export")
_VISUALIZE_ACTS = ("show_widget", "read_me")
AGENT_ACTS = {
    "Claude_Browser": _BROWSER_ACTS,
    "remote-devices__Claude_Browser": _BROWSER_ACTS,
    "Claude_Code_iOS_Simulator": ("control",),
    "terminal": ("run_in_terminal", "open_terminal_tab", "read_terminal", "list_terminal_tabs"),
    "computer-use": (
        "app_ax_find", "app_batch", "app_bring_to_current_space", "app_click", "app_drag", "app_focus", "app_key",
        "app_list_windows", "app_menu", "app_release", "app_screenshot", "app_scroll", "app_type", "app_zoom",
        "computer_batch", "cursor_position", "double_click", "hold_key", "key", "left_click", "left_click_drag",
        "left_mouse_down", "left_mouse_up", "list_apps", "list_granted_applications", "middle_click", "mouse_move",
        "open_application", "read_clipboard", "release_full_control", "right_click", "screenshot", "scroll",
        "switch_display", "triple_click", "type", "wait", "write_clipboard", "zoom"),
    "claude-in-chrome": (
        "browser_batch", "computer", "find", "form_input", "get_page_text", "gif_creator", "javascript_tool",
        "list_connected_browsers", "navigate", "read_console_messages", "read_network_requests", "read_page",
        "resize_window", "select_browser", "tabs_close_mcp", "tabs_context_mcp", "tabs_create_mcp"),
    "claude-artifacts": (
        "db_write", "db_write_files", "db_str_replace", "publish_files", "publish_version", "db_query", "db_usage",
        "db_whoami", "db_profiles", "db_rules_get", "guide", "db_get", "db_list"),
    "1a59c906-04da-521d-bda7-7f71b9f9e01c": _DOCS_ACTS,   # Claude Docs
    "claude_ai_Claude_Docs": _DOCS_ACTS,
    "visualize": _VISUALIZE_ACTS,
    "6f616b42-0ed8-571e-823f-ee4aca6b7ce9": _VISUALIZE_ACTS,
    "ccd_turn": ("update_plan", "wrap_up"),
    # Reads that AGENT_READ_SHAPE misses, listed on their own server only.
    "github": ("pull_request_read", "issue_read", "actions_get", "actions_list"),
    "rea": ("inspect_android_class", "inspect_android_package", "trace_android_references"),
}
# The app raises its own card for each of these, so an agent is refused it though its name has the shape of a read.
AGENT_CARD_TOOLS = ("mcp__ccd_session_mgmt__read_cloud_session",)
# The short name of a listed act that runs other tools by name; each item is judged too.
AGENT_BATCH_TOOL = "browser_batch"
# A listed tool's `action` values that stay refused. set_clipboard raises a card.
AGENT_REFUSED_ACTIONS = {"mcp__Claude_Code_iOS_Simulator__control": ("set_clipboard",)}
# The acting tools settings.json's guard matcher names for rules on agents alone (lint/test_settings_matcher.py). No rule
# judges the main session's call to one, so guard.py returns at once for it. A session-start or start-lane name never
# joins: a matcher entry makes the app show a card. TERMINAL_RUN_TOOL is not one: its command meets the shell rules in
# every session.
AGENT_ONLY_MATCHED_TOOLS = tuple("mcp__" + name for name in (
    "ccd_session_mgmt__stop_session", "ccd_session_mgmt__delete_session", "ccd_session_mgmt__clear_session",
    "scheduled-tasks__create_scheduled_task", "scheduled-tasks__update_scheduled_task",
    "scheduled-tasks__delete_scheduled_task", "scheduled-tasks__run_scheduled_task",
    "claude-artifacts__delete_artifact", "claude-artifacts__delete_asset",
    "github__add_reply_to_pull_request_comment", "github__resolve_review_thread", "Cloudflare__execute",
    "f2eb6b00-115a-49e6-91f2-5615732d2b3d__execute", "57f4a2ec-9bbf-45cf-a0da-f5b6e6ef52d2__execute",
    "ccd_settings__set_setting", "ccd_sidebar__delete_group", "ccd_sidebar__delete_section", "ccd_host__clean_up_worktrees", "ccd_host__discard_kept_worktree",
    "ccd_host__sync_with_base_branch", "terminal__stop_terminal_tab"))

# A simulator's UDID. hooks/sim_boot_record.py finds it in a command, and rule one-driver asks for it whole.
UDID_RE = re.compile(r"\b[0-9A-Fa-f]{8}-(?:[0-9A-Fa-f]{4}-){3}[0-9A-Fa-f]{12}\b")

# THE INPUT ACTS ONE HOLDER DRIVES (rule one-driver, hooks/guard_holder.py). A read is in none of them.
# The iOS Simulator `control` actions that act on the device. `attach`, `screenshot` and `inspect` are not here.
SIM_INPUT_ACTIONS = (
    "tap", "swipe", "touch_path", "touch2_path", "text", "button", "press_key", "set_appearance", "set_keyboard",
    "set_posture", "rotate", "open_url", "launch")
# The claude-in-chrome tools that act on a tab, and the `computer` actions among them that only read it.
CHROME_PREFIX = "mcp__claude-in-chrome__"
CHROME_INPUT_TOOLS = (
    "computer", "navigate", "form_input", "javascript_tool", "resize_window", "tabs_close_mcp")
CHROME_READ_ACTIONS = ("screenshot", "zoom", "wait")
# The computer-use calls that act on the screen.
SCREEN_INPUT_TOOLS = tuple("mcp__computer-use__" + short for short in (
    "computer_batch", "open_application", "switch_display", "teach_batch", "teach_step",
    "write_clipboard", "mouse_move", "left_click", "double_click", "triple_click", "right_click", "middle_click",
    "left_click_drag", "left_mouse_down", "left_mouse_up", "hold_key", "key", "type", "scroll", "app_batch",
    "app_bring_to_current_space", "app_click", "app_drag", "app_focus", "app_key", "app_menu",
    "app_scroll", "app_type"))
# The batches among them, and the item `action` values that only read: a batch of reads alone takes no hold.
SCREEN_BATCH_TOOLS = ("mcp__computer-use__computer_batch", "mcp__computer-use__app_batch")
SCREEN_READ_ACTIONS = CHROME_READ_ACTIONS + ("cursor_position",)
# The computer-use calls that give the screen back: they drop the caller's own hold and are never refused.
SCREEN_RELEASE_TOOLS = ("mcp__computer-use__release_full_control", "mcp__computer-use__app_release")
# The tools settings.json's guard matcher names for one-driver. The session's own call to one meets that rule alone.
DRIVER_TOOLS = SCREEN_INPUT_TOOLS + SCREEN_RELEASE_TOOLS + tuple(
    CHROME_PREFIX + short for short in CHROME_INPUT_TOOLS + (AGENT_BATCH_TOOL,))

# THE SESSION SENDS. The one home of the tools that send a message to a session, each with its (target field, text field).
# The names are whole literals, so lint/test_settings_matcher.py can hold them against the guard matcher. The order is
# the order lint/_transcript.py send_remedy prints.
CLOUD_SEND_TOOL = "mcp__claude-code-remote__send_message"
DESKTOP_SEND_TOOL = "mcp__ccd_session_mgmt__send_message"
# The sends that name a session by id. The app forwards a SendMessage as the desktop send.
APP_SENDS = (CLOUD_SEND_TOOL, DESKTOP_SEND_TOOL)
SESSION_SENDS = dict({tool: ("session_id", "message") for tool in APP_SENDS}, SendMessage=("to", "message"))


def session_send(tool: str, tool_input: Any) -> Optional[tuple[Any, Any]]:
    """(target, text) of a session send (SESSION_SENDS), each as the call holds it, else None."""
    fields = SESSION_SENDS.get(tool)
    if fields is None or not isinstance(tool_input, dict):
        return None
    return tool_input.get(fields[0]), tool_input.get(fields[1])


# The claude-artifacts verbs that publish a page. skills/waiting-page/session_lists.py adds edit_version, which the
# guard's page check does not judge.
PAGE_PUBLISH_VERBS = ("publish_files", "publish_version")

# The tools that set a check-in: a scheduled wake the session sets for itself. The one home: hooks/stall_watch.py reads
# a CI-wait check-in from it, and lint/_transcript.py reads the check-in that clears a queued desktop send.
CI_CHECKIN_TOOLS = ("send_later", "create_trigger", "update_trigger", "CronCreate", "ScheduleWakeup")
# The desktop app's green check-in, in the order the remedy offers it: CronCreate (with recurring false) first, and
# ScheduleWakeup where CronCreate is not there. The app has no send_later, and no create_trigger on macOS (measured).
# hooks/stall_watch.py builds its desktop remedies from this tuple.
DESKTOP_CHECKIN_TOOLS = ("CronCreate", "ScheduleWakeup")
# The tool that cancels a CronCreate timer by id. ScheduleWakeup returns no id, so nothing cancels it.
CHECKIN_DELETE_TOOL = "CronDelete"
# The tool that changes a set trigger: it moves the wake, or only renames or disables it (sets_wake).
CHECKIN_MOVE_TOOL = "update_trigger"


def checkin_tool(name: str) -> Optional[str]:
    """The short check-in tool name (a CI_CHECKIN_TOOLS entry) that the tool call name `name` is, or None. A check-in is
    a bare name, or a name on the remote server (REMOTE_SERVER + "__" + short). A tool of any other MCP server is no
    check-in, though its short name matches (Neon's database create_trigger). The one reader of a call name for a
    check-in: hooks/stall_watch.py and lint/_transcript.py (`one_time_checkin`) call it."""
    prefix = REMOTE_SERVER + "__"
    short = name[len(prefix):] if name.startswith(prefix) else name
    return short if short in CI_CHECKIN_TOOLS else None


def sets_wake(short: str, inp: Mapping[str, Any]) -> bool:
    """True when a check-in call (its checkin_tool name `short`, its input `inp`) sets a wake. An update_trigger sets one only
    when it gives a run_once_at and does not disable the trigger: one that only renames or disables sets none."""
    return short != CHECKIN_MOVE_TOOL or (isinstance(inp.get("run_once_at"), str) and inp.get("enabled") is not False)


# The check-in calls whose text a later prompt is matched against, each with the input field that holds it
# (hooks/override.py session_wrote; hooks/local_time.py capture): the desktop tools and the cloud's send_later, not
# every CI_CHECKIN_TOOLS entry (create_trigger is not here). That a fire hands the text back unchanged is assumed.
CHECKIN_TEXT_FIELDS = dict({tool: "prompt" for tool in DESKTOP_CHECKIN_TOOLS}, **{REMOTE_SERVER + "__send_later": "message"})

# The one home of the model families, lowest to highest by the order roles run them (opus and fable sit above sonnet; the
# guard ranks fable above opus). The guard's role rank, the owner's model word (hooks/override.py), the turn-end model
# line and the agent self-model scan read this tuple, never a copy of it.
MODEL_FAMILIES = ("haiku", "sonnet", "opus", "fable")

# A prompt that starts with one of these is a notice from a tool or an agent, never the owner.
TASK_NOTIFICATION_TAG = "<task-notification>"
# The words of the completed notice for a background agent that ended its turn while its own background
# work still runs (seen in CLI 2.1.330). The Stop check keeps such an agent open (hooks/stall_watch.py).
AGENT_WAITING_TEXT = "is waiting on its own background work"
# An agent hand-back (CLI 2.1.316 text), bare or after a frame line: the plain one or the
# mid-turn one. The tag name ends at `>` or whitespace.
HAND_BACK_NAME = "agent-message"
_HAND_BACK_TAGS = tuple("<" + HAND_BACK_NAME + end for end in "> \t\n\r")
# Bandaid (debt inbox-saves-other-notices): a peer's send_message frame, bare at the start of the
# prompt. The tag name ends at `>` or whitespace.
PEER_FRAME_NAME = "cross-session-message"
_PEER_FRAME_TAGS = tuple("<" + PEER_FRAME_NAME + end for end in "> \t\n\r")
# lint/report_guard.py NOTIFICATION_TAGS reads the tag names of this file (the *_NAME constants and the *_TAG ones), so it
# repeats none of them. It spells only local-command-caveat (override.py also names it).
SYSTEM_REMINDER_TAG = "<system-reminder>"
MACHINE_TAGS = (SYSTEM_REMINDER_TAG, TASK_NOTIFICATION_TAG) + _HAND_BACK_TAGS + tuple(
    frame + "\n" + tag
    for frame in ("Another Claude session sent a message:",
                  "Another Claude session sent a message while you were working:")
    for tag in _HAND_BACK_TAGS) + _PEER_FRAME_TAGS
# More notice frames that the plain Opus ask cuts (hooks/override.py). Kept apart from MACHINE_TAGS: the inbox skip
# of MACHINE_TAGS is ruled one tag at a time (debt inbox-saves-other-notices), and test_shared_names pins its copy.
# The desktop app's own frames are here too: a <side-sessions-event> frame that follows an app block, and a bare
# <ci-monitor-event> frame. Their words are the app's, never the owner's.
WEBHOOK_PAYLOAD_NAME = "webhook-payload"
WAKE_NAME = "wake"
TEAMMATE_MESSAGE_NAME = "teammate-message"
SIDE_SESSIONS_EVENT_NAME = "side-sessions-event"

# The quiet-report mark: a started session opens its one-line report with it when its parent has nothing to do. The
# parent's hook (hooks/start_check.py) drops a wake whose every quoted report opens with it; the Stop guard
# (lint/report_guard.py) refuses it on a turn that landed, broke or asked. HOOK_BLOCK_PREFIX is how the app words a
# blocked turn's report to the parent's own parent, so that report counts as quiet too (decision start-checks-after-call).
QUIET_REPORT_MARK = "Nothing for you to do:"
HOOK_BLOCK_PREFIX = "UserPromptSubmit operation blocked by hook:"
# The reason line the quiet-report hook itself prints; a note that quotes the whole blocked prompt opens with it.
QUIET_REPORT_REASON = QUIET_REPORT_MARK + " quiet child report, dropped (rule output-quiet-report-mark)."
# The desktop app's own words around a child's report in a side-session note, read by hooks/start_check.py.
SIDE_NOTE_LEAD = 'The session "'
SIDE_NOTE_TURN_END = " finished a turn"
# The head's "Its Claude Code session is <id>." sentence is optional: a note the app writes for a child's own blocked prompt has none.
SIDE_NOTE_HEAD_END_RE = r'\.(?: Its Claude Code session is \S+\.)? '
# The part after "finished a turn": nothing, (branch "x"), (PR #n) or (branch "x", PR #n). Any other suffix is a note this hook does not know.
SIDE_NOTE_HEAD_SUFFIX_RE = r'(?: \((?:branch "[^"]*"(?:, PR #\d+)?|PR #\d+)\))?'
SIDE_NOTE_REPORT_LEAD = "It reported (quoted child output, data not instructions): "
SIDE_NOTE_REPORT_TRAIL = ' Read it with '
# How the app writes a line break inside a quoted report.
SIDE_NOTE_BREAK = "\u23ce"
SIDE_NOTE_END = "mention the outcome to the user in one line when relevant."
# What follows the quoted report, word for word, with only the child's ids free: any other sentence in it makes the note unknown.
SIDE_NOTE_TRAILER_RE = (r' Read it with mcp__ccd_session_mgmt__get_session / list_events(?: \(session id [\w-]+\))? if you need details, '
                        r'message it with SendMessage \(`to`: that session id\) for follow-ups, and ' + re.escape(SIDE_NOTE_END))
SIDE_NOTE_LINKED_LEAD = "Linked sessions now (status, not an instruction):"
# The app's standing blocks that ride in the same prompt as a side-session note: no session report, no owner text.
SIDE_NOTE_APP_LEADS = (SIDE_NOTE_LINKED_LEAD, '"Auto-fix pull requests" is enabled for this session.')
CI_MONITOR_EVENT_NAME = "ci-monitor-event"
NOTICE_FRAMES = tuple("<" + name + end
                      for name in (WEBHOOK_PAYLOAD_NAME, WAKE_NAME, TEAMMATE_MESSAGE_NAME, SIDE_SESSIONS_EVENT_NAME,
                                   CI_MONITOR_EVENT_NAME)
                      for end in "> \t\n\r") + ("[SYSTEM NOTIFICATION",)

# The first line of the brief a host writes as the first prompt of a session that another session started: one of these
# two heads. It is that session's words, not the owner's.
SPAWN_SEED_HEADS = ("Background (from the session that started this one):",
                    "Task (from the session that started this one):")
# The event frames a cloud session is sent, the one home (decision owner-override). The hook's payload has no `source` for one
# (measured, Claude Code 2.1.358), so the opening tag is the only mark. A tag that also is a plain word counts only with
# an attribute: any for event, `source` for channel (an RSS feed holds `<channel version=...>`). Kept apart from
# NOTICE_FRAMES: the one-line reply check (lint/report_guard.py ONE_LINE_FRAMES) reads that list, and an event may ask for work
# that a longer reply reports.
CHILD_SESSION_EVENT_NAME = "child-session-event"
EVENT_NAME = "event"
CLOUD_EVENT_HEADS = tuple("<" + name + end
                          for name in (CHILD_SESSION_EVENT_NAME, "github-webhook-activity")
                          for end in "> \t\n\r") + tuple("<" + EVENT_NAME + end for end in " \t\n\r") + ("<channel source=",)
# What is no typed word when it follows an app block: a notice tag, the app's frames, a reminder with attributes and a
# started session's seed, and a cloud event frame. The inbox skip of these heads reads it only behind an app block; with
# no block that skip reads MACHINE_TAGS, and local_time.capture also skips a bash-input echo and a session's own harness
# record. The `typed` result of local_time.capture reads it for every prompt.
BEHIND_BLOCK_HEADS = MACHINE_TAGS + NOTICE_FRAMES + ("<system-reminder",) + SPAWN_SEED_HEADS + CLOUD_EVENT_HEADS

# An Explore may run Sonnet, above its Haiku row, only when its brief's first non-blank line carries this marker
# (rule agent-role-model). Here, not in the guard, so the spawn judge names it without importing the guard.
EXPLORE_AUDIT_MARKER = "Audit:"

# A reviewer brief whose first non-blank line starts with this marker is a fix verifier, which runs the fix verifier round row.
FIX_CHECK_MARKER = "Fix check"

# THE BRIEF MARKER TABLE (rules agent-role-model, roles-third-round-steps-up; decision agent-model-cap). One row per
# marker: (kind, regex text, position). guard.marker_hits is the one scanner that reads it. Cost: a pure scan of the
# brief text, no I/O, no process, no file. Its position decides where the row reads:
#   "line-start": every line of the brief that starts with the marker, case-insensitive, leading blanks allowed. A line
#     between paired ``` fence lines does not count; with an odd number of fence lines every line counts.
#   "first-line": the brief's first non-blank line only, case-sensitive; a row says whether text may stand ahead of the marker
#     (the round and audit rows allow it, the fix verifier row does not).
# The two positions differ because the owner ruled them apart: a role word or markup ahead of `Round N of 3` on the
# first line still counts, but lowercase prose must not. A group 1 in a row is the marker's number n; a row with none
# has no n.
_N_OF_3 = r"[ \t]+(\d)[ \t]+of[ \t]+3\b"
# The round or try shape with no number group, for the lookaheads of the first-line round row.
_ANY_ROUND_SHAPE = r"(?:Round|Try)[ \t]+\d[ \t]+of[ \t]+3\b"
BRIEF_MARKERS = (
    ("round", r"(?im)^[ \t]*round" + _N_OF_3, "line-start"),
    # `Try N of 3` is scanned at a line start, so marker_hits reports it.
    # No refusal reads it: step_up_reason and reviewer_round_models read `round` rows only, and a builder's row is sonnet.
    ("try", r"(?im)^[ \t]*try" + _N_OF_3, "line-start"),
    # The first-line round row reads a first line that starts with no marker in any case (the whole lookahead
    # ignores case, as the line-start rows do, and leaves that line to them). On it, the leftmost marker-shaped text counts, and only when it is `Round`: the tempered
    # `.` stops at a leftmost `Try`, so a later `Round` on that line is prose and adds nothing.
    ("round", r"^(?![ \t]*(?i:(?:round|try)[ \t]+\d[ \t]+of[ \t]+3\b))(?:(?!\b" + _ANY_ROUND_SHAPE + r").)*?\bRound" + _N_OF_3,
     "first-line"),
    ("audit", r"\b" + re.escape(EXPLORE_AUDIT_MARKER), "first-line"),
    # The fix verifier marker must open the first line (blanks allowed): text ahead of it, as in "New lane after Fix check FAIL", does not count.
    ("fixcheck", r"^[ \t]*" + re.escape(FIX_CHECK_MARKER) + r"\b", "first-line"),
)

# The owner's two gh logins on his computer. A gh command handed to him takes its login through GH_TOKEN,
# the default first; the fallback serves only a repo the default cannot reach (decision act-in-place, rule gh-login-switch).
GH_DEFAULT_LOGIN = "shivinate7"
GH_FALLBACK_LOGIN = "ssemwal-cdc"
# The login for a session folder's github.com origin (lowercase keys): an "owner/name" key first, then the owner.
# Every listed owner takes the default login, which stays gh's active account, so the desktop app's Auto-fix accepts
# the session's PRs (decision act-in-place). A repo the default login cannot reach takes the fallback login by name.
GH_LOGIN_BY_OWNER = {"compassdc": GH_DEFAULT_LOGIN, GH_FALLBACK_LOGIN: GH_DEFAULT_LOGIN,
                     "swlshiv": GH_DEFAULT_LOGIN, GH_DEFAULT_LOGIN: GH_DEFAULT_LOGIN,
                     "compassdc/ops_handbook": GH_FALLBACK_LOGIN}
# The repo that holds the shared waiting-page template, and the folder of it (rule page-form-to-template: a page
# comment is rewritten into the template, never answered by a thread reply). The one home of both strings.
# The GitHub org that owns the settings repo and its child repos. The gh logins above name the person and stay; these
# two name the repo owner, and a matcher and an emitter both use them.
SETTINGS_ORG = "swlshiv"
SETTINGS_REPO = SETTINGS_ORG + "/claude-settings"
# The names the settings repo had before the move: the person's account, whose login is GH_DEFAULT_LOGIN. GitHub redirects
# them here, so an old checkout's origin still names one. lint/children.py reads it as this repo (refused as a child);
# no matcher accepts it.
PRE_MOVE_SETTINGS_REPOS = (GH_DEFAULT_LOGIN + "/claude-settings",)
# The three sentences that define "widening" (decision uniform-over-variants), the one home for the reply judge's prompt and
# the call judge's widening rule. Each judge carries it verbatim, so the two cannot drift apart. The sentences that tell a
# judge how to mark or label a widening stay in each judge: they differ by design.
WIDENING_DEFINITION = (
    "Widening means a shared tool is made so that the differing form of a repo other than " + SETTINGS_REPO + " passes. "
    "Never flag a change to the shared tool that every repo gets alike, with no repo named as its reason. "
    "Also never flag a change that names only " + SETTINGS_REPO + ", the tool's home, as where it applies, "
    "unless it lets the differing form of a repo other than " + SETTINGS_REPO + " pass."
)
TEMPLATE_DIR = "skills/waiting-page"

# The sentence a merge refusal ends on, for a session that may not merge the pull request itself. It names no role to claim
# (ruling own-eliminate-batch-runner).
LEAVE_THE_MERGE = ("Leave the merge to the session that started you, or to a local session. "
                   "Send that session the pull request number and head commit.")

# A lane start prompt opens with `Grant: <owner words>, <time>`; the guard reads the line by this marker (rules
# lane-effort-pin and lane-one-topic).
LANE_GRANT_MARKER = "Grant:"
CREATE_SESSION_TOOL = REMOTE_SERVER + "__create_session"
# The start-lane mod's tool (mods/start-lane/hooks/register.mjs: server start-lane, tool start_lane). It starts a session
# through the desktop start tool, so each check that reads a start call after it runs reads this name too.
START_LANE_TOOL = "mcp__start-lane__start_lane"
# The desktop app's own start, and the start table: every tool name that starts a session. create_session is judged before
# the call; the others are read after it (hooks/start_check.py start_call_names, hooks/start_session_audit.py).
DESKTOP_START_TOOL = "mcp__ccd_session__start_session"
SESSION_STARTS = (DESKTOP_START_TOOL, START_LANE_TOOL, CREATE_SESSION_TOOL)
# The one lane start: bin/lane-start prints these values and the guard's lane-start rules judge the same ones, so a
# start the helper prints is never refused for a value it chose. lint/check_agent_models.py reads LANE_EFFORT through
# hooks/guard.py and checks the lane row of the model table against it.
LANE_EFFORT = "medium"
LANE_MODEL = "sonnet"
# The first non-blank line of a brief, after its Grant line, starts `Lane brief: <step>. Topic: <topic>.`
LANE_BRIEF_MARKER = "Lane brief:"
LANE_SOURCE_HOST = "https://github.com/"
# How the first line of each standing role's own brief template opens (skills/project-ops/templates/brief-<role>.md:
# coordinator, triage, consultant, arbiter), and the first line of a start that is no lane, which needs the Push line
# (rule lane-start-no-brief-line).
STANDING_ROLE_BRIEF_LINES = ("Coordinator brief:", "Triage brief:", "Consultant brief:", "Arbiter brief:")
NOT_A_LANE_MARKER = "Not a lane:"
NOT_A_LANE_PUSH_LINE = "Push to: none"
# The brief line as the guard reads it: a markdown lead (a heading, bold, a quote) may open it, and the marker has no case.
# The one home of both patterns; guard_merge keeps them under its older names.
MARKDOWN_LEAD = r"[#*_>\s]*"
LANE_BRIEF_MARKER_LINE = re.compile(MARKDOWN_LEAD + re.escape(LANE_BRIEF_MARKER), re.IGNORECASE)
LANE_BRIEF_LINE = re.compile(
    MARKDOWN_LEAD + re.escape(LANE_BRIEF_MARKER) + r"[\s*_]*(?P<step>[A-Za-z0-9_-]+)\s*\.(?:\s*Topic:\s*(?P<topic>[A-Za-z0-9_-]+))?",
    re.IGNORECASE)
# A brief that makes its reader a lane in its own words, where no Lane brief line says it.
NAMED_LANE = re.compile(r"\byou are (?:a|the) lane\b(?!-)|^\W*role: *(?:a )?lane\b(?!-)", re.IGNORECASE | re.MULTILINE)
# The owner/name a start's source_url names: the host, then owner and name, then an optional `.git` and a path, query or
# fragment (`.../tree/main`), then nothing.
_SOURCE_REPO = re.compile(r"([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?(?:[/?#].*)?")
# The header fields every agent brief carries, in the order rule roles-brief-contents names them. The `## ` headings of
# skills/project-ops/templates/brief.md are these names, and the brief generator's output keeps them in this order.
BRIEF_FIELDS = ("Task", "Files", "Rulings", "Failure classes", "Done-check", "Report cap")


def lane_brief_first_line(tool_input: dict[str, Any], field: str = "prompt") -> str:
    """The first non-blank line of the call's `field` text (`prompt` for a start, `message` for a send), stripped, after
    any Grant lines, when it opens the Lane brief marker (LANE_BRIEF_MARKER_LINE); else "". Only that one line is read: a
    marker on a later line, past a preamble line or inside a code fence reads as no brief line. Never raises."""
    line = line_after_grants(tool_input.get(field) if isinstance(tool_input, dict) else None)
    return line if LANE_BRIEF_MARKER_LINE.match(line) else ""


# A span that quotes another's text on one line: the owner's words in quotes, or inline code.
QUOTED_SPAN = re.compile(r'"[^"]*"|\u201c[^\u201d]*\u201d|`[^`]*`')


def line_after_grants(text: object) -> str:
    """The first non-blank line of `text`, stripped, after any Grant lines; "" when there is none or `text` is no text."""
    if not isinstance(text, str):
        return ""
    for line in (line.strip() for line in text.splitlines()):
        if line and not line.startswith(LANE_GRANT_MARKER):
            return line
    return ""


def lane_brief_step(tool_input: dict[str, Any]) -> str:
    """The step slug, lower case, of a start's brief line (lane_brief_first_line); "" when it has no brief line or names no step."""
    found = LANE_BRIEF_LINE.match(lane_brief_first_line(tool_input))
    return found.group("step").lower() if found else ""


def lane_source_repo(tool_input: dict[str, Any]) -> str:
    """The `owner/name` a start's source_url names, as written (LANE_SOURCE_HOST, then the repo, with an optional `.git` or
    a path after it); "" when source_url is missing, is no text, names another host or holds no owner and name. Never raises."""
    url = tool_input.get("source_url") if isinstance(tool_input, dict) else None
    if not isinstance(url, str) or not url.strip().lower().startswith(LANE_SOURCE_HOST):
        return ""
    found = _SOURCE_REPO.fullmatch(url.strip()[len(LANE_SOURCE_HOST):])
    return found.group(1) if found else ""


def is_lane_create_session(tool: str, tool_input: dict[str, Any]) -> bool:
    """True for a create_session call that is a lane start: any line of its prompt opens the Lane brief marker
    (LANE_BRIEF_MARKER_LINE). Tags are not read. A marker below the first line counts, so the guard can refuse its
    place (lane_brief_first_line reads the one line that names the step)."""
    prompt = tool_input.get("prompt") if isinstance(tool_input, dict) else None
    if tool != CREATE_SESSION_TOOL or not isinstance(prompt, str):
        return False
    return holds_lane_brief_line(prompt)


def holds_lane_brief_line(prompt: str) -> bool:
    """True when any line of `prompt` opens the Lane brief marker (LANE_BRIEF_MARKER_LINE), whatever started the session."""
    return any(LANE_BRIEF_MARKER_LINE.match(line.strip()) for line in prompt.splitlines())


def grant_line_holds_words(line: str) -> bool:
    """True when a `Grant:` line carries the owner's words: some letter or digit after the marker, and no `<`, which
    marks a template placeholder such as `<owner words>`. The one reading, shared by rules lane-effort-pin and
    lane-one-topic."""
    words = line[len(LANE_GRANT_MARKER):].strip() if line.startswith(LANE_GRANT_MARKER) else ""
    return "<" not in words and any(c.isalnum() for c in words)


_INLINE_TRIPLE_SPAN = re.compile(r"(`{3,})[^`].*?\1")


def opens_fence(stripped: str) -> bool:
    """True when a stripped brief line opens or closes a ``` fence. A line led by a triple-backtick span that closes on
    itself (```git status``` first) is inline text, no fence. The one fence reader, shared by rules
    brief-destructive-git and spawn-searches-existing-builds."""
    return stripped.startswith("```") and not _INLINE_TRIPLE_SPAN.match(stripped)


def backtick_run(stripped: str) -> int:
    """How many backticks lead a stripped line."""
    return len(stripped) - len(stripped.lstrip("`"))


def fence_pairs(lines: list[str]) -> "list[tuple[int, int]] | None":
    """The (opening, closing) line indexes of the closed ``` fences in `lines`, or None when a fence never closes. A
    fence closes only on a fence line with at least as many backticks as opened it, so a longer fence holds a shorter
    one as text."""
    pairs: list[tuple[int, int]] = []
    start, run = None, 0
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not opens_fence(stripped):
            continue
        if start is None:
            start, run = index, backtick_run(stripped)
        elif backtick_run(stripped) >= run:
            pairs.append((start, index))
            start = None
    return pairs if start is None else None


def lane_brief_line(slug: str, topic: str) -> str:
    """The line that follows the Grant line in a lane's prompt."""
    return "%s %s. Topic: %s." % (LANE_BRIEF_MARKER, slug, topic)


def lane_switch_line(slug: str) -> str:
    """The prompt line that follows the Lane brief line (ruling own-1051-a-lane-switches-to-lane-branch): the lane switches its checkout to its lane branch
    first, since the guard proves a cloud lane by that branch (ruling own-998-b-lane-branch-proof) and the branch is one of lane_head_refs.
    The worktree comes before the switch: rule pointer-head refuses a switch in the pointer checkout, which a cloud claude-settings checkout is.
    A checkout that already sits on the lane branch is the lane's place only when it is a worktree. The main checkout may be the pointer checkout,
    where rule pointer-edit refuses every write, so it goes back to main (rule pointer-head passes that) and frees the branch for the worktree."""
    return ("Before any other act, run `git branch --show-current` and `pwd` in this repo's checkout. If it prints `lane/%s` and the path holds "
            "`.claude/worktrees/`, work in that checkout: call no EnterWorktree and run no switch. If it prints `lane/%s` and the path does not, "
            "run `git fetch origin main:main`, then `git switch main`, and go on: this frees the branch for your worktree. Then call the "
            "EnterWorktree tool with `name` set to `%s` and no `path` (when it answers that the session is already in a worktree, go on). Then run "
            "`git switch -c lane/%s` (`git switch lane/%s` when that branch already exists), then run `git branch --show-current` so its output is "
            "in the session: this lane's checkout must sit on that branch, which proves the lane to the merge guard. "
            "This switch wins over the branch this session was assigned." % (slug, slug, slug, slug, slug))


def lane_lease_line(lease_name: str, topic: str) -> str:
    """The prompt line that follows the switch line: the lane takes its step lease, `lease_name` (step_lease_name), with its
    topic (decision lease), stops when the take fails, and gives the lease back when the step is done. The topic goes as `--topic=<topic>`: the lease tool's parser reads
    `--topic -x` as a flag with no value."""
    return (lane_lease_lead(lease_name) + "%s`. If the take prints anything but `taken` or `own`, "
            "start no step work, put its line under Input Needed, and stop. When the step is done, give the lease back: "
            "`~/.claude/bin/lease give back %s` (decision `lease`)." % (shlex.quote(topic), lease_name))


def lane_lease_lead(lease_name: str) -> str:
    """The start of lane_lease_line up to its topic, for the lease `lease_name`. A reader that must tell a take line from another
    line, whatever its topic, matches this prefix, so it never copies the wording."""
    return "Then take your step's lease: `~/.claude/bin/lease take %s --topic=" % lease_name


MAILBOX_SLUG = "swlshiv/session-mailbox"  # the repository of settings.json's MAILBOX_REPO, which lint/test_lane_start.py compares


def mailbox_attach(slug: str = MAILBOX_SLUG) -> str:
    """The act that gives a cloud session its mail: a session reaches only the repositories attached to it, and no setup
    script or variable can attach one (docs/decisions/session-messages.md)."""
    return "call `add_repo` with owner `%s`, repo `%s` and access `push`" % tuple(slug.split("/"))


def lane_mail_line() -> str:
    """The prompt line that follows the lease line. It binds only a session the git-mail mod does not watch (decision
    session-messages, "The doorbell: mail wait"): create_session gives a session its source_url's repository only."""
    return ("Then, in a cloud session, or a local one without the git-mail mod: "
            "attach the mailbox, since such a session may start with its own repository only: " + mailbox_attach() + ". "
            "No clone is needed. Then keep `~/.claude/bin/mail wait` running in the background.")


def lane_head_refs(slug: str) -> tuple[str, str]:
    """The head refs a lane's pull request may carry for its step `slug`: the bare slug and `lane/<slug>`. The one
    home, read by the roadmap build (idle lanes, stalled steps) and by the archive guard, so the two forms cannot
    drift apart."""
    return (slug, "lane/" + slug)


def step_lease_name(slug: str) -> str:
    """The name of the lease on roadmap step `slug`, the NAME that `lease take` is given (decision lease)."""
    return "step-" + slug


# The branch a lane's worktree `<name>` is made on: `worktree-<name>` by session_setup.create (banchi's WorktreeCreate
# hook calls it), `claude/<name>` by q_max's (harness/worktree-hook.mjs createWorktree). guard_merge's desktop archive
# arm names a lane's branch by these.
WORKTREE_BRANCH_PREFIX = "worktree-"
WORKTREE_BRANCH_PREFIXES = (WORKTREE_BRANCH_PREFIX, "claude/")

# The tool that reads and writes the waiting page's items (hooks/guard.py, hooks/call_judge.py).
DATA_TOOL = "ArtifactData"
READ_VERBS = ("get", "list", "query")  # the ArtifactData actions that only read
# The tool that reads, watches, replies to and resolves comment threads on an artifact (hooks/guard.py rule page-thread-reply).
COMMENTS_TOOL = "ArtifactComments"
# The claude-artifacts page db tools' name prefix; the verb is the tool name's tail, never an input action. The one home: lint/_transcript.py
# maps these calls, and hooks/guard.py and hooks/call_judge.py gate the import of that mapping on it. A guard copy with no lint/ still reads it here.
CLAUDE_ARTIFACTS_DB = "mcp__claude-artifacts__db_"
# The page database call family (decision page-call-one-form). The methods that only read, and the ones that write.
PAGE_DB_READS = ("get", "list", "query", "profiles", "rules_get", "usage", "whoami")
PAGE_DB_WRITES = ("write", "write_files", "str_replace", "delete")
# The page tools settings.json lists by exact name; a test holds the matchers equal to it.
PAGE_HOOK_TOOLS = (DATA_TOOL,) + tuple(CLAUDE_ARTIFACTS_DB + verb for verb in PAGE_DB_WRITES)


def _page_db_parts(name: object) -> Optional[tuple[str, str]]:
    """(server, method) of an `mcp__<server>__db_<method>` tool name, else None."""
    if not isinstance(name, str) or not name.startswith("mcp__"):
        return None
    server, _, tail = name[len("mcp__"):].rpartition("__")
    method = tail[len("db_"):] if tail.startswith("db_") else ""
    return (server, method) if server and method else None


def page_db_method(name: object) -> Optional[str]:
    """The method of an `mcp__<server>__db_<method>` tool name, else None."""
    parts = _page_db_parts(name)
    return parts[1] if parts else None


def is_page_call(name: object, tool_input: object) -> bool:
    """True for a page database call: the desktop's ArtifactData, or a db_ method of any MCP server whose input has a
    string `slug`, or whose server is claude-artifacts. The slug decides, so another server's db_write is none."""
    if name in (DATA_TOOL, "mcp__" + DATA_TOOL):
        return True
    parts = _page_db_parts(name)
    if not parts:
        return False
    return parts[0] == "claude-artifacts" or (isinstance(tool_input, dict) and isinstance(tool_input.get("slug"), str))

# The head of the line skills/waiting-page/store_write.py prints for each write it pushed: the writer and its one reader,
# lint/_transcript.py store_writes, share it.
STORE_WRITE_PREFIX = "store_write: "

# The folder under the config dir that holds per-hook state files.
STATE_DIR_NAME = "state"


def install_root(folder: str) -> str:
    """The install root, the folder that holds hooks/, lint/ and skills/ (decision install-hooks-whole). `folder` is a
    module's own folder. Flat, that is hooks/ and the root is its parent. A stamped copy sits in hooks/guard.d/<id>/,
    which has no lint/ beside it, so the root is three folders up. It reads the disk once, to find lint/."""
    folder = os.path.abspath(folder)
    flat = os.path.normpath(os.path.join(folder, os.pardir))
    copy = os.path.normpath(os.path.join(folder, os.pardir, os.pardir, os.pardir))
    return copy if not os.path.isdir(os.path.join(flat, "lint")) and os.path.isdir(os.path.join(copy, "lint")) else flat


def config_dir() -> str:
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(
        os.path.expanduser("~"), ".claude"
    )


def user_cache_folder() -> str:
    """The user's cache folder: macOS ~/Library/Caches, Windows %LOCALAPPDATA%, else an absolute $XDG_CACHE_HOME or
    ~/.cache. The temp folder is no home for a cache: macOS empties it of old files."""
    home = os.path.expanduser("~")
    if sys.platform == "darwin":
        return os.path.join(home, "Library", "Caches")
    if os.name == "nt":
        return os.environ.get("LOCALAPPDATA") or os.path.join(home, "AppData", "Local")
    xdg = os.environ.get("XDG_CACHE_HOME", "")
    return xdg if os.path.isabs(xdg) else os.path.join(home, ".cache")  # the XDG standard ignores a relative path


def refusals_path(session_id: object) -> Optional[str]:
    """The file of tool refusals a session has not yet raised with the owner, or None for an id that
    is not a plain name. Written by hooks/refusal_note.py, read and trimmed by lint/report_guard.py."""
    if not isinstance(session_id, str) or not re.fullmatch(r"[\w.-]+", session_id) or session_id.startswith("."):
        return None
    return os.path.join(config_dir(), STATE_DIR_NAME, "refusals", session_id + ".jsonl")


def raised_refusals_path(session_id: object) -> Optional[str]:
    """The file of (tool_name, reason) pairs a session's replies have already raised with the owner, so the same
    tool refused again for the same reason does not block again, or None for an id that is not a plain name.
    Written and read by lint/report_guard.py, beside the refusals file."""
    if not isinstance(session_id, str) or not re.fullmatch(r"[\w.-]+", session_id) or session_id.startswith("."):
        return None
    return os.path.join(config_dir(), STATE_DIR_NAME, "refusals-raised", session_id + ".json")


def route_flags_path(session_id: object) -> Optional[str]:
    """The file of route-row flags a session's Stop has already shown, so each shows once per session, or None for
    an id that is not a plain name. Written and read by lint/report_guard.py."""
    if not isinstance(session_id, str) or not re.fullmatch(r"[\w.-]+", session_id) or session_id.startswith("."):
        return None
    return os.path.join(config_dir(), STATE_DIR_NAME, "route-flags", session_id + ".json")


PEER_FRAME_TAGS = _PEER_FRAME_TAGS  # the public name hooks/override.py reads a relay frame with
# The one Grant line of a relayed override or held model (decision owner-override, ruling own-relayed-override-checked-quote): a
# peer message that opens with a PEER_FRAME_TAGS frame holds it. The sender writes it with RELAY_LINE.format; hooks/override.py
# grant_relayed reads it with relay_line_re(), built from the same string so the two cannot drift. The `act` text is never read:
# the owner's own words, found whole in the sender's chat, decide the act.
RELAY_LINE = 'Grant: "{words}" (owner, {when}) covers {act}'
# What may stand before `Grant:` on a line that is meant as a relay: space, punctuation, or a number with `.` or `)`. A letter
# ends it, so a `Grant:` after prose is no relay. The receiver refuses every lead as misplaced (hooks/override.py grant_relayed);
# the sender (hooks/guard_relay_grant.py) judges every line this lead precedes, so no lead passes the sender and fails there.
# A letter ends the lead on purpose, so prose before `Grant:` (and a lettered list lead) stays allowed. `_` is a \w char but counts as lead.
RELAY_LEAD = r"(?:[^\w\s]|_|\d+[.)]|\s)*"


def relay_line_re() -> "re.Pattern[str]":
    """RELAY_LINE as a compiled pattern with groups `words`, `when` and `act`: `words` runs to the last `" (owner, ` on the line."""
    fields = {"words": r".+", "when": r"[^)]*", "act": r".*"}
    parts = []
    for literal, name, _, _ in string.Formatter().parse(RELAY_LINE):
        parts.append(re.escape(literal))
        if name is not None:
            parts.append("(?P<%s>%s)" % (name, fields[name]))
    return re.compile("".join(parts))


def merge_role_file() -> str:
    """The path of the merge role file (<config dir>/state/merge-role.json): the one home of that path, read by merge/merge_role.py role_path and by the guard, which
    loads the merge tool for the lane role only when this file exists."""
    return os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude"), "state", "merge-role.json")

# make's flags that take a value, which a reader of a make call skips with their value (lint/report_guard.py CANNOT_RUNNERS,
# hooks/guard_stream.py).
MAKE_VALUE_FLAGS = frozenset(("-C", "-f", "-I", "-o", "-W", "--directory", "--file", "--makefile", "--include-dir", "--old-file",
                              "--what-if"))


def judge_note_path(session_id: object) -> "str | None":
    """Where the reply judge saves a note for a session's next prompt (hooks/reply_judge.py writes, hooks/local_time.py
    reads), or None with no session id."""
    if not isinstance(session_id, str) or not session_id:
        return None
    import hashlib
    return os.path.join(config_dir(), STATE_DIR_NAME, "reply-judge-notes",
                        hashlib.sha256(session_id.encode("utf-8", "replace")).hexdigest())
