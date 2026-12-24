"""The guard's merge family: a merge made outside the merge tool, and the git and gh call readers.

guard.py is the only entry point, and it runs these checks in its fixed order.
Other files reach these names through `guard`.
"""
import contextlib
import fnmatch
import importlib
import io
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

from guard_core import (
    COMPLY_TAIL, SHELL_TOOLS, WRITE_TOOLS, _absolute, ASSIGNMENT, GIT_WRITES, _git, _git_subcommand_index, _segment_git_c_target, subcommand_call, redirect_width, basename, cap_safe, command_root, GIT_WORK_TREE_RE,
    REPLAY_MARKS, dir_before_segment, heredoc_heads, inline_script, inner_commands, own_heredoc_bodies, resolve_command, resolve_default_base, segment_tokens, split_segments,
    dirs_before_segments, is_cloud, lint_dir, segment_with_vars, shell_abs, strip_heredoc_bodies, strip_redirections, walk_quotes,
)
import cut_list  # the one home of a cut list's total line
import guard_core  # attribute call keeps `refuse` readable by rule_audit; a nested `refuse` below keeps its own name
import git_reads  # the one home of the git reads a guard makes
from git_reads import github_repo, origin_slug  # the one home of a checkout's GitHub repo; guard_core imports git_reads at the top, so this adds no load
import lease  # hooks/lease.py: the one home of a lease and its hat names
import own_session  # the one home of the own get_session read, small so report_guard imports it too
from required_check import REQUIRED_CHECK  # the one home of the rollup job's name
from shared_names import opens_fence, BUILD_TAG, CREATE_SESSION_TOOL, DATA_TOOL, LANE_BRIEF_MARKER, LANE_GRANT_MARKER, LANE_TAG, REPO_TAG, SETTINGS_REPO, LEAVE_THE_MERGE, STEP_TAG, TASK_NOTIFICATION_TAG, TOPIC_TAG, grant_line_holds_words, is_lane_create_session, lane_head_refs, lane_tags, repo_tag_names, LANE_BRIEF_LINE, LANE_BRIEF_MARKER_LINE, MARKDOWN_LEAD, lane_brief_first_line, lane_brief_step, lane_source_repo, merge_role_file, step_lease_name  # the one home of the lane tags and head refs, shared with the roadmap build
from guard_pointer import (
    pointer_checkout,
)
from guard_push_delete import (
    ARCHIVE_COPY_SUFFIX, ARCHIVE_PREFIX, DEFAULT_BRANCH_FALLBACK, push_calls, push_destinations, push_is_plain, push_refspecs,
    push_target,
)


# ------------------------------------------------------------------ three git acts
#
# Each clause below judges the ACT a segment performs, read off its command word (decisions/
# predicate-is-the-act.md), never a substring of the text. `echo git commit`, a `git log`, a
# quoted message and a heredoc body name an act and perform none.
#
# 1. merge-checks: a merge made outside the merge tool is
#    refused while the head has a check or a workflow run pending or red, or when that read could not run.
#    The merge tool (merge/merge.py) runs its own `gh pr merge` as a subprocess, so no hook
#    sees it; it has already read the head green. The read below is the tool's own `Host.head_read`, one home.
# 2. cite-by-id (CLAUDE.md `git-cite-by-id`): a commit message or PR body that cites a record by
#    its path is refused. The id is the record's file name without folder or `.md`, the slug
#    lint/check_record_slugs.py measures, or the number the stamp claims at merge.

def git_call_of(segment: str):
    """Return (subcommand, args) when the segment's COMMAND WORD is git, else None.

    Args come from shlex, so a quoted message stays one token. A shell redirection is no argument:
    `strip_redirections` cuts the unquoted ones. A segment shlex cannot parse judges nothing: the
    same fail-open stance as `segment_tokens`.
    """
    tokens = segment_tokens(strip_redirections(segment))
    if not tokens:
        return None
    index = resolve_command(tokens)
    if index is None or basename(tokens[index]) not in ("git", "git.exe"):
        return None
    cursor = _git_subcommand_index(tokens, index)
    if cursor >= len(tokens):
        return None
    return subcommand_call(tokens[cursor], tokens[cursor + 1:])


def _gh_root_repo_flag(tokens, index):
    """Return how many tokens the gh root repo flag at `index` takes (0 when it is none):
    `-R o/r` and `--repo o/r` take two, `--repo=o/r` and `-Ro/r` take one."""
    token = tokens[index]
    if token in ("-R", "--repo"):
        return 2
    if token.startswith("--repo=") or (token.startswith("-R") and not token.startswith("--")):
        return 1
    return 0


def gh_root_repo_value(tokens, index, taken):
    """The repo a gh root repo flag at `index` names, given the `taken` count of _gh_root_repo_flag: the next token for
    `-R o/r` and `--repo o/r` ("" when none follows), else the text after `--repo=` or `-R`."""
    token = tokens[index]
    if taken == 2:
        return tokens[index + 1] if index + 1 < len(tokens) else ""
    return token.split("=", 1)[1] if token.startswith("--repo=") else token[2:].removeprefix("=")


def gh_call_of(segment: str):
    """Return the tokens after `gh` when the segment's COMMAND WORD is gh, else None.

    A repo flag before the verb (`gh -R o/r pr merge`) is valid gh and hid the verb from every
    caller, which read the first two words. The same flag right after the group word
    (`gh pr -R o/r comment`) hid the subcommand the same way. The flag moves to the end: gh
    reads `-R` after the verb the same, and the callers that look for the repo (merge_call_of,
    ci_wake) already read it there.
    """
    tokens = segment_tokens(segment)
    if not tokens:
        return None
    if tokens[0].startswith("("):   # a subshell, as detached_launch_hit reads it
        tokens = [tokens[0].lstrip("(")] + tokens[1:]
        tokens[-1] = tokens[-1].rstrip(")")
        tokens = [t for t in tokens if t]
        if not tokens:
            return None
    index = resolve_command(tokens)
    if index is None or basename(tokens[index]) not in ("gh", "gh.exe"):
        return None
    rest, root, group = tokens[index + 1:], [], []
    for _ in (0, 1):   # before the group word, then right after it
        while rest and _gh_root_repo_flag(rest, 0):
            taken = _gh_root_repo_flag(rest, 0)
            root += rest[:taken]
            rest = rest[taken:]
        if group or not rest:
            break
        group, rest = rest[:1], rest[1:]
    return group + rest + root


# ---- a merge made outside the merge tool
# The two auto-merge tools arm the same merge: GitHub merges once the head's checks pass, so each is judged on the same head read.
# The desktop app's switch names its pull request by URL and carries `enabled`; turning it off merges nothing.
APP_AUTO_MERGE_TOOL = "mcp__ccd_pr__set_auto_merge"
MERGE_TOOLS = ("mcp__github__merge_pull_request", "mcp__github__enable_pr_auto_merge", APP_AUTO_MERGE_TOOL)
APP_PR_URL_RE = re.compile(r"^https?://(?:www\.)?github\.com/([^/\s]+)/([^/\s]+)/pull/(\d+)", re.I)


def merge_tool_merges(tool: str, tool_input: dict) -> bool:
    """False for the app's auto-merge switch turned off, which merges nothing. Any other value of `enabled`, or none, is judged."""
    return not (tool == APP_AUTO_MERGE_TOOL and tool_input.get("enabled") is False)


def merge_tool_target(tool: str, tool_input: dict):
    """The (number, repo) a MERGE_TOOLS call names, or None for the app's switch whose url names no github.com pull
    request. The caller refuses None: reading the checkout's own branch pull request instead could allow another one.
    A host tool call with no number gives ("", repo), which `merge_check` reads from the checkout."""
    if tool == APP_AUTO_MERGE_TOOL:
        url = tool_input.get("url")
        found = APP_PR_URL_RE.match(url.strip()) if isinstance(url, str) else None
        return (found.group(3), found.group(1) + "/" + found.group(2)) if found else None
    owner, name, number = (tool_input.get(k) for k in ("owner", "repo", "pullNumber"))
    repo = owner + "/" + name if isinstance(owner, str) and isinstance(name, str) else ""
    return "" if number is None else str(number), repo


MERGE_VALUE_FLAGS = {"-R", "--repo", "-b", "--body", "-F", "--body-file", "-t", "--subject",
                     "--match-head-commit", "-A", "--author-email"}
MERGE_TOOL_REL = os.path.join("merge", "merge.py")


def merge_call_of(segment: str):
    """Return (selector, repo) for a `gh pr merge` segment, else None.

    `selector` is the first positional word, '' for the current branch's pull request. `--auto` is
    judged like any merge: GitHub's auto-merge waits only on REQUIRED checks, and a base with none
    merges at once.
    """
    rest = gh_call_of(segment)
    if rest is None or rest[:2] != ["pr", "merge"]:
        return None
    selector, repo = "", ""
    args = rest[2:]
    if "-h" in args or "--help" in args:
        return None   # help merges nothing
    index = 0
    while index < len(args):
        arg = args[index]
        index += 1
        taken = _gh_root_repo_flag(args, index - 1)
        if taken == 2:
            repo = args[index] if index < len(args) else ""
            index += 1
        elif taken:   # `--repo=o/r`, `-Ro/r`; pflag drops the '=' of a shorthand (`-R=o/r`)
            repo = arg[len("--repo="):] if arg.startswith("--repo=") else arg[2:].removeprefix("=")
        elif arg in MERGE_VALUE_FLAGS:
            index += 1
        elif arg.startswith("-"):
            continue
        elif not selector:
            selector = arg
    return selector, repo


_MERGE_MODULE = []


def settings_roots():
    """The clones of claude-settings this guard may read a sibling file from: the one beside its
    own real path (the hooks are symlinks into the clone), then the one the global rules file
    points at."""
    roots = [os.path.dirname(os.path.dirname(os.path.realpath(__file__)))]
    pointer = pointer_checkout()
    if pointer:
        roots.append(pointer)
    return roots


def merge_module():
    """Load merge/merge.py, the merge tool, or return None. Looked up beside this file's real
    path first (the hooks are symlinks into the clone), then in the clone the global rules
    file points at. An unloadable tool is an unknown read, never a pass."""
    if _MERGE_MODULE:
        return _MERGE_MODULE[0]
    for root in settings_roots():
        path = os.path.join(root, MERGE_TOOL_REL)
        if not os.path.isfile(path):
            continue
        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location("merge_tool", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            getattr(module, "enter_hook", lambda: None)()  # a tool with no switch is a stand-in or an older copy
            _MERGE_MODULE.append(module)
            return module
        except (Exception, SystemExit):  # a tool that exits at import is unloadable too, never a pass
            continue
    return None


def has_workflows(where: str) -> bool:
    """True when the checkout at `where` holds a workflow file, or when that cannot be told: a
    head with nothing reported is then unsettled, never green."""
    try:
        folder = os.path.join(where, ".github", "workflows")
        return any(name.endswith((".yml", ".yaml")) for name in os.listdir(folder))
    except FileNotFoundError:
        return False
    except Exception:
        return True


def merge_check(selector, repo: str, where: str):
    """Return (verdict, detail) for the head of the named pull request: green, pending, red, or unknown. One read, no
    wait, run in `where` so `gh` names the repo the command names."""
    module = merge_module()
    if module is None:
        return "unknown", "the merge tool's check reader could not be loaded"
    where = os.path.normpath(where) if where else ""   # a `cd` target may carry either separator
    pinned = pinned_required(where)
    if isinstance(pinned, UnknownPin):
        return "unknown", pinned.reason()
    host = module.Host(required=pinned or "protection", repo=repo or None, cwd=where or None)
    # No ignore list: this head counts every check, so an ignored red check on it still refuses.
    return host.head_read(selector, nothing_is_green=not has_workflows(where))


MERGE_CHECK_REASON = (
    "Rule (Git): this head is not settled: %s. A merge waits for every check and workflow run on "
    "the head, required or not, and a read that could not run counts as not settled "
    "(rule git-never-merge-failing-ci, never merge failing CI). "
    "Remedy: run the merge tool, `merge <pr> --confirm`, which waits on the required checks, then "
    "merges the head it waited on."
)
UNKNOWN_PIN_CAUSE = " is not a string the loaded merge tool pins"  # UnknownPin.reason's tail, the one home merge_check_reason reads it from
MERGE_CHECK_UNKNOWN_PIN_REASON = (
    "Rule (Git): this head is not settled: %s. A merge waits for every check and workflow run on "
    "the head, required or not, and a read that could not run counts as not settled. "
    "A string the merge tool cannot read is refused as unknown (decision stable-branch, the guard section). "
    "Remedy: the merge tool the guard loaded does not know this string yet, so the merge tool refuses it too. "
    "Wait for the installed merge tool to move to a version that pins it, or land the reader for the string first, then retry."
)


def merge_check_reason(verdict: str, detail: str) -> str:
    if verdict == "unknown" and UNKNOWN_PIN_CAUSE in detail:  # `merge <pr> --confirm` fails on the same string, so it is no remedy
        return MERGE_CHECK_UNKNOWN_PIN_REASON % ("unknown (" + cap_safe(detail, 160) + ")")
    return MERGE_CHECK_REASON % (verdict + (" (" + cap_safe(detail, 160) + ")" if detail else ""))


def _merge_config_at(root: str):
    """The `.github/stamp.json` object in the nearest folder at or above `root` that holds `.git`,
    when it is a JSON object with a `merge` key. Any other outcome is None."""
    while not os.path.exists(os.path.join(root, ".git")):
        if os.path.dirname(root) == root:
            return None
        root = os.path.dirname(root)
    try:
        with open(os.path.join(root, ".github", "stamp.json"), encoding="utf-8") as handle:
            config = json.load(handle)
    except (OSError, ValueError):
        return None
    return config if isinstance(config, dict) and "merge" in config else None


def _merge_configs(where: str):
    """The merge configs of the repo the cwd sits in. The path is walked as written AND with symlinks
    resolved: a cwd that is a symlink into a repo finds its `.git` only on the real path, and a
    symlink out of one only on the written path."""
    configs = (_merge_config_at(root) for root in dict.fromkeys((os.path.abspath(where), os.path.realpath(where))))
    return [c for c in configs if c is not None]


def uses_merge_tool(where: str) -> bool:
    """True when the repo the cwd sits in uses the merge tool (see `_merge_configs`). No root, or a
    missing, unreadable, invalid or non-object file, is False: nothing to ask."""
    return bool(_merge_configs(where))


class UnknownPin:
    """A stamp `merge.requiredChecks` string the loaded merge tool does not pin. The merge tool the guard loaded may be older
    than the stamp, so the string's meaning is unread: a read that cannot run is unknown, never "no pin"."""

    def __init__(self, name: str):
        self.name = name

    def reason(self) -> str:
        return "merge.requiredChecks %r" % self.name + UNKNOWN_PIN_CAUSE


def pinned_required(where: str):
    """The repo's pinned `merge.requiredChecks`: the string "none", another of the merge tool's PINNED_STRINGS ("first-proof"), or a non-empty list of names; else None. Any other string is an UnknownPin, which merge_check refuses as unknown. "none" is the merge tool's value for a repo
    that requires no check (decision private-repos-no-ci), so a head with no check and no run reads green here too: it is read with no load of the tool.
    "first-proof" is its value for a repo whose CI is live: the merge tool's own head_read then needs the rollup (decision merge-needs-current-base).
    That string is the merge tool's constant, never a copy: with the tool unloadable it is not pinned, and merge_check reads that as unknown."""
    for config in _merge_configs(where) if where else ():
        merge = config["merge"]
        names = merge.get("requiredChecks") if isinstance(merge, dict) else None
        if names == "none":
            return names
        if isinstance(names, str) and names != "protection":  # the default pins nothing and loads nothing
            module = merge_module()
            if module is not None:  # an unloadable tool stays None: merge_check reads that as unknown
                return names if names in getattr(module, "PINNED_STRINGS", ()) else UnknownPin(names)
        if isinstance(names, list) and names and all(isinstance(k, str) and k for k in names):
            return names
    return None


def runs_no_ci(where: str) -> bool:
    """True when the repo pins merge.requiredChecks "none": no CI run exists, so a push has no run to cancel. "first-proof" is no such pin: CI is live, and a ready branch still merges on the first proof of its head, so a push moves the head under that proof. Reads no merge tool: "none" is the one string pinned_required returns before a load."""
    return pinned_required(where) == "none"


BARE_MERGE_REASON = (
    "Rule (Git): this repo merges with the merge tool, and a bare merge skips its claim and "
    "leaves the local main behind origin "
    "(decision bare-merge-asks, decision guard-remedy-not-to-owner). "
    "Remedy: run the merge tool, `merge <pr> --confirm`. "
    + COMPLY_TAIL
)


DRAFT_PR_REASON = ("draft-pr: open every PR as a draft. Add --draft (or -d) to gh pr create. "
                   "Only the batch's integration PR goes ready; CI skips drafts.")


# `gh pr create` flags that take a value; the next token is data, never a flag.
PR_CREATE_VALUE_FLAGS = {"-t", "--title", "-b", "--body", "-F", "--body-file", "-B", "--base",
                         "-H", "--head", "-l", "--label", "-a", "--assignee", "-m", "--milestone",
                         "-p", "--project", "-r", "--reviewer", "-R", "--repo", "-T", "--template"}
GH_TRUE = ("1", "t", "T", "TRUE", "true", "True")
# Named limits (decision draft-until-reviewed): a `gh api` POST to the pulls endpoint and
# `hub pull-request` open a PR and are not judged here. A short-flag cluster such as `-dt x` is
# not read as a draft flag, so it is refused (a rare false alarm).


def undrafted_pr_create(segment: str) -> bool:
    """True for a `gh pr create` segment (or a `sh -c` script holding one) that ends not draft.
    The last --draft, -d or --draft=X wins."""
    tokens = segment_tokens(segment) or []
    script = inline_script(tokens) if tokens else ""
    if script:
        return any(undrafted_pr_create(part) for part in split_segments(script) if part.strip())
    rest = gh_call_of(segment)
    if rest is None or rest[:2] != ["pr", "create"]:
        return False
    args = rest[2:]
    draft, index = False, 0
    while index < len(args):
        arg = args[index]
        index += 1
        if arg in PR_CREATE_VALUE_FLAGS:
            index += 1
        elif arg in ("-h", "--help"):
            return False   # help creates nothing
        elif arg in ("-d", "--draft"):
            draft = True
        elif arg.startswith(("--draft=", "-d=")):
            draft = arg.split("=", 1)[1] in GH_TRUE   # gh's ParseBool set; any other value is false
    return not draft


# ---- a gh write in a cloud session (rule gh-write-cloud)
#
# The GitHub MCP tools and the merge tool write there; a `gh` write is refused. Judged per segment from the
# command word, so quoted text and heredoc bodies never fire. The caller applies it only when is_cloud().
GH_WRITE_CLOUD_REASON = (
    "Rule (GitHub): in a cloud session a pull request write, an issue write and an API write made with gh are "
    "refused; the one exception is a REST call that opens a draft pull request. A GitHub write goes through the GitHub "
    "MCP tools, and the merge tool merges. "
    "Remedy: open a draft PR with mcp__github__create_pull_request, comment with mcp__github__add_issue_comment, "
    "edit or close with mcp__github__update_pull_request or mcp__github__issue_write, review with "
    "mcp__github__pull_request_review_write, and merge with `merge <pr> --confirm`. A session without those tools "
    "asks a session on the owner's computer. "
    "(rule gh-write-cloud, a GitHub write in a cloud session goes through the MCP tools)"
)
GH_CREATE_CLOUD_REASON = (
    "Rule (GitHub): in a cloud session gh opens a pull request only as a draft, through the REST API, in a form the "
    "guard can read whole. Remedy: `gh api repos/<owner>/<repo>/pulls -f title=<title> -f head=<branch> "
    "-f base=<base> -F draft=true -F body=@<file>`, or `gh api repos/<owner>/<repo>/pulls --input <file.json>` whose "
    "draft is true. The body file or JSON file exists before the call runs. The route, method, field names, draft, "
    "body and input file are written out: no stdin, substitution or variable, even one the same call sets. Another "
    "value may hold one, inside double quotes. After a directory change that may not run, a file takes its absolute "
    "path. "
    "mcp__github__create_pull_request with draft true does the same. "
    "(rule gh-write-cloud, a GitHub write in a cloud session goes through the MCP tools)"
)
GH_WRITE_VERBS = {"pr": ("create", "merge", "comment", "edit", "close", "review", "ready"),
                  "issue": ("create", "comment", "edit", "close")}
GH_API_WRITE_METHODS = ("POST", "PATCH", "PUT", "DELETE")
# `gh api` flags whose next token is data, never a flag.
GH_API_VALUE_FLAGS = {"-H", "--header", "-q", "--jq", "-t", "--template", "--cache", "-p", "--preview",
                      "--hostname", "-R", "--repo"}
GH_API_BOOL_FLAGS = ("-i", "--include", "--paginate", "--silent", "--slurp", "--verbose")


# `gh api` flags that add a field or a request body, so a call with no method is a POST. The long forms and the short
# forms with a separate value take the next token; `-fname=x` and `--field=x` carry it.
GH_API_FIELD_FLAGS = ("-f", "-F", "--field", "--raw-field", "--input")


def gh_api_parts(args, values=None):
    """(method, fields, route, repo) of a `gh api` call's tokens after `api`, or None for help. `method` is the last method
    flag, upper case, "" when none; `fields` is True when a field or input flag is present; `route` is the first token that
    is no flag and no flag's value, else None; `repo` is the -R or --repo value, else "". gh reads a call with fields and no
    method as a POST, so a caller that needs the effective method reads `method or ("POST" if fields else "GET")`. Every flag
    that takes a separate value is skipped with it, so a header, a jq filter or a field never reads as the route.
    `values`, a list, gets one ("raw", "typed" or "input", value) pair for each field or input flag, in call order, and
    ("odd", token) for each token this reader does not know."""
    method, fields, route, repo, index = "", False, None, "", 0
    while index < len(args):
        arg = args[index]
        taken = _gh_root_repo_flag(args, index)
        if taken:
            repo = gh_root_repo_value(args, index, taken)
            index += taken
            continue
        index += 1
        while arg.startswith("-i") and len(arg) > 2:   # `-iF x` is `-i -F x`
            arg = "-" + arg[2:]
        if arg in ("-h", "--help"):
            return None   # help writes and cancels nothing
        if arg in ("-X", "--method"):
            method = (args[index] if index < len(args) else "").upper()
            index += 1
        elif arg.startswith("--method="):
            method = arg[len("--method="):].upper()
        elif arg.startswith("-X") and not arg.startswith("--"):
            method = arg[2:].lstrip("=").upper()
        elif arg in GH_API_VALUE_FLAGS:
            index += 1
        elif arg in GH_API_FIELD_FLAGS:
            fields = True
            if values is not None:
                values.append((_gh_field_kind(arg), args[index] if index < len(args) else ""))
            index += 1
        elif arg.startswith(("-f", "-F")) and not arg.startswith("--") or arg.startswith(("--field=", "--raw-field=", "--input=")):
            fields = True
            if values is not None:
                flag, value = (arg.split("=", 1) if arg.startswith("--")
                               else (arg[:2], arg[3:] if arg[2] == "=" else arg[2:]))
                values.append((_gh_field_kind(flag), value))
        elif route is None and not arg.startswith("-"):
            route = arg
        elif values is not None and not (arg in GH_API_BOOL_FLAGS or arg[:2] in GH_API_VALUE_FLAGS
                                         or arg.split("=", 1)[0] in GH_API_VALUE_FLAGS):
            values.append(("odd", arg))
    return method, fields, route, repo


def _gh_field_kind(flag: str) -> str:
    return "input" if flag == "--input" else "typed" if flag in ("-F", "--field") else "raw"


def _gh_api_write(args) -> str:
    """The label of a `gh api` call that writes, else "". The last method flag wins, as gh reads it; an
    explicit method alone decides, and with none a field or input flag makes it a POST."""
    parts = gh_api_parts(args)
    if parts is None:
        return ""
    method, fields = parts[0], parts[1]
    if method:
        unread = any(mark in method for mark in ("$", "`", _GH_UNREAD))
        return "api " + method.replace(_GH_UNREAD, "$") if unread or method in GH_API_WRITE_METHODS else ""
    return "api with fields" if fields else ""


# The one write allowed: a POST that opens a draft pull request. `GH_PULLS_ROUTE` finds a create, `GH_PULLS_PLAIN`
# holds the route names the allowed form takes.
GH_PULLS_ROUTE = re.compile(r"/?repos/[^/]+/[^/]+/pulls/?")
GH_PULLS_PLAIN = re.compile(r"/?repos/(?!\.\.?/)(\{owner\}|[\w.-]+)/(?!\.\.?/)(\{repo\}|[\w.-]+)/pulls")
# What bash expands after a `$`. `$'...'` is a quoted string, which segment_tokens decodes.
_GH_EXPANDS = re.compile(r"\$[A-Za-z0-9_({@*#?$!\[-]|`")
# A field name bash and gh read one way: a brace word such as `{x=1,-Fdraft=false}` is no such name.
_GH_FIELD_NAME = re.compile(r"[A-Za-z_]+")


def _gh_expansion(segment: str) -> bool:
    """True when the segment holds a `$` expansion or a backtick outside single quotes."""
    return any(quote not in ("'", "$'") and _GH_EXPANDS.match(segment, index)
               for index, _char, quote in walk_quotes(segment))


# What stands where an expansion inside double quotes was. It stays one word, and its value is unknown.
_GH_UNREAD = "\x01"
# `"$@"` and `"${a[@]}"` give many words from inside double quotes, and `${!x}` may name either.
_GH_SPLITS = re.compile(r"\$@|\$\{[^}]*@|\$\{!")


def _gh_mark(segment: str):
    """(`segment` with each double-quoted expansion marked unread, True when an expansion may add words to the call)."""
    chars, loose = list(segment), False
    for index, _char, quote in walk_quotes(segment):
        if quote in ("'", "$'") or not _GH_EXPANDS.match(segment, index):
            continue
        if quote == '"' and not _GH_SPLITS.match(segment, index):
            chars[index] = _GH_UNREAD
        else:
            loose = True
    return "".join(chars), loose


def _gh_only_reads(segment: str) -> bool:
    """True when the segment changes no file it names: a plain `NAME=value`, a read command, or `git add` and the git
    reads. A redirect onto the file is read by `shell_write_hit`. An expansion may run anything, so it is no read."""
    from guard_checkout import READ_ONLY_COMMAND_WORDS, READ_ONLY_GIT_WORDS  # a later family, read at call time
    from guard_env import ENV_EXISTENCE_COMMANDS
    if _gh_expansion(segment):
        return False
    tokens = segment_tokens(strip_redirections(segment)) or []
    if tokens and all(ASSIGNMENT.match(token) for token in tokens):
        return True
    git = git_call_of(segment)
    if git:
        return git[0] in READ_ONLY_GIT_WORDS + ("add",) and not any(arg.startswith("--output") for arg in git[1])
    index = resolve_command(tokens) if tokens else None
    return index is not None and basename(tokens[index]) in READ_ONLY_COMMAND_WORDS + ENV_EXISTENCE_COMMANDS + ("wc",)


def _gh_call_file(name: str, what: str, folder, call):
    """(text, "") of a file the create reads, else (None, why). `call` is (raw command, cwd, earlier segments). A file
    that an earlier segment names, or that the command writes, may change before gh reads it. `what` names the file by
    its flag: no reason names a path or another word of the call (rule git-remedy-never-names-target)."""
    import guard_cite  # later families, read at call time: the one reader of a message file
    import guard_env
    from guard_frozen import shell_write_hit
    raw, cwd, earlier = call
    if name.startswith("~"):
        return None, "%s starts at a home folder the call may change, so give its absolute path" % what
    if name == "-":
        return None, "%s is stdin" % what
    if not name or guard_env.is_env(name):
        return None, "%s is unnamed or an environment file, which the guard does not open" % what
    given = os.path.basename(name)
    if not os.path.isabs(name):
        folder = folder() if folder else None
        if folder is None:
            return None, "the folder of %s cannot be told, so give its absolute path" % what
    path = os.path.realpath(_absolute(name, folder))
    if path.startswith(("/dev/", "/proc/")) or not os.path.isfile(path):
        return None, "%s does not exist as a plain file" % what
    named = [part for part in earlier if not _gh_only_reads(part)]
    if (any(spelled in part for part in named for spelled in (given, os.path.basename(path)))
            or shell_write_hit(raw, cwd, lambda p, c: os.path.realpath(_absolute(p, c)) == path, follow_cd=True)):
        return None, "this call may write %s" % what
    text = guard_cite._read_message(path)
    return (None, "%s cannot be read" % what) if text is None else (text, "")


def _gh_draft_create(values, folder, call) -> str:
    """"" when the field and input flags of a POST to the pulls route open a draft whose body passes, else why not.
    Without --input the fields are the body of the request; with it the file is, and the fields go to the query string."""
    if any(kind == "odd" for kind, _value in values):
        return "it holds a flag or a word the guard does not know"
    fields = [(kind,) + value.partition("=")[::2] for kind, value in values if kind != "input"]
    for _kind, key, _value in fields:
        if key == "issue" or not _GH_FIELD_NAME.fullmatch(key):
            return "a field name is not a plain name, or is the one that converts an issue"
    drafts = [(kind, value) for kind, key, value in fields if key == "draft"]
    inputs = [value for kind, value in values if kind == "input"]
    judged = inputs + [value for _kind, key, value in fields if key in ("draft", "body")]
    if any(_GH_UNREAD in value for value in judged):
        return "a variable or a substitution stands in the draft field, the body or the input file"
    if inputs and fields:
        return "--input takes the whole body, and a field beside it goes to the query string, so pass --input alone"
    if not inputs and drafts[-1:] != [("typed", "true")]:
        return "draft is not true as a typed field (-F draft=true)"
    bodies = []
    if inputs:
        text, why = _gh_call_file(inputs[-1], "the `--input` file", folder, call)
        if why:
            return why
        try:
            data = json.loads(text)
        except (ValueError, RecursionError):
            return "the `--input` file is not JSON"
        if not isinstance(data, dict) or data.get("draft") is not True or "issue" in data:
            return "the `--input` file does not set draft true for a new pull request"
        bodies.append(data.get("body"))
    else:
        found = [(kind, value) for kind, key, value in fields if key == "body"]
        # gh sets every raw field before any typed one, so the last in the call and the one gh sends may differ.
        # Both are judged.
        for kind, value in dict.fromkeys(found[-1:] + sorted(found, key=lambda pair: pair[0])[-1:]):
            if kind == "typed" and value.startswith("@"):
                value, why = _gh_call_file(value[1:], "the file after `body=@`", folder, call)
                if why:
                    return why
            bodies.append(value)
    if any(isinstance(body, str) and _blank_body(body) for body in bodies):
        return "the body is blank (decision blank-pr-body-refused)"
    line = own_session.own_session_line()
    if line and not (bodies and all(own_session.own_session_link(body) for body in bodies)):
        return "the body does not name this session, so add the line `%s` (decision pr-create-session-link)" % line
    return ""


def _gh_is_create(args) -> bool:
    """True when the `gh api` tokens after `api` read as a POST to a pulls route."""
    parts = gh_api_parts(args)
    return bool(parts and (parts[0] or ("POST" if parts[1] else "GET")) == "POST"
                and GH_PULLS_ROUTE.fullmatch(parts[2] or ""))


def _gh_create_judged(args, loose: bool, segment: str, folder, call) -> str:
    """The label of a refused create, else "". `args`, `loose` and `segment` are the create as written, with no
    variable read, so a value bash may set another way never reads as known."""
    values = []
    route = gh_api_parts(args, values)[2]
    run = _gh_run_write(segment, call)
    if run:
        return run   # the write a substitution runs is refused as that write, wherever it stands
    if loose:
        why = "a variable or a substitution outside double quotes may add words"
    elif not GH_PULLS_PLAIN.fullmatch(route):
        why = "the route is not repos/<owner>/<repo>/pulls with plain owner and repo names"
    elif any(basename(token) == "xargs" for token in segment_tokens(segment) or []):
        why = "a wrapper adds words the guard cannot read"
    else:
        why = _gh_draft_create(values, folder, call)
    if why and _gh_expansion(segment):   # a substitution with its own quotes and spaces is read as several words
        why += "; write the value out, or put the text in a file and pass `-F body=@<file>`"
    return "api create, " + why if why else ""


def _gh_run_write(segment: str, call) -> str:
    """The label of a gh write that a substitution of the create's segment runs, read as its own command, else "".
    A `sh -c` script's substitutions reach no other reader."""
    from guard_env import _substitutions  # a later family, read at call time: the one cut of substitutions
    texts, too_deep = _substitutions(segment)
    if too_deep:
        return "api create, its substitutions nest too deep to read"
    raw, cwd, earlier = call
    for text, _in_message in texts[:-1]:
        parts = split_segments(text)
        for number, part in enumerate(parts):
            label = gh_write_of(segment_with_vars(parts, number), raw, cwd, None, list(earlier) + parts[:number],
                                part) if part.strip() else ""
            if label:
                return label
    return ""


def _gh_dir_unsure(segment: str) -> bool:
    """True when the segment may move the shell in a way the folder walk does not follow."""
    tokens = segment_tokens(segment.strip().lstrip("({ ")) or []
    return (segment.lstrip().startswith("{") or bool(re.match(r"\s*[\w.:-]+\s*\(\s*\)", segment))
            or bool(tokens) and tokens[0] in ("case", "function", "eval", "source", "."))


def gh_folders(segments, base, ends):
    """`at(number)`: the folder `segments[number]` surely runs in, else None. `base` gives the folder the first one
    runs in, or None. The walk runs at the first ask and once, so a call that reads no relative file pays nothing."""
    walked = []

    def at(number):
        if not walked:
            start = base()
            walked.extend(dirs_before_segments(segments, start, ends) if start else [(None, False)] * len(segments))
        here, maybe = walked[number]
        return None if maybe or any(_gh_dir_unsure(part) for part in segments[:number]) else here

    return at


def gh_cloud_reason(label: str) -> str:
    """The refusal text for a label of gh_write_of."""
    if label.startswith(("pr create", "api create")):
        cause = label.partition(", ")[2]
        line = own_session.own_session_line()
        body = " The body holds the line `%s` on its own line." % line if line else ""
        return GH_CREATE_CLOUD_REASON + body + (" This call: %s." % cause if cause else "")
    return GH_WRITE_CLOUD_REASON


def _gh_unclosed(segment: str) -> str:
    """`segment` without redirections, and without each `)` that closes a subshell or substitution an earlier
    segment opened, which would else stick to the last word."""
    text = strip_redirections(segment).rstrip()
    extra = sum((char == ")") - (char == "(") for _at, char, quote in walk_quotes(text) if not quote)
    while extra > 0 and text.endswith(")"):
        text, extra = text[:-1].rstrip(), extra - 1
    return text


def _gh_read(segment: str):
    """(tokens after `gh`, or None; True when an expansion may add words) of one segment."""
    marked, loose = _gh_mark(_gh_unclosed(segment))
    rest = gh_call_of(marked)
    return (None if not rest or "-h" in rest or "--help" in rest else rest), loose


def gh_write_of(segment: str, raw: str = "", cwd: str = "", folder=None, earlier=(), written=None) -> str:
    """The label of a refused gh write in the segment (or in a `sh -c` script it holds), else "": gh pr create,
    merge, comment, edit, close, review or ready; gh issue create, comment, edit or close; gh api with
    a write method, or with a field or input flag and no method. A draft create by the pulls route passes
    (`_gh_draft_create`). `segment` has its variables read, and `written` is the same segment as the command holds
    it (None: the same text; "": the command holds no such text). A write is refused from either reading, and a create
    passes only on `written`. `raw` is the whole command, `cwd` the shell's folder, `folder` gives the folder this
    segment runs in (None when unknown) and `earlier` the texts that run ahead of it."""
    if written is None:
        written = segment
    scripts = []
    for text in (written, segment):
        tokens = segment_tokens(text) or []
        scripts.append(inline_script(tokens) if tokens else "")
    if any(scripts):
        for index, script in enumerate(scripts):
            if not script or index and script == scripts[0]:
                continue
            parts = split_segments(script)
            for number, part in enumerate(parts):
                if not part.strip():
                    continue
                moved = any(_gh_dir_unsure(one) or re.match(r"[\s({]*(cd|pushd|popd)\b", one) for one in parts[:number])
                label = gh_write_of(segment_with_vars(parts, number), raw or segment, cwd, None if moved else folder,
                                    list(earlier) + parts[:number], "" if index else part)
                if label:
                    return label
        return ""
    rest, _loose = _gh_read(segment)
    own, loose = _gh_read(written)
    if own and own[0] == "api" and _gh_is_create(own[1:]):
        return _gh_create_judged(own[1:], loose, _gh_unclosed(written), folder, (raw or segment, cwd, earlier))
    if rest and rest[0] == "api" and _gh_is_create(rest[1:]):
        return "api create, the gh words, the route and the method are not written out in the command"
    for read in (rest, own):
        if not read:
            continue
        if read[0] == "api":
            label = _gh_api_write(read[1:])
            if label:
                return label
        elif len(read) > 1 and read[1] in GH_WRITE_VERBS.get(read[0], ()):
            return read[0] + " " + read[1]
    return ""


# ---- a ready mark on a head whose records page is stale (rule records-page-ready, decision records-index-at-merge)
# The merge tool rebuilds the page on a draft, before the branch goes ready. Marking it ready first (MCP update_pull_request
# draft:false, or the gh ready command) skips that step, so the ready run is not the merge run. The read is merge.ready_page_state.
# Cost: only a call that marks a pull request ready starts anything. Per such call: the pull request's REST reads, one git fetch of the
# base and one of the head, a temporary worktree, one run of the generator and the worktree's removal. No file stays and no
# process outlives the call. One call's ready reads (the transcript read and agent scan and the head read of rule ready-mcp-mark-guard,
# the page read and the worktree's removal) share ready_hook_budget(), counted from the hook's load start (HOOK_START, set by guard.py), else from the first read, so a passing call ends
# under the hook's kill, which a guard that runs past lets the call through. No part of it is held back: no read starts with less than one full
# hang stop left (ready_start_needs), and the merge tool bounds the worktree's removal by what is left.
# A read that cannot run, or runs out of time, refuses as unknown (decision guard-hooks-fail-closed).
# Rule ready-mcp-mark-guard runs first. It judges a call whose transcript it can read, and that call makes no page read (the pass line names the head
# after the page commit). A call it cannot judge (no transcript, an unreadable one, no merge tool, an MCP selector that is no number) is handed to this
# rule, which reads its page live (ready_mark_hit's `unjudged` out-list, ready_page_hit's `unjudged`).
READY_BUDGET_OUT_CAUSE = "the call's read budget of %g s ran out"
READY_BUDGET_UNREAD_CAUSE = "the call's read budget could not be read from the limits file"
_READY_START = []  # the monotonic time of the first ready read in this hook process: one call per process
HOOK_START = None  # the monotonic time guard.py started loading, set by guard.py after its load loop; None when this module is loaded on its own
_READY_BUDGET = []  # the budget read once per process: [seconds or None]


def ready_hook_budget():
    """Seconds the call's reads may take: limits.hook_budget with row ready-hook-cleanup as the reserve (ruling 59a), read once per
    process. None when it cannot be read: a read that cannot run refuses (decision guard-hooks-fail-closed)."""
    if not _READY_BUDGET:
        try:
            import limits  # lazy: the one home of the fixed limits, read only by a ready mark
            budget = limits.hook_budget("ready-hook-cleanup")
        except Exception:
            budget = None
        _READY_BUDGET.append(budget)
    return _READY_BUDGET[0]


def ready_start() -> float:
    """The clock's start: the hook's load start when guard.py set it, else the call's first ready read."""
    if HOOK_START is not None:
        return HOOK_START
    if not _READY_START:
        _READY_START.append(time.monotonic())
    return _READY_START[0]


def ready_elapsed() -> float:
    """Seconds since the clock's start."""
    return time.monotonic() - ready_start()


def ready_budget_left() -> float:
    """Seconds left of the call's budget (limits.seconds_left). A budget that cannot be read leaves nothing."""
    started = ready_start()
    try:
        import limits
    except Exception:
        return 0.0
    return limits.seconds_left(ready_hook_budget(), started, time.monotonic)


def ready_head_reserve() -> float:
    """Seconds the agent scan keeps back for the mark rule's head read: the read's own time (limits row ready-mark-head-read)
    on top of what the start rule asks for before each of its reads (ready_start_needs). A reserve that cannot be worked out
    is the whole budget, so the scan opens no agent file and an agent-only pass is refused (it fails closed)."""
    try:
        import limits  # lazy: the one home of the fixed limits, read only by a ready mark's scan
        return float(limits.limit("ready-mark-head-read")) + ready_start_needs()
    except Exception:  # a missing or malformed row or file, or a bin/verdict that will not load
        return ready_hook_budget() or 0.0


def ready_start_needs() -> float:
    """Seconds one full hang stop takes: the silence window, then bin/verdict's tick and TERM grace. 0 where no hang check runs or
    the stop is off, since the deadline is then the only stop."""
    window = git_reads.silence_window()
    nowindow = git_reads._nowindow  # silence_window is None where it has none
    if not window or not os.path.isfile(nowindow.VERDICT_PATH):
        return 0.0
    verdict = nowindow.load_verdict()
    return window + verdict.hang_tick(window) + verdict.TERM_GRACE


def ready_cause_read_fits() -> bool:
    """True when the reads that name a stale merge tool may run after a failed read: what is left of the budget covers one full
    hang stop. An unreadable budget spent nothing, so they run."""
    if ready_hook_budget() is None:
        return True
    try:
        return ready_budget_left() >= max(1, ready_start_needs())
    except Exception:  # the plain unknown reason then stands
        return False


def start_rule(module, needs):
    """The merge tool's start_rule, so each read inside a ready mark's deadline asks for `needs` seconds too."""
    return getattr(module, "start_rule", lambda _: contextlib.nullcontext())(needs)


class HungCause(str):
    """The cause text of a read that a stop ended. A loop of reads ends on the first."""


def read_cause(error: Exception) -> str:
    """The one cause text of a read that raised."""
    if getattr(error, "not_started", False):
        return READY_BUDGET_OUT_CAUSE % (ready_hook_budget() or 0.0)
    if isinstance(error, subprocess.TimeoutExpired):  # its text names the resolved program path
        return HungCause("a read timed out after %d s" % error.timeout)
    return " ".join(str(error).split()) or type(error).__name__


READY_PAGE_MCP_TOOL = "mcp__github__update_pull_request"
READY_PAGE_STALE_REASON = (
    "Rule (Git, records-index-at-merge): the records page on the head of #%s is stale, and a pull request marked ready "
    "skips the step that rebuilds it, so the ready run would not be the merge run. Remedy: %s "
    "(decision records-index-at-merge, where the page is tracked the merge tool rebuilds it before the branch goes ready; where .gitignore lists it, CI writes it and nobody commits it)"
)
READY_PAGE_UNKNOWN_REASON = (
    "Rule (Git, guard-hooks-fail-closed): the records page on the head of this pull request could not be read, so it is "
    "unknown whether it is stale: %s. A read that cannot run refuses the ready mark. "
    "Remedy: retry when the read works, or return the pull request to draft and run the merge tool's draft step. "
    "(decision guard-hooks-fail-closed, a guard that cannot run its read refuses)"
)

READY_PAGE_BEHIND_REASON = (
    "Rule (Git, guard-hooks-fail-closed): the records page on the head of this pull request could not be read, so it is "
    "unknown whether it is stale: %s. The merge tool the guard loaded is behind %s, and a tool that old can "
    "fail this read. A read that cannot run refuses the ready mark. "
    "Remedy: from the claude-settings clone, run merge/install_from_main.sh, which moves the install to that ref, then retry. "
    "(decision guard-hooks-fail-closed, a guard that cannot run its read refuses)"
)


def merge_tool_behind_followed_ref() -> str:
    """The name of the ref (stale_install.followed_ref's) when the checkout that holds the loaded merge tool is behind it
    (its HEAD is an ancestor of that ref's local tip and not equal to it), else "". The ref is the install record's ref,
    else the pin's own. Any read that fails is "": the plain unknown reason then stands."""
    module = merge_module()
    path = getattr(module, "__file__", None)
    if not path:
        return ""
    root = os.path.dirname(os.path.dirname(os.path.realpath(path)))
    try:
        import stale_install  # the one home of "the ref the installed copy follows"; imported here, so a call with no unknown read loads nothing
        record, _ = stale_install.load_record()
        _, name, tip = stale_install.followed_ref({"source": root, "ref": record["ref"] if record else stale_install.PIN_REF})
        head = stale_install.local_sha(root, "HEAD")
        return name if tip and head and head != tip and stale_install.covered(root, head, tip) else ""
    except Exception:  # an unreadable ref is the plain unknown reason
        return ""


def ready_page_calls(tool: str, tool_input: dict, command: str):
    """[(selector, repo)], one per call in this tool call that marks a pull request ready. The shell form is read by
    ci_wake.triggers, the one parser of the gh ready command (quotes, heredocs, comments, -R, GH_REPO, --undo). The MCP form is
    update_pull_request with draft false. Any other call is []: a text with no `ready` imports nothing and starts nothing."""
    if tool == READY_PAGE_MCP_TOOL:
        if tool_input.get("draft") is not False:
            return []
        owner, name = tool_input.get("owner"), tool_input.get("repo")
        repo = owner + "/" + name if isinstance(owner, str) and isinstance(name, str) else ""
        return [(str(tool_input.get("pullNumber")), repo)]
    if "ready" not in command.lower():
        return []
    import ci_wake
    return ci_wake.triggers(command, tool == "PowerShell")


def ready_page_read(selector: str, repo: str, where: str):
    """-> (state, detail): ("stale"/"current"/"skip", the pull request's number) or ("unknown", the one cause).
    Never raises: an unloadable tool, a Stop, a timeout and any other failure are one unknown with its cause."""
    module = merge_module()
    if module is None:
        return "unknown", "the merge tool could not be loaded"
    selector = selector[1:] if selector[:1] == "#" and selector[1:].isdigit() else selector
    budget = ready_hook_budget()
    if budget is None:
        return "unknown", READY_BUDGET_UNREAD_CAUSE
    try:
        needs = ready_start_needs()
        seconds = ready_budget_left()
        if seconds < max(1, needs):
            return "unknown", READY_BUDGET_OUT_CAUSE % budget
        with module.shared_deadline(seconds), start_rule(module, needs):
            host = module.Host(repo=repo or None, cwd=where)
            number = host.pr_number(selector)
            state = module.ready_page_state(where, number, host)
    except Exception as e:  # a timeout, a Stop, a missing gh, malformed JSON: all unread
        return "unknown", read_cause(e)
    return state, str(number)


def ready_page_hit(tool: str, tool_input: dict, command: str, where: str, unjudged=None):
    """(reason, matched) when a ready mark in this call must be refused, else None. Judged only in a repo that uses the merge
    tool. The first stale or unread head ends the scan. `unjudged` is ready_mark_hit's out-list, the calls that rule could not
    judge, as (selector, repo, cause): only those are read, and each read writes one noted row that names its cause. None reads
    every ready mark of the call, with no row."""
    if not where or not uses_merge_tool(where):
        return None
    if unjudged is None:
        reads = [(selector, repo, "") for selector, repo in ready_page_calls(tool, tool_input, command)]
    else:
        reads = unjudged if isinstance(unjudged, list) else []  # a check never raises: a value that is no list holds no unjudged call
    for selector, repo, cause in reads:
        if cause:  # reader: lint/guard_log_report.py --rule records-page-ready
            guard_core.record(tool, "noted", "records-page-ready", cause + ": live page read")
        state, detail = ready_page_read(selector, repo, where)
        if state == "stale":
            remedy = merge_module().stale_page_remedy(int(detail))
            return READY_PAGE_STALE_REASON % (detail, remedy), "ready on a stale page #" + detail
        if state == "unknown":
            behind = merge_tool_behind_followed_ref() if ready_cause_read_fits() else ""
            cause = cap_safe(detail, 200)
            reason = READY_PAGE_BEHIND_REASON % (cause, behind) if behind else READY_PAGE_UNKNOWN_REASON % cause
            return reason, "ready, page read unknown"
    return None



# ---- a push to the branch of a ready pull request (rule ready-pr-push): one CI run per pull request, never restarted by a push
# A push cancels the ready pull request's running CI run (checks.yml cancels in progress), and the run is the one the merge
# reads. The push is refused while that run is running, queued or green. Allowed: a draft, no pull request for the branch, a
# run with a red job (the push may fix it), a push to another branch, an archive push, a repo with no CI run to cancel, and a
# push whose pull request read fails (a destination git cannot name is read the same way: the list read still runs, and
# matches no branch): one stderr line, never a refusal, since a refusal on a failed read would block every push while GitHub
# is out of reach. The merge tool's own pushes run as subprocesses no hook sees; a segment that runs the tool is skipped.
# Cost: only a call that holds a `git push` reads GitHub, and only in a repo that uses the merge tool. Per such
# push: one open-pull-request list read (a draft, no pull request or another branch ends there), and, when a ready pull request
# holds the branch, one read of its head's check runs. Each read pages by 100 (host.pages: one gh call per 100 items), so a
# repo with 100 open pull requests or fewer, and a head with 100 check runs or fewer, costs two gh calls. The reads share no
# deadline: each gh call stops only on the hook's silence window (decision hang-stop). No other tool call reads anything.
READY_PUSH_RED = ("failure", "timed_out", "startup_failure")  # a check run conclusion that is a red job; cancelled and skipped are not
READY_PUSH_REASON = (
    "Rule (Git, one CI run per pull request): this push goes to the branch of #%s, a ready pull request whose CI run is %s. "
    "A push cancels that run, and the merge needs the run to finish on this head. "
    "Remedy: %s "
    "When the run has a red job, a push may go ahead and fix it. "
    "(decision standing-merge-grant, a ready pull request takes no push; owner ruling 13:05 CST Nov 23, 2026) "
    + COMPLY_TAIL
)
READY_PUSH_REMEDY_PENDING = "wait for the run to finish. To push before then, %s, push, and mark it ready again with the merge tool."
READY_PUSH_REMEDY_GREEN = (
    "the run has finished green, so there is nothing to wait for: merge this head with the merge tool. "
    "To push first, %s, push, and mark it ready again with the merge tool; the push starts a new run."
)
READY_PUSH_WARNING = "ready-pr-push: the pull request list read failed (%s), so the push is allowed unchecked (decision standing-merge-grant)"
READY_PUSH_PIN_WARNING = "ready-pr-push: %s, so the push was judged as under the protection pin (decision standing-merge-grant)"


def ready_push_remedy(number, verdict: str) -> str:
    """The remedy text for a push refused in state `verdict` ("pending" or "green"). The way back to draft is the one the merge
    tool takes (Host.to_draft): a cloud session is refused `gh pr ready --undo` (GraphQL, HTTP 403), so it gets the merge tool's
    own DRAFT_ROUTES text; a computer gets the command."""
    module = merge_module()
    routes = getattr(module, "DRAFT_ROUTES", None) if is_cloud() else None
    way = "return the pull request to draft (%s)" % routes if routes else "return the pull request to draft with `gh pr ready --undo %s`" % number
    return (READY_PUSH_REMEDY_PENDING if verdict == "pending" else READY_PUSH_REMEDY_GREEN) % way


def _ready_push_branches(args, where: str, overrides):
    """(names, archive_only): the branches this `git push` writes, an unreadable one left out, and whether every destination
    is an archive name. An archive-only push can hold no ready pull request, so it reads nothing."""
    found = push_destinations(args, where, overrides)
    names = [name for name in found if name and not name.startswith(ARCHIVE_PREFIX)]
    return names, bool(found) and all(name and name.startswith(ARCHIVE_PREFIX) for name in found)


def ready_push_hit(stripped: str, cwd: str, read_verb):
    """None, or ("deny", reason, matched) for a push to the branch of a ready pull request whose run is running, queued or
    green, or ("warn", line, "") when the pull request read failed and the push passes. `read_verb(subcommand, args)` is
    guard.py's test for a dry run, which writes nothing. One list read serves every push of the call."""
    pulls = {}  # where -> (host, open pull requests) or the failure text: one read per folder
    warning = None
    pin_warning = None  # an unknown pin string is reported, and never loosens the judgment
    hung = False  # the first hung read ends the reads of this call: the rest of the pushes are unchecked
    for segment in split_segments(stripped):
        if hung or merge_tool_args(segment) is not None:
            continue
        for args, where, overrides in _push_calls(segment, stripped, cwd):
            if not where or read_verb("push", args) or not uses_merge_tool(where):
                continue
            branches, archive_only = _ready_push_branches(args, where, overrides)
            if hung or archive_only or runs_no_ci(where):  # a repo that runs no CI has no run to cancel
                continue
            if where not in pulls:
                pulls[where] = _ready_push_pulls(where)
                pin = pinned_required(where)
                if isinstance(pin, UnknownPin) and pin_warning is None:
                    pin_warning = READY_PUSH_PIN_WARNING % pin.reason()
            host, rows = pulls[where]
            if host is None:
                hung = isinstance(rows, HungCause)
                if warning is None:
                    warning = ("warn", READY_PUSH_WARNING % cap_safe(rows, 120), "")
                continue
            for number, info in rows:
                same_repo = info["head_repo"] in (None, info["base_repo"])
                if info["branch"] in branches and not info["draft"] and same_repo:
                    verdict, detail = _ready_push_run(host, number, info["head"])
                    if verdict == "unknown":
                        if warning is None:
                            warning = ("warn", READY_PUSH_WARNING % cap_safe(detail, 120), "")
                        if isinstance(detail, HungCause):
                            hung = True
                            break
                    elif verdict != "red":
                        state = "running or queued" if verdict == "pending" else "finished green"
                        return "deny", READY_PUSH_REASON % (number, state, ready_push_remedy(number, verdict)), "push to ready #%d" % number
    if pin_warning:
        return ("warn", warning[1] + "; " + pin_warning, "") if warning else ("warn", pin_warning, "")
    return warning


def _ready_push_pulls(where: str, repo: str = ""):
    """(host, [(number, pull request fields)]) of the open pull requests, or (None, why) when the read cannot run. `repo` is the
    OWNER/NAME a `-R` flag names; empty reads the repo of `where`."""
    module = merge_module()
    if module is None:
        return None, "the merge tool could not be loaded"
    pinned = pinned_required(where)
    required = "protection" if isinstance(pinned, UnknownPin) else pinned or "protection"  # an unread pin judges the push as on main: the list read needs no pin, and ready_push_hit reports the string
    try:
        host = module.Host(required=required, cwd=os.path.normpath(where), repo=repo or None)
        return host, host.open_prs()
    except Exception as e:  # a hang, a Stop, a missing gh, malformed JSON: all unread
        return None, read_cause(e)


def _ready_push_run_id(row):
    """The workflow run id in a check row's job link (`/actions/runs/<id>/job/<id>`), or None when the row has no such link."""
    m = re.search(r"/actions/runs/(\d+)/", row.get("details_url") or row.get("html_url") or "")
    return m.group(1) if m else None


def _ready_push_run(host, number: int, head: str):
    """(verdict, detail) of the ready pull request's head, from one read of its check runs: "red" when a job failed or timed out
    in the run that carries the rollup job (any run, when none carries it; the push may fix it, even while the run goes on), "pending" for any other state, including no job reported yet, and
    "unknown" with the cause when the read cannot run."""
    try:
        rows = host.pages(f"commits/{head}/check-runs", "check_runs")
    except Exception as e:  # a hang, a Stop, a missing gh, malformed JSON: all unread
        return "unknown", read_cause(e)
    gating = {_ready_push_run_id(r) for r in rows if r.get("name") == REQUIRED_CHECK}  # the run that carries the rollup job
    counted = [r for r in rows if _ready_push_run_id(r) in gating] if gating else rows  # another run's red row, or a row with no run link, is not the gating run's
    if any(r.get("status") == "completed" and r.get("conclusion") in READY_PUSH_RED for r in counted):
        return "red", ""
    done = rows and all(r.get("status") == "completed" for r in rows)
    return ("green" if done else "pending"), ""


# ---- a manual workflow run on the head of an open pull request (rule dispatch-pr-head)
# A BANDAID. The cause is that the merge tool counts a workflow_dispatch run on a pull request's head as that pull request's own run
# (Host.runs reads every event; judge_runs keeps the newest run per workflow), so a red manual run blocks the merge until the head
# moves. This guard stops the mistake that makes the run; the merge tool's counting is the owner's to change.
# `gh workflow run <workflow> --ref X` is refused when X, or a local origin branch at X's commit, is the head of an open pull request
# (a draft too) whose head already shows any run: queued, in progress or completed, a skipped one too. A head that shows no run is
# allowed. A failed read is allowed, with one stderr line, as ready-pr-push allows it
# (decision dispatch-not-on-pr-head). No tag form, and no `gh api .../dispatches` form.
# A ref of `$(git branch --show-current)` or `$(git rev-parse --abbrev-ref HEAD)` is read as the folder's current branch, with git. Any
# other ref that holds `$` or a backtick cannot be read: it is allowed with one stderr line and no gh call.
# `-R <repo>` names the repo to gate on: the folder's merge-tool stamp is not read for it, and the open-pull-request list is the gate.
# Cost: nothing is read unless a segment is `gh workflow run` with a ref that is not main or master. Then, in a repo that uses the merge
# tool and runs CI, or in the repo `-R` names: local git reads (the folder's current branch, the default-branch lookup, the ref's tracking commit), one
# open-pull-request list read (a gh call per 100 open pull requests, one for a repo with 100 or fewer), and one run-list read per matched
# pull request head, so two gh calls for the one pull request a ref names. Each gh read stops only on a hang, and the first hung one ends them. No timer, no process left running.
DISPATCH_VALUE_FLAGS = ("-f", "-F", "--raw-field", "--field")  # flags whose next word is an input, never the ref
DISPATCH_REPO_NAME = re.compile(r"^(?:https?://)?(?:[^/\s]+/)?([^/\s]+/[^/\s]+?)(?:\.git)?/?$")  # OWNER/NAME, HOST/OWNER/NAME or a URL
DISPATCH_BRANCH_READS = {  # the two refs read as the folder's current branch, and the git read that answers each
    "$(git branch --show-current)": ("branch", "--show-current"),
    "$(git rev-parse --abbrev-ref HEAD)": ("rev-parse", "--abbrev-ref", "HEAD"),
}
DISPATCH_PR_HEAD_REASON = (
    "Rule (Git, manual runs): this manual run goes to a ref whose commit is the head of open pull request #%s, and that head already "
    "shows a run: queued, in progress or completed. The run's check runs attach to that commit, and the merge reads every check run on the head, so a red job "
    "in this run blocks that merge until the head moves. "
    "Remedy: to run these jobs on the same code, make a new branch for this run with one empty commit on top "
    "(`git commit --allow-empty`), push it, run the workflow on that new branch, and delete that branch when the run ends. "
    "A new branch at the same commit does not help: it marks the same commit. "
    "The new branch is not on main, so deleting it goes through the archive push and leaves an archive branch. "
    "(decision dispatch-not-on-pr-head) "
    + COMPLY_TAIL
)
DISPATCH_PR_HEAD_WARNING = "dispatch-pr-head: the %s read failed (%s), so the manual run is allowed unchecked (decision dispatch-not-on-pr-head)"
DISPATCH_REF_WARNING = "dispatch-pr-head: the ref of this manual run cannot be read, so the manual run is allowed unchecked (decision dispatch-not-on-pr-head)"


def _dispatch_call(rest):
    """(ref, repo) of a `gh workflow run` call read by gh_call_of, else None. The last `--ref`, `--ref=X`, `-r X`, `-rX` or `-r=X`
    wins. A `-f ref=X` input is an input, never the ref. `repo` is the `-R` value, or "" when the call names none."""
    if rest[:2] != ["workflow", "run"]:
        return None
    args = rest[2:]
    if "-h" in args or "--help" in args:
        return None  # help runs nothing
    ref = repo = ""
    index = 0
    while index < len(args):
        arg = args[index]
        taken = _gh_root_repo_flag(args, index)
        if taken == 2:
            repo = args[index + 1] if index + 1 < len(args) else ""
        elif taken == 1:
            repo = arg.split("=", 1)[1] if arg.startswith("--repo=") else arg[2:].removeprefix("=")
        elif arg in ("--ref", "-r"):
            ref = args[index + 1] if index + 1 < len(args) else ""
            taken = 2
        elif arg.startswith("--ref="):
            ref = arg[len("--ref="):]
        elif arg.startswith("-r") and not arg.startswith("--"):
            ref = arg[2:].removeprefix("=")
        elif arg in DISPATCH_VALUE_FLAGS:
            taken = 2
        index += taken or 1
    found = DISPATCH_REPO_NAME.match(repo)
    return ref, found.group(1) if found else repo


def _dispatch_ref(where: str, ref: str):
    """The branch name the call's ref reads as, or None when it cannot be read. `refs/heads/` is dropped. The two current-branch
    substitutions read the folder's branch with git (None when git answers nothing, such as a detached HEAD); any other ref with
    `$` or a backtick is a shell word the guard cannot resolve."""
    ref = " ".join(ref.split())
    if ref in DISPATCH_BRANCH_READS:
        found = _git(where, *DISPATCH_BRANCH_READS[ref])
        name = found.stdout.strip() if found is not None and found.returncode == 0 else ""
        return name if name and name != "HEAD" else None
    if "$" in ref or "`" in ref:
        return None
    return ref.removeprefix("refs/heads/")


def _dispatch_matches(where: str, ref: str, rows):
    """The (number, head) of each open pull request the ref names, branch match first: the one whose branch is the ref in this repo
    (a fork's pull request on the same name does not match), and the one whose head is the commit of the local origin branch of that
    name. One local git read, for the second."""
    found = _git(where, "rev-parse", "--verify", "--quiet", "refs/remotes/origin/%s^{commit}" % ref)
    tip = found.stdout.strip() if found is not None and found.returncode == 0 else ""
    hits = [(n, i["head"]) for n, i in rows if i["branch"] == ref and i["head_repo"] in (None, i["base_repo"])]
    hits += [(n, i["head"]) for n, i in rows if tip and i["head"] == tip and (n, i["head"]) not in hits]
    return hits


def _dispatch_run_shown(host, head: str):
    """(True or False, "") when the head's run list says whether it shows a run, of any status, else (None, why) when the read cannot run."""
    try:
        runs = host.runs(head)
    except Exception as e:  # a hang, a Stop, a missing gh, malformed JSON: all unread
        return None, read_cause(e)
    return bool(runs), ""


# ---- a pull request body left empty or a placeholder (rule pr-body-empty-edit-guard)
#
# Mistake: a session sends an empty body, or the lone word PLACEHOLDER, to `gh pr create`, `gh pr edit`, or the MCP
# create or update tool (a lane sent "PLACEHOLDER" as #1969's whole body, Nov 8). Harm: the lines the merge tool and CI
# read from the body (`Drops-lines:`, the session link) are lost. Decision blank-pr-body-refused holds the limits.
# Cost: a substring test per shell call; a call with `gh` and `pr` text is split and tokenized; a `--body-file` call
# reads at most MESSAGE_FILE_MAX characters of one file; an MCP create or update call tests its body string. No process,
# no log beyond a refusal's line, no timer.
PR_BODY_PLACEHOLDER = "placeholder"
PR_BODY_REASON = (
    "Rule (Git): this call leaves the pull request body empty or a lone placeholder, so the lines the body holds are lost. "
    "Remedy: pass the whole new body (read the live one first), or leave the body out of the call. "
    "(decision blank-pr-body-refused, a pull request body is never blanked)"
)


def _blank_body(text: str) -> bool:
    return text.strip().casefold() in ("", PR_BODY_PLACEHOLDER)


def blank_pr_body(segment: str, where, earlier) -> str:
    """"create" or "edit" when a `gh pr create|edit` segment (or a `sh -c` script holding one) leaves the body blank,
    else "". The last body value wins. A body file is read from `where`, and passes when it cannot be read, when `where`
    is unknown and the name is relative, or when an `earlier` segment of the call names it (that segment may write it)."""
    tokens = segment_tokens(segment) or []
    script = inline_script(tokens) if tokens else ""
    if script:
        parts = split_segments(script)
        for number, part in enumerate(parts):
            found = blank_pr_body(part, where, list(earlier) + parts[:number])
            if found:
                return found
        return ""
    rest = gh_call_of(segment)
    if rest is None or rest[:1] != ["pr"] or rest[1:2] not in (["create"], ["edit"]) or "--help" in rest:
        return ""
    import guard_cite  # a later family, read at call time: the one reader of a call's body flags
    import guard_env  # a later family, read at call time: the one home of what an environment file is
    texts, files, _stdin = guard_cite.message_sources(rest[2:], rest[1])
    if texts and _blank_body(texts[-1]):
        return rest[1]
    name = files[-1] if files else ""
    if not name or guard_env.is_env(name) or any(name in part for part in earlier):
        return ""
    if where is None and not os.path.isabs(name):
        return ""
    path = os.path.normpath(_absolute(name, where))
    try:
        if not os.path.isfile(path):
            return ""
        with open(path, encoding="utf-8", errors="replace") as handle:
            return rest[1] if _blank_body(handle.read(guard_cite.MESSAGE_FILE_MAX)) else ""
    except OSError:
        return ""


def pr_body_hit(call):
    """Refuse a shell call that leaves a pull request body blank (rule pr-body-empty-edit-guard)."""
    stripped = getattr(call, "stripped", None)
    if not stripped or "gh" not in stripped or "pr" not in stripped:
        return
    ends = []
    segments = split_segments(stripped, ends)
    for number, segment in enumerate(segments):
        found = blank_pr_body(segment, dir_before_segment(segments, number, call.cwd, ends), segments[:number])
        if found:
            guard_core.refuse(call.tool, "deny", "pr-body-empty-edit-guard", PR_BODY_REASON, "gh pr %s" % found)


def hit(call):
    """Refuse an MCP create or update call whose body field is blank (rule pr-body-empty-edit-guard). A call with no body
    field passes, as a gh call with no body flag does."""
    if call.tool not in (CREATE_PR_MCP_TOOL, READY_PAGE_MCP_TOOL) or not isinstance(call.tool_input, dict):
        return
    body = call.tool_input.get("body")
    if isinstance(body, str) and _blank_body(body):
        guard_core.refuse(call.tool, "deny", "pr-body-empty-edit-guard", PR_BODY_REASON, "blank body field")


def mail_header_hit(call):
    """Refuse a Bash or PowerShell call whose `mail send` body opens with a header stamp that is wrong for the clock
    (rule message-time-matches-clock): the same text test as a send_message, on the body hooks/send_text.py reads.
    Cost: one substring test per call, then one shlex pass over a call that names `send`. Fails open."""
    raw = getattr(call, "raw", None)
    if not raw or "send" not in raw:
        return
    try:
        import send_text
        bodies = send_text.send_texts(call.payload)
    except Exception:
        return
    for body in bodies:
        stamped = header_text_hit(body)
        if stamped:
            guard_core.refuse(call.tool, "deny", "message-time-matches-clock", stamped[1], stamped[0])


def shell_hit(call):
    """The family's shell rules, in order."""
    pr_body_hit(call)
    dispatch_hit(call)
    mail_header_hit(call)


def dispatch_hit(call):
    """Refuse a `gh workflow run` whose ref is the head of an open pull request that shows a run (rule dispatch-pr-head).
    A failed read, or a ref the guard cannot read, lets the call through with one stderr line."""
    stripped = getattr(call, "stripped", None)
    if not stripped or "workflow" not in stripped:
        return
    pulls = {}  # (folder, repo) -> (host, open pull requests) or the failure text: one list read per folder and repo
    warning = None
    hung = False  # the first hung read ends the reads of this call
    for segment in split_segments(stripped):
        if hung:
            break
        rest = None if merge_tool_args(segment) is not None else gh_call_of(segment)
        found = _dispatch_call(rest) if rest else None
        if not found or not found[0]:
            continue
        repo = found[1]
        where = push_target(segment, stripped, call.cwd)[0]
        if repo:  # the repo `-R` names is the gate: the folder's stamp says nothing about it
            where = where or call.cwd
        elif not where or not uses_merge_tool(where) or runs_no_ci(where):
            continue
        ref = _dispatch_ref(where, found[0])
        if ref is None:
            warning = warning or DISPATCH_REF_WARNING
            continue
        if ref in DEFAULT_BRANCH_FALLBACK or ref == resolve_default_base(where):
            continue
        if (where, repo) not in pulls:
            pulls[where, repo] = _ready_push_pulls(where, repo)
        host, rows = pulls[where, repo]
        if host is None:
            hung = isinstance(rows, HungCause)
            warning = warning or DISPATCH_PR_HEAD_WARNING % ("pull request list", cap_safe(rows, 120))
            continue
        for number, head in _dispatch_matches(where, ref, rows):
            shown, why = _dispatch_run_shown(host, head)
            if shown:
                guard_core.refuse(call.tool, "deny", "dispatch-pr-head", DISPATCH_PR_HEAD_REASON % number, "manual run on #%s" % number)
            elif shown is None:
                warning = warning or DISPATCH_PR_HEAD_WARNING % ("workflow run list", cap_safe(why, 120))
                if isinstance(why, HungCause):
                    hung = True
                    break
    if warning:
        print(warning, file=sys.stderr)


# ---- a lane commit of the generated records page (decision records-index-at-merge)
#
# Where the repo tracks the page, it is rebuilt only at merge. Where the base's .gitignore lists it (the page lives on the
# branch `pages`) and the base holds none, a commit that holds a page git stages (a tracked one, or one `git add -f`
# reaches) is refused too, unless it equals HEAD's or origin/<base>'s page. A first adoption (no page, no ignore line) is no hit.
# A forced add that reaches an untracked page counts with no file on disk yet, since an earlier segment of the same call
# (the generator) may write it after the hook has read the tree. `add -A`, `add -f src`, `git rm` and a merge that drops the page pass.
# A commit that finishes a merge of the base into a lane that edited a page the base removed (a modify/delete conflict) is refused when it
# keeps the page, for each page of IGNORED_PAGES: the page is in the commit's index, or an earlier `git add` in the call reaches it, MERGE_HEAD lacks
# it, and the base lists and lacks it (`_merge_keeps_ignored_page`). The page is no copy of HEAD's or the base's: it would put the page back on main.
# The remedy is `git rm <page>`: an earlier `git rm` of the page in the same call takes it out of what `git add -A` reaches (`git rm <pages> && git add -A && git commit` passes), until a later
# `git add` names it again or the generator runs; a `git rm` segment costs one `git rev-parse --show-toplevel`. A plain commit on a lane that inherited the page and edited none is no hit. Not read: `git merge --continue`;
# `lint/hook_catalog.py --check` refuses a tree that tracks a page its own .gitignore lists, so CI backstops that form and the revert that restores a page.
# Cost: a commit in a repo whose base has no page adds one `git ls-files` (a tracked-page read, and a page's hash when the working
# copy rides in); the base's .gitignore (one `git ls-tree`, then one `git cat-file`) and the lint import are read only when that commit holds a page of its own.
# A failed read of the base's .gitignore (a path that exists and cannot be read, or no lint folder) refuses; a base with no .gitignore is no hit.
# Any commit also adds one `git rev-parse MERGE_HEAD`; the page reads below it (`ls-files`, `ls-tree`, the base's .gitignore) run only inside a merge.
# The commit is refused when the page it would hold differs from
# HEAD's page, the base tip's page AND origin/<base>'s page: a merge of the base into the lane brings
# the base's page, so it passes. The base is `resolve_default_base`, read at its TIP. A merge that brought
# a page the base has since moved past also passes: the page equals MERGE_HEAD's page by exact blob id, and
# one of two holds. MERGE_HEAD is on origin/<base>'s first-parent line (`rev-list --first-parent`), so a
# branch merged into the base is no pass. Or some best merge base of HEAD and MERGE_HEAD (`merge-base --all`,
# more than one after a criss-cross merge) is no ancestor of origin/<base> (`merge-base --is-ancestor` exits
# 1): the lane is stacked on a branch main has not merged, and MERGE_HEAD is that branch moved on. A lane cut
# from main has every best base on main, so it gets no pass from the second. Those reads run only on the path
# that would refuse. A failed merge-base read, or an is-ancestor exit other than 0 or 1, gives no stacked
# pass for that base and falls through to the first-parent test, which refuses unless MERGE_HEAD is on the
# base's first-parent line. A failed rev-parse or rev-list read refuses. The stacked clause cannot tell the
# lane's base from a sibling lane that shares its unmerged history: a sibling's page passes the same way,
# and the merge tool rebuilds the page before ready.
# A rebuilt page, a page of a merge of any other commit, and a page taken after the merge state is gone
# are refused.
# The hook runs BEFORE the shell chain, so `commit -a` (a tracked page), `commit <page>` and a `git add`
# that reaches the page earlier in the same command read the working tree, and any other commit reads
# the index. A commit that names paths (`--`, --only) holds only those paths. A non-git segment whose
# command word is `hook_catalog.py`, or a python interpreter whose script is `hook_catalog.py`, rewrites
# the page unless it has `--check` or `--print`. A later commit that reaches the page is then refused
# with no page id compared, while the base has a page. The rule acts only when the base tip's page
# opens with the generated header, so a hand-written page is no hit. Any read that fails is no hit. Limits: a
# `sh -c` script and `python -m` are not read, and `commit --include` is judged as `commit <paths>`.
RECORDS_PAGE = "docs/records.md"
RECORDS_HEADER = "# Records index\n"   # the first line of RECORDS_INTRO in lint/hook_catalog.py
IGNORED_PAGES = (RECORDS_PAGE, "docs/catalog.md")   # the generated pages the base keeps off main (hook_catalog GENERATED_PAGES); a literal, as RECORDS_PAGE is, so a commit that needs no ignore read imports no lint module
RECORDS_PAGE_REASON = (
    "Rule (Git): this commit changes docs/records.md. Where the repo tracks the page, the merge tool rebuilds it at "
    "merge and a lane never commits a change to it; a merge of the base into the lane brings the base's own page, and "
    "that is allowed. Where the base's .gitignore lists the page, CI writes it to the branch `pages` and nobody commits "
    "it. Remedy: drop the page from this commit, and leave the rebuild to the merge (or to CI where the page is listed). "
    "A commit that deletes the page is allowed only when the same commit's .gitignore lists docs/records.md: add that "
    "line, or restore the page. A commit that finishes a merge of the base and keeps docs/records.md or docs/catalog.md, "
    "which the base's .gitignore lists and the base lacks, puts the page back on main. Remedy: `git rm` the page "
    "this refusal names, then commit again."
)
_COMMIT_VALUE_LETTERS = "mFCct"   # short commit flags whose value is the rest of the token, or the next
_COMMIT_VALUE_FLAGS = {"--message", "--file", "--reuse-message", "--reedit-message", "--fixup",
                       "--squash", "--template", "--author", "--date", "--cleanup", "--trailer",
                       "--pathspec-from-file"}
_ADD_ALL_FLAGS = {"-A", "--all", "-u", "--update"}


def _commit_shape(args):
    """Return (all_flag, pathspecs) of a `git commit` call: `-a` or `--all` (also in a short
    cluster such as `-am`), and the pathspecs. A value flag's value is never a pathspec, and neither is a shell
    redirection (`2>&1`, `>out`, `< in`): it names a stream, not a path. A pipe or `&&` already ended the segment."""
    all_flag, specs, index, only_paths = False, [], 0, False
    while index < len(args):
        arg = args[index]
        skipped = redirect_width(args, index)
        if skipped:
            index += skipped
            continue
        index += 1
        if only_paths:
            specs.append(arg)
        elif arg == "--":
            only_paths = True
        elif arg == "--all":
            all_flag = True
        elif arg in _COMMIT_VALUE_FLAGS:
            index += 1
        elif arg.startswith("--") or arg.startswith("<<"):   # a heredoc header (`-F - <<EOF`) is no pathspec
            continue
        elif arg.startswith("-") and len(arg) > 1:
            for at, letter in enumerate(arg[1:], 1):
                if letter == "a":
                    all_flag = True
                elif letter in _COMMIT_VALUE_LETTERS:
                    index += 1 if at == len(arg) - 1 else 0
                    break
        else:
            specs.append(arg)
    return all_flag, specs


def _add_shape(args):
    """Return (whole_tree, pathspecs) of a `git add` call. Whole tree: `-A`, `--all`, `-u` or
    `--update` with no pathspec."""
    flags = [a for a in args if a.startswith("-") and a != "--"]
    specs = [a for a in args if not a.startswith("-") and a != "--"]
    whole = any(f in _ADD_ALL_FLAGS or (not f.startswith("--") and set(f[1:]) & set("Au")) for f in flags)
    return whole and not specs, specs


def _names_page(specs, where, top, rel=RECORDS_PAGE):
    """True when a pathspec, read from `where`, names the file REL (the page by default), a folder above it, or a glob over it."""
    page = os.path.normcase(os.path.realpath(os.path.join(top, rel)))
    for spec in specs:
        if spec.startswith(":"):   # pathspec magic: not read, so it may name the page
            return True
        full = os.path.normcase(os.path.realpath(os.path.join(where, spec)))
        if page == full or page.startswith(full.rstrip(os.sep) + os.sep):
            return True
        if any(mark in spec for mark in "*?[") and fnmatch.fnmatch(page, full):
            return True
    return False


def _page_ids(top, base):
    """Return the page's blob ids at HEAD, at `base` and at `origin/<base>`: an id, '' for no page,
    None for a failed read."""
    out = []
    for rev in ("HEAD", base, base if base.startswith("origin/") else "origin/" + base):
        done = _git(top, "ls-tree", rev, "--", RECORDS_PAGE)
        if done is None or done.returncode != 0:
            out.append(None)
        else:
            out.append(done.stdout.split()[2] if done.stdout.strip() else "")
    return out


def _page_tracked(top):
    done = _git(top, "ls-files", "--", RECORDS_PAGE)
    return done is not None and done.returncode == 0 and bool(done.stdout.strip())


_GENERATOR = "hook_catalog.py"
_GENERATOR_READS = {"--check", "--print"}   # the two modes that write no page
_PYTHON_VALUE_FLAGS = {"-X", "-W"}


def _is_python(word):
    word = word.lower()
    word = word[:-4] if word.endswith(".exe") else word
    return word in ("py", "python") or (word.startswith("python") and word[6:].replace(".", "").isdigit())


def _runs_generator(segment):
    """True when the segment's command word is lint/hook_catalog.py, or a python interpreter whose
    script argument is it, and it has neither `--check` nor `--print`. The caller passes no git call."""
    tokens = list(segment_tokens(segment) or [])
    index = resolve_command(tokens) if tokens else None
    if index is None:
        return False
    word, rest = basename(tokens[index]), tokens[index + 1:]
    if _is_python(word):
        while rest and rest[0].startswith("-"):
            flag = rest.pop(0)
            if flag in ("-c", "-m", "-"):
                return False
            if flag in _PYTHON_VALUE_FLAGS and rest:
                rest.pop(0)
        if not rest:
            return False
        word, rest = basename(rest[0]), rest[1:]
    return word == _GENERATOR and not _GENERATOR_READS & set(rest)


def _merge_head_page(top, base):
    """The blob id of the page at MERGE_HEAD when a merge is in progress and one of two holds, else ''.
    (1) Some best merge base of HEAD and MERGE_HEAD is no ancestor of origin/<base>: the lane is stacked on
    a branch that main has not merged, and MERGE_HEAD is that branch moved on. (2) MERGE_HEAD is a commit on
    origin/<base>'s first-parent line (a past base tip). A merge-base read with no answer, or an
    is-ancestor exit other than 0 or 1, gives no stacked pass for that base and falls through to (2). A
    failed rev-parse or rev-list read gives ''."""
    # One read gives MERGE_HEAD's commit and its page: it fails when no merge is in progress.
    done = _git(top, "rev-parse", "MERGE_HEAD", "MERGE_HEAD:" + RECORDS_PAGE)
    ids = done.stdout.split() if done is not None and done.returncode == 0 else []
    if len(ids) != 2:
        return ""
    origin = base if base.startswith("origin/") else "origin/" + base
    meet = _git(top, "merge-base", "--all", "HEAD", "MERGE_HEAD")
    for best in meet.stdout.split() if meet is not None and meet.returncode == 0 else []:
        seen = _git(top, "merge-base", "--is-ancestor", best, origin)
        if seen is not None and seen.returncode == 1:   # 1 is "not an ancestor"; 0 is one, other is a failure
            return ids[1]
    line = _git(top, "rev-list", "--first-parent", origin)   # one id per base tip, newest first
    return ids[1] if line is not None and line.returncode == 0 and ids[0] in line.stdout.split() else ""


def _commit_page_id(top, working):
    """The blob id of the page the commit will hold: the working tree's (as `git add` would store
    it) or the index's. '' for no page, None for a failed read or an unmerged page."""
    if working:
        path = os.path.join(top, RECORDS_PAGE)
        if not os.path.isfile(path):
            return ""
        done = _git(top, "hash-object", "--path=" + RECORDS_PAGE, "--", path)
        return done.stdout.strip() if done is not None and done.returncode == 0 and done.stdout.strip() else None
    done = _git(top, "ls-files", "-s", "--", RECORDS_PAGE)
    if done is None or done.returncode != 0:
        return None
    rows = done.stdout.splitlines()
    return "" if not rows else (rows[0].split()[1] if len(rows) == 1 else None)


def _hook_catalog():
    """The lint/hook_catalog module, the one home of `gitignore_lists`. ImportError when this copy of the hooks has no lint folder."""
    lint = lint_dir()
    if lint not in sys.path:
        sys.path.append(lint)
    import hook_catalog
    return hook_catalog


def _base_lists_page(top, base, rel=RECORDS_PAGE):
    """True when the root .gitignore at the base tip lists `rel`: a repo whose page lives on the branch `pages`. False when it does not,
    a base with no .gitignore (first adoption) included. None when the read cannot be answered, a missing lint folder included: the caller
    refuses on None, as `_commit_lists_page` does."""
    try:
        have = _git(top, "ls-tree", "--name-only", base, "--", ".gitignore")
        if have is None or have.returncode != 0:
            return None
        if not have.stdout.strip():
            return False
        done = _git(top, "cat-file", "-p", base + ":.gitignore")
        return None if done is None or done.returncode != 0 else _hook_catalog().gitignore_lists(done.stdout, rel)
    except ImportError:
        return None


def _merge_keeps_ignored_page(top, base, added):
    """The first page of IGNORED_PAGES that a commit finishing a merge would keep though the merge removes it, else ''. `added`: the pages an earlier
    `git add` in the same call reaches. The page is kept when it is in the index at stage 0 (resolved by an earlier call), or still unmerged (a
    modify/delete conflict) and `added` reaches it. The merge removes it when MERGE_HEAD lacks it, and the base lists it and holds none. A failed read is no hit,
    except the base's .gitignore read (`_base_lists_page`)."""
    merging = _git(top, "rev-parse", "-q", "--verify", "MERGE_HEAD")
    if merging is None or merging.returncode != 0:
        return ""
    for rel in IGNORED_PAGES:
        rows = _git(top, "ls-files", "-s", "--", rel)
        if rows is None or rows.returncode != 0 or not rows.stdout.strip():
            continue
        if {row.split()[2] for row in rows.stdout.splitlines() if len(row.split()) > 2} != {"0"} and rel not in added:
            continue
        theirs, ours = _git(top, "ls-tree", "MERGE_HEAD", "--", rel), _git(top, "ls-tree", base, "--", rel)
        if any(r is None or r.returncode != 0 or r.stdout.strip() for r in (theirs, ours)):
            continue
        if _base_lists_page(top, base, rel) is not False:
            return rel
    return ""


def _add_forces(args):
    """True when a `git add` call carries `-f` or `--force` (also in a short cluster such as `-fA`): it stages a page that .gitignore lists."""
    return any(a == "--force" or (a.startswith("-") and not a.startswith("--") and "f" in a[1:]) for a in args)


def _commit_lists_page(top, where, specs, all_flag, staged_ignore=False):
    """True when the root .gitignore the commit will hold lists the page: an exact line and no later `!` line, read by
    lint/hook_catalog.py `gitignore_lists`, the one home of that rule. The copy depends on the commit's form. A commit
    with paths holds the working copy when a path names .gitignore, else HEAD's. `-a` holds the working copy of a
    tracked .gitignore, even after `git rm` of the page. An earlier `git add` in the same call that reaches .gitignore
    (`add -A`, `add .`, `add .gitignore`) makes any commit without paths hold the working copy. Any other commit holds
    the index's. False (a refusal) when the file, the reader, or the read that says which copy the commit holds cannot
    be answered."""
    try:
        hook_catalog = _hook_catalog()
        if specs:
            source = "working" if _names_page(specs, where, top, ".gitignore") else "HEAD"
        elif staged_ignore:
            source = "working"
        elif all_flag:
            tracked = _git(top, "ls-files", "--", ".gitignore")
            if tracked is None or tracked.returncode != 0:
                return False
            source = "working" if tracked.stdout.strip() else "index"
        else:
            source = "index"
        if source == "working":
            with open(os.path.join(top, ".gitignore"), encoding="utf-8-sig") as handle:
                return hook_catalog.gitignore_lists(handle.read(), RECORDS_PAGE)
        done = _git(top, "cat-file", "-p", "HEAD:.gitignore" if source == "HEAD" else ":.gitignore")
        return done is not None and done.returncode == 0 and hook_catalog.gitignore_lists(done.stdout, RECORDS_PAGE)
    except (ImportError, OSError, UnicodeDecodeError):
        return False


def records_page_hit(stripped: str, cwd: str) -> str:
    """Return the commit when it would hold a records page that is none of HEAD's, the base tip's,
    origin/<base>'s and MERGE_HEAD's (`_merge_head_page` says when MERGE_HEAD's page counts), else ''. Each segment is judged from its own command word."""
    staged = generated = False   # an earlier `git add` reaches the page / an earlier segment rewrites it
    staged_ignore = False   # an earlier `git add` reaches the root .gitignore, so the commit holds its working copy
    forced = False   # an earlier `git add -f` reaches the page, so it stages a page that .gitignore lists
    added = set()   # the pages of IGNORED_PAGES an earlier `git add` reaches
    removed = set()   # the pages of IGNORED_PAGES an earlier `git rm` takes off the tree and nothing since has put back
    for segment in split_segments(stripped):
        call = git_call_of(segment) if segment.strip() else None
        if call is None or call[0] not in ("add", "commit", "rm"):
            if call is None and bool(segment.strip()) and _runs_generator(segment):
                generated = True
                removed.clear()   # the generator writes the pages again, so a later `git add -A` reaches them
            continue
        c_target = _segment_git_c_target(segment_tokens(segment) or [])
        root = command_root(stripped, cwd)
        where = _absolute(c_target, root) if c_target is not None else root
        done = _git(where, "rev-parse", "--show-toplevel") if where and os.path.isdir(where) else None
        if done is None or done.returncode != 0 or not done.stdout.strip():
            continue
        top = os.path.normpath(done.stdout.strip())
        if call[0] == "rm":
            # A page `git rm` takes off the tree is no page a later `git add -A` reaches, and no page the commit keeps. `-n` removes nothing.
            if not any(a in ("-n", "--dry-run") for a in call[1]):
                gone = {rel for rel in IGNORED_PAGES if _names_page(_add_shape(call[1])[1], where, top, rel)}
                removed |= gone
                added -= gone
            continue
        if call[0] == "add":
            whole, specs = _add_shape(call[1])
            staged = staged or whole or _names_page(specs, where, top)
            staged_ignore = staged_ignore or whole or _names_page(specs, where, top, ".gitignore")
            forced = forced or (_add_forces(call[1]) and (whole or _names_page(specs, where, top)))
            named = {rel for rel in IGNORED_PAGES if _names_page(specs, where, top, rel)}
            added |= {rel for rel in IGNORED_PAGES if rel in named or (whole and rel not in removed)}
            removed -= named   # a page named again after the `git rm` is put back
            continue
        all_flag, specs = _commit_shape(call[1])
        # The working tree's page rides in when a path names it, or (no paths) an add reached it, or
        # `-a` meets a tracked page. A commit with paths ignores the index.
        working = _names_page(specs, where, top) if specs else staged or (all_flag and _page_tracked(top))
        working = working and RECORDS_PAGE not in removed   # the commit holds the page's removal, not its working copy
        if specs and not working:
            continue
        base = resolve_default_base(top)
        if base is None:
            continue
        kept = _merge_keeps_ignored_page(top, base, added)
        if kept:
            return "git commit " + kept
        head_id, base_id, origin_id = _page_ids(top, base)
        if head_id is None or base_id is None:   # a failed read: no hit
            continue
        if not base_id:
            # A base with no page and no ignore line is the first adoption: no hit. A base whose .gitignore lists the page keeps it on
            # the branch `pages`, so a commit that holds a page of its own brings it back. Only a page git would stage counts: a tracked
            # one, or one an earlier `git add -f` reaches. An ignored file on disk that `add -A` skips is no hit.
            held = _commit_page_id(top, working and (forced or _page_tracked(top)))
            if held and held not in (head_id, origin_id) and _base_lists_page(top, base) is not False:
                return "git commit " + RECORDS_PAGE
            # The hook runs before an earlier segment writes the page (`hook_catalog.py && git add -f docs/records.md && git commit`),
            # so a forced add that reaches an untracked page counts even with no file on disk yet. A tracked page that is gone stages
            # its removal, which is no hit.
            if held == "" and working and forced and not head_id and not _page_tracked(top) and _base_lists_page(top, base) is not False:
                return "git commit " + RECORDS_PAGE
            continue
        opens = _git(top, "cat-file", "-p", base_id)   # a hand-written page is no generated page: no hit
        if opens is None or opens.returncode != 0 or not opens.stdout.startswith(RECORDS_HEADER):
            continue
        if generated and working:
            return "git commit " + RECORDS_PAGE
        page_id = _commit_page_id(top, working)
        if page_id is not None and page_id not in (head_id, base_id, origin_id):
            if page_id == "" and _commit_lists_page(top, where, specs, all_flag, staged_ignore):   # a delete of a page the commit moves off the tree
                continue
            if not page_id or page_id != _merge_head_page(top, base):
                return "git commit " + RECORDS_PAGE
    return ""


# ---- conflict-markers: a Bash `git commit` or `git push` that would carry a leftover conflict marker
#
# The hook runs before the chain, so it cannot see what an earlier segment does to the tree. A commit, or
# a `merge`, `rebase` or `cherry-pick` with `--continue` (each commits the index), is judged only when
# every earlier segment is a git add, a git commit (judged on its own), a git read (status, diff, log,
# show), `true`, `false` or `cd`; after any other earlier segment (a blind one) it gives no hit at commit.
# A judged commit with pathspecs holds those working-tree files. `commit -a` and an earlier whole-tree
# `git add` hold the whole working tree, untracked files too. An add path that holds a substitution
# (`$`, a backtick, a parenthesis) counts as a whole-tree add. An earlier `git add <paths>` holds those
# paths from the working tree, and the rest from the index. Any other commit holds the index. Each is
# read against HEAD with `git diff --check`; an untracked file is read against /dev/null.
# A blind commit with a push after it in the call is refused only when the files that commit covers
# already hold a triplet, or the chain runs a conflict-making git step (merge, pull, rebase,
# cherry-pick, stash pop or apply, am). Otherwise it is no hit, and the push check judges what is sent.
# A push is judged on the commits it would send, which are real when the hook runs. For each ref it
# names, the range runs from the merge base with the remote-tracking tip of the destination, else the
# source's upstream, else the default base, up to the local source ref (HEAD for a bare push, and for a
# source that does not resolve). The range is one three-dot `git diff --check`, and the line kinds come from the
# source ref's blob, so it judges the net change sent. Only the "leftover conflict marker" findings
# count, never the exit code, so trailing whitespace passes.
# A file is a hit when its findings hold all three kinds: a start, a lone mid and an end marker line.
# Context never hides a marker: a fence, a string, a comment and a template literal are not read.
# Limits: a `sh -c` script and `eval` are not read, and a script that writes new markers in a blind chain
# is not caught (guard-guards-mistakes-only); at most _UNTRACKED_CAP untracked files are read per commit;
# a failed read, no HEAD, no resolvable range, `--all`, `--mirror` and a deletion push are no hit; an
# unmerged index judged alone (git refuses that commit itself) is no hit.
# Cost: per commit, one `git diff --check` (plus one read per file with a finding, and one `git ls-files`
# and up to _UNTRACKED_CAP `git diff --no-index` reads when an add reaches untracked files); per push,
# one `git diff --check` over `<tracking>...<source>`, built from the arguments with no spawn first (and
# one read per file with a finding). Only when the remote-tracking ref is missing does it cost more:
# a call per base tried (upstream, then default base), one `git rev-parse` of the source after the
# first rejection, and the default base's own reads once. Nothing is read when the command holds neither.
# red-run (decision red-run-trailer-on-test-commits) rides the same push check: after the marker read finds
# nothing, `check_red_run.gaps` reads the accepted base up to the source in one `git log --no-merges
# --numstat -z`, so a push costs one more `git log`, and nothing else when no commit is a gap. A push that
# carries a gap costs more: the rollout's `git ls-tree` (the source, then each flagged commit's parent), the
# default base's reads (once, in `memo`), and a second `git log` without the default base's commits, which a
# merge or a rebase brings in and which are not the lane's, then one `git rev-parse` of the source, and one
# `git merge-base --is-ancestor` (one `git rev-parse --is-shallow-repository` more when it says no). The
# guard passes its own `is_test_rel`, so the lazy import of check_red_run loads no second guard. When the range has no
# Red-run gap, the Case read (`_case_found`) follows. It costs nothing more for a range with no test line and no Case-fix
# line. Else it costs the default base's reads, one more `git log` (none when the default base is the range base), and
# what `case_findings` reads per judged commit. A commit in the same call as the push lands after the
# guard reads: its `-m` paragraphs are read as its message (an `--amend` with none keeps the commit's own),
# and the test lines it stages are read the way the marker read reads its tree (`_commit_test_adds`: one
# `git diff --numstat`, and one `git ls-files --others` for each add that names paths). Only a commit with a
# push after it costs that read. A message the guard cannot read (`-F`, `-C`, `-c`, an editor) makes the whole
# push a no-hit, except an `-m "$(cat <<'EOF' ...)"` message and an `-F - <<'EOF'` message, which are read from their heredoc body. A failed
# read, a copy of the hooks with no lint folder beside it, and a default base that cannot be read are no hit.
CONFLICT_MARKERS_REASON = (
    "Rule (Git, conflict-markers; decision commit-refuses-conflict-markers): this commit would hold conflict markers in {file}. "
    "Remedy: resolve the markers in that file, re-stage it, then retry."
)
CONFLICT_MARKERS_PUSH_REASON = (
    "Rule (Git, conflict-markers; decision commit-refuses-conflict-markers): this push would send commits that hold "
    "conflict markers in {file}. Remedy: resolve the markers in that file, commit the fix, then retry."
)
CONFLICT_MARKERS_CHAIN_REASON = (
    "Rule (Git, conflict-markers; decision commit-refuses-conflict-markers): the commit in this call follows a step "
    "the guard cannot read, so it cannot be checked for conflict markers before this push sends it. "
    "Remedy: run the push in a call of its own, after the commit has landed."
)
CONFLICT_MARKERS_CD_REASON = (
    "Rule (Git, conflict-markers; decision commit-refuses-conflict-markers, decision refuse-git-after-missing-cd; "
    "ruling own-476-c-refuse-cd-missing-folder): "
    "the cd before this git write names a folder that does not exist, so the cd failed and the shell stays in the "
    "current folder. The write would land in the current folder's repository, which is not the one you named. "
    "Remedy: check the folder path, or join the cd to the git command with `&&`, then retry."
)
RED_RUN_PUSH_REASON = (
    "Rule (Git, red-run; decision red-run-trailer-on-test-commits): this push would send test commits with no "
    "valid Red-run trailer: {flagged}. Remedy: {fix}"
)
# A flagged commit that is not the tip: a trailer-only commit named `amend! <sha>` carries the new message, and
# the autosquash rebase folds it into that commit. No editor opens (`fixup -C`, and `merge -C` for a merge), so a
# session can drive it. `--rebase-merges` keeps a merge in the range: without it the rebase flattens the merge
# and replays main's commits under new shas, which the check then judges as the lane's. The sha is the one the
# refusal lists for the flagged commit. The editors are set by `-c`, and the parent is `<sha>~1`, so the same
# text runs in bash, PowerShell and cmd.exe: `NAME=value git` is bash only, and a trailing caret joins lines in cmd.exe.
RED_RUN_BELOW_FIX = (
    "Reword each flagged commit by its sha, listed above: `git commit --allow-empty -m \"amend! <sha>\" "
    "-m \"<subject>\" -m \"Red-run: ...\"`, then `git -c sequence.editor=true -c core.editor=false rebase -i "
    "--autosquash --rebase-merges <sha>~1`, then `git push`."
)
# A branch rewritten since it was pushed: the remote holds an earlier form of the flagged commits, so the reword
# changes pushed history. A lease that names the remote sha refuses when the remote moved, so the reword plus that
# push is safe off the default branch (decision stale-safe-force-push) and needs no owner.
RED_RUN_PUSHED_FIX = (
    "These commits were pushed before, and the branch has been rewritten since. Reword each flagged commit with "
    "the Red-run trailer, then push with git push --force-with-lease=<ref>:<sha> origin HEAD:<branch>, where <sha> "
    "is the remote's current sha of that branch: the push is refused if the remote moved. Use it off the default "
    "branch only."
)
# A lone commit that has not landed: nothing is pushed or amended yet, so the fix is the same commit with the trailer.
RED_RUN_COMMIT_REASON = (
    "Rule (Git, red-run; decision red-run-trailer-on-test-commits): this commit adds lines to {paths} and its -m "
    "message holds no valid Red-run trailer. Remedy: {form} Re-run the commit with the trailer in -m."
)
# The Case read of the same push: each fix is made before the push publishes the commit.
RED_RUN_CASE_REASON = (
    "Rule (Git, red-run; decision red-run-trailer-on-test-commits): this push would send commits whose Case lines the "
    "red-run check fails: {flagged}. Remedy, while nothing is published: {fix}"
)
RED_RUN_CASE_AMEND = (
    "The last commit: reword it with `git commit --amend --allow-empty -m <subject> -m \"Red-run: ...\" -m \"Case: ...\"`, "
    "then `git push`."
)
RED_RUN_CASE_BELOW = (
    "A commit below the tip: `git commit --allow-empty -m \"amend! <sha>\" -m \"<subject>\" -m \"Red-run: ...\" "
    "-m \"Case: ...\"`, then `git -c sequence.editor=true -c core.editor=false rebase -i --autosquash --rebase-merges "
    "<sha>~1`, then `git push`."
)
RED_RUN_CASE_NEW = "A commit of this call has not landed: run the call again with lines in its -m that pass."
# A Case-fix line counts only for a commit the remote holds, so no refusal offers one for a commit the push sends.
RED_RUN_CASE_FIXING = (
    "A correction commit takes, in place of the Red-run and Case lines, one right `Case-fix:` line per wrong cite of a "
    "commit the remote holds."
)
RED_RUN_SHOWN = 3   # flagged commits a red-run refusal lists, the rest counted
OCTOPUS_PUSH_REASON = (
    "Rule (Git, octopus-push; decision octopus-push-refused): this push would send {sha}, a merge commit of more than two parents. "
    "Remedy: redo that merge as a chain of two-parent merges, then retry the push."
)
OCTOPUS_PUSH_STALE = (" The remote's tracking refs could not be refreshed, so a merge the remote already holds may show as new."
                      " Run `git fetch <remote>` and push again. If that merge is still listed, redo it as two-parent merges.")
# {hint} is check_silent_undo's own hint line (`hint_line`), so the wording lives in that one home. The remedy is a new commit
# or a reworded message that is not pushed yet: this remedy needs an unpushed commit. A key line with no ` -- <reason>`
# names no path, so no trailer excuses it and an empty commit cannot clear it: only rewording its own message can.
DROPS_LINES_PUSH_REASON = (
    "Rule (Git, drops-lines-trailer; decision silent-undo-check-design): this push would send a commit with a Drops-lines line git does not read. "
    "{hint} The silent-undo check reads only a trailer, so that line excuses nothing, and the silent-undo check may fail in CI. Remedy: {remedy} Retry the push."
)
DROPS_LINES_EMPTY_COMMIT_FIX = (
    "add one empty commit (`git commit --allow-empty`) whose message is a subject, then one last paragraph holding the Drops-lines line "
    "and the Co-Authored-By line together, with no blank line between them. A path that a trailer names is then not refused."
)
DROPS_LINES_REWORD_FIX = (
    "reword the commit's message, which is not pushed yet, so that no line starts with `Drops-lines:`. A line with no ` -- <reason>` "
    "names no path, so no trailer excuses it."
)
DROPS_LINES_BOTH_FIXES = ("for a line that names a path, " + DROPS_LINES_EMPTY_COMMIT_FIX + " For a line with no ` -- <reason>`, "
                          + DROPS_LINES_REWORD_FIX)
DROPS_LINES_PUSH_STALE = (" The remote's tracking refs could not be refreshed, so a commit the remote already holds may show as new."
                          " Run `git fetch <remote>` and push again. If that commit is still listed, apply the remedy above.")


def drops_lines_reason(found, stale):
    """The refusal text of rule `drops-lines-trailer` for `found` as `_push_range_hit` gives it: the hint line and the fix
    that clears the refused lines (an empty commit for a line that names a path, a reworded message for one with no path)."""
    # A function the guard calls never raises: a value that is not the (short, hint, fix) tuple, or a fix kind not named here, gets the empty-commit text.
    hint, kind = (found[1], found[2]) if isinstance(found, tuple) and len(found) >= 3 else ("", "")
    remedy = {"reword": DROPS_LINES_REWORD_FIX, "both": DROPS_LINES_BOTH_FIXES}.get(kind, DROPS_LINES_EMPTY_COMMIT_FIX) if isinstance(kind, str) else DROPS_LINES_EMPTY_COMMIT_FIX
    return DROPS_LINES_PUSH_REASON.format(hint=hint, remedy=remedy) + (DROPS_LINES_PUSH_STALE if stale else "")
_READ_VERBS = ("status", "diff", "log", "show")
_CONTINUE_VERBS = ("merge", "rebase", "cherry-pick")
_CONFLICT_VERBS = ("merge", "pull", "rebase", "cherry-pick", "am")
_UNTRACKED_CAP = 100
_CONFLICT_FINDING = re.compile(r"^(.+):(\d+): leftover conflict marker\s*$")
_MARKER_KINDS = {"<": "start", "=": "mid", ">": "end"}


def _diff_check(where, diff_args):
    """The finished `git diff --check` over `diff_args`, or None when git did not run."""
    return _git(where, "-c", "core.quotepath=off", "-c", "diff.relative=false", "diff", "--no-ext-diff", "--no-color", "--check", *diff_args)


def _marker_findings(where, top, diff_args, source):
    """Return {file: set of marker kinds} for the leftover conflict markers `git diff --check` reports."""
    done = _diff_check(where, diff_args)
    return {} if done is None else _kinds_of(done, top, source)


def _kinds_of(done, top, source):
    """{file: set of marker kinds} for the leftover conflict markers in a finished `git diff --check`.
    A line's kind is read from the new side of the file: `source` None is the working-tree file, ''
    the index blob, and a revision that revision's blob. Only a file with a finding costs a read."""
    wanted = {}
    for row in done.stdout.splitlines():
        found = _CONFLICT_FINDING.match(row)
        if found:
            wanted.setdefault(found.group(1), []).append(int(found.group(2)))
    kinds = {}
    for name, numbers in wanted.items():
        if source is not None:
            read = _git(top, "cat-file", "-p", source + ":" + name)
            text = read.stdout if read is not None and read.returncode == 0 else ""
        else:
            try:
                with open(os.path.join(top, name), encoding="utf-8", errors="replace", newline="") as handle:
                    text = handle.read()
            except OSError:
                text = ""
        lines = text.split("\n")
        for number in numbers:
            if 0 < number <= len(lines) and lines[number - 1][:1] in _MARKER_KINDS:
                kinds.setdefault(name, set()).add(_MARKER_KINDS[lines[number - 1][0]])
    return kinds


def _covered_by(where, specs):
    """The staged files that the pathspecs `git add` would restage, as git reads them."""
    done = _git(where, "-c", "core.quotepath=off", "diff", "--cached", "--name-only", "--", *specs)
    return set(done.stdout.splitlines()) if done is not None and done.returncode == 0 else set()


def _triplet_file(found):
    """The first file whose findings hold all three marker kinds, else ''."""
    return next((name for name, seen in found.items() if len(seen) == len(_MARKER_KINDS)), "")


_UNPLAIN_REV = re.compile(r"[\s$`*?\[\\]|\.\.|^-")


def _plain_source(source):
    """The local ref a push refspec sends, as a revision git reads literally: HEAD for an empty or `@`
    source, and for one with a substitution, a glob, an option dash or a range in it."""
    return "HEAD" if source in ("", "@") or _UNPLAIN_REV.search(source) else source


def _ref_sha(top, ref):
    """The commit a revision names, or '' when it names none."""
    if ref.startswith("-"):
        return ""
    done = _git(top, "rev-parse", "--verify", "-q", ref + "^{commit}")
    return done.stdout.strip() if done is not None and done.returncode == 0 else ""


def _checked_range(where, source, tracking, memo):
    """(finished `git diff --check <base>...<source>`, source, base) for the first base that git accepts, else
    (None, source, ''). The three dots make git find the merge base itself, so no ref is read first. The
    bases are the destination's remote-tracking ref, the source's upstream, then the default base (read
    once per push, in `memo`). Only a rejected base costs more. After the first rejection the source is
    read once: one that does not resolve is read as HEAD, and the same base is tried again.
    `--check` exits 2 on a finding. The red-run check reads the same base, so it resolves none of its own."""
    verified = source == "HEAD"
    step = 0
    while step < 3:
        if step == 2 and "default" not in memo:
            memo["default"] = resolve_default_base(where) or ""
        base = (tracking, source + "@{upstream}", memo.get("default"))[step]
        if base:
            done = _diff_check(where, [base + "..." + source, "--"])
            if done is None:
                return None, source, ""
            if done.returncode in (0, 2):
                return done, source, base
            if not verified:
                verified = True
                if not _ref_sha(where, source):
                    source = "HEAD"
                    continue
        step += 1
    return None, source, ""


def _push_refs(segment, stripped, cwd, args, skip=()):
    """(directory, source, destination, remote-tracking ref, remote, memo) for each ref a `git push`
    names, except a destination in `skip`. The tracking ref is `refs/remotes/<remote>/<dest>`, the named
    remote else origin. A source that does not resolve (a `$(...)`, a backtick, a glob, a typo) is read as
    HEAD. Everything comes from the arguments alone, with no git read beyond the destinations."""
    named = push_refspecs(args)
    where, overrides = push_target(segment, stripped, cwd)
    if named is None or not where or not os.path.isdir(where):
        return
    specs = named[1] or [""]
    dests = push_destinations(args, where, overrides)
    memo = {}
    remote = named[0] or "origin"
    for spec, dest in zip(specs, dests):
        source, colon, _target = spec.lstrip("+").partition(":")
        if (colon and not source) or dest in skip:
            continue
        tracking = ("refs/remotes/%s/%s" % (remote, dest)) if dest else ""
        yield where, _plain_source(source), dest, tracking, remote, memo


def _red_run_module():
    """lint/check_red_run.py, imported from the lint folder beside this file's folder, the one home of the
    rule. It waits for the first push that needs it, and raises ImportError in a copy of the hooks with no lint
    folder beside it. The caller reads that as no hit."""
    lint = lint_dir()
    if lint not in sys.path:
        sys.path.append(lint)
    import check_red_run
    return check_red_run


def _red_run_present():
    """True when check_red_run imports, the same gate `_red_run_found` uses for a copy with no lint folder."""
    try:
        _red_run_module()
    except ImportError:
        return False
    return True


def _read_rows(check_red_run, where, base, source, exclude, refs, is_test_rel, memo):
    """`check_red_run.commits` for one range, kept in `memo` for the push, so the Red-run and Case reads share one
    `git log`. A read of the same range after the remote's refs were refreshed is a new read."""
    fetched = bool(refs) and ("fetched", refs.partition("=")[2]) in memo
    key = ("rows", where, base, source, exclude, refs, fetched)
    if key not in memo:
        memo[key] = check_red_run.commits(where, base, source, exclude, is_test_rel, refs)
    return memo[key]


def _judge_unsent(check_red_run, where, base, source, exclude, refs, extra, memo):
    """`check_red_run.judge` for the commits a push sends: the range less every commit a remote-tracking ref in
    `refs` holds (a `--remotes=<name>` option, or '' for none). A read that fails with that exclusion is read once
    more without it, a wider range, so a failed read of the remote refs never lets a commit through."""
    def read(held):
        rows = _read_rows(check_red_run, where, base, source, exclude, held, extra["is_test_rel"], memo)
        return check_red_run.judge(where, base, source, exclude, rows=rows, **extra)
    try:
        return read(refs)
    except (check_red_run.Unknown, OSError):
        if not refs:
            raise
        return read("")


def _judge_range(check_red_run, where, base, source, refs, extra, memo):
    """`(found, last)` of `_judge_unsent` over base..source. A push that carries a gap is read again without the
    commits the default base holds, which are not the lane's: a merge or a rebase brings them in. The default base is
    read only then, once per push in `memo`. A default base that cannot be read is no hit, for the push would judge
    main's commits."""
    found, last = _judge_unsent(check_red_run, where, base, source, "", refs, extra, memo)
    if found:
        if "default" not in memo:
            memo["default"] = resolve_default_base(where) or ""
        default = memo["default"]
        if not default:
            return [], ""
        if default != base.removeprefix("refs/remotes/"):
            found, last = _judge_unsent(check_red_run, where, base, source, default, refs, extra, memo)
    return found, last


def _pushed_remote(where, remote):
    """The configured remote a push names, else ''. A plain word is taken as a configured name, with no read. A word
    with a `/`, `:`, `\\`, `.` or `~` in it may be a URL or a path: it is a configured name when `remote.<word>.url`
    exists, else the name of the configured remote whose url it equals, else '' (two `git config` reads at most)."""
    if not _NOT_A_PLAIN_NAME.search(remote):
        return remote
    done = _git(where, "config", "--get", "remote." + remote + ".url")
    if done is not None and done.returncode == 0:
        return remote
    done = _git(where, "config", "--get-regexp", r"^remote\..*\.url$")
    for line in (done.stdout.splitlines() if done is not None and done.returncode == 0 else []):
        key, _, url = line.partition(" ")
        if url == remote:
            return key[len("remote."):-len(".url")]
    return ""


def _unsent(check_red_run, ranged, where, source, base, memo, remote, tracking):
    """`(found, last)` of `ranged(refs)`, a read of the commits a push sends, where `refs` is a `--remotes=<name>`
    option whose commits are left out, or ''. Each row of `found` starts with a short sha, `new` for a commit that has
    not landed.
    A commit that a remote-tracking ref of the pushed remote already holds (`refs/remotes/<name>/*`, and no other
    remote's) was sent before, so it is not judged. A push by URL or path names that remote only when the URL equals a
    configured remote's url (`_pushed_remote`); any other URL excludes nothing. The range is read first with no
    exclusion, so a clean push costs one read. On a hit that holds a landed commit the range is read again less the
    pushed remote's refs. A clone's tracking refs can lag the remote, or hold a branch the remote deleted, so then
    the tracking refs of that configured remote are refreshed once per push in `memo`, with a prune
    (`git_reads.fetch_remote`), and the range is read a third time. A refresh that fails keeps the wide hit when the
    exclusion alone let the push through, as does a range that cannot be read after the refresh. Before the refresh,
    `memo[("rewritten", tracking)]` takes `_rewritten` of the destination's `tracking` ref: a refresh can move that ref
    past `source` with other people's commits, which is no rewrite of the branch."""
    wide, wide_last = ranged("")
    name = _pushed_remote(where, remote) if wide else ""
    if not name or all(row[0] == "new" for row in wide):
        return wide, wide_last
    refs = "--remotes=" + name
    found, last = ranged(refs)
    key = ("fetched", name)
    first = key not in memo
    if first:
        memo[("rewritten", tracking)] = _rewritten(where, tracking, base, source)
        import git_reads  # the one home of a git call and its timeout
        memo[key] = git_reads.fetch_remote(where, name, prune=True)
    if not memo[key]:
        return (found, last) if found else (wide, wide_last)
    if first:
        try:
            found, last = ranged(refs)
        except (check_red_run.Unknown, OSError):
            return wide, wide_last
    return found, last


def _red_run_found(where, source, base, memo, is_test_rel, virtual, remote, tracking=""):
    """`(found, last)` from check_red_run.judge for the commits a push of `source` sends from `base` (the one the
    conflict check accepted), else `([], '')`. `virtual` holds the commits of the same call that have not landed.
    `_unsent` says which commits are sent. A default base that cannot be read is no hit, so is a failed read before the
    refresh, a message the guard cannot read, and a copy of the hooks with no check_red_run beside it."""
    if is_test_rel is None or virtual["unreadable"]:
        return [], ""
    try:
        check_red_run = _red_run_module()
    except ImportError:
        return [], ""
    extra = {"is_test_rel": is_test_rel, "tip": virtual["tip"], "pending": virtual["pending"]}
    try:
        return _unsent(check_red_run, lambda refs: _judge_range(check_red_run, where, base, source, refs, extra, memo),
                       where, source, base, memo, remote, tracking)
    except (check_red_run.Unknown, OSError):
        return [], ""


def _case_range(check_red_run, where, base, source, refs, is_test_rel, virtual, memo):
    """`(fails, last)` of check_red_run.case_findings for base..source less the default base (`memo["default"]`) and the
    commits `refs` holds, with the call's unlanded commits. A Case-fix line that names a commit outside them is resolved
    over the lane, default base..source, where an already sent commit is read and not judged itself. Those sent commits are
    `case_findings`' `only`, so a line clears a cite only of a commit outside them, which the remote holds."""
    default = memo["default"]
    exclude = "" if default == base.removeprefix("refs/remotes/") else default
    try:
        sent = _read_rows(check_red_run, where, base, source, exclude, refs, is_test_rel, memo)
    except (check_red_run.Unknown, OSError):
        if not refs:
            raise
        sent = _read_rows(check_red_run, where, base, source, exclude, "", is_test_rel, memo)
    rows = check_red_run.unlanded(where, sent, source, virtual["tip"], virtual["pending"])
    only = {row[0] for row in rows}
    named = [sha for row in rows for sha, _cited in check_red_run.case_fixes(row[3])]
    if any(not any(row[0].startswith(sha) for row in rows) for sha in named):
        lane = _read_rows(check_red_run, where, default, source, "", "", is_test_rel, memo)
        rows = check_red_run.unlanded(where, lane, source, virtual["tip"], virtual["pending"])
    fails, _observes = check_red_run.case_findings(where, rows, source, only)  # an unread Case trailer is no hit
    return fails, rows[-1][0][:7] if rows else ""


def _case_found(where, source, base, memo, is_test_rel, virtual, remote, tracking=""):
    """The fails check_red_run.case_findings gives the commits a push of `source` sends, else `[]`. It runs after
    `_red_run_found` found nothing, over the same rows: a range with no test line and no Case-fix line costs nothing
    more. The default base is left out before any commit is judged, since each judged commit costs git reads. It gives
    no hit where `_red_run_found` gives none, and when the default base cannot be read."""
    if is_test_rel is None or virtual["unreadable"]:
        return []
    try:
        check_red_run = _red_run_module()
    except ImportError:
        return []
    try:
        wide = _read_rows(check_red_run, where, base, source, "", "", is_test_rel, memo)
        rows = check_red_run.unlanded(where, wide, source, virtual["tip"], virtual["pending"])
        if not any(row[4] or check_red_run.case_fixes(row[3]) for row in rows):
            return []
        if "default" not in memo:
            memo["default"] = resolve_default_base(where) or ""
        if not memo["default"]:
            return []
        return _unsent(check_red_run,
                       lambda refs: _case_range(check_red_run, where, base, source, refs, is_test_rel, virtual, memo),
                       where, source, base, memo, remote, tracking)[0]
    except (check_red_run.Unknown, OSError):
        return []


def case_reason(matched):
    """`(reason, shown)` for a Case hit `(fails, tip, rewritten)`, the fails as check_red_run.case_findings gives them.
    A landed tip is reworded by an amend, a commit below it by the autosquash rebase. A branch rewritten since its push
    takes no reword, so it names the owner. No flagged commit is on the remote, so none is offered a Case-fix line; a
    FAIL of a Case-fix line's own commit adds RED_RUN_CASE_FIXING. The Case forms are check_red_run's own."""
    try:
        fails, tip, rewritten = matched
        fails = [tuple(fail) for fail in fails]
        if not fails or any(len(fail) != 4 for fail in fails):
            raise ValueError("not a Case hit")
    except (TypeError, ValueError):
        # conflict_markers_hit never builds this shape; the deny check still answers, with the remedy and no rows.
        fails, tip, rewritten = [], "", False
    check_red_run = _red_run_module()
    if fails:
        *rows, total = cut_list.render(["%s %s: %s" % fail[:3] for fail in fails], RED_RUN_SHOWN)
        flagged = cap_safe("; ".join(rows), 900) + "; " + total
    else:  # the placeholder is no list, so it takes no total
        rows = ["a pushed test commit"]
        flagged = rows[0]
    landed = [fail for fail in fails if fail[0] != "new"]
    fix = [RED_RUN_CASE_NEW] if len(landed) < len(fails) else []
    if rewritten:
        if landed:
            fix.append(RED_RUN_PUSHED_FIX)
    else:
        if any(fail[0] == tip for fail in landed):
            fix.append(RED_RUN_CASE_AMEND)
        if any(fail[0] != tip for fail in landed):
            fix.append(RED_RUN_CASE_BELOW)
    if any(fail[3] for fail in fails):
        fix.append(RED_RUN_CASE_FIXING)
    line = check_red_run.CASE_REMEDY.removeprefix("check_red_run: ")
    fix.append(line[:1].upper() + line[1:])
    return RED_RUN_CASE_REASON.format(flagged=flagged, fix=" ".join(fix)), cap_safe(rows[0], 120)


def red_run_reason(matched, commit=False):
    """`(reason, shown)` for a red-run hit `(found, tip, rewritten)`: the refusal text, and the first flagged commit
    for the log. A lone commit's hit (`commit`) prints the first line of `REMEDY` and RED_RUN_COMMIT_REASON's
    re-run with the trailer in `-m`, and no amend: the commit has not landed. `tip` is the pushed source's own short sha, or `new` for a commit of the same call. The remedy is
    the first two lines of check_red_run's own (`REMEDY`); the third names a branch switch, which a refusal never
    names. A flagged commit that is not the tip (a commit under a merge at the tip included) prints the trailer line
    of `REMEDY` and RED_RUN_BELOW_FIX in place of the amend, which reaches only the tip. A rewritten branch
    (`rewritten`) prints RED_RUN_PUSHED_FIX alone: the reword, then a --force-with-lease=<ref>:<sha> push, and no printed command."""
    try:
        found, tip, rewritten = matched
        found = [tuple(row) for row in found]
        if not found or any(len(row) != 3 for row in found):
            raise ValueError("not a red-run hit")
    except (TypeError, ValueError):
        # conflict_markers_hit never builds this shape; the deny check still answers, with the remedy and no rows.
        found, tip, rewritten = [], "", False
    check_red_run = _red_run_module()
    if found:
        *rows, total = cut_list.render(["%s %s: adds lines to %s" % row for row in found], RED_RUN_SHOWN)
        flagged = cap_safe("; ".join(rows), 600) + "; " + total
    else:  # the placeholder is no list, so it takes no total
        rows = ["a pushed test commit"]
        flagged = rows[0]
    lines = [line.removeprefix("check_red_run: ")[:1].upper() + line.removeprefix("check_red_run: ")[1:]
             for line in check_red_run.REMEDY[:2]]
    if commit and found:
        return RED_RUN_COMMIT_REASON.format(paths=cap_safe(found[0][2], 300), form=lines[0]), cap_safe(rows[0], 120)
    below = any(row[0] not in (tip, "new") for row in found)
    fix = RED_RUN_PUSHED_FIX if rewritten else " ".join(lines[:1] + [RED_RUN_BELOW_FIX] if below else lines)
    return RED_RUN_PUSH_REASON.format(flagged=flagged, fix=fix), cap_safe(rows[0], 120)


def _rewritten(where, tracking, base, source):
    """True when the range base is the destination's remote-tracking ref and `source` no longer holds it: the branch
    was rewritten after it was pushed, so its flagged commits are copies of pushed ones. An unknown answer (a failed
    read, or a shallow clone that cut the history) is False."""
    if not tracking or base != tracking:
        return False
    import git_reads  # branch_is_ancestor is the one home of the ancestry read and its shallow-clone unknown
    return git_reads.branch_is_ancestor(where, source, base) is False


def _red_run_base(where, source, base, remote, memo):
    """The base of the red-run range. The conflict check accepts the source's upstream as a base when the destination
    has no tracking ref. An upstream on another remote than the pushed one holds commits this push does not send to
    the pushed remote, so its tip is no base: the default base stands in for it (one `git rev-parse` more, only when the
    base is an upstream). An upstream on the pushed remote, a local branch, or no readable default base keeps `base`."""
    if base != source + "@{upstream}":
        return base
    done = _git(where, "rev-parse", "--symbolic-full-name", base)
    full = done.stdout.strip() if done is not None and done.returncode == 0 else ""
    if not full.startswith("refs/remotes/"):
        return base
    name = _pushed_remote(where, remote)
    if name and full.startswith("refs/remotes/%s/" % name):
        return base
    if "default" not in memo:
        memo["default"] = resolve_default_base(where) or ""
    return memo["default"] or base


def _push_hit(segment, stripped, cwd, args, is_test_rel=None, virtual=None):
    """Return `("push", file)` for the first file a `git push` would send with all three conflict markers,
    else `("red-run", (found, last, rewritten))` for the first ref that sends a test commit with no valid Red-run trailer
    (`_red_run_found`), or `("red-run-case", (fails, last, rewritten))` for one that sends a Case line the check fails
    (`_case_found`), else `("", "")`. For each ref the push names, the range is the merge base with the
    destination's remote-tracking tip, else the source's upstream, else the default base, up to the local
    source ref: in the usual case one `git diff --check`, with no read of the top folder, the source or a base
    first. The red-run check then adds one `git log` over the same base (`_red_run_base`: the source's upstream on another
    remote is no base), and when it hits, a second less the pushed remote's refs (`_red_run_found`, with `_pushed_remote`:
    one `git config` more for a remote named by a URL or a path). A hit that holds a landed commit also runs one `git fetch
    --prune` of the remote and a third read, then one `git rev-parse` of the
    source (the tip an amend reaches) and one `git merge-base --is-ancestor` (before that fetch, so a ref the fetch moves is no rewrite), plus one shallow
    probe when that says no: a destination tracking ref the source no longer holds is a branch rewritten since its push."""
    virtual = virtual or {"tip": None, "pending": [], "unreadable": False}
    for where, source, _dest, tracking, remote, memo in _push_refs(segment, stripped, cwd, args):
        done, source, base = _checked_range(where, source, tracking, memo)
        if done is None:
            continue
        name = _triplet_file(_kinds_of(done, where, source))
        if name:
            return "push", name
        base = _red_run_base(where, source, base, remote, memo)
        found, last = _red_run_found(where, source, base, memo, is_test_rel, virtual, remote, tracking)
        if found:
            # `last` is the newest non-merge commit, which a merge at the tip sits above; an amend reaches only the tip.
            tip = last if last == "new" else _ref_sha(where, source)[:7]
            # Read before any refresh: a refresh that moves the tracking ref past `source` is not a rewrite.
            rewritten = memo.get(("rewritten", tracking), None)
            if rewritten is None:
                rewritten = _rewritten(where, tracking, base, source)
            return "red-run", (found, tip, rewritten)
        fails = _case_found(where, source, base, memo, is_test_rel, virtual, remote, tracking)
        if fails:
            tip = "new" if virtual["pending"] else _ref_sha(where, source)[:7]
            rewritten = memo.get(("rewritten", tracking), None)
            if rewritten is None:
                rewritten = _rewritten(where, tracking, base, source)
            return "red-run-case", (fails, tip, rewritten)
    return "", ""


_NOT_A_PLAIN_NAME = re.compile(r"[/:\\.~]")


def _remote_refs(where, remote):
    """The `git rev-list` option that selects the remote-tracking refs of `remote`. A push may name a URL
    or a path, whose refs sit under another name, so a word with a `/`, `:`, `\\`, `.` or `~` in it reads
    `git config --get remote.<word>.url` once, and an unconfigured one selects every remote's refs. A
    plain word is taken as a configured name, with no read."""
    if _NOT_A_PLAIN_NAME.search(remote):
        done = _git(where, "config", "--get", "remote." + remote + ".url")
        if done is None or done.returncode != 0:
            return "--remotes"
    return "--remotes=" + remote


def _silent_undo_module():
    """lint/check_silent_undo.py, imported as `_red_run_module` imports its home: from the lint folder beside the hooks,
    on the first push that holds a `Drops-lines` word, and an ImportError in a copy with no lint folder. The caller
    reads that as no hit."""
    lint = lint_dir()
    if lint not in sys.path:
        sys.path.append(lint)
    import check_silent_undo
    return check_silent_undo


# sha, parents, parsed Drops-lines trailers (unfolded), body. NUL splits the fields, as in check_silent_undo.misplaced.
# The key is a literal here, not check_silent_undo.TRAILER: this read runs on every push, and the constant would import that
# module on a push that holds no Drops-lines word.
_RANGE_FORMAT = "%H%x00%P%x00%(trailers:key=Drops-lines,unfold)%x00%B"


def _range_records(where, source, refs, live=()):
    """[(sha, parents, parsed trailers, body)] of the commits in `source` less `refs` and less each sha in `live` (live remote
    heads the clone holds), merges included, newest first, from one `git log -z`. None for a failed read."""
    done = _git(where, "log", "-z", "--no-show-signature", "--format=" + _RANGE_FORMAT, source, "--not", refs,
                *(["--stdin"] if live else []), "--", stdin="".join("^" + sha + "\n" for sha in live) if live else None)
    if done is None or done.returncode != 0:
        return None
    f = done.stdout.split("\0")
    return list(zip(f[0::4], f[1::4], f[2::4], f[3::4]))  # the closing NUL leaves a short last record, which drops out


def _unjudged_slot(virtual, args):
    """Marks the message that a `git commit` the guard cannot read leaves behind as unjudged (False): an amend's own
    commit, else a new commit that no pending entry has. The commit is never refused or used to excuse."""
    if "--amend" not in args:
        virtual["pending"].append((False, []))
    elif virtual["pending"]:
        virtual["pending"][-1] = (False, [])
    else:
        virtual["tip"] = (False, [])


def _is_here_string(text):
    """True for a PowerShell here-string message: `guard_core.segment_tokens` reads `@'`...`'@` as one token that starts and
    ends with `@` and holds a newline, so the delimiters are still in the text and the last paragraph is not the message's."""
    return text[:1] == text[-1:] == "@" and "\n" in text


def _note_drops_commit(virtual, args, bodies):
    """Records a `git commit` of this call in `virtual` through `_note_commit`, the red-run tracker. A message the guard
    cannot read (`_commit_message`, an `-m` with a `$` or a backtick but no heredoc body, which is a substitution, or a
    PowerShell here-string) leaves that commit unjudged, and no other commit of the call. Only this path reads a here-string
    as unreadable: red-run's `_commit_red_run` keeps its own read of the message."""
    readable, message = _commit_message(args, bodies)
    if readable and message is not None and not bodies and set(message) & set("$`"):
        readable = False
    if readable and any(_is_here_string(paragraph) for paragraph in _commit_paragraphs(args, bodies) or ()):
        readable = False
    if readable:
        _note_commit(virtual, args, [], bodies)
    else:
        _unjudged_slot(virtual, args)
    virtual["unreadable"] = False  # red-run's whole-push flag: here only the one commit is unjudged


def _push_range_hit(where, source, refs, virtual, reads, live=()):
    """`(rule, found, in_range)` for the first thing wrong in what a push sends, else None. The range is `source` less
    `refs`, plus the commits of the same call that have not landed (`virtual`). Rule `octopus-push` (found: the short
    sha) wins over rule `drops-lines-trailer` (found: `(short sha or '', hint line, fix)`: the first refused commit, and the
    fix that clears every refused line, "empty-commit", "reword" or "both"). `in_range` is False when the
    only hit is a message of the same call: a refresh of the remote's refs cannot change that. A failed read of the range
    is None. `reads` keeps each message's read for the call, so a second read of the range starts no second process."""
    records = _range_records(where, source, refs, live)
    if records is None:
        return None
    for sha, parents, _parsed, _body in records:
        if len(parents.split()) > 2:
            return "octopus-push", sha[:12], True
    messages = [m for m, _paths in virtual["pending"] if m]
    tip = virtual["tip"][0] if virtual["tip"] else None   # the new message of the range's own tip (an amend); None: kept, False: unjudged
    if tip:
        messages.append(tip)
    # The key as a literal, for the reason `_RANGE_FORMAT` gives: a push with no such word imports nothing, and
    # check_silent_undo judges the rest.
    if not any("drops-lines" in text.lower() for text in [body for _s, _p, _t, body in records] + messages):
        return None
    try:
        undo = _silent_undo_module()
    except ImportError:
        return None
    tip_sha = _ref_sha(where, source) if tip is not None else ""
    if tip is not None and not tip_sha:
        return None   # the amended commit cannot be told apart from the range's, and a failed read of the guard's own never refuses
    named, hits = set(), []   # paths a parsed trailer names anywhere in what is sent; (short sha or '', unread paths) per commit
    for sha, _parents, parsed, body in records:
        if tip_sha and sha == tip_sha:
            continue   # an amend of this call rewrites it: its message is judged below
        named.update(path for path in map(undo.path_of, undo.KEY_LINE.findall(parsed)) if path)
        unread = undo.unread_paths(body, parsed)
        if unread:
            hits.append((sha[:9], unread))
    for message in messages:
        if (where, message) not in reads:
            try:
                reads[(where, message)] = undo.read_message(where, message)
            except undo.Unknown:
                reads[(where, message)] = ([], [])
        unread, named_here = reads[(where, message)]
        named.update(named_here)
        if unread:
            hits.append(("", unread))
    first, pathless, pathed = None, False, False
    for short, unread in hits:
        refused = [path for path in unread if path is None or path not in named]
        if refused:
            first = first or (short, undo.hint_line(short or undo.MESSAGE_SUBJECT))
            pathless = pathless or None in refused
            pathed = pathed or any(path is not None for path in refused)
    if first is None:
        return None
    return "drops-lines-trailer", first + ("both" if pathless and pathed else "reword" if pathless else "empty-commit",), bool(first[0])


def _octopus_hit(segment, stripped, cwd, args, virtual=None):
    """Return `(rule, found, stale)` for the first thing a `git push` would send that rule `octopus-push` or rule
    `drops-lines-trailer` refuses, else `("", "", False)`. `found` is the short sha of the first merge of more than two
    parents, else `(short sha or '', hint line, fix)` of a commit whose `Drops-lines` line git does not read as a trailer
    (`_push_range_hit`). The range is what the push adds to the remote: the source ref, less every ref of the pushed
    remote, so a commit that a remote ref already holds (a merge of origin/main brings some in) is not
    sent. A clone's tracking refs can lag the remote, and a lagging ref hides a commit the remote holds. So on a
    hit from the range, and only then, the tracking refs of a configured remote are refreshed once (`git_reads.fetch_remote`, once per
    directory and remote in the call) and the range is read again; the refusal stands only when the hit survives. A
    refresh that fails or times out reads the remote's live branch heads instead (`git_reads.ls_remote_heads`): the
    range is read once more less each live head the clone holds, so a commit that is an ancestor of one is not sent.
    That read decides whether the push is refused; when it fails too, the refusal stands. Either way a failed fetch
    leaves `stale` True, so a refusal then carries the fetch step; a successful fetch leaves it False. A destination named
    like the default branch is skipped before any read: force-push refuses that push, and a deny from here would
    win over the ask. One `git log` for each ref, one `git config` more for a remote named by a URL or a path
    (`_remote_refs`), and on a hit one `git fetch` of a plain remote name (a URL or a path has no tracking refs). A fetch
    that failed adds one `git ls-remote` and one `git cat-file`. A message of the same call is read by one
    `git interpret-trailers` when it holds a key line. `virtual` holds the commits of the same call that have not landed
    (`_note_drops_commit`)."""
    virtual = virtual or {"tip": None, "pending": [], "unreadable": False}
    refreshed, reads = {}, {}
    for where, source, _dest, _tracking, remote, _memo in _push_refs(
            segment, stripped, cwd, args, DEFAULT_BRANCH_FALLBACK):
        refs = _remote_refs(where, remote)
        hit = _push_range_hit(where, source, refs, virtual, reads)
        if not hit:
            continue
        if refs == "--remotes" or not hit[2]:
            return hit[0], hit[1], False
        key = (where, remote)
        if key not in refreshed:
            import git_reads  # the one home of a git call and its timeout
            fetched = git_reads.fetch_remote(where, remote)
            heads = None if fetched else git_reads.ls_remote_heads(where, remote)
            # (live heads the clone holds, whether the fetch failed: the reason then carries the fetch step)
            refreshed[key] = ([] if heads is None else git_reads.held_commits(where, heads), not fetched)
        live, dead = refreshed[key]
        hit = _push_range_hit(where, source, refs, virtual, reads, live)
        if not hit:
            continue
        return hit[0], hit[1], dead
    return "", "", False


def octopus_push_hit(stripped: str, cwd: str, read_verb, raw=None):
    """Return `(rule, found, stale)` as `_octopus_hit` does for the first push in the command that rule `octopus-push` or
    rule `drops-lines-trailer` refuses, else `("", "", False)`. Each segment is judged from its own command word. A push whose
    destination is unnamed reads its source's range all the same. `read_verb("push", args)` is true for a dry run,
    which sends nothing. A `git commit` earlier in the call is read from its message (`_note_drops_commit`); a step
    between that is no read, no add and no commit (`_chain_safe`) may change which commits the push sends, so the
    messages before it are not judged. `raw` is the command before the heredoc strip, where a commit's heredoc message is read."""
    virtual = {"tip": None, "pending": [], "unreadable": False}   # commits of this call that have not landed
    heads_before = 0                    # heredoc headers in the segments ahead, which picks a segment's own bodies in `raw`
    for segment in split_segments(stripped):
        if not segment.strip():
            continue
        before, heads_before = heads_before, heads_before + len(heredoc_heads(segment)[0])
        call = git_call_of(segment)
        if call is not None and call[0] == "commit":
            bodies = own_heredoc_bodies(segment, raw, before) if raw and "<<" in segment else ()
            _note_drops_commit(virtual, call[1], bodies)
        elif call is not None and call[0] == "push":
            if not read_verb("push", call[1]):   # a dry run sends nothing, so it leaves the call's commits for the next push
                rule, found, stale = _octopus_hit(segment, stripped, cwd, call[1], virtual)
                if rule:
                    return rule, found, stale
                virtual = {"tip": None, "pending": [], "unreadable": False}   # this push sent them
        elif not _chain_safe(segment):
            virtual = {"tip": None, "pending": [], "unreadable": False}   # a step that may move HEAD: nothing before it is judged
    return "", "", False


def _untracked_names(where, specs):
    """The untracked, not-ignored files that `git add` would stage: all of them under the top folder when `specs`
    is None, else those the pathspecs name. At most _UNTRACKED_CAP, in git's order. A failed read gives none."""
    done = _git(where, "-c", "core.quotepath=off", "ls-files", "--others", "--exclude-standard", "-z",
                "--full-name", *(["--", *specs] if specs else []))
    if done is None or done.returncode != 0:
        return []
    return [n for n in done.stdout.split("\0") if n][:_UNTRACKED_CAP]


def _untracked_findings(where, top, specs):
    """Marker findings in the untracked files that `git add` would stage (`_untracked_names`).
    `git diff HEAD` skips an untracked file, so each is read against /dev/null."""
    found = {}
    for name in _untracked_names(where, specs):
        found.update(_marker_findings(top, top, ["--no-index", "--", "/dev/null", name], None))
    return found


def _numstat_test_adds(where, diff_args, is_test_rel):
    """The test paths on which `git diff --numstat <diff_args>` shows added lines, or a binary file. The test is
    check_red_run's own: a row whose added count is not 0. A failed read gives none."""
    done = _git(where, "-c", "core.quotepath=off", "-c", "diff.relative=false", "diff", "--no-ext-diff",
                "--no-renames", "--numstat", "-z", *diff_args)
    if done is None or done.returncode != 0:
        return []
    paths = []
    for row in done.stdout.split("\0"):
        parts = row.lstrip("\n").split("\t", 2)
        if len(parts) == 3 and parts[0] != "0" and is_test_rel(parts[2]):
            paths.append(parts[2])
    return paths


def _untracked_test_adds(where, top, specs, is_test_rel):
    """The non-empty untracked files on a test path that `git add` would stage (`_untracked_names`)."""
    paths = []
    for name in _untracked_names(where, specs):
        try:
            if is_test_rel(name) and os.path.getsize(os.path.join(top, name)) > 0:
                paths.append(name)
        except OSError:
            continue
    return paths


def _commit_test_adds(where, top, all_flag, specs, wholes, adds, is_test_rel):
    """The test paths a commit adds lines to, read from the tree the marker read uses: the index, else the working
    tree for `-a`, a pathspec, a whole-tree add (`wholes` holds the tops) and the pathspecs of earlier adds
    (`adds`). No diff form shows an untracked file, so each add's untracked paths are read in every form."""
    if specs:
        return _numstat_test_adds(where, ["HEAD", "--", *specs], is_test_rel)
    whole = all_flag or top in wholes
    paths = _numstat_test_adds(top, ["HEAD"] if whole else ["--cached"], is_test_rel)
    if top in wholes:
        paths += _untracked_test_adds(top, top, None, is_test_rel)
    for add_where, add_top, add_paths in adds:
        if add_top == top:
            if not whole:
                paths += _numstat_test_adds(add_where, ["HEAD", "--", *add_paths], is_test_rel)
            paths += _untracked_test_adds(add_where, top, add_paths, is_test_rel)
    return list(dict.fromkeys(paths))


_MESSAGE_ELSEWHERE = {"--file", "--reuse-message", "--reedit-message", "--fixup", "--squash", "--template"}


def _commit_paragraphs(args, bodies=()):
    """The message paragraphs of a `git commit` call, in order, or None when its message comes from a place the guard
    cannot read: `-F` (a file, or `-` with no heredoc body), `-C`, `-c`, `-t`, `--fixup`, `--squash`, or no `-m` at all
    with no `--amend` (an editor). `-F -` (also `--file=-`, `-F-`) with a heredoc on its own segment reads the
    heredoc `bodies` as the message: the body is in the command, so no file or stdin read is needed."""
    paragraphs, elsewhere, index = [], False, 0
    stdin_text = "\n\n".join(bodies)
    while index < len(args):
        arg = args[index]
        index += 1
        if arg == "--":
            break
        if arg.startswith("--"):
            name, equals, value = arg.partition("=")
            if name == "--message":
                if equals:
                    paragraphs.append(value)
                elif index < len(args):
                    paragraphs.append(args[index])
                    index += 1
                continue
            if name == "--file":
                source = value if equals else (args[index] if index < len(args) else "")
                if source == "-" and stdin_text:
                    paragraphs.append(stdin_text)
                else:
                    elsewhere = True
            else:
                elsewhere = elsewhere or name in _MESSAGE_ELSEWHERE
            if name in _COMMIT_VALUE_FLAGS and not equals:
                index += 1
        elif arg.startswith("-") and len(arg) > 1:
            for at, letter in enumerate(arg[1:], 1):
                if letter in _COMMIT_VALUE_LETTERS:
                    rest = arg[at + 1:]
                    if letter == "m":
                        if rest:
                            paragraphs.append(rest)
                        elif index < len(args):
                            paragraphs.append(args[index])
                    elif letter == "F":
                        source = rest or (args[index] if index < len(args) else "")
                        if source == "-" and stdin_text:
                            paragraphs.append(stdin_text)
                        else:
                            elsewhere = True
                    else:
                        elsewhere = True
                    index += 0 if rest else 1
                    break
    if elsewhere or (not paragraphs and "--amend" not in args):
        return None
    return paragraphs


def _commit_message(args, bodies=()):
    """`(readable, message)` of a `git commit` call. A message the guard cannot read (`_commit_paragraphs` gives None)
    is `(False, None)`; an `--amend` with no `-m` keeps the commit's own message, `(True, None)`. `bodies` are the
    heredoc bodies of the commit's own segment: an `-m` that holds a `$(cat <<'EOF' ...)` takes its message from
    them, so they join the paragraphs; an `-F -` takes them as its whole message. The guard's strip leaves them out of
    the segment text."""
    paragraphs = _commit_paragraphs(args, bodies)
    if paragraphs is None:
        return False, None
    if bodies and any("<<" in paragraph for paragraph in paragraphs):
        paragraphs = paragraphs + list(bodies)
    return True, "\n\n".join(paragraphs) if paragraphs else None


def _note_commit(virtual, args, paths, bodies=()):
    """Records a `git commit` of this call in `virtual`, for the red-run read of a push after it: a new commit adds
    a (message, test paths) to `pending`, and an `--amend` rewrites the newest pending commit, else the tip, where
    a message of its own replaces the old one. A message the guard cannot read makes the push a no-hit."""
    readable, message = _commit_message(args, bodies)
    if not readable:
        virtual["unreadable"] = True
        return
    if "--amend" not in args:
        virtual["pending"].append((message, paths))
        return
    if virtual["pending"]:
        old_message, old_paths = virtual["pending"][-1]
        virtual["pending"][-1] = (old_message if message is None else message, list(dict.fromkeys(old_paths + paths)))
    else:
        old_message, old_paths = virtual["tip"] or (None, [])
        virtual["tip"] = (old_message if message is None else message, list(dict.fromkeys(old_paths + paths)))


def _replaying(top):
    """True when a merge or another replay is in progress at TOP: MERGE_HEAD or a `REPLAY_MARKS` entry sits in its git
    dir, which is `.git`, or the folder a `.git` file names. Read from files alone: no git is spawned. Its commit
    holds lines that other commits already carry, so it is not judged."""
    git_dir = os.path.join(top, ".git")
    try:
        if not os.path.isdir(git_dir):
            with open(git_dir, encoding="utf-8") as handle:
                first = handle.readline(4096).strip()
            if not first.startswith("gitdir:"):
                return False
            git_dir = os.path.join(top, first[len("gitdir:"):].strip())
    except (OSError, UnicodeDecodeError):
        return False
    return any(os.path.exists(os.path.join(git_dir, mark)) for mark in ("MERGE_HEAD", *REPLAY_MARKS))


def _readable_commit_message(args, bodies):
    """The message of a `git commit` call that the guard can read, else None: an unreadable one (`_commit_message`), an
    `--amend` with no `-m`, and an `-m` with a `$` or a backtick but no heredoc body (a substitution it cannot read)."""
    readable, message = _commit_message(args, bodies)
    if not readable or message is None or (not bodies and set(message) & set("$`")):
        return None
    return message


def commit_messages(stripped, raw):
    """The readable message of each `git commit` segment of a call (`_readable_commit_message`). `stripped` is the command
    less its heredoc bodies and `raw` the command as typed, from which a segment's own bodies are read. It reads no git."""
    found, heads_before = [], 0
    for segment in split_segments(stripped):
        if not segment.strip():
            continue
        before, heads_before = heads_before, heads_before + len(heredoc_heads(segment)[0])
        call = git_call_of(segment)
        if call is None or call[0] != "commit":
            continue
        message = _readable_commit_message(call[1], own_heredoc_bodies(segment, raw, before) if raw and "<<" in segment else ())
        if message is not None:
            found.append(message)
    return found


def _commit_red_run(args, bodies, check_red_run, top, read_adds):
    """`([row], "new", False)` for a lone `git commit` (no push after it in the call) that adds lines to a test path
    and whose own `-m` message holds no valid Red-run trailer, else None. `read_adds()` gives the test paths the
    commit stages (`_commit_test_adds`): the one git read, made only when the message could be a gap. No hit for a
    message the guard cannot read (`_commit_message`; an `-m` with a `$` or a backtick but no heredoc body is a
    substitution it cannot read), an `--amend` with no `-m`, a merge or another replay in progress, a revert's own
    message, and a commit with no test line added."""
    message = _readable_commit_message(args, bodies)
    if message is None:
        return None
    if check_red_run.has_trailer(message) or _replaying(top):
        return None
    row = check_red_run.pending_gap(message, read_adds())
    return ([row], "new", False) if row else None


def _chain_safe(segment):
    """True when the segment cannot change the tree a later commit reads: a git add, a git read,
    `true`, `false`, `cd` (the root already resolves through a cd), `mkdir` (git tracks no empty folder) or a plain
    `VAR=value`, or an `echo` or `printf` with no redirect and no substitution. A commit is judged on its own, so
    the caller never asks about one."""
    call = git_call_of(segment)
    if call is not None:
        return call[0] == "add" or call[0] in _READ_VERBS
    tokens = segment_tokens(segment) or []
    if tokens and all(ASSIGNMENT.match(token) for token in tokens) and not set(segment) & set("`("):
        return True   # a plain `VAR=value` runs nothing; a substitution could, so it stays unsafe
    index = resolve_command(tokens) if tokens else None
    if index is not None and basename(tokens[index]) == "mkdir":
        return not set(segment) & set("`(")   # a substitution in its operands could run anything
    if index is not None and basename(tokens[index]) in ("echo", "printf"):
        return not set(segment) & set("`(<>&")   # a redirect writes a file, a substitution or a `&` runs a command: each can change the tree
    return index is not None and basename(tokens[index]) in ("true", "false", "cd")


def _continues(call):
    """True for a `merge`, `rebase` or `cherry-pick` with `--continue`: it commits the index."""
    return call[0] in _CONTINUE_VERBS and "--continue" in call[1]


def _makes_conflict(call):
    """True for a git step that can leave conflict markers in the tree: merge, pull, rebase,
    cherry-pick, `stash pop`, `stash apply` and am. A `--continue` or `--abort` leaves none."""
    if call[0] == "stash":
        return "pop" in call[1] or "apply" in call[1]
    return call[0] in _CONFLICT_VERBS and not {"--continue", "--abort"} & set(call[1])


def _unresolved(specs):
    """True when an add pathspec holds a substitution, which the guard cannot read."""
    return any(set(spec) & set("$`()") for spec in specs)


def _repo_of(repos, where):
    """`(top folder, has HEAD)` of the checkout at `where`, or None when it is not one. One
    `git rev-parse --show-toplevel --verify -q HEAD`, kept in `repos` by `where`: git prints the top
    folder, then HEAD when it resolves, and exits 1 only for a missing HEAD."""
    if where not in repos:
        done = _git(where, "rev-parse", "--show-toplevel", "--verify", "-q", "HEAD") if where and os.path.isdir(where) else None
        lines = done.stdout.splitlines() if done is not None and done.returncode in (0, 1) else []
        repos[where] = (os.path.normpath(lines[0].strip()), done.returncode == 0) if lines and lines[0].strip() else None
    return repos[where]


def _after_missing_cd(segments, number, cwd, ends, made=frozenset()):
    """True when a `cd` ahead of `segments[number]` named a folder that is missing now and the segment still runs: the
    shell stayed where it was. The walk that reads a failed cd as staying (`failed_cd_stays`) and the one that does
    not trust it (None) differ only there, so a folder in the first and None in the second marks that cd. A folder in
    `made` (`_made_folders`) is read as present."""
    return (dir_before_segment(segments, number, cwd, ends, failed_cd_stays=True, made=made) is not None
            and dir_before_segment(segments, number, cwd, ends, made=made) is None)


_MKDIR_VALUE_FLAGS = ("-m", "--mode", "--context")
_CLONE_VALUE_FLAGS = ("-b", "--branch", "-o", "--origin", "-c", "--config", "-u", "--upload-pack", "-j", "--jobs",
                      "--depth", "--reference", "--reference-if-able", "--separate-git-dir", "--template", "--filter",
                      "--shallow-since", "--shallow-exclude", "--server-option", "--bundle-uri", "--ref-format")
_WORKTREE_ADD_VALUE_FLAGS = ("-b", "-B", "--reason")
_INIT_VALUE_FLAGS = ("-b", "--initial-branch", "--template", "--separate-git-dir", "--object-format", "--ref-format")


def _operands(args, value_flags):
    """The operands of a command's args: a flag is skipped, and so is the value of one in `value_flags`. After `--`
    every arg is an operand."""
    found, skip, ended = [], False, False
    for arg in args:
        if skip:
            skip = False
        elif ended or not arg.startswith("-") or arg == "-":
            found.append(arg)
        elif arg == "--":
            ended = True
        else:
            skip = arg in value_flags
    return found


def _made_folders(segments, number, cwd, ends):
    """The normalized folders that a segment ahead of `segments[number]` makes: a `mkdir`'s operands, a `git clone`'s
    target (git's default name when none is given), a `git init`'s folder and a `git worktree add`'s path, each with its
    parents. A `mkdir`'s parents count only with `-p`; without it the folder counts only when its parent is present
    (a folder on disk, or one made earlier), because the mkdir fails otherwise. Each is resolved against the folder its own segment runs in. Parsing only: no process is
    spawned."""
    made = set()
    for at in range(number):
        tokens = segment_tokens(segments[at]) if segments[at].strip() else None
        index = resolve_command(tokens) if tokens else None
        if index is None:
            continue
        paths, call, parents = [], git_call_of(segments[at]), True
        if basename(tokens[index]) == "mkdir":
            paths = _operands(tokens[index + 1:], _MKDIR_VALUE_FLAGS)
            parents = any(arg == "--parents" or re.match(r"-[a-zA-Z]*p", arg) for arg in tokens[index + 1:])
        elif call is not None and call[0] == "clone":
            operands = _operands(call[1], _CLONE_VALUE_FLAGS)
            if len(operands) > 1:
                paths = [operands[1]]
            elif operands:
                default = operands[0].rstrip("/").rsplit("/", 1)[-1].rsplit(":", 1)[-1]
                paths = [default[:-4] if default.endswith(".git") else default]
        elif call is not None and call[0] == "init":
            paths = _operands(call[1], _INIT_VALUE_FLAGS)[:1]
        elif call is not None and call[0] == "worktree" and call[1][:1] == ["add"]:
            paths = _operands(call[1][1:], _WORKTREE_ADD_VALUE_FLAGS)[:1]
        if not paths:
            continue
        base = dir_before_segment(segments, at, cwd, ends, failed_cd_stays=True, made=frozenset(made))
        c_target = _segment_git_c_target(tokens) if call is not None else None
        if c_target is not None:
            base = _absolute(c_target, base or "")
        for path in paths:
            target = shell_abs(path, base)
            while target and os.path.isabs(target):
                target = os.path.normpath(target)
                if target in made or os.path.dirname(target) == target:
                    break
                parent = os.path.dirname(target)
                if not parents and parent not in made and not os.path.isdir(parent):
                    break   # a mkdir without -p fails when its parent is missing, so nothing is made
                made.add(target)
                target = os.path.dirname(target) if parents else None
    return frozenset(made)


def _git_segment_dir(segments, number, cwd, ends):
    """The folder a git segment runs in: where the shell stands before it (a failed `cd` stays put), moved by `git -C` and
    `--work-tree`; None when that is no absolute folder."""
    segment = segments[number]
    c_target = _segment_git_c_target(segment_tokens(segment) or [])
    where = dir_before_segment(segments, number, cwd, ends, failed_cd_stays=True)
    if c_target is not None:
        where = _absolute(c_target, where or "")
        where = where if os.path.isabs(where) else None
    tree = GIT_WORK_TREE_RE.search(segment)
    if tree and where:
        where = _absolute(tree.group(2), where)
    return where


def _taken_adds(taken, repos):
    """`(wholes, adds)` of the earlier adds one commit takes: `wholes` the tops an add stages whole, `adds` the
    (where, top, specs) of the adds that name paths. `taken` holds (where, specs) with specs None for a whole add."""
    wholes, adds = set(), []
    for add_where, add_paths in taken:
        add_repo = _repo_of(repos, add_where)
        if add_repo is None:
            continue
        if add_paths is None:
            wholes.add(add_repo[0])
        else:
            adds.append((add_where, add_repo[0], add_paths))
    return wholes, adds


def commit_plan_changes(stripped, cwd, wanted_rel):
    """For each `git commit` of a call, `(top, ref, paths)`: the checkout's top folder, the diff base its change is read
    against (`--cached` for a plain commit, `HEAD` when `-a`, a pathspec or an earlier add widens it) and the paths on which
    the commit adds lines and `wanted_rel(top, path)` holds. It reads the same tree the red-run read of a commit reads
    (`_commit_test_adds`, the one reader of what a commit takes) and no message. A commit with no such path, no HEAD or
    no checkout adds no row."""
    rows, pending, repos, ends = [], [], {}, []
    segments = split_segments(stripped, ends)
    for number, segment in enumerate(segments):
        call = git_call_of(segment) if segment.strip() else None
        if call is None or call[0] not in ("add", "commit"):
            continue
        where = _git_segment_dir(segments, number, cwd, ends)
        if call[0] == "add":
            whole, specs = _add_shape(call[1])
            if whole or _unresolved(specs):
                pending.append((where, None))
            elif specs:
                pending.append((where, specs))
            continue
        repo = _repo_of(repos, where)
        taken, pending = pending, []
        if repo is None:
            continue
        top, has_head = repo
        wholes, adds = _taken_adds(taken, repos)
        repos.clear()
        if not has_head:
            continue
        all_flag, specs = _commit_shape(call[1])
        paths = _commit_test_adds(where, top, all_flag, specs, wholes, adds, lambda rel, top=top: wanted_rel(top, rel))
        if paths:
            plain = not (all_flag or specs or wholes or adds)
            rows.append((top, "--cached" if plain else "HEAD", paths))
    return rows


def conflict_markers_hit(stripped: str, cwd: str, is_test_rel=None, raw=None, written_test=None):
    """Return `(kind, file)` for the first commit or push that would carry all three conflict markers
    in one file, else `('', '')`. The kind is `commit`, `push`, `chain` (a push after a commit the
    guard could not judge; the file is then `git push`), or `cd` (a git write, any verb in `GIT_WRITES`, after a `cd`
    into a folder that is missing now and that no earlier segment makes (`_made_folders`), which the shell survives:
    the file is then `git <verb>`; the reason prints no folder, ruling own-476-c-refuse-cd-missing-folder). A push that carries no marker but sends a test
    commit with no valid Red-run trailer returns `('red-run', (found, last, rewritten))` (`_red_run_found`), and one that
    sends a Case line the check fails returns `('red-run-case', (fails, last, rewritten))` (`_case_found`); a caller that
    passes no `is_test_rel` reads no red-run hit. A lone commit (no push after it in the call) that adds test lines with no
    valid trailer in its `-m` returns `('red-run-commit', (found, 'new', False))` (`_commit_red_run`). Each segment is judged from its own command word. `raw` is the
    command before the heredoc strip: a commit's `-m "$(cat <<'EOF' ...)"` message is read from it."""
    pending = []                        # earlier adds no commit has taken: (where, None) stages whole, (where, specs) names paths
    repos = {}                          # where -> (top, has_head), one `git rev-parse` each until the next commit
    readable = True                     # every segment so far is one that cannot change the tree
    blind_commit = blind_triplet = conflict_step = False   # a commit after a blind step / that covers a triplet / a conflict step ran
    ends = []
    segments = split_segments(stripped, ends)
    calls = [git_call_of(segment) if segment.strip() else None for segment in segments]
    # A commit with no push after it lands before any push reads a range, so it needs no red-run read.
    last_push = max((number for number, call in enumerate(calls) if call is not None and call[0] == "push"), default=-1)
    virtual = {"tip": None, "pending": [], "unreadable": False}   # commits of this call that have not landed, for the red-run read
    heads_before = 0                    # heredoc headers in the segments ahead, which picks a segment's own bodies in `raw`
    for number, segment in enumerate(segments):
        if not segment.strip():
            continue
        call = calls[number]
        before, heads_before = heads_before, heads_before + len(heredoc_heads(segment)[0])
        if call is not None and call[0] in GIT_WRITES and _segment_git_c_target(segment_tokens(segment) or []) is None:
            if (_after_missing_cd(segments, number, cwd, ends)
                    and _after_missing_cd(segments, number, cwd, ends, _made_folders(segments, number, cwd, ends))
                    and _repo_of(repos, dir_before_segment(segments, number, cwd, ends, failed_cd_stays=True)) is not None):
                return "cd", "git " + call[0]
        if call is not None and call[0] == "push":
            if blind_commit and (blind_triplet or conflict_step):
                return "chain", "git push"
            kind, found = _push_hit(segment, stripped, cwd, call[1], is_test_rel, virtual)
            if kind:
                return kind, found
            virtual = {"tip": None, "pending": [], "unreadable": False}   # this push sent them
            readable = False
            continue
        if call is None or not (call[0] in ("add", "commit") or _continues(call)):
            readable = readable and _chain_safe(segment)
            conflict_step = conflict_step or (call is not None and _makes_conflict(call))
            continue
        where = _git_segment_dir(segments, number, cwd, ends)   # this segment's own folder
        if call[0] == "add":   # an add reads nothing here: a commit that takes it reads its top folder
            whole, specs = _add_shape(call[1])
            if whole or _unresolved(specs):
                pending.append((where, None))
            elif specs:
                pending.append((where, specs))
            continue
        repo = _repo_of(repos, where)
        if repo is None:
            continue
        top, has_head = repo
        taken, pending = pending, []   # this commit takes the adds so far; the next starts clean
        wholes, adds = _taken_adds(taken, repos)
        repos.clear()   # a commit moves HEAD: the next segment reads afresh
        all_flag, specs = _commit_shape(call[1]) if call[0] == "commit" else (False, [])
        red_hit = None
        if not has_head:   # no HEAD: `git diff` would read an empty tree
            continue
        # An earlier step of this call may edit a test file the commit then takes (`sed -i f && git commit -a`): the hook
        # runs before the shell, so the tree it reads is still clean. `written_test` names the test paths those steps write.
        earlier = " && ".join(prior for prior in segments[:number] if prior.strip()) if (
            written_test and number and (all_flag or specs or wholes or adds)) else ""

        def test_adds(where=where, top=top, all_flag=all_flag, specs=specs, wholes=wholes, adds=adds, earlier=earlier):
            paths = _commit_test_adds(where, top, all_flag, specs, wholes, adds, is_test_rel)
            return list(dict.fromkeys(paths + (written_test(earlier) if earlier else [])))

        if call[0] == "commit" and number < last_push and is_test_rel is not None and _red_run_present():
            bodies = own_heredoc_bodies(segment, raw, before) if raw and "<<" in segment else ()
            _note_commit(virtual, call[1], test_adds(), bodies)
        elif call[0] == "commit" and is_test_rel is not None and _red_run_present():
            bodies = own_heredoc_bodies(segment, raw, before) if raw and "<<" in segment else ()
            red_hit = _commit_red_run(call[1], bodies, _red_run_module(), top, test_adds)
        if specs:
            found = _marker_findings(where, top, ["HEAD", "--", *specs], None)
        else:
            if all_flag or top in wholes:
                found = _marker_findings(top, top, ["HEAD"], None)
            else:
                found = _marker_findings(top, top, ["--cached"], "")
            if top in wholes:
                found.update(_untracked_findings(top, top, None))
            for add_where, add_top, add_paths in adds:
                if add_top != top:
                    continue
                if not (all_flag or top in wholes):
                    for name in _covered_by(add_where, add_paths):
                        found.pop(name, None)
                    found.update(_marker_findings(add_where, top, ["HEAD", "--", *add_paths], None))
                found.update(_untracked_findings(add_where, top, add_paths))
        name = _triplet_file(found)
        if readable and name:
            return "commit", name
        if red_hit:   # read from the index at hook time, whatever command runs before the commit: a miss costs a later push refusal
            return "red-run-commit", red_hit
        if not readable:
            blind_commit = True
            blind_triplet = blind_triplet or bool(name)
    return "", ""


# ---- merge --role: the role is read from this session's own get_session record
ROLE_TIERS = ("lane", "standing")  # glossary-ok: ROLE_TIERS is the existing name; merge.py MERGE_ROLES names the same roles
ROLE_WITH_STEP = "lane"  # the role whose call also names a step (--step), proved by the checkout being on one of that step's lane branches (_lane_branch_proves)
# copy-of: merge/merge_role.py: the guard loads the merge tool only on the paths that need it, never for one constant at import
STANDING_ROLE = "standing"  # ruling own-tiny-fixes-b: a standing session merges through the merge tool
STANDING_HOLDERS = lease.STANDING_HATS  # the hats whose lease proves the standing session role (decision session-tiers; hooks/lease.py, the one home of the hat names)  # glossary-ok: session-tiers is the decision
LANE_BRANCH_PREFIX = lane_head_refs("")[1]  # `lane/`, from the one home of the head refs; a bare slug branch is no proof of a lane
STEP_LEASE_PREFIX = step_lease_name("")  # the name prefix of a lane's step lease (hooks/shared_names.py, the one home)
LANE_MERGE_REPO = SETTINGS_REPO  # the one repo whose lanes hold the lane merge role; merge.py LANE_MERGE_REPO reads the same constant
ROLE_TAG_PREFIX = BUILD_TAG
ROLE_REASON = (
    "merge-role-proof: this session does not prove the merge role it claims. "
    "Only a lane records a role. The merge tool reads any other right to merge by itself. "
    "A lane proves its role by its checkout: be on the lane's own branch, `lane/<slug>` for step <slug> (create it when it does not exist, else switch to it), in a claude-settings checkout, "
    "name that step with --step, then retry; or post the review log on the PR for your branch. Once the review passes: " + LEAVE_THE_MERGE + " "
    "(ruling own-998-b-lane-branch-proof, a lane proves itself by its branch)"
)


PYTHON_VALUE_FLAGS = ("-X", "-W")  # interpreter flags whose next word is a value, never the script (`-m` runs a module, so `python3 -m merge.merge` is not read here; note merge-bare-call-dash-m)


def _merge_tool_call(tokens, index: int, in_merge_dir: bool = False):
    """(the script's file name, the arguments after it) when the command word at `index` is python on `merge/merge.py` or `merge/launch.py`, or the
    script itself run directly (`./merge/merge.py`), or ("", the arguments) when it is the shim `merge`, else None. `in_merge_dir` is True after a
    `cd merge` in the same command, where a script with no folder is the merge folder's. The one reader of the tool's call shapes."""
    word = basename(tokens[index])
    rest = tokens[index + 1:]

    def in_merge_folder(path: str) -> bool:
        folder = basename(os.path.dirname(path.replace("\\", "/")))
        return folder == "merge" or (in_merge_dir and not folder)

    if word.startswith("python"):
        at = 0
        while at < len(rest) and rest[at].startswith("-"):
            at += 2 if rest[at] in PYTHON_VALUE_FLAGS else 1
        script = rest[at] if at < len(rest) else None
        if script is None or basename(script) not in ("merge.py", "launch.py") or not in_merge_folder(script):
            return None
        return basename(script), rest[at + 1:]
    if word == "merge.py" and in_merge_folder(tokens[index]):   # the script run directly, not through an interpreter
        return word, rest
    return ("", rest) if word == "merge" else None


def merge_tool_args(segment: str):
    """The arguments after the merge tool in a segment that runs it, else None. The one reader of which segment runs the merge tool.

    The command word is the shim (`merge`, `~/.claude/bin/merge`, `bin/merge`) or python on
    `merge/merge.py` or `merge/launch.py`.
    """
    tokens = segment_tokens(segment)
    if not tokens:
        return None
    index = resolve_command(tokens)
    found = _merge_tool_call(tokens, index) if index is not None else None
    return found[1] if found else None


# ---- a bare call of the merge script (rule merge-bare-call)
# `python merge/merge.py` runs this checkout's own copy of the merge tool, so a lane worktree cut from an old base runs old code. The shims
# (`merge`, `~/.claude/bin/merge`, `bin/merge`) run the stable copy, and `merge --dev` runs the checkout's own copy on purpose.
UV_VALUE_FLAGS = ("--with", "--with-editable", "--with-requirements", "--python", "-p", "--project", "--directory", "--env-file",
                  "--extra", "--group", "--package", "--index", "--index-url")
BARE_CALL_REASON = (
    "Rule (Git): a bare call of the merge tool's script runs this checkout's own copy, which in a lane worktree cut from an old "
    "base is old code that can print a removed cap or skip a current check. "
    "Remedy: run the merge tool through its shim, `merge <pr> ...` (the stable copy), and add `merge --dev <pr> ...` only when you mean to run "
    "this checkout's own copy (decision stable-branch)."
)


def bare_merge_call(segment: str, in_merge_dir: bool = False) -> bool:
    """True when the segment's command word is python, or `uv run` (with or without python), on the merge folder's merge.py. The shims, `merge --dev`,
    launch.py, the test files beside the script and a grep of it are no hit. The call shapes are _merge_tool_call's. The script run directly
    (`./merge/merge.py`) is a hit too, and so is a bare `merge.py` when `in_merge_dir` says an earlier `cd merge` of the command is in force."""
    tokens = segment_tokens(segment)
    index = resolve_command(tokens) if tokens else None
    if index is None:
        return False
    if basename(tokens[index]) == "uv":
        at = index + 1
        if at >= len(tokens) or tokens[at] != "run":
            return False
        at += 1
        while at < len(tokens) and tokens[at].startswith("-"):
            at += 2 if tokens[at] in UV_VALUE_FLAGS else 1
        if at >= len(tokens):
            return False
        # `uv run merge/merge.py` runs the script with python: read it as the python call it stands for
        tokens, index = (tokens[:at] + ["python"] + tokens[at:], at) if not basename(tokens[at]).startswith("python") else (tokens, at)
    found = _merge_tool_call(tokens, index, in_merge_dir)
    return bool(found) and found[0] == "merge.py"


def last_shell_hit(call):
    """Refuse a bare call of the merge script (rule merge-bare-call). It runs after every other shell family, so a call another rule refuses keeps that
    rule's id. A script a wrapper hands on (`bash -c`, `$(...)`) is read as role_proof_hit reads it. Cost: one substring test per call, then the tokens of
    each segment of a call that names merge.py."""
    stripped = getattr(call, "stripped", None)
    if not stripped or "merge.py" not in stripped:
        return
    in_merge_dir = False   # an earlier `cd merge` of the command: a bare `merge.py` after it is the merge folder's
    for segment, too_deep in _nested_segments(stripped):
        if too_deep:
            continue
        tokens = segment_tokens(segment)
        index = resolve_command(tokens) if tokens else None
        if index is not None and basename(tokens[index]) == "cd" and len(tokens) > index + 1:
            in_merge_dir = basename(tokens[-1].rstrip("/")) == "merge"
        if bare_merge_call(segment, in_merge_dir):
            guard_core.refuse(call.tool, "deny", "merge-bare-call", BARE_CALL_REASON, "python merge script")


def role_call_of(segment: str):
    """Return the role word after the role flag when the segment runs the merge tool with it, else None.

    A role flag with no value gives ''.
    """
    rest = merge_tool_args(segment)
    if rest is None:
        return None
    for at, arg in enumerate(rest):
        if arg == "--role":
            return rest[at + 1] if at + 1 < len(rest) else ""
        if arg.startswith("--role="):
            return arg[len("--role="):]
    return None


def role_step_of(segment: str) -> str:
    """The value after the step flag when the segment runs the merge tool with it (`--step X` or `--step=X`), else ''. The last flag wins, as argparse reads it."""
    rest = merge_tool_args(segment) or []
    step = ""
    for at, arg in enumerate(rest):
        if arg == "--step":
            step = rest[at + 1] if at + 1 < len(rest) else ""
        elif arg.startswith("--step="):
            step = arg[len("--step="):]
    return step


def _own_session_read(transcript: str, own_id: str, created: bool = False):
    """(tags, tagged_after): the own-record read of hooks/own_session.py, without the parent id."""
    # `created` counts a create_session call as a record too: rule lane-one-topic reads a lane by its start.
    return own_session.own_session_read(transcript, own_id, created)[:2]


def _own_get_session_tags(transcript: str, session_id: str):
    """The tags of the newest get_session result in this session's own transcript whose ccr.id is
    session_id (the session's own id, or a target's id for lane-closes-after-records), else None."""
    return _own_session_read(transcript, session_id)[0]


def _nested_segments(text: str, depth: int = 0):
    """Yield (segment, too_deep) for each non-blank segment of `text`, then for each script a segment hands on (inner_commands, the one reader of
    `bash -c`, `$(...)` and the other wrappers), down to MERGE_NEST_DEPTH, and for each command substitution of `text`. A script nested deeper, or text whose
    substitutions nest too deep to cut, is yielded whole, with too_deep True."""
    for segment, too_deep, _where in _nested_segments_in(text, None, depth):
        yield segment, too_deep


def _nested_segments_in(text: str, cwd: str, depth: int = 0):
    """_nested_segments with the directory each segment runs in: (segment, too_deep, where). `where` is dir_before_segment of the segment among its
    siblings, from `cwd`; a script a wrapper hands on starts in its own segment's directory, and a substitution starts in `cwd`. '' is a directory
    that cannot be told (a cd the walk cannot follow), and a too_deep text has none. With `cwd` None no directory is read (every `where` is ''), which
    is _nested_segments."""
    try:
        from guard_env import _substitutions  # the one cut of `$(...)`, backtick and process substitutions outside single quotes
        found, deep = _substitutions(text)
        texts = [part for part, _in_message in found]
    except Exception:
        texts, deep = [text], True   # an unreadable cut is read whole and judged as a refusal where it holds the flag
    if deep:
        yield text, True, ""
    for part in texts:
        ends = []
        segments = split_segments(part, ends)
        for number, segment in enumerate(segments):
            if not segment.strip():
                continue
            where = (dir_before_segment(segments, number, cwd, ends) or "") if cwd is not None else ""
            yield segment, False, where
            tokens = segment_tokens(segment)
            for script in (inner_commands(tokens) if tokens else []):
                if depth >= MERGE_NEST_DEPTH:
                    yield script, True, ""
                else:
                    yield from _nested_segments_in(script, None if cwd is None else where, depth + 1)


def _tags_name_lane_merge_repo(tags) -> bool:
    """True when a cs-repo tag of the own record names LANE_MERGE_REPO: the only repo whose lanes hold the lane merge role. Own tags only, no REST read."""
    return any(repo_tag_names(tag, LANE_MERGE_REPO) for tag in tags)


def _lane_branch_of(root):
    """The branch the checkout at `root` is on, else None: a detached HEAD, a folder that is no checkout and a failed read are each None. One git start
    (`symbolic-ref`). The one reader of a lane's branch, which the lane proofs and the handoff push share."""
    if not root:
        return None
    done = _git(root, "symbolic-ref", "-q", "--short", "HEAD")
    return (done.stdout.strip() or None) if done is not None and done.returncode == 0 else None


def _lane_branch_proves(step, root):
    """True when the checkout at `root` is a lane's (ruling own-998-b-lane-branch-proof): its origin is LANE_MERGE_REPO, compared without case, and its branch is one of
    lane_head_refs of `step`. A record's tags prove nothing (ruling 992a). No step, no folder, a detached HEAD, another repo and a failed read are each False.
    Cost: one origin read (none when the layout extras name the repo) and one `symbolic-ref`."""
    if not step or not root or not os.path.isdir(root):
        return False
    repo = github_repo(root)
    return bool(repo) and repo.lower() == LANE_MERGE_REPO.lower() and _lane_branch_of(root) in lane_head_refs(step)


def _lease_names_for(role: str):
    """The lease names whose live hold by this session proves the merge role `role`: any lease of STANDING_HOLDERS for the standing role
    (ruling 96b), none for any other role. The confirm lease arm reads the standing role's names (ruling 992a)."""
    return STANDING_HOLDERS if role == STANDING_ROLE else ()


def role_proof_hit(stripped: str, transcript: str, cwd: str = "") -> str:
    """Return the matched call when a segment runs the merge tool with a role the own record does not prove, else ''. Fails closed inside the
    clause: any error in the reads is a refusal, because the allow rule has no classifier behind it and the guard-wide crash path fails open.
    Only the lane role is recorded now (ruling 992a): a standing session's role is the hat lease it holds, which merge/merge.py
    reads, so the role flag is refused for every other tier whatever tag or lease the session has. A lane's call is proved by its checkout (ruling
    own-998-b-lane-branch-proof): a cloud session with an id whose checkout is on one of the lane branches of its --step, in LANE_MERGE_REPO
    (_lane_branch_proves). The checkout is the one the call acts in, read as _unproved_confirm reads it: the directory in force where the segment runs
    (_nested_segments_in; a script a wrapper hands on runs where its own segment does) and the -C or --repo-dir value. `transcript` is kept for the callers' signature,
    and no tag of the own record is read.
    Cost: none for a call with no role flag; else, for a lane call, one parse of the call, one origin read and one `symbolic-ref`; no transcript read and no lease read.
    A script a wrapper hands on (`bash -c`, `$(...)`: _nested_segments_in) is judged as a top-level call is; one nested deeper than
    MERGE_NEST_DEPTH that holds a role flag is refused."""
    if "--role" not in stripped:   # the cheap filter: every spelling of the flag holds this text, so no other call is cut or read
        return ""
    for segment, too_deep, where in _nested_segments_in(stripped, cwd):
        if too_deep:
            if "--role" in segment:
                return "merge role in a deep wrapper"
            continue
        role = role_call_of(segment)
        if role is None:
            continue
        if role == ROLE_WITH_STEP:
            try:
                from override import remote_session_id
                if remote_session_id() and _lane_branch_proves(role_step_of(segment), _call_checkout(segment, where)):
                    continue
            except Exception:
                pass
        return "merge role " + role
    return ""


# ---- merge --confirm: the checkout it acts in must be a repo the own record names (rule merge-confirm-repo)
REPO_REASON = (
    "merge-confirm-repo: this session does not prove it may merge in the checkout this command acts in. "
    "A cloud merge is allowed only from a checkout that proves the session: a lane's own branch (`lane/<slug>` for step <slug>) in a claude-settings checkout, "
    "or a checkout whose origin holds a live hat lease of this session (the lease tool takes it by hand). A tag of the session's record proves nothing. "
    "If this session is a lane: be on its lane branch `lane/<slug>` in the checkout the merge acts in (create it when it does not exist, else switch to it), then retry. "
    "Otherwise: " + LEAVE_THE_MERGE + " "
    "(decision merge-confirm-repo, a cloud merge acts only from a checkout that proves the session)"
)


class _FlagsUnreadable(Exception):
    """The merge tool's own parser refused a command's arguments."""


def _merge_flags(rest):
    """The merge tool's parsed arguments for `rest`, read with the tool's own parser (merge.build_parser), so the guard and the tool
    read -C, --repo-dir and --confirm alike. Raises _FlagsUnreadable when the tool is not loadable or the parser refuses."""
    module = merge_module()
    if module is None:
        raise _FlagsUnreadable("the merge tool is not loadable")
    parser = module.build_parser()

    def refuse(message):
        raise _FlagsUnreadable(message)
    parser.error = refuse
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        try:
            return parser.parse_args(list(rest))
        except SystemExit:  # --help and the like exit without calling error
            raise _FlagsUnreadable("the parser exited")


def _merge_target_dir(segments, number: int, cwd: str, ends, repo_dir):
    """The directory of the checkout the merge in `segments[number]` acts in, or None: the -C value (relative to the shell directory
    in force where that segment runs), else that directory. The directory comes from `dir_before_segment`, which walks each earlier
    segment's `cd` in order, ignores `git -C` (it does not move the shell) and returns None for a move it cannot follow (a variable,
    `cd -` with no earlier directory, `popd`): None here is a refusal. `command_root` is not used: it reads the last `cd` of the whole
    command, and its other callers want that."""
    return _dir_with_repo_dir(dir_before_segment(segments, number, cwd, ends), repo_dir)


def _dir_with_repo_dir(where, repo_dir):
    """The checkout directory of a merge call that runs in `where` (None: unknown) with the tool's -C or --repo-dir value `repo_dir` (None: not given):
    `repo_dir` made absolute against `where`, else `where`. None when the directory cannot be told, or the flag has an empty value."""
    if repo_dir is not None:
        if not repo_dir:
            return None
        repo_dir = os.path.expanduser(repo_dir)
        if os.path.isabs(repo_dir):
            return repo_dir
        return os.path.join(where, repo_dir) if where else None
    return where


def _call_checkout(segment: str, where: str):
    """The checkout directory the merge-tool call in `segment` acts in, when the shell is in `where` where it runs: the tool's own parse of the call
    gives -C or --repo-dir (_merge_flags), as _merge_target_dir reads it for a confirm. Raises _FlagsUnreadable when the call does not parse."""
    bare = merge_tool_args(strip_redirections(segment))
    if bare is None:
        raise _FlagsUnreadable("the segment runs no merge tool")
    return _dir_with_repo_dir(where, _merge_flags(_command_words(bare)).repo_dir)


def repo_proof_hit(stripped: str, cwd: str, transcript: str, session_id: str = "") -> str:
    """Return a short label when a cloud session's `merge --confirm` or `merge --ready` acts in a checkout that proves neither a lane (the lane arm: its branch is
    one of its step's lane branches, in LANE_MERGE_REPO) nor a lease holder (the lease arm), else ''. A record's tags prove nothing. Fails closed inside the clause,
    like role_proof_hit: an unparseable command and an unreadable checkout are each a refusal, because the guard-wide crash path fails open.
    --lane-lint merges no pull request and is not judged. Cost: none for a call that is no merge confirm;
    else one parse; the lane arm adds one origin read and one `symbolic-ref` (and one small read of the lane role file when the call names no --role), and the lease arm one lease read.
    `transcript` is kept for the callers' signature.

    A local session is not judged here, and the merge tool reads no merge role for it
    (merge.py read_merge_record).

    A redirection (`2>&1`, `> run.log`) belongs to the shell, not to the merge tool, so the parser reads the segment without them
    (strip_redirections, the quote-aware reader of their shape; a quoted `<` or `>` is text and stays). When the segment no longer
    tokenizes once they are gone (a quote left open), the merge is denied, never skipped."""
    if not is_cloud():
        return ""
    return "merge --confirm or --ready" if _unproved_confirm(stripped, cwd, transcript, 0) else ""


MERGE_NEST_DEPTH = 4  # `bash -c` inside `bash -c` is followed this far; a deeper script is judged as a refusal
PROVED_FLAGS = ("--confirm", "--ready")  # each pushes to the pull request's branch from the checkout it acts in, so each takes the repo proof


def _unproved_confirm(text: str, cwd: str, transcript: str, depth: int) -> bool:
    """True when a `merge --confirm` or `merge --ready` (PROVED_FLAGS) in `text` acts in a checkout the own record does not prove. `text` is the command, or a script a
    segment hands on (`bash -c`, `sh -c`, `eval`: inner_commands, the one reader of those wrappers), which runs in the directory its own
    segment is in. A `)` or `&` glued to the last word ends the merge's arguments (_command_words), so a merge closing a subshell is read.
    Only a cloud session reaches this (repo_proof_hit)."""
    ends = []
    segments = split_segments(text, ends)
    for number, segment in enumerate(segments):
        if not segment.strip():
            continue
        tokens = segment_tokens(segment)
        scripts = inner_commands(tokens) if tokens else []
        if scripts:
            if depth >= MERGE_NEST_DEPTH:
                if any(f in script for script in scripts for f in PROVED_FLAGS):
                    return True
            else:
                where = dir_before_segment(segments, number, cwd, ends) or ""
                if any(_unproved_confirm(script, where, transcript, depth + 1) for script in scripts):
                    return True
        if merge_tool_args(segment) is None:
            continue
        try:
            rest = _command_words(merge_tool_args(segment))
            bare = merge_tool_args(strip_redirections(segment))
            bare = None if bare is None else _command_words(bare)
            if not any(f in (rest if bare is None else bare) for f in PROVED_FLAGS):
                continue
            if bare is None:
                raise _FlagsUnreadable("the segment does not tokenize without its redirections")
            flags = _merge_flags(bare)
            if flags.lane_lint or not (flags.confirm or flags.ready):
                continue
            target = _merge_target_dir(segments, number, cwd, ends, flags.repo_dir)
            from override import remote_session_id
            own_id = remote_session_id()
            # The lane arm (ruling own-998-b-lane-branch-proof): the target checkout is on one of the lane branches of the lane's step, in LANE_MERGE_REPO. The step is
            # the call's own --step when it names the lane role, else the step of this session's lane role file, which the merge tool reads (lane_role_record). A tag proves nothing.
            step = flags.step if flags.role == ROLE_WITH_STEP else ""
            if own_id and not step:
                module = merge_module()
                step = ((module.lane_role_record() or {}).get("step") or "") if module is not None else ""
            if own_id and _lane_branch_proves(step, target):
                continue
            # The lease arm: a live lease of any standing hat that this session holds on the origin of the target checkout proves the
            # confirm (ruling 992a). No record is needed, and a set_session_tags call does not void it: a tag proves nothing.
            if own_id and _lease_proves(_lease_names_for(STANDING_ROLE), own_id, _checkout_top(target)):
                continue
        except Exception:
            pass
        return True
    return False


LANE_READY_REASON = (
    "merge-role-proof: this session's own record is a claude-settings lane's. A lane marks only its own pull request ready, once, "
    "through the merge tool: the tool's role flag with its own step, then the pull request number and the ready flag, on a pull request whose head is that step's branch. "
    "A lane makes no other ready mark. " + LEAVE_THE_MERGE + " "
    "(decision session-tiers, a session's role decides which merge acts it may run)"  # glossary-ok: session-tiers is the decision's file name
)


def lane_ready_hit(stripped: str, transcript: str, folder: str = "") -> str:
    """Return a label when a cloud session that is a claude-settings lane (_own_record_is_lane: the tags of its own newest get_session record, or the checkout `folder`
    shows it) runs the merge tool's ready mark, else ''. A call is let through only when it names the lane role and a --step, and the pull
    request it names has a head that is one of lane_head_refs of that step (_lane_ready_own_pr). A lane of another repo or with no cs-repo tag, a session with another or no cs-build tag, and a
    session with no readable record are not judged here: the repo proof
    (repo_proof_hit) still judges each. A script a wrapper hands on is read as a top-level call is (_nested_segments); one nested deeper
    than MERGE_NEST_DEPTH that holds the flag counts as a call. Cost: one parse per merge-tool segment, one transcript read when a ready flag is found,
    and one pull request read when the call names the lane role."""
    if not is_cloud() or "--ready" not in stripped:   # the cheap filter: a call with no ready flag reads no transcript
        return ""
    for segment, too_deep in _nested_segments(stripped):
        if too_deep:
            called = "--ready" in segment
        else:
            rest = merge_tool_args(segment)
            try:
                called = rest is not None and "--ready" in _command_words(rest)
            except Exception:
                called = True   # an unreadable merge-tool segment fails closed, as the other clauses do
        if not called:
            continue
        if _own_record_is_lane(transcript, folder) and (too_deep or not _lane_ready_own_pr(segment)):
            return "merge --ready from a lane"
    return ""


def _lane_ready_own_pr(segment: str) -> bool:
    """True when the merge-tool call in `segment` is a lane's ready mark of its own pull request: the lane role with a step (role_proof_hit proves it by the checkout),
    the ready flag without --confirm, a pull request number, and a head on that number in LANE_MERGE_REPO that is one of lane_head_refs of the step.
    The read is the merge tool's own Host, so the guard and the tool read a head alike. Any failure is False: an unread pull request is refused."""
    try:
        bare = merge_tool_args(strip_redirections(segment))
        if bare is None:
            return False
        flags = _merge_flags(_command_words(bare))
        if flags.role != ROLE_WITH_STEP or not flags.step or not flags.ready or flags.confirm or not str(flags.pr or "").isdigit():
            return False
        module = merge_module()
        if module is None:
            return False
        info = module.Host(repo=LANE_MERGE_REPO).pr(int(flags.pr))
        return info["branch"] in lane_head_refs(flags.step)
    except Exception:
        return False


def _own_step_lease_held(root) -> bool:
    """True when this session holds a live step lease (name `step-<slug>`) on the origin of the checkout at `root`: one `lease.tips` read (one `ls-remote`, plus one fetch and
    one log when a record is new to the process). A read that cannot finish is True, so the caller refuses: a lane's judge never passes on an unknown."""
    try:
        holder = lease.holder_id(os.environ)
        if not holder:
            return False
        return any(record.fields.get("holder") == holder for record in lease.tips(root, LEASE_REMOTE, STEP_LEASE_PREFIX).values())
    except Exception:
        return True


def _checkout_is_lane(folder: str, read_lease: bool = True) -> bool:
    """True when the checkout at `folder` shows this session is a claude-settings lane, whatever its record's tags say: its origin is LANE_MERGE_REPO and one of three holds.
    The branch is `lane/<x>`; or the lane role file's step proves by
    _lane_branch_proves (the step is the file's, never the branch name's); or the session holds a step lease (_own_step_lease_held), read last and only when `read_lease`.
    No folder, no checkout (no `.git` above it), no GitHub origin and another repo are False; a checkout whose origin git cannot name is True (_lease_checkout). Cost: one origin read (none when the layout extras name the repo) and one `symbolic-ref`; the merge tool loads only when the lane role file exists; a lease read adds one `ls-remote`. A lease read that fails is True."""
    try:
        root, repo = _lease_checkout(folder)   # the one reader of a checkout and its origin: it raises when git cannot name the origin
    except Exception:
        return True   # a checkout whose origin cannot be read is refused, never read as another repo
    if not root:
        return False
    if not repo or repo.lower() != LANE_MERGE_REPO.lower():
        return False
    branch = _lane_branch_of(root) or ""
    if branch.startswith(LANE_BRANCH_PREFIX):
        return True
    # The role file exists only in a session that was given a lane role; without it the merge tool's load (a heavy import) would find no step.
    module = merge_module() if os.path.isfile(merge_role_file()) else None
    step = ((module.lane_role_record() or {}).get("step") or "") if module is not None else ""
    if step and _lane_branch_proves(step, root):
        return True
    return read_lease and _own_step_lease_held(root)


def _own_record_is_lane(transcript: str, folder: str = "", read_lease: bool = True) -> bool:
    """True when this session is a claude-settings lane: its own newest get_session record in `transcript` carries cs-build:lane and a cs-repo tag naming LANE_MERGE_REPO, or the
    call's checkout `folder` shows it (_checkout_is_lane: a `lane/` branch, the role file's step, or a step lease the session holds). The tags stay; the checkout reads sit
    beside them, so a record with no tag no longer lets a lane through. No id is False: the callers refuse only a session that proves it is a lane, and the repo proof
    judges the rest. A tag read that fails falls to the checkout reads; a checkout read that fails refuses (_own_step_lease_held). `read_lease` False skips the lease read,
    for a caller that reads it last (agent_send_hit). Cost: the tag read as before, and, when the tags prove nothing and `folder` is given, _checkout_is_lane."""
    try:
        from override import remote_session_id
        own_id = remote_session_id()
        tags = _own_get_session_tags(transcript, own_id) if own_id and transcript else None
    except Exception:
        return False
    if not own_id:
        return False
    if tags is not None and LANE_TAG in tags and _tags_name_lane_merge_repo(tags):
        return True
    return bool(folder) and _checkout_is_lane(folder, read_lease)


_AGENT_REF = re.compile(r"\s*\[[^\]]*\]\s*$")  # a SendMessage reply address ends in ` [ref]`; the bare id is what stays
_SPAWN_TOOL_NAMES = ("Agent", "Task")


def spawn_kinds(transcript: str):
    """{agentId: "named" | "unnamed" | "older"} for the Agent spawns in `transcript`, or None when it cannot be read.
    The id is the launch result's toolUseResult.agentId; "named" is a spawn whose input carried a `name` that no newer
    spawn took, "older" the earlier of two spawns that took one name, "unnamed" a spawn with no name."""
    try:
        from guard_core import lint_dir  # lazy: the one home of where lint/ is
        lint = lint_dir()
        if lint not in sys.path:
            sys.path.insert(0, lint)
        import _transcript
        records = _transcript.read_transcript(transcript)
    except Exception:
        return None
    given, spawns = {}, []  # tool_use id -> name; (agentId, name) in launch order
    for rec in records:
        for use in _transcript.tool_uses(rec):
            if use.get("name") in _SPAWN_TOOL_NAMES and isinstance(use.get("id"), str):
                name = (use.get("input") or {}).get("name")
                given[use["id"]] = name.strip() if isinstance(name, str) else ""  # blank is no name
        result = rec.get("toolUseResult")
        if isinstance(result, dict) and isinstance(result.get("agentId"), str):
            for block in _transcript.tool_results(rec):
                if block.get("tool_use_id") in given:
                    spawns.append((result["agentId"], given[block["tool_use_id"]]))
    holder = {name: agent for agent, name in spawns if name}  # the newest spawn holds a name
    return {agent: ("unnamed" if not name else "named" if holder[name] == agent else "older") for agent, name in spawns}


def agent_send_hit(payload, tool: str, tool_input, transcript: str, folder: str = ""):
    """Return ("deny", matched) when a lane's built-in SendMessage is addressed to the bare agentId of a spawn that had a
    name, else None (rule sendmessage-session-id). The name addresses it. Passes: a name, `main`, an id no spawn holds, a
    spawn with no name or a blank one (the SendMessage tool text prescribes the raw id for it, so no name can address it),
    the older of two spawns that took one name (the newer holds the name, so the raw id is the only route), a send from
    an agent, and a session that is not a lane or whose transcript cannot be read. A spawn with no name is not refused at
    launch: the PreToolUse payload may strip `name`, unmeasured. Cost: a send with no remote id reads no transcript; any other SendMessage reads one; the lane judge (_own_record_is_lane) runs only
    for a send to a named spawn."""
    if tool != "SendMessage" or not isinstance(tool_input, dict) or (payload or {}).get("agent_id"):
        return None
    target = tool_input.get("to")
    if not isinstance(target, str) or not isinstance(transcript, str) or not transcript:
        return None
    target = _AGENT_REF.sub("", target)
    if not target:
        return None
    # No remote id is no lane (_own_record_is_lane), so such a send reads no transcript. Then the spawn kind is read, so a send to anything but a named spawn pays no git start; the judge (tags, then checkout, then lease) runs only for a named one.
    try:
        from override import remote_session_id
        if not remote_session_id():
            return None
    except Exception:
        return None
    if (spawn_kinds(transcript) or {}).get(target) != "named":
        return None
    if _own_record_is_lane(transcript, folder):
        return "deny", "SendMessage to a bare agent id"
    return None


def lane_mcp_ready_hit(tool: str, tool_input, transcript: str, folder: str = "") -> str:
    """Return a label when a cloud session whose own record is a claude-settings lane's (_own_record_is_lane) marks a pull request ready through the MCP update tool (draft false), else ''.
    Only a draft of exactly False counts: a title edit, no draft field and draft true mark nothing ready. The refusal is LANE_READY_REASON, as for
    lane_ready_hit. Cost: none for another tool; one transcript read for a draft-false update."""
    if tool != READY_PAGE_MCP_TOOL or not is_cloud() or not isinstance(tool_input, dict) or tool_input.get("draft") is not False:
        return ""
    return "update_pull_request draft false from a lane" if _own_record_is_lane(transcript, folder) else ""


# ---- a ready mark by MCP with no ready run that stood for the head (rule ready-mcp-mark-guard, decision ready-mcp-mark-guard)
# `merge <pr> --ready` and `merge <pr> --confirm` on a draft run the draft step, which writes no durable record of its pass. It prints lines (merge/merge.py READY_*_FMT),
# and they reach the guard only as the result of the Bash call in this session's transcript (read by lint/_transcript.py, the one home).
# The patterns are built from those templates (ready_line_pattern), never copied here. A run stands for a head when its pass line names it, when a dry-merge line maps the
# pass's sha to it, or, in a repo with no ready checks, when a line of the step names it. `--fast-checks` prints the pass line but builds no records page: it stands for nothing.
# Cost: a call that marks nothing ready reads nothing: a shell text holding `ready` is only parsed (ready_page_calls). A ready mark costs one transcript read, the merge
# tool's load, the agent scan, and, once a pass stood, one read of the pull request's head per selector, made after the scan, so a head that moved during it is judged as it is.
# The scan keeps the budget the head read needs: it stops at ready_head_reserve(), the measured read time plus what the start rule asks for. A head read that raises, or finds
# less of the budget left than one full hang stop (ready_start_needs), refuses as unknown (decision guard-hooks-fail-closed).
# A call with no transcript, or one that cannot be read, is not judged here: it is handed to rule records-page-ready, which reads the page live (ready_mark_hit's `unjudged` out-list).
READY_RUN_FLAGS = ("--ready", "--confirm")
READY_MARK_UNKNOWN_REASON = (
    "Rule (Git, guard-hooks-fail-closed): the head of this pull request could not be read, so it is unknown whether a `merge %(n)s --ready` run "
    "of this session passed its ready checks on it (rule ready-mcp-mark-guard): %(cause)s. A read that cannot run refuses. "
    "Remedy: %(remedy)s "
    "(decision guard-hooks-fail-closed, a guard that cannot run its read refuses)"
)
READY_MARK_UNKNOWN_REMEDY = "retry when the read works, as a separate command."
READY_MARK_BEHIND_REMEDY = (
    "the merge tool the guard loaded is behind %s, and a tool that old can fail this read. From the claude-settings clone, "
    "run merge/install_from_main.sh, which moves the install to that ref, then retry."
)
READY_MARK_REASON = (
    "Rule (Git, ready-mcp-mark-guard): no `merge %(n)s --ready` run in this session passed its ready checks on %(head)s. A ready mark made without that pass "
    "skips the ready checks and the records step, so the confirm refuses it and costs a second CI run (PR 3255 and PR 3472, 2026-11-15). "
    "Remedy: run `merge %(n)s --ready` as its own command in this session and let it pass, then repeat this call as a separate command once its draft run shows. "
    "%(bg)s(decision ready-mcp-mark-guard, a ready mark needs a ready pass on the head)"
)
# Added when a background `merge <pr> --ready` run of this session has an output file that nothing counted yet: no completed notice names it and no read of it shows.
READY_MARK_BG_NOTE = (
    "A background `merge %(n)s --ready` run of this session wrote its output to %(path)s, and no completed notice or read of it shows: "
    "wait for its completion notice, or Read that output file once the run finishes, then repeat the call. "
)
READY_OUTPUT_READ_MAX = 4_000_000  # bytes read from the end of a counted run's output file: the pass line is printed last
READY_FAST_FLAG = "--fast-checks"  # a run with it builds no records page, so a call naming it stands for nothing, wrapper script or not
READY_LINE_LEAD = "merge: "  # every READY_*_FMT line opens with this; a result with no such text holds no ready line, so the patterns run only on a result that has it


def _ready_stood_shas(text: str, merge) -> set:
    """The shas (7 to 40 hex chars) that the ready run whose result is `text` stands for: its pass shas, the head a dry-merge line maps a pass sha to, and,
    when the run declared no ready checks, the head each sha-bearing line of the draft step names. `merge` is the merge tool module, the home of the line templates."""
    pattern = merge.ready_line_pattern
    shas = {m.group("sha") for fmt in (merge.READY_PASS_FMT, merge.READY_PASS_SKIPPED_FMT) for m in pattern(fmt).finditer(text)}
    for m in pattern(merge.READY_DRY_FMT).finditer(text):
        if any(sha.startswith(m.group("dry")) or m.group("dry").startswith(sha) for sha in shas):
            shas.add(m.group("head"))
    if merge.READY_NO_CHECKS_LINE in text:
        for fmt in (merge.READY_UNCHECKED_FMT, merge.READY_RECORDS_CURRENT_FMT, merge.READY_RECORDS_PUSHED_FMT, merge.READY_MERGED_FMT,
                    merge.READY_CLAIM_STOP_FMT):
            shas.update(m.group("sha") for m in pattern(fmt).finditer(text))
    return shas


READY_BACKGROUND_MARKERS = ("Command running in background with ID:", "moved to the background")  # the harness text of a call started in, or moved to, the background


def _started_in_background(tool_input, rec, text: str) -> bool:
    """True when a ready call's start result shows a background run: the call asked for run_in_background, the result carries a backgroundTaskId (the
    field stall_watch scan_jobs reads, which also holds for a call the Bash timeout moved to the background), or the result text carries a harness marker."""
    tur = rec.get("toolUseResult")
    return (tool_input.get("run_in_background") is True or (isinstance(tur, dict) and isinstance(tur.get("backgroundTaskId"), str))
            or any(marker in text for marker in READY_BACKGROUND_MARKERS))


def _result_text(result) -> str:
    """The text of one tool_result block: its string content, or the text blocks of a list content joined with a space."""
    content = result.get("content")
    return content if isinstance(content, str) else " ".join(
        b.get("text", "") for b in content or [] if isinstance(b, dict) and isinstance(b.get("text"), str))


def _notice_text(rec) -> str:
    """The text of a task notice record, else '': a user record whose content is a string or holds text blocks (never a tool result, whose text may
    quote a notice), or a queued_command attachment's prompt. stall_watch scan_jobs reads the same two forms."""
    if rec.get("type") == "attachment":
        att = rec.get("attachment")
        prompt = att.get("prompt") if isinstance(att, dict) else None
        return prompt if isinstance(prompt, str) else ""
    if rec.get("type") != "user":
        return ""
    content = (rec.get("message") or {}).get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(b["text"] for b in content if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str))
    return ""


def _read_output_file(path: str):
    """The last READY_OUTPUT_READ_MAX bytes of the file at `path` as text, or None when it cannot be read."""
    try:
        with open(path, "rb") as handle:
            handle.seek(0, os.SEEK_END)
            handle.seek(max(0, handle.tell() - READY_OUTPUT_READ_MAX))
            return handle.read().decode("utf-8", "replace")
    except OSError:
        return None


def _ready_scan_ends() -> float:
    """The elapsed seconds at which the budget left is the head read's reserve (ready_head_reserve): the scan counts nothing more from then on. The caller has read the budget."""
    return (ready_hook_budget() or 0.0) - ready_head_reserve()  # compared on the elapsed clock, in the terms the clock counts


def _scan_ready_records(records, merge, tools, outputs: dict, read_paths: set, shas: set, spawned=None, scripts: bool = False) -> None:
    """Add to `shas` the shas that the records of one transcript stand for (see _ready_pass_shas). `tools` is (the _transcript module, the stall_watch
    module). `outputs` and `read_paths` hold the background-run bookkeeping of that transcript and are filled here. A dict passed as `spawned` is filled
    with the agent ids that this transcript's own Agent results carry. With `scripts` true, a Bash or PowerShell call whose text holds no ready flag (a wrapper
    script that runs `merge <pr> --ready`) stands too, for the lines its own result or its background output file holds, unless its text already holds a
    ready line: a line the call itself carries is typed text, not the merge tool's output."""
    from guard_rule9 import SPAWN_TOOLS  # lazy: guard_checkout imports this module
    _transcript, stall = tools
    ready_calls = {}  # ready call id -> its input: only a background start result names an output file
    script_calls = set()  # ids of the ready calls that hold no ready flag in their text (`scripts` only): counted by their output, not by their text
    read_calls = set()
    spawn_calls = set()
    counted = set()  # output files that a completed notice already counted
    for rec in records:
        for use in _transcript.tool_uses(rec):
            tool_input = use.get("input") or {}
            command = tool_input.get("command")
            if not isinstance(use.get("id"), str):
                continue
            shell = use.get("name") in ("Bash", "PowerShell") and isinstance(command, str)
            if shell and any(flag in command for flag in READY_RUN_FLAGS):
                ready_calls[use["id"]] = tool_input
            elif shell and scripts and READY_FAST_FLAG not in command and not any(path in command for path in outputs) and not _ready_stood_shas(command, merge):
                ready_calls[use["id"]] = tool_input  # the output of any other shell call may hold a pass line
                script_calls.add(use["id"])
            elif use.get("name") == "Read" and tool_input.get("file_path") in outputs:
                read_calls.add(use["id"])
                read_paths.add(tool_input["file_path"])
            elif shell and any(path in command for path in outputs):
                read_calls.add(use["id"])
                read_paths.update(path for path in outputs if path in command)
            elif spawned is not None and use.get("name") in SPAWN_TOOLS:
                spawn_calls.add(use["id"])
        for result in _transcript.tool_results(rec):
            text = _result_text(result)
            if result.get("tool_use_id") in read_calls:
                shas |= _ready_stood_shas(text, merge)
            elif result.get("tool_use_id") in ready_calls:
                if READY_LINE_LEAD in text or result.get("tool_use_id") not in script_calls:
                    shas |= _ready_stood_shas(text, merge)
                started = stall.RESULT_PATH.search(text) if _started_in_background(ready_calls[result["tool_use_id"]], rec, text) else None
                if started:
                    outputs[started.group(1)] = ready_calls[result["tool_use_id"]].get("command")
            elif result.get("tool_use_id") in spawn_calls:
                tur = rec.get("toolUseResult")
                if isinstance(tur, dict) and isinstance(tur.get("agentId"), str):
                    spawned[tur["agentId"]] = True
        notice = _notice_text(rec) if outputs else ""  # no background ready start yet: no notice can name its file
        for note in notice.split(TASK_NOTIFICATION_TAG)[1:]:
            status, named = stall.TASK_STATUS.search(note), stall.NOTICE_OUTPUT.search(note)
            path = named.group(1).strip() if named else ""
            if not status or status.group(1).strip().lower() != "completed" or path not in outputs or path in counted:
                continue
            script = not any(flag in (outputs[path] or "") for flag in READY_RUN_FLAGS)
            if script and ready_elapsed() >= _ready_scan_ends():  # a call with no ready flag may be any of the session's background calls: it never spends the head read's share
                continue
            counted.add(path)  # one read per file, a missing file included
            body = _read_output_file(path)  # the notice names the file, and a ready start of this transcript named the same path
            if body is not None:
                read_paths.add(path)
                shas |= _ready_stood_shas(body, merge)


def _ready_pass_shas(transcript: str, merge, unread=None):
    """The shas that a `--ready` or `--confirm` Bash or PowerShell call of this transcript stood for (_ready_stood_shas), or None when the
    transcript cannot be read. Each counted pass names its head through its pass line, and the caller matches that sha to the pull request's head.
    A run in the background stands for its shas once the transcript reads its output (whether it started in the background or the timeout moved it there,
    _started_in_background): a Read of the output file, or a Bash or PowerShell command that names it, whose result holds the run's lines. The output path
    is the one the run's start result names (stall_watch RESULT_PATH, the one home of that format), so a pass in any other file counts for nothing.
    It also stands once a completed task notice of this transcript names that same path (stall_watch NOTICE_OUTPUT): the guard then opens that one file.
    A failed notice, a path no ready start named and a file with no pass line count nothing.
    A ready run of an agent this session spawned counts as the parent's run does. The agent ids are those the toolUseResult of this transcript's own
    Agent results carry, and the only file read for each is `agent-<id>.jsonl` in this session's folder (own_session.agent_transcript_path), from its last
    READY_OUTPUT_READ_MAX bytes only. The agent files are read newest first and only while the budget left (ready_budget_left()) is above ready_head_reserve(), so the head read
    that follows keeps its time: the scan stops and counts nothing more from agents, and the refusal stands.
    A caller that passes a dict as `unread` gets it filled with {output path: the start command} for each background ready run of this transcript (its
    start command holds a READY_RUN_FLAGS flag; a wrapper script's does not) whose file no notice and no call counted. That only feeds the refusal's text and never changes the shas."""
    from guard_core import lint_dir  # lazy: the one home of where lint/ is
    lint = lint_dir()
    if lint not in sys.path:
        sys.path.insert(0, lint)
    try:
        import _transcript
        records = _transcript.read_transcript(transcript)
        stall = importlib.import_module("stall_watch")
    except Exception:
        return None
    tools = (_transcript, stall)
    outputs = {}  # output file of each background ready run seen so far -> its start command
    read_paths = set()
    shas = set()
    spawned = {}
    _scan_ready_records(records, merge, tools, outputs, read_paths, shas, spawned, scripts=True)
    if unread is not None:
        unread.update((path, command) for path, command in outputs.items()
                      if path not in read_paths and any(flag in command for flag in READY_RUN_FLAGS))
    from guard_checkout import AGENT_ID  # lazy: guard_checkout imports this module
    scan_ends = _ready_scan_ends()
    for agent in reversed(list(spawned)):  # the newest agent first: it is the likeliest to hold the pass
        if ready_elapsed() >= scan_ends:  # keep back the head read's share: a call that runs past the hook's timeout is let through
            break
        path = own_session.agent_transcript_path(transcript, agent) if AGENT_ID.match(agent) else ""
        try:
            # Only the last READY_OUTPUT_READ_MAX bytes, oldest record first. A run whose start fell before that cut counts nothing.
            agent_records = list(reversed(list(_transcript.tail_records(path, READY_OUTPUT_READ_MAX)))) if path and os.path.isfile(path) else []
        except Exception:  # an agent file that cannot be read counts nothing
            continue
        _scan_ready_records(agent_records, merge, tools, {}, set(), shas)
    return shas


def _ready_bg_note(unread: dict, number: str) -> str:
    """READY_MARK_BG_NOTE for the latest unread background ready run on pull request `number` (a whole token of its start command), else ''.
    It only adds text to the refusal; no verdict reads it."""
    if not number.isdigit():
        return ""
    for path, command in reversed(list(unread.items())):
        if number in (token.lstrip("#") for token in command.split()):
            return READY_MARK_BG_NOTE % {"n": number, "path": path}
    return ""


def _ready_mark_unknown(number: str, cause: str):
    """(reason, matched) of a head read that could not run: the one refusal of an unread head, with the stale-install remedy when it fits."""
    behind = merge_tool_behind_followed_ref() if ready_cause_read_fits() else ""
    remedy = READY_MARK_BEHIND_REMEDY % behind if behind else READY_MARK_UNKNOWN_REMEDY
    return READY_MARK_UNKNOWN_REASON % {"n": number, "cause": cap_safe(cause, 200), "remedy": remedy}, "ready mark, head read unknown #" + number


def ready_mark_hit(tool: str, tool_input, transcript: str, where: str, command: str = "", *, unjudged=None):
    """-> hit: (reason, matched) when a ready mark, by MCP update with draft false or by the shell `gh pr ready` (ready_page_calls, the one
    parser of both), marks a pull request ready and this session's transcript shows no `merge <pr> --ready` or `--confirm` run that stood for the head the pull
    request has now, else None. The head is read here, once per selector, after the agent scan, so a head that moved during the scan is judged as it is. A head
    read that raises, or finds less of the call's budget left than one full hang stop (ready_start_needs), refuses as unknown. The caller's `unjudged` list, when passed, gets the (selector, repo, cause)
    of each call this rule could not judge (an out-list, so the return stays the hit that the refusal-cite audit reads), which the records-page-ready rule reads live: no transcript, an unreadable transcript, no merge tool, or an MCP selector that is no number.
    Judged only in a repo that uses the merge tool: a call that marks nothing ready, or is made elsewhere, gives None and adds nothing. An MCP selector may carry a
    leading `#`, as ready_page_read reads it; a shell selector may also be a branch, a URL or empty, which `Host.pr_number` resolves."""
    if not isinstance(unjudged, list):  # a check never raises: a value that is no list is a fresh out-list
        unjudged = []
    mcp = tool == READY_PAGE_MCP_TOOL
    if mcp and (not isinstance(tool_input, dict) or tool_input.get("draft") is not False):
        return None
    if not mcp and (not isinstance(command, str) or "ready" not in command.lower()):
        return None
    if not where or not uses_merge_tool(where):
        return None
    calls = ready_page_calls(tool, tool_input if isinstance(tool_input, dict) else {}, command)  # before the merge tool loads: a text with no ready call starts nothing
    if not calls:
        return None

    def not_judged(cause):
        unjudged.extend((selector, repo, cause) for selector, repo in calls)
    if not isinstance(transcript, str) or not transcript:
        not_judged("no transcript")
        return None
    module = merge_module()
    if module is None:
        not_judged("no merge tool")
        return None
    budget = ready_hook_budget()  # before the transcript read: a budget that cannot be read refuses the mark
    if budget is None:
        number = calls[0][0][1:] if calls[0][0][:1] == "#" else calls[0][0]
        return _ready_mark_unknown(number if number.isdigit() else "<pr>", READY_BUDGET_UNREAD_CAUSE)
    ready_budget_left()  # starts the call's clock (when guard.py set none) before the transcript read, so that read counts against the budget
    unread = {}
    shas = _ready_pass_shas(transcript, module, unread)
    if shas is None:
        not_judged("unreadable transcript")
        return None
    for selector, repo in calls:
        selector = selector[1:] if selector[:1] == "#" and selector[1:].isdigit() else selector
        if mcp and not selector.isdigit():
            unjudged.append((selector, repo, "MCP selector not a number"))
            continue
        number = selector if selector.isdigit() else "<pr>"
        head = ""
        if shas:  # no stood sha at all refuses without a head read
            try:
                needs = ready_start_needs()
                seconds = ready_budget_left()
                if seconds < max(1, needs):
                    return _ready_mark_unknown(number, READY_BUDGET_OUT_CAUSE % budget)
                with module.shared_deadline(seconds), start_rule(module, needs):
                    host = module.Host(repo=repo or None, cwd=where)
                    resolved = host.pr_number(selector)
                    number = str(resolved)
                    head = host.pr(int(resolved))["head"]
            except Exception as e:  # a timeout, a Stop, a missing gh, malformed JSON: the head is unread
                return _ready_mark_unknown(number, read_cause(e))
            if any(head.startswith(sha) for sha in shas):
                continue
        named = "its current head " + head[:9] if head else "its current head"
        return (READY_MARK_REASON % {"n": number, "head": named, "bg": _ready_bg_note(unread, number)}, "ready mark with no ready pass #" + number)
    return None


# ---- a pull request created with no line that names its session (rule pr-create-session-link, decision pr-create-session-link)
# Every pull request names the session that opened it, in any repo and folder, and the agent that opens it is the one that can add the line, so the
# refusal comes at creation. The line and its reader live in hooks/own_session.py, which merge.py shares. Judged: the MCP create tool from any
# session with a known id, and a shell `gh pr create` from a desktop session (gh-write-cloud judges a cloud one). A session with no id
# passes. Cost: env reads, and for a shell create a parse of the call and a read of its body file. No gh call.
CREATE_PR_MCP_TOOL = "mcp__github__create_pull_request"
PR_SESSION_LINK_REASON = (
    "Rule (Git, pr-create-session-link): this pull request's body has no line that names this session. Every pull request names its session, "
    "so the session can be found from any machine. Remedy: add this line to the body, on its own line, then retry: `%(line)s`. "
    "The body is read from text in the call, or from a file that exists before the call runs. "
    "The merge tool reads that line to tell which session opened the pull request: without it, a standing session may not confirm its own draft. "
    "(decision pr-create-session-link, a pull request body names its session)"
)


def _shell_create_lacks_line(segment: str, raw: str, where: str, before: int) -> bool:
    """True for a `gh pr create` segment (or a `sh -c` script holding one) whose body, as far as the guard reads it, does not name
    this session. A body that cannot be read holds no line."""
    from guard_cite import heredoc_offsets, message_texts  # here: guard_cite imports this module
    tokens = segment_tokens(segment) or []
    script = inline_script(tokens) if tokens else ""
    if script:
        ends = []
        parts = split_segments(script, ends)
        return any(_shell_create_lacks_line(part, script, where, ahead)
                   for part, ahead in zip(parts, heredoc_offsets(parts, ends)) if part.strip())
    rest = gh_call_of(segment)
    if rest is None or rest[:2] != ["pr", "create"] or "-h" in rest or "--help" in rest:
        return False
    _, texts, unread = message_texts(segment, raw, where, before)
    return bool(unread) or not any(own_session.own_session_link(text) for text in texts)


def _shell_create_hit(command: str, where: str) -> bool:
    """True when the command, or a text its `$( )` or backticks run, holds a create that lacks the line."""
    if "create" not in command:  # most shell calls: no parse
        return False
    from guard_cite import heredoc_offsets  # here: guard_cite imports this module
    from guard_env import substitution_commands
    stripped = strip_heredoc_bodies(command)
    for text in (stripped, *substitution_commands(command, stripped)):
        ends = []
        segments = split_segments(text, ends)
        offsets = heredoc_offsets(segments, ends, stripped == command)
        if any(_shell_create_lacks_line(segment, command, where, before)
               for segment, before in zip(segments, offsets) if segment.strip()):
            return True
    return False


def create_pr_link_hit(tool: str, tool_input, where: str):
    """(reason, matched) when a pull request create's body does not name this session, else None. `tool_input` is the MCP create
    tool's input, or `{"command": ...}` of a shell call, whose body files are read from the folder `where`."""
    if not isinstance(tool_input, dict) or (tool != CREATE_PR_MCP_TOOL and tool not in SHELL_TOOLS):
        return None
    line = own_session.own_session_line()
    if not line:
        return None
    if tool == CREATE_PR_MCP_TOOL:
        if own_session.own_session_link(tool_input.get("body")):
            return None
        matched = "create_pull_request body without session line"
    else:
        if not own_session.own_body_id().startswith("local_") or not _shell_create_hit(tool_input.get("command") or "", where):
            return None
        matched = "gh pr create body without session line"
    return PR_SESSION_LINK_REASON % {"line": line}, matched


# ---- the record branch's one writer: only the triage session pushes to it (rule roadmap-one-writer)
RECORD_WRITER_TIER = "triage"
# copy-of: lint/layout.py: the fallback for when layout.py cannot be imported
DEFAULT_RECORD_BRANCH = "roadmap"
RECORD_DECISION_CITE = "(decision session-tiers, the triage session is the only writer of the record branch)"  # glossary-ok: session-tiers is the decision's file name
RECORD_CITE = (
    "Before this session asks the owner to push a commit, run `git fetch origin <record "
    "branch>`, then `git merge-base --is-ancestor <commit> origin/<record branch>`: exit 0 means the commit is "
    "already there, so ask the owner only when it is not. "
    + RECORD_DECISION_CITE
)
RECORD_WRITER_TEXT = (
    "roadmap-one-writer: the repo's record branch has one writer, the triage session"
)
# The two remedies of one refusal: a session that takes the triage hat pushes freely, and a lane (a checkout on one of its step's lane branches) pushes its own handoff.
RECORD_LEASE_STEP = (
    ", and this session does not hold the triage hat. To take the hat, run `lease take triage` (it needs no relaunch and no tag), then "
    "retry. When the hat is held, run `lease show triage`: it names the holder, so send the step change to "
    "that session. Or, from a lane, push the lane's own handoff from its own branch (`lane/<slug>`, which the lane's start switches to). "
)
RECORD_FORM_TEXT = (
    "A lane may push only its own roadmap/outbox/<slug>-handoff.md, as plain commits that "
    "each add or change that file alone, with no force, lease or tags. If the lane's push was refused for that "
    "form: fetch the record branch's origin tip (a single-branch clone widens its fetch refspec first), then rebase "
    "the commits onto that tip, with no merge commit, since a pull's merge commit is refused. Make each commit in its "
    "own call first, then retry the handoff push in a later call: a push chained after a commit is read before that "
    "commit exists. "
    + RECORD_CITE
)
RECORD_REASON = RECORD_WRITER_TEXT + RECORD_LEASE_STEP + RECORD_FORM_TEXT
RECORD_MATCH = "git push to the record branch"

# A push whose folder still holds a variable or a substitution after the command's own assignments are read: the
# folder is the shell's to know, so the push's repo and record branch are unknown. A cloud triage proof reads the
# transcript, never the folder, so it still lets the push through.
RECORD_FOLDER_MATCH = RECORD_MATCH + " through an unreadable folder: "
RECORD_FOLDER_REASON = (
    "roadmap-one-writer: this push to the record branch runs in a folder this guard cannot read, because it holds "
    "{names} that the command does not assign. The push's repo and record branch are unknown, so a local "
    "role file cannot be matched to its repo. Write the folder as a literal path, or assign the variable earlier in the same command "
    "(`W=<folder>; git -C \"$W\" push ...`), then retry. "
    + RECORD_DECISION_CITE
)
UNREAD_FOLDER = re.compile(r"\$\{?[A-Za-z_][A-Za-z0-9_]*\}?|\$\(|`")


def _unread_folder_names(where: str) -> str:
    """The variables and substitutions still in the folder WHERE, comma-joined, else ''."""
    names = dict.fromkeys(UNREAD_FOLDER.findall(where or ""))
    return ", ".join("a command substitution" if name in ("$(", "`") else name for name in names)


def record_reason(matched: str) -> str:
    """The refusal text for a record_writer_hit result, with its names filled in."""
    if matched.startswith(RECORD_FOLDER_MATCH):
        return RECORD_FOLDER_REASON.format(names=matched[len(RECORD_FOLDER_MATCH):])
    return RECORD_REASON


def _own_proved_tags(transcript: str):
    """The tags of the own newest get_session record when no set_session_tags call follows it, else None.
    Fails closed: no cloud id (a local session), no transcript or any read error is None."""
    try:
        from override import remote_session_id
        own_id = remote_session_id()
        if own_id and transcript:
            tags, tagged_after = _own_session_read(transcript, own_id)
            if tags is not None and not tagged_after:
                return tags
    except Exception:
        pass
    return None


LEASE_REMOTE = "origin"  # the remote a hat lease lives on, as `lease take` names it by default (hooks/lease.py)


def _checkout_top(where):
    """The top of the checkout that holds the directory `where`, else None (no directory, not a checkout, or git cannot be read)."""
    if not where or not os.path.isdir(where):
        return None
    top = _git(where, "rev-parse", "--show-toplevel")
    return top.stdout.strip() if top is not None and top.returncode == 0 and top.stdout.strip() else None


def _lease_proves(names, holder: str, root) -> bool:
    """True when one of the leases `names` (a name or a tuple of names) on the checkout's origin is live and held by `holder`. The caller
    names the holder: the hook payload's id for the triage proof, the environment's cloud id for the merge role. A lease held under another
    id proves nothing. Any failed read (lease.Unknown), no name, no id or no checkout is False. Cost: one name is lease.holds, at most 4 git
    starts (ls-remote, fetch and its one retry, log); several names are one ls-remote plus at most 3 starts for each lease present. No total
    time: each git call stops only on a hang, and the first one ends the group (decision hang-stop)."""
    names = (names,) if isinstance(names, str) else tuple(names)
    if not names or not holder or not root or not os.path.isdir(root):
        return False
    try:
        import lease
        if len(names) == 1:
            return lease.holds(root, LEASE_REMOTE, names[0], holder)
        present = lease.listed(root, LEASE_REMOTE, "")
        for name in names:
            if name not in present:
                continue
            record = lease.record_of(root, LEASE_REMOTE, name, present[name])
            if not record.released and record.fields.get("holder") == holder:
                return True
        return False
    except Exception:
        return False


def _own_role_proved(transcript: str, role: str, session_id: str = "", root=None) -> bool:
    """True when a live lease/<role> on the checkout's origin is held by this session (_lease_proves), for the triage role only: a cs-build tag is no proof
    of a role (ruling 992a), so the transcript is not read (it stays a parameter for the callers). The holder is the cloud session's own id, session_<x> for
    the cloud id cse_<x> (hooks/override.py remote_session_id), else the hook payload's `session_id`, a local session's. A set_session_tags call does not void the lease.
    Fails closed: no id, no checkout or any read error is False. Cost: one lease read, at most 4 git starts."""
    try:
        from override import LANE_ENV, remote_session_id
        holder = remote_session_id() if os.environ.get(LANE_ENV) else session_id
    except Exception:
        return False
    return role == RECORD_WRITER_TIER and _lease_proves(role, holder, root)  # glossary-ok: RECORD_WRITER_TIER is the existing name


def _open_substitutions(text: str) -> int:
    """How many `$(` spans in `text` are still open at its end. Inside a span, a `(` opens and a `)` closes."""
    depth = index = 0
    while index < len(text):
        if text.startswith("$(", index):
            depth, index = depth + 1, index + 2
            continue
        if depth and text[index] in "()":
            depth += 1 if text[index] == "(" else -1
        index += 1
    return depth


def _command_words(args):
    """`args` up to the end of their command. The segment splitter cuts at `&&`, `||`, `;`, `|` and a
    newline, but not at `(`, `)` or a lone `&`. A `)` glued to a word closes the subshell the command
    sits in, and a glued `&` sends it to the background: either ends that word and the command.
    A `)` that closes a `$(` does neither. The words of a `$( )` span join into one word, whose text
    is unknown until the shell runs it, so `$(printf origin) main` keeps its `main`."""
    words = []
    span = ""
    for arg in args:
        arg = span + " " + arg if span else arg
        word = arg.rstrip(")&")
        tail = arg[len(word):]
        opened, closes = _open_substitutions(word), len(tail) - len(tail.lstrip(")"))
        span = arg if opened > closes else ""
        if span:
            continue
        word = arg[:len(word) + opened]
        if word != arg:
            if word:
                words.append(word)
            break
        words.append(arg)
    if span:
        words.append(span)
    return words


def _push_calls(segment: str, script: str, cwd: str):
    """(arguments, directory, config overrides) of each `git push` in one segment, and in the scripts the
    segment hands on (`bash -c`, `sh -lc`, `eval`, `ssh`): the one reader of those wrappers is inner_commands.
    `script` is the text the segment came from, which push_target reads for a leading `cd`. A script
    runs in the folder its segment's own `cd` or `git -C` names."""
    for subcommand, args in push_calls(segment, script):
        if subcommand == "push":
            where, overrides = push_target(segment, script, cwd)
            yield _command_words(args), where, overrides
    tokens = segment_tokens(segment)
    inner = inner_commands(tokens) if tokens else []
    if inner:
        inner_cwd = push_target(segment, script, cwd)[0] or cwd
        from guard_env import substitution_commands   # imported late: a family reads only the families before it
        for text in inner:
            # The shell reads the wrapped script as it reads a command: a heredoc body is data, and
            # each `$( )` or backtick text runs as a command of its own (judge_shell does the same).
            stripped = strip_heredoc_bodies(text)
            for each in (stripped, *substitution_commands(text, stripped)):
                for part in split_segments(each):
                    yield from _push_calls(part, each, inner_cwd)


HANDOFF_SLUG =re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")  # no `/` and no `.`, so a slug is one plain file-name part
HANDOFF_PATH = re.compile(r"roadmap/outbox/(" + HANDOFF_SLUG.pattern + r")-handoff\.md")


def _lane_handoff_holds(args, where: str, overrides, root: str, destination, tags=None) -> bool:
    """True when a push of `args` to the record branch from a lane's checkout sends only commits that each change one path
    against their parent, that path is roadmap/outbox/<slug>-handoff.md in every commit, the change is an add
    or a modify, and the slug is the lane's own: the checkout's branch is one of lane_head_refs of it (ruling own-998-b-lane-branch-proof;
    a record's tags prove nothing, so `tags` is unread and kept for the callers' signature). The range is the commits from the record branch's origin tip to the pushed
    source, read per commit, so a file added in one commit and removed in a later one is seen. Fails closed:
    a force, a lease of any form, `--force-if-includes`, a `+` refspec, a delete, a mirror, `--tags`,
    `--follow-tags`, an unnamed remote or source, no origin tip, an unreadable range, a merge or root commit,
    a rename, a delete or an empty range, and a detached HEAD, is False. Cost: three git processes, `rev-list --parents` for the
    range, one `diff-tree --stdin` for every commit's paths and one `symbolic-ref` for the branch; no transcript read."""
    named = push_refspecs(args)  # None for a mirror, `--all`, a delete or a tags-only push
    if named is None or not named[0] or destination is None or not push_is_plain(args):
        return False
    remote, specs = named
    if len(specs) > 1:
        return False
    source = specs[0].partition(":")[0] if specs else "HEAD"
    if not source or source.startswith("-"):
        return False
    walk = _git(root, "rev-list", "--parents", "refs/remotes/" + remote + "/" + destination + ".." + source, "--")
    if walk is None or walk.returncode != 0:
        return False
    commits = []
    for line in walk.stdout.splitlines():
        fields = line.split()
        if len(fields) != 2:  # a root commit (1 field) or a merge (3 or more) hides its paths from diff-tree
            return False
        commits.append(fields[0])
    if not commits:
        return False
    done = _git(root, "diff-tree", "--stdin", "--no-commit-id", "--no-renames", "-r", "--name-status",
                stdin="\n".join(commits) + "\n")
    if done is None or done.returncode != 0:
        return False
    changes = [line.split("\t") for line in done.stdout.splitlines() if line.strip()]
    if not changes or any(len(change) != 2 or change[0] not in ("A", "M") for change in changes):
        return False
    slugs = set()
    for change in changes:
        found = HANDOFF_PATH.fullmatch(change[1])
        if not found:
            return False
        slugs.add(found.group(1))
    if len(slugs) != 1:  # every commit names the one own handoff path
        return False
    return _lane_branch_of(root) in lane_head_refs(slugs.pop())


def record_writer_hit(stripped: str, cwd: str, transcript: str, record_branch_of, read_verb, session_id: str = "") -> str:
    """Return the reason text when a segment pushes to the checkout's record branch, or to the default
    name `roadmap`, and the session neither holds the triage lease nor pushes a lane's own handoff from that lane's branch, else ''.
    The text is `RECORD_MATCH`, or `RECORD_FOLDER_MATCH` plus the unread variable names when
    the push goes to `roadmap` from a folder the command names with a variable or substitution it does not assign.
    `record_branch_of(root)` reads the checkout's branch (lint/layout.py); a read error means the default.
    `read_verb(subcommand, args)` is guard.py's own test for a dry run, which moves nothing. The proof is
    read only after a push reaches the branch. `session_id` is the hook payload's id, which a local session's
    triage lease is read for. Triage is allowed with no diff read. Any other session is allowed only for its own lane's handoff
    file (`_lane_handoff_holds`), which reads the pushed range's paths and the checkout's branch in three git processes."""
    for segment in split_segments(stripped):
        for args, where, overrides in _push_calls(segment, stripped, cwd):
            if read_verb("push", args):
                continue
            top = _git(where, "rev-parse", "--show-toplevel") if where else None
            root = top.stdout.strip() if top is not None and top.returncode == 0 and top.stdout.strip() else where
            try:
                record = record_branch_of(root)
            except Exception:
                record = DEFAULT_RECORD_BRANCH
            destinations = push_destinations(args, where, overrides)
            if not {record, DEFAULT_RECORD_BRANCH} & set(destinations):
                continue
            # The lease is read at the folder the push acts in. A session with a cloud id, when it cannot read that folder (an unassigned variable), falls back to the
            # session's own checkout, as the old tag proof, which was session-wide, covered it. A local session's unreadable folder is read as before: no proof.
            from override import remote_session_id
            proof_root = root if root and os.path.isdir(root) else (_checkout_top(cwd) if remote_session_id() else root)
            if _own_role_proved(transcript, RECORD_WRITER_TIER, session_id, proof_root):  # glossary-ok: RECORD_WRITER_TIER is the existing name
                continue
            unread = _unread_folder_names(where)
            if unread and DEFAULT_RECORD_BRANCH in destinations:
                return RECORD_FOLDER_MATCH + unread
            # Any session whose checkout is on its lane's branch may push that lane's own handoff (ruling own-998-b-lane-branch-proof): the branch proves
            # the lane, so no tag, no cloud id and no transcript is read.
            if len(destinations) == 1 and root and _lane_handoff_holds(args, where, overrides, root, destinations[0]):
                continue
            return RECORD_MATCH
    return ""


TRUST_TOOLS = ("mcp__claude-code-remote__confirm_repository_trust", "mcp__claude-code-remote__request_computer_folder")
TRUST_REASON = (
    "trust-card-in-build: this call opens an owner card that blocks every message into the session, and "
    "this session's own record does not prove it has no cs-build tag. A cs-build session hands the act to "
    "the owner or to an untagged session. A session with no record yet: run get_session (no "
    "argument) alone in its own turn, then retry."
)


def trust_card_hit(tool: str, transcript: str) -> str:
    """Return the tool name when it opens a trust card and the own record does not prove an untagged
    session, else ''. Fails closed: any error in the reads is a refusal, because the guard-wide crash
    path fails open."""
    if tool not in TRUST_TOOLS:
        return ""
    try:  # cost: one transcript read, only on these two calls
        from override import remote_session_id
        own_id = remote_session_id()
        if own_id and transcript:
            tags, tagged_after = _own_session_read(transcript, own_id)
            if tags is not None and not tagged_after and not any(str(t).startswith(ROLE_TAG_PREFIX) for t in tags):
                return ""
    except Exception:
        pass
    return tool


# ---- archive_session: a lane closes only after its records pull request has left the open list
ARCHIVE_TOOL = "mcp__claude-code-remote__archive_session"
ARCHIVE_DESKTOP_TOOL = "mcp__ccd_session_mgmt__archive_session"  # the desktop app's archive tool: the same act, the same checks
ARCHIVE_TOOLS = (ARCHIVE_TOOL, ARCHIVE_DESKTOP_TOOL)
ARCHIVE_SELF = "self"  # the desktop tool's session_id for the calling session
ARCHIVE_LANE_TAG = LANE_TAG
ARCHIVE_STEP_PREFIX, ARCHIVE_REPO_PREFIX = STEP_TAG, REPO_TAG
ARCHIVE_CITE = (
    "(decision session-tiers, a lane closes only after its records pull request has landed)"
)
ARCHIVE_NO_RECORD_REASON = (
    "this session's or this agent's transcript holds no get_session record of the target, so the guard cannot tell whether "
    "the target is a lane with records still to land. Run get_session on each target in one message, "
    "then archive them in the next message. " + ARCHIVE_CITE
)
ARCHIVE_OPEN_REASON = (
    "the lane's records pull request is still open, so closing the lane now strands its records. Wait until "
    "that pull request merges or is closed as replaced, then retry. (decision session-tiers, a lane closes only after its records pull request has landed)"
)
ARCHIVE_TAGS_REASON = (
    "the target's record is a lane with no cs-step tag or no cs-repo tag, and no step lease of this checkout's origin names "
    "it, so the guard cannot find its records pull request. Add the missing tag, run get_session on each target in one "
    "message, then archive them in the next message. " + ARCHIVE_CITE
)
ARCHIVE_NO_BRANCH_REASON = (
    "the target's record names no branch (external_metadata.current_branches is missing or empty), so the guard cannot tell "
    "whether closing it strands work. Run get_session on each target in one message, then archive them in the next message. "
    "If the record still names none, only the owner can lift this. " + ARCHIVE_CITE
)
ARCHIVE_NO_REPO_REASON = (
    "no repo is known for the target: no step lease names it, this transcript holds no start call for it, and its record "
    "names no GitHub repo, so the guard cannot read its branches. Run get_session on each target in one message, then "
    "archive them in the next message. If the record still names none, only the owner can lift this. " + ARCHIVE_CITE
)
ARCHIVE_NEVER_PUSHED_REASON = (
    "a branch the target's record names was never pushed to a repo that the record puts it in: it is not there, and no "
    "merged or closed pull request of that repo has it as head, so the guard cannot tell whether its work is stranded. "
    "Push it to that repo, or to each known repo when the record names no repo for it. If it then holds commits that the "
    "default branch lacks, also push an archive copy of it or get its pull request merged. Then retry. A branch that "
    "nobody can push stays refused, and only the owner can lift this. " + ARCHIVE_CITE
)
ARCHIVE_DEFAULT_ONLY_REASON = (
    "the target's record names only the default branch and no step of the target is known, so the guard cannot tell what "
    "work it holds. Run get_session on each target in one message, then archive them in the next message. If the record "
    "still names the same, only the owner can lift this. " + ARCHIVE_CITE
)
ARCHIVE_BRANCH_OPEN_REASON = (
    "a pull request on a branch that the target's record names is still open, so closing the session now can strand that "
    "work. Wait until that pull request merges or is closed as replaced, then retry. " + ARCHIVE_CITE
)
ARCHIVE_DESKTOP_RECORD_REASON = (
    "the target's record is a desktop record, which the cloud archive tool cannot judge. Archive it with the desktop "
    "archive tool (" + ARCHIVE_DESKTOP_TOOL + "), then retry. " + ARCHIVE_CITE
)
# A template: {remedy} is archive_read_remedy's wording.
ARCHIVE_READ_REASON = (
    "the open pull requests of the lane's repo could not be read, so the guard cannot tell whether its "  # glossary-ok: session-tiers is the decision's file name
    "records have landed. {remedy} (decision session-tiers, a lane closes only after its records pull request has landed)"  # glossary-ok: session-tiers is the decision's file name
)
ARCHIVE_SELF_REASON = (
    "the archive names the session as self, and the guard cannot resolve self to this session's own id (the environment "
    "names neither a remote session id nor the desktop host's local session id), so it cannot read the own session's record. Pass the session's explicit id as "
    "session_id instead of self: run get_session on that id in one message, then archive it in the next message. " + ARCHIVE_CITE
)
ARCHIVE_NO_PR_REASON = (
    "a branch of the lane is ahead of its repo's default branch and has no pull request that covers it, so closing "
    "the lane now strands that work. Either open a pull request for that branch, or "
    "push an archive copy of it under archive/, then retry. If the branch was archived under another name, push one "
    "more copy under the stranded branch's own name, archive/<branch> (archive/<branch>-<n> when that is taken), at the branch tip, then retry. "
    + ARCHIVE_CITE
)
# A template, as ARCHIVE_READ_REASON.
ARCHIVE_BRANCH_READ_REASON = (
    "the lane's branches or their pull requests could not be read, so the guard cannot tell whether any work of "  # glossary-ok: session-tiers is the decision's file name
    "the lane is stranded. {remedy} (decision session-tiers, a lane closes only after its records pull request has landed)"  # glossary-ok: session-tiers is the decision's file name
)


ARCHIVE_LEASE_READ_REASON = (
    "the step leases of this checkout's origin could not be read, or one that names the target holds no repo, so the guard cannot tell "  # glossary-ok: session-tiers is the decision's file name
    "whether the target is a lane with records still to land. Run `lease show` on the lane's step lease (step-<slug>) to read it, "
    "and retry once origin answers. (decision session-tiers, a lane closes only after its records pull request has landed)"  # glossary-ok: session-tiers is the decision's file name
)


def _lease_checkout(cwd):
    """(root, repo): the checkout `cwd` and the lower-case `owner/name` of its origin (git_reads.github_repo), the repo whose
    step leases the checkout's origin holds. (None, None), so the tags decide, when `cwd` is no directory, no checkout (the
    .git files above it answer none, git_reads._common_dir_from_files), or its origin names no GitHub repo (no origin remote,
    or one whose URL gives no owner/name). Raises lease.Unknown when `cwd` is a checkout and git gave no answer about its
    origin: a read that cannot finish is never read as "no origin". Cost: one file read, and at most two git starts (local)."""
    if not isinstance(cwd, str) or not cwd or not os.path.isdir(cwd) or git_reads._common_dir_from_files(cwd) is None:
        return None, None
    repo = github_repo(cwd)
    if isinstance(repo, str) and repo:
        return cwd, repo.lower()
    origin = git_reads._git(cwd, "remote", "get-url", "origin")
    if origin is None or origin.returncode not in (0, _NO_SUCH_REMOTE):
        raise lease.Unknown("git did not name the origin of the checkout")
    return None, None


_NO_SUCH_REMOTE = 2  # `git remote get-url` exits 2 for a remote the checkout does not have


_ATTACH_STATUSES = (403, 404)  # the answers of a repo this session cannot read: 403 for an unattached repo (measured), 404 for one gh cannot find


def archive_read_remedy(repo, status) -> str:
    """The remedy of an unreadable archive read. Only a 403 or 404 on the read of `repo` names its add_repo act; every other
    failure (a 500, a timeout, no gh, text that is not JSON, a shape the read does not know) says to retry. The one home of the wording."""
    if repo and status in _ATTACH_STATUSES:
        # Push access, not read: a lane that archives must push an archive/ branch, so a read-only attach would only move the refusal.
        return "This session cannot read that repo until it is attached: add_repo " + repo + " access push, then retry."
    return "Retry once gh answers."


_HTTP_TAIL = re.compile(r"\bHTTP (\d{3})\)?\s*\Z")  # the end of a failed `gh api` reply: "gh: <message> (HTTP 403)"


def _http_status(out: str):
    """The HTTP status that a failed gh reply ends with, or None."""
    match = _HTTP_TAIL.search(out)
    return int(match.group(1)) if match else None


class _GhReadFailed(RuntimeError):
    """A gh read failed. `status` is the HTTP status gh printed, None when the read failed another way (a reply that is no JSON, a shape the read does not know)."""

    def __init__(self, message: str, status=None):
        super().__init__(message)
        self.status = status


class _ArchiveReadFailed(Exception):
    """A gh read of the branch arm failed in `repo` with HTTP `status` (None when it has none), so archive_hit can word the remedy."""

    def __init__(self, repo: str, status=None):
        super().__init__(repo)
        self.repo, self.status = repo, status


def _read_status(module, exc):
    """The HTTP status of a failed read, or None. A network error (NetStop, a rate limit included) has none: it is no answer about the repo."""
    if isinstance(exc, (_ArchiveReadFailed, _GhReadFailed)):
        return exc.status
    if module is not None and isinstance(exc, module.Stop) and not isinstance(exc, module.NetStop):
        return _http_status(str(exc))  # Host.pages raises a Stop whose message ends with the failed reply
    return None


ARCHIVE_STRANDED_MATCH = "archive of a lane with a branch that has no pull request"
_REPO_NAME = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
# A source URL on github.com (https, ssh or scp form, an optional www., any case, an optional path after owner/name): `repo`
# is its owner/name, and is None when the host is github.com but the rest is no owner/name. Another host does not match.
_SOURCE_REPO = re.compile(
    r"(?:[A-Za-z][A-Za-z0-9+.-]*://)?(?:[^@/]+@)?(?:www\.)?github\.com(?=[/:]|\Z)"
    r"(?:[/:](?P<repo>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?(?:/.*)?\Z)?",
    re.IGNORECASE,
)
_AHEAD = ("ahead", "diverged")
_CONTAINED = ("behind", "identical")  # a compare of base...head where the head is already in the base


def _read_json(host, rel: str, what: str):
    """The parsed JSON of one REST read of `host`; a failed read or a reply that is not JSON raises _GhReadFailed."""
    code, out = host.api(rel)
    try:
        if code:
            raise ValueError(out)
        return json.loads(out)
    except ValueError as e:
        raise _GhReadFailed("the " + what + " read failed: " + str(e), _http_status(out) if code else None)


def _compare_status(module, host, base: str, head: str, missing_ok: bool = False):
    """The status of GitHub's compare of base...head (the one read behind the draft, the ahead and the containment
    tests). With `missing_ok`, a 404 means the head is not in that repo and gives None. Any other failed read raises."""
    code, out = host.api("compare/" + base + "..." + head)
    if code and missing_ok and not module.is_net(code, out) and re.search(r"\bHTTP 404\b", out):
        return None
    try:
        if code:
            raise ValueError(out)
        return str(json.loads(out)["status"])
    except (ValueError, KeyError, TypeError) as e:
        raise _GhReadFailed("the compare read failed: " + str(e), _http_status(out) if code else None)


def _head_landed(module, repo: str, row) -> bool:
    """True when the head commit of the pull request `row` is already in the repo's default branch: the row's
    base is that branch (base.repo.default_branch, so a draft stacked on another branch is not released), and
    GitHub's compare of default...sha reads behind or identical. A failed read raises, and archive_hit refuses on it."""
    base, sha = str(row["base"]["ref"]), str(row["head"]["sha"])
    if base != str(row["base"]["repo"]["default_branch"]):
        return False
    return _compare_status(module, module.Host(repo=repo), base, sha) in _CONTAINED


def open_pull_rows(module, repo: str):
    """The open pull request rows of `repo`, every page, read through the merge tool's page reader `module` with the
    session's token. The one home of this read: rules lane-closes-after-records and lane-step-dup call it. A repo the
    session has not attached is not read. On the archive caller's 403 or 404 the refusal names the add_repo access push
    (owner, page item 937 b, 14:20 CST Nov 17); step_pr_hit keeps its own STEP_PR_READ_REASON. A failed read raises. Cost: one gh call per page."""
    return module.Host(repo=repo).pages("pulls", fields={"state": "open"})


def _branch_repos(ccr, tag_repos):
    """The repos a lane's branches may live in: its cs-repo tags, the github repos of
    session_context.sources[].git_repository.url, and each current_branches key that names owner/repo, in first-seen
    order. Shape drift raises: a sources field that is present but not a list, and a github.com URL that does not
    parse as owner/name. A URL on another host is skipped."""
    found = list(tag_repos)
    sources = (ccr.get("session_context") or {}).get("sources")
    if sources is not None and not isinstance(sources, list):
        raise RuntimeError("sources is not a list")
    named = []
    for source in sources or []:
        repo = source.get("git_repository") if isinstance(source, dict) else None
        url = repo.get("url") if isinstance(repo, dict) else None
        match = _SOURCE_REPO.match(url) if isinstance(url, str) else None
        if not match:
            continue
        if not match.group("repo"):
            raise RuntimeError("a github.com source URL is no owner/name")
        named.append(match.group("repo"))
    meta = ccr.get("external_metadata")
    keys = meta.get("current_branches") if isinstance(meta, dict) else None
    named += [k for k in keys if isinstance(k, str) and _REPO_NAME.fullmatch(k)] if isinstance(keys, dict) else []
    return found + [r for r in dict.fromkeys(named) if r not in found]


def _on_lane_form(ref: str, slugs) -> bool:
    """True when `ref` is a head form of a slug (lane_head_refs) or a `-*` variant of one, such as `lane/<slug>-r2`."""
    return any(ref == form or ref.startswith(form + "-") for slug in slugs for form in lane_head_refs(slug))


def _is_merged(row) -> bool:
    """True when the pull request row is merged: its `merged` flag, or `merged_at` (what a list read carries)."""
    return row.get("merged") is True or bool(row.get("merged_at"))


def _is_open(rows) -> bool:
    return any(row["state"] == "open" for row in rows)


def _covered(module, host, branch: str, tip, rows, pool) -> bool:
    """True when a pull request or an archive copy holds the work of `branch`, whose pull requests in every state are
    `rows` and whose tip is `tip` (read from the branch when None, once no open pull request covers it). An open pull
    request covers. A merged one covers when its head is the tip. A closed unmerged one covers only when the tip is
    contained in the head of an open or merged pull request (compare of that head...tip reads behind or identical).
    Those heads come from `pool`, the rows already read: the repo's open list rows on a lane head form and the rows
    of every other branch of the lane that was read. A merged pull request on a head no read reached is not seen,
    so that case refuses. Last, an archive copy covers when the tip is contained in it (compare of copy...tip reads
    behind or identical). The copies are those listed at git/matching-refs/heads/archive/<branch> that are named
    exactly `archive/<branch>` or `archive/<branch>-<digits>`; any other listed name does not count, and an empty
    listing means no copy, so the branch is not covered. This adds one tip read when the caller had none, one compare
    per head to test, one copy listing and one compare per counted copy, all on the refusal path."""
    if _is_open(rows):
        return True
    if tip is None:
        tip = str(_read_json(host, "branches/" + branch, "branch")["commit"]["sha"])
    if any(str(row["head"]["sha"]) == tip for row in rows if _is_merged(row)):
        return True
    if any(row["state"] == "closed" and not _is_merged(row) for row in rows):
        heads = [str(row["head"]["sha"]) for row in [*rows, *pool] if row["state"] == "open" or _is_merged(row)]
        if any(sha == tip or _compare_status(module, host, sha, tip) in _CONTAINED for sha in dict.fromkeys(heads)):
            return True
    copy_name = re.compile(re.escape(ARCHIVE_PREFIX + branch) + ARCHIVE_COPY_SUFFIX)
    for ref in host.pages("git/matching-refs/heads/archive/" + branch):
        name = str(ref["ref"])[len("refs/heads/"):]
        if copy_name.fullmatch(name) and _compare_status(module, host, name, tip, missing_ok=True) in _CONTAINED:
            return True
    return False


def _named_branches(ccr):
    """[(repo, branch)] for the non-null values of the record's external_metadata.current_branches: `repo` is the key when
    it names owner/repo, else "" (the record ties the branch to no repo). A record with no branch field, an empty
    list or map, or only null values names none. A branch field that is not a map, and a value that is neither null nor a
    string, are shapes the read does not know, so they raise."""
    meta = ccr.get("external_metadata")
    named = meta.get("current_branches") if isinstance(meta, dict) else None
    if named is None or named == []:
        named = {}
    if not isinstance(named, dict):
        raise RuntimeError("current_branches is not a map")
    if any(b is not None and not isinstance(b, str) for b in named.values()):
        raise RuntimeError("a current_branches value is not a string")
    return [(k if _REPO_NAME.fullmatch(k) else "", b) for k, b in named.items() if b]


def _stranded_branch(module, ccrs, tag_repos, slugs, open_rows, found=None, defaults=None) -> bool:
    """True when a branch of the lane is ahead of its repo's default branch (compare status ahead or diverged) and no
    pull request covers it (_covered). The branches are those each record names
    (_named_branches), and, in each repo, the branches under a slug form (`<slug>`, `lane/<slug>`,
    and their `-*` variants) that the records do not name, read from git/matching-refs/heads/<form>. A 404 on the compare
    means the branch is not in that repo, so it is skipped in that repo. Any other failed read raises, and
    archive_hit refuses on it, naming the repo whose read failed (_ArchiveReadFailed). `open_rows` is each repo's open pull request list, already read. Every pull
    request read of a repo is judged together, so a replacement on another branch of the lane is in hand.
    With a `found` set, it gets (repo, branch) for each non-default branch that a compare showed to be in that repo (an
    archive/ branch is compared then too), and `defaults` gets each repo's default branch (_unproven_branch)."""
    branches, repos = [], list(tag_repos)
    for ccr in ccrs:
        branches += [b for _, b in _named_branches(ccr)]
        repos += [r for r in _branch_repos(ccr, tag_repos) if r not in repos]
    branches = list(dict.fromkeys(branches))
    defaults = {} if defaults is None else defaults
    for repo in repos:
        try:
            host = module.Host(repo=repo)
            owner = repo.split("/")[0]
            pool = [row for row in open_rows.get(repo, []) if _on_lane_form(str(row["head"]["ref"]), slugs)]
            pending = []  # (branch, tip or None, rows) of each branch ahead of the default: judged once every row is read

            def ahead(branch):
                """True when `branch` is not the default or an archive copy, and its compare with the default reads ahead."""
                if repo not in defaults:
                    defaults[repo] = str(_read_json(host, "", "repo")["default_branch"])
                copy = branch.startswith("archive/")
                if branch == defaults[repo] or (copy and found is None):
                    return False
                status = _compare_status(module, host, defaults[repo], branch, missing_ok=True)
                if status is not None and found is not None:
                    found.add((repo, branch))
                return not copy and status in _AHEAD

            for branch in branches:
                if ahead(branch):
                    rows = host.pages("pulls", fields={"state": "all", "head": owner + ":" + branch})
                    pool += rows
                    pending.append((branch, None, rows))
            seen = set(branches)
            for slug in slugs:
                for form in lane_head_refs(slug):
                    for ref in host.pages("git/matching-refs/heads/" + form):
                        name = str(ref["ref"])[len("refs/heads/"):]
                        if name in seen or not _on_lane_form(name, [slug]):
                            continue
                        seen.add(name)
                        # The branch exists (the refs read just listed it), so an open pull request covers it before any
                        # default-branch read; its tip is on the row already in hand.
                        rows = host.pages("pulls", fields={"state": "all", "head": owner + ":" + name})
                        pool += rows
                        if not _is_open(rows) and ahead(name):
                            pending.append((name, str(ref["object"]["sha"]), rows))
            if any(not _covered(module, host, branch, tip, rows, pool) for branch, tip, rows in pending):
                return True
        except (Exception, SystemExit) as exc:
            raise _ArchiveReadFailed(repo, _read_status(module, exc)) from exc

    return False


def _unproven_branch(module, named, repos, slugs, found, defaults):
    """(matched, reason) when the branches that records with no tags name are no evidence that their work is held, else
    None. `named` is _named_branches' pairs. A branch is judged in the repo its key names, or in each of `repos` when the
    key names none, on evidence from that repo only. No evidence is not cover: a branch that the repo does not hold
    (`found`) and that is not its default branch passes only when a merged or closed pull request of that repo has it as
    head, so one deleted after its merge passes. Records that name only default branches pass only when a step of the
    target is known (`slugs`), whose pull requests are judged. A failed read raises _ArchiveReadFailed. Cost: one pulls
    read per repo and branch pair whose repo does not hold the branch."""
    placed = list(dict.fromkeys((repo, branch) for key, branch in named for repo in ([key] if key else repos)))
    if not slugs and all(branch == defaults.get(repo) for repo, branch in placed):
        return "archive of a record that names only the default branch", ARCHIVE_DEFAULT_ONLY_REASON
    for repo, branch in placed:
        if branch == defaults.get(repo) or (repo, branch) in found:
            continue
        try:
            head = repo.split("/")[0] + ":" + branch
            rows = module.Host(repo=repo).pages("pulls", fields={"state": "all", "head": head})
            held = any(row["state"] == "closed" for row in rows)
        except (Exception, SystemExit) as exc:
            raise _ArchiveReadFailed(repo, _read_status(module, exc)) from exc
        if not held:
            return "archive of a record with a branch that was never pushed", ARCHIVE_NEVER_PUSHED_REASON
    return None


def _archive_transcripts(transcript: str, agent_id):
    """The transcripts that hold the record of an archive's target: the main transcript and, for an agent's call
    (agent_id already checked by the caller), the agent's own. The one home of that choice."""
    return [transcript] + ([own_session.agent_transcript_path(transcript, agent_id)] if agent_id else [])


def _archive_records(transcript: str, target, agent_id):
    """(ccrs, made): the `ccr`, or the bare desktop record, of the target's newest get_session record in each transcript of
    _archive_transcripts, None where one holds none (when that record holds no tags field, the older lane record it
    follows is in ccrs too, since its step and repo still count), and the sessions their start calls made (own_session.created_sessions).
    Each transcript is read once, and the tags, the branch read and the start calls all come from that read. An agent file
    that does not exist holds no record; one that exists and cannot be read as a file (a folder, no read access)
    raises, because own_session_ccr reads it as no record. cost: one transcript read per transcript, no file written,
    no gh call."""
    ccrs, made = [], {}
    for path in _archive_transcripts(transcript, agent_id):
        under = []
        ccr = own_session.own_session_ccr(path, target, made, under)
        if ccr is None and os.path.lexists(path) and not (os.path.isfile(path) and os.access(path, os.R_OK)):
            raise OSError("the transcript is not a readable file: " + path)
        ccrs.append(ccr)
        ccrs += [older for older in under if ARCHIVE_LANE_TAG in older["tags"]]
    return ccrs, made


def _archive_tags(ccrs):
    """The tags that decide an archive, or None when no record of the target exists. A record with the lane tag decides:
    its tags, or the two records' tags joined when both are lanes. Else the first record decides."""
    records = [c["tags"] for c in ccrs if isinstance(c, dict) and isinstance(c.get("tags"), list)]
    lanes = [tags for tags in records if ARCHIVE_LANE_TAG in tags]
    if lanes:
        return [tag for tags in lanes for tag in tags]
    return records[0] if records else None


# A desktop record holds its pull request's state at the time it was read, and no repo name, so nothing is read with gh.
# A lane on no pull request has its branch read locally, in the record's own folder.
ARCHIVE_DESKTOP_DONE_STATES = ("MERGED", "CLOSED")
ARCHIVE_DESKTOP_OPEN_REASON = (
    ARCHIVE_OPEN_REASON + " The desktop record is a snapshot: run get_session on the target again before you retry."
)
ARCHIVE_DESKTOP_NO_PR_REASON = (
    "a branch of the lane has no pull request on its desktop record and is not shown to be in origin/main, so closing "
    "the lane now can strand that work. Open a pull request for that branch. Once it has "
    "merged or closed, run get_session on the target again and retry. If the branch's work is already on main, or it has "
    "no commit of its own, run git fetch origin in the lane's worktree, then retry. An archive copy, under another name "
    "or under the stranded branch's own name, does not clear this refusal: the guard compares only the local branch with "
    "the local origin/main, in the record's worktreePath or cwd, and also refuses when that compare could not run. "
    + ARCHIVE_CITE
)


def _desktop_branch_landed(record) -> bool:
    """True only when the local branch of the desktop `record` is behind or equal to the local origin/main, read in the
    record's worktreePath, else its cwd. Ahead, diverged, no folder, and a read that cannot run are all False. Cost: one
    git process (two on a shallow-clone check), no fetch, no gh."""
    import git_reads  # branch_is_ancestor is the one home of the ancestry read and its shallow-clone unknown
    branch = record.get("branch")
    where = next((p for p in (record.get("worktreePath"), record.get("cwd")) if isinstance(p, str) and os.path.isdir(p)), None)
    if not isinstance(branch, str) or where is None:
        return False
    return git_reads.branch_is_ancestor(where, "refs/remotes/origin/main", "refs/heads/" + branch) is True


def _desktop_archive_hit(records, leased=False):
    """(matched, reason) when a desktop record of the target must stop its archive, else None. A record with a
    parentSessionId is a lane, and with `leased` (a live step lease names the target) each record is; any other passes. A lane passes when its prState is MERGED or CLOSED. Any other
    prState, or a prNumber with no state, is refused as open. With no pull request, a lane with a branch is
    refused unless that branch is in the local origin/main (_desktop_branch_landed), and one with no branch passes. Each
    record is judged, so any refusal wins."""
    for record in records:
        if not leased and record.get("parentSessionId") in (None, ""):
            continue
        state = record.get("prState")
        if state in ARCHIVE_DESKTOP_DONE_STATES:
            continue
        if state is not None or record.get("prNumber") is not None:
            return "archive of a desktop lane with an open pull request", ARCHIVE_DESKTOP_OPEN_REASON
        if record.get("branch") and not _desktop_branch_landed(record):
            return ARCHIVE_STRANDED_MATCH, ARCHIVE_DESKTOP_NO_PR_REASON
    return None


def _target_step_leases(root, target):
    """{lease name: record} of the live step leases on `root`'s origin whose send id (own_session.record_send_id) is `target`, a
    non-empty str. Raises when the leases cannot be listed. Cost: lease.tips on the step prefix."""
    found = lease.tips(root, LEASE_REMOTE, step_lease_name(""))
    return {name: record for name, record in found.items() if own_session.record_send_id(record.fields) == target}


def _lease_work(target, cwd):
    """([(step, repo, topic)], unread) for the live step leases of this checkout's origin whose send id (own_session.record_send_id) is
    `target`: the lanes that the target's own tags may not name. `topic` is "" when the lease holds none. `unread` is True when the leases cannot be read, or one that names
    the target holds no usable repo. No checkout or origin (_lease_checkout) gives ([], False). Cost: one `ls-remote`, and for a lease record new to this process one fetch and one log, each git call stopped only on a hang."""
    prefix = step_lease_name("")
    try:
        root, _repo = _lease_checkout(cwd)
        if root is None or not isinstance(target, str) or not target:
            return [], False
        lanes = []
        for name, record in _target_step_leases(root, target).items():
            repo = origin_slug(record.fields.get("repo", ""))
            if not repo or not _REPO_NAME.fullmatch(repo):
                raise ValueError("the lease names no repo")
            lanes.append((name[len(prefix):], repo, record.fields.get("topic", "")))
    except (Exception, SystemExit):
        return [], True
    return lanes, False


def _target_work(target, made, cwd):
    """([(step, repo, topic)], unread): what `target` works on, the one reader of it for a record with no tags. From its
    live step leases (_lease_work), else from this transcript's start call of it (`made`, own_session.created_sessions).
    A repo or topic the source does not name is "". An unread lease reads no start call."""
    work, unread = _lease_work(target, cwd)
    if work or unread:
        return work, unread
    tags = made.get(target, [])
    repos = _tag_values(tags, ARCHIVE_REPO_PREFIX) or [""]
    topic = next(iter(_tag_values(tags, TOPIC_TAG_PREFIX)), "")
    return [(step, repo, topic) for step in _tag_values(tags, ARCHIVE_STEP_PREFIX) for repo in repos], False


def archive_hit(tool: str, tool_input, transcript: str, agent_id=None, cwd: str = ""):
    """Return (matched, reason) when this archive call must be refused, else None. The target's newest get_session
    record is read in this session's transcript and, for an agent's call (`agent_id`, checked by the caller against
    guard.AGENT_ID), in the agent's own transcript too.
    A record with tags: a target with no cs-build:lane tag passes, unless a live step lease of `cwd`'s origin names it
    (_lease_work): then it is a lane on that lease's step and repo, beside any tags. A lane in either record is a lane.
    A record with no tags field is judged by its work, a lane or not: its step and repo (_target_work), and each branch
    it names. It is refused when it names no branch, when no repo is known (_branch_repos too), when a named branch
    other than the repo's default has an open pull request, and when its branches are no evidence that the work is held,
    each in its own repo (_unproven_branch). The tags
    of an older lane record of the same target still count beside it.
    Either way the target is refused while any open pull request of its repo has a head ref in lane_head_refs of a step
    of its, except an open draft whose head commit is already in its base (compare: behind or identical), and while a
    branch of it (the records' current_branches, and the repos' branches under its slug forms) is ahead of the repo's
    default branch with no covering pull request (_stranded_branch). Fails closed: any error in the reads is a refusal,
    because the guard-wide crash path fails open. A failed open-list read (the list and the draft compares), a failed
    branch read and a failed lease read each refuse with their own reason. No total time: each gh read stops only on a hang, and the first that fails ends them all.
    A desktop record on the cloud tool is refused: only the desktop tool's checks can judge it.
    On the desktop tool, desktop records with no tagged record are judged by _desktop_archive_hit; when a live step
    lease names the target, it is a lane there too, and the reads above run on the lease's step and repo."""
    if tool not in ARCHIVE_TOOLS:
        return None
    target = tool_input.get("session_id") if isinstance(tool_input, dict) else None
    if tool == ARCHIVE_DESKTOP_TOOL and target == ARCHIVE_SELF:
        # The desktop tool's "self" is the calling session: a cloud session by its remote session id, else a desktop
        # session by the host's local id (lease.host_local_id), else refuse.
        try:
            from override import LANE_ENV, remote_session_id
            # A cloud id that is set but malformed gives no id; it never falls through to the host's id (as lease.holder_id).
            target = remote_session_id() if os.environ.get(LANE_ENV) else lease.host_local_id()
        except Exception:
            target = None
        if not target:
            return "archive of self with no resolvable own session", ARCHIVE_SELF_REASON
    try:  # cost: one read of each transcript per archive call (two for an agent's call)
        ccrs, made = _archive_records(transcript, target, agent_id) if transcript and isinstance(target, str) and target else ([], {})
    except Exception:
        ccrs, made = [], {}
    records = [c for c in ccrs if isinstance(c, dict)]
    if not records:
        return "archive with no record of the target", ARCHIVE_NO_RECORD_REASON
    tags = _archive_tags(records)
    if tags is None and tool == ARCHIVE_TOOL and any("sessionId" in c for c in records):
        return "cloud archive of a desktop record", ARCHIVE_DESKTOP_RECORD_REASON
    desk = [c for c in records if "sessionId" in c] if tags is None and tool == ARCHIVE_DESKTOP_TOOL else []
    bare = [c for c in records if "sessionId" not in c and not isinstance(c.get("tags"), list)]  # cloud records with no tags
    # Only a record with no tags takes a start call; a live step lease names any target a lane.
    work, unread = _target_work(target, made, cwd) if bare else _lease_work(target, cwd)
    if desk:
        hit = _desktop_archive_hit(desk, bool(work))
        if hit:
            return hit
    if unread:
        return "archive with an unreadable step lease", ARCHIVE_LEASE_READ_REASON
    if desk and len(desk) == len(records) and not work:
        return None
    if tags is not None and ARCHIVE_LANE_TAG not in tags and not work:
        return None
    slugs = [str(t)[len(ARCHIVE_STEP_PREFIX):].strip() for t in tags or () if str(t).startswith(ARCHIVE_STEP_PREFIX)]
    repos = [str(t)[len(ARCHIVE_REPO_PREFIX):].strip() for t in tags or () if str(t).startswith(ARCHIVE_REPO_PREFIX)]
    slugs = list(dict.fromkeys(x for x in slugs + [w[0] for w in work] if x))
    repos = list(dict.fromkeys(x for x in repos + [w[1] for w in work] if x))
    if tags is not None and (not slugs or not repos or not all(_REPO_NAME.fullmatch(r) for r in repos)):
        return "archive of a lane with no step or repo tag", ARCHIVE_TAGS_REASON
    judge_record = bool(bare)  # a desktop record names its branch another way
    named, found, defaults = [], set(), {}
    reading_branches = False  # picks the reason a failed read refuses with
    reading = None  # the repo whose read is under way, the one an unreadable read's remedy may name
    module = None
    try:  # cost, each read stopped only on a hang: one paged gh REST read per cs-repo tag (one in practice), through
        # the merge tool's page reader; one compare read per open draft of the lane; per repo, one matching-refs read per
        # slug form (a paged read); and, for each branch the records name, one repo read per repo, one compare read per
        # repo x branch, and one pulls read per branch that is ahead. A branch under a slug form adds one pulls read, and
        # one compare read when no open pull request covers it. A branch with a pull request adds one tip read, and a
        # closed unmerged one adds one compare read per distinct open or merged head among the rows already read.
        if judge_record:
            reading_branches = True
            for record in records:
                repos = _branch_repos(record, repos)
            for record in bare:
                named += [pair for pair in _named_branches(record) if pair not in named]
            reading_branches = False
            if not repos or not all(_REPO_NAME.fullmatch(r) for r in repos):
                if not named:
                    return "archive of a record that names no branch", ARCHIVE_NO_BRANCH_REASON
                return "archive with no known repo", ARCHIVE_NO_REPO_REASON
        module = merge_module()
        if module is None:
            raise RuntimeError("the merge tool could not be loaded")
        open_rows = {}
        for repo in repos:
            reading = repo
            rows = open_rows[repo] = open_pull_rows(module, repo)
            for row in rows:
                ref = str(row["head"]["ref"])
                slug = next((s for s in slugs if ref in lane_head_refs(s)), None)
                # A default-branch head is a fork's or a promotion's pull request, not work on a named branch.
                if not slug and (not any(ref == b and key in ("", repo) for key, b in named)
                                 or ref == ((row.get("base") or {}).get("repo") or {}).get("default_branch")):
                    continue
                if row.get("draft") is True and _head_landed(module, repo, row):
                    continue
                number = str(row.get("number", "?"))
                if slug:
                    return "archive of lane " + slug + " with open pull request " + number, ARCHIVE_OPEN_REASON
                return "archive with open pull request " + number + " on a named branch", ARCHIVE_BRANCH_OPEN_REASON
        if judge_record and not named:
            return "archive of a record that names no branch", ARCHIVE_NO_BRANCH_REASON
        reading_branches, reading = True, None
        stranded = _stranded_branch(module, records, repos, slugs, open_rows, found if judge_record else None, defaults)
        unproven = _unproven_branch(module, named, repos, slugs, found, defaults) if judge_record and not stranded else None
    except (Exception, SystemExit) as exc:
        if isinstance(exc, _ArchiveReadFailed):
            reading = exc.repo
        remedy = archive_read_remedy(reading, _read_status(module, exc))
        if reading_branches:
            return "archive with an unreadable branch read", ARCHIVE_BRANCH_READ_REASON.format(remedy=remedy)
        return "archive with an unreadable pull request list", ARCHIVE_READ_REASON.format(remedy=remedy)
    if stranded:
        return ARCHIVE_STRANDED_MATCH, ARCHIVE_NO_PR_REASON
    return unproven


# ---- send_message: a lane brief goes to a lane of its own topic (rule lane-one-topic)
BRIEF_TOOL = "mcp__claude-code-remote__send_message"
# The first non-blank line of a brief (after its Grant line, if any) starts `Lane brief: <step>. Topic: <topic>.`
# (LANE_BRIEF_MARKER, shared_names).
TOPIC_TAG_PREFIX = TOPIC_TAG
_MARKDOWN_LEAD = MARKDOWN_LEAD  # a brief may open with markdown: a heading, bold, a quote
_BRIEF_MARKER_LINE = LANE_BRIEF_MARKER_LINE  # the patterns live in shared_names, beside the lane start's own reader
_BRIEF_LINE = LANE_BRIEF_LINE
BRIEF_NO_RECORD_REASON = (
    "this session's transcript holds no get_session or create_session record of the target, so the guard "
    "cannot tell which topic the lane holds. Run get_session on the target alone, in its own turn, then retry. "
    "(decision session-tiers, a lane holds one topic)"
)
BRIEF_STALE_REASON = (
    "a set_session_tags call on the target followed this session's newest record of it, so the guard cannot tell "
    "which topic or steps the lane holds now. Run get_session on the target alone, in its own turn, then retry. "
    "(decision session-tiers, a lane holds one topic)"
)
BRIEF_TOPIC_REASON = (
    "this brief names a topic the lane does not hold. A lane holds one topic, and a brief's first line is "  # glossary-ok: the message cites decision session-tiers by its slug
    "`Lane brief: <step>. Topic: <topic>.` with the lane's own cs-topic. Work on another topic goes to a new "
    "lane: start one with create_session. Also tell the refused lane that its work moved. "
    "(decision session-tiers, a lane holds one topic)"
)
BRIEF_STEP_REASON = (
    "this brief names a step the lane does not carry, and the lane has no cs-topic tag to judge its Topic by. "
    "Work on another step goes to a new lane: start one with create_session. "
    "(decision session-tiers, a lane holds one topic)"
)
BRIEF_LEASE_TOPIC_REASON = (
    "this brief names a topic the lane's step lease does not hold. The lane holds one or more live step leases on this checkout's "  # glossary-ok: the message cites decision session-tiers by its slug
    "origin, and this brief's topic is not the one the lease on the brief's step holds, or, when the lane holds no topic on that "
    "step, none of the topics its leases hold. A lane holds one topic: put it on the brief's first line, `Lane brief: <step>. "
    "Topic: <topic>.` (`lease show step-<step>`, with a step the lane holds, prints it). Work on another topic "
    "goes to a new lane: start one with create_session. Also tell the refused lane that its work moved. "
    "(decision session-tiers, a lane holds one topic)"
)
BRIEF_LEASE_READ_REASON = (
    "the step leases could not be read from this checkout's origin, so the guard cannot tell which topic the lane holds. "  # glossary-ok: the message cites decision session-tiers by its slug
    "Run `lease show step-<step>` to see why, and retry once origin answers. "
    "(decision session-tiers, a lane holds one topic)"
)
BRIEF_START_TOPIC_REASON = (
    "this start's brief names a topic that the start's cs-topic tag does not hold. A lane holds one topic. Set the "  # glossary-ok: session-tiers is the decision's file name
    "cs-topic tag to the brief's Topic, or put the lane's own topic on the brief's first line: "
    "`Lane brief: <step>. Topic: <topic>.` (decision session-tiers, a lane holds one topic)"
)
BRIEF_START_STEP_REASON = (
    "this start carries no cs-topic tag, and no cs-step tag for the brief's step, to judge its brief by. Add a "  # glossary-ok: session-tiers is the decision's file name
    "cs-topic tag that matches the brief's Topic, or a cs-step tag for its step. "
    "(decision session-tiers, a lane holds one topic)"
)
BRIEF_PLACE_REASON = (
    "this start's prompt holds a `Lane brief:` line that is not the first line after the Grant line, so no reader "  # glossary-ok: session-tiers is the decision's file name
    "judges its topic. Move that line up: the first line after the Grant line is "
    "`Lane brief: <step>. Topic: <topic>.` (decision session-tiers, a lane holds one topic)"
)

BRIEF_GRANT_REASON = (
    "this brief opens with a Grant line that is empty or a placeholder: it holds a `<`, or no letter or digit, "
    "after `Grant:`. A template placeholder is no grant. Put the grant and its time after `Grant:`, as the "
    "owner gave them. (decision agent-model-cap, the lane start)"
)


def topic_hit(first: str, tags, start: bool = False):
    """(matched, reason) when the brief line `first` names a topic the lane holding `tags` does not hold, else None.
    A lane with a cs-topic tag is judged by the brief's Topic, an older lane without one by the brief's step against
    its cs-step tags. The one judge for a send_message brief and a create_session start prompt. `start` picks the
    start's reasons, which name the missing tag, in place of the steer to start a new lane."""
    found = _BRIEF_LINE.match(first)
    step, topic = (found.group("step"), found.group("topic")) if found else (None, None)
    topics = [str(t)[len(TOPIC_TAG_PREFIX):].strip() for t in tags if str(t).startswith(TOPIC_TAG_PREFIX)]
    topics = [t for t in topics if t]
    if topics:
        if (topic or "").lower() not in [t.lower() for t in topics]:
            return "lane brief for topic " + str(topic) + " to a lane on " + ", ".join(topics), \
                BRIEF_START_TOPIC_REASON if start else BRIEF_TOPIC_REASON
        return None
    steps = [str(t)[len(ARCHIVE_STEP_PREFIX):].strip() for t in tags if str(t).startswith(ARCHIVE_STEP_PREFIX)]
    if step not in steps:
        return "lane brief for step " + str(step) + " to a lane with no topic tag", \
            BRIEF_START_STEP_REASON if start else BRIEF_STEP_REASON
    return None


def _brief_lease_hit(first: str, target, tags, cwd):
    """(matched, reason) when the brief's Topic is not one the target's live step leases (_target_step_leases) allow, else None. When
    the target's lease on the brief's step holds a topic, only that topic is allowed. Else each topic of its step leases is, and
    with no topic on any of them the leases give no verdict. Judged only when this checkout's origin is the repo of the target's
    cs-repo tags (any one of them; a target with none is judged by its leases alone). A lease whose send id names no one, or another
    session, and a lease with no topic, are no verdict: the tags decide. A failed lease read refuses. Cost: one `ls-remote`, and for
    a record new to this process one fetch and one log (each stopped only on a hang), plus one local start to name the checkout's repo
    (_lease_checkout, which raises when git gives no answer)."""
    found = _BRIEF_LINE.match(first)
    if found is None or not isinstance(target, str) or not target:
        return None
    try:
        root, here = _lease_checkout(cwd)
        repos = _tag_values(tags, ARCHIVE_REPO_PREFIX)
        if root is None or (repos and here not in repos):
            return None
        topics = {name: record.fields.get("topic", "") for name, record in _target_step_leases(root, target).items()}
    except (Exception, SystemExit):
        return "lane brief with an unreadable step lease", BRIEF_LEASE_READ_REASON
    own = topics.get(step_lease_name(found.group("step").lower()))
    held = [own] if own else sorted({topic for topic in topics.values() if topic})
    if not held or (found.group("topic") or "").lower() in [topic.lower() for topic in held]:
        return None
    return "lane brief for topic " + str(found.group("topic")) + " to a lane whose step leases hold " + ", ".join(held), \
        BRIEF_LEASE_TOPIC_REASON


def brief_hit(tool: str, tool_input, transcript: str, cwd: str = ""):
    """Return (matched, reason) when this send_message is a lane brief for a topic the target lane does not
    hold, else None. Only a message whose first non-blank line (after its Grant line, if any) starts with
    LANE_BRIEF_MARKER is read; the transcript is read for that message alone. A Grant line before such a brief
    must hold the owner's words (grant_line_holds_words). A target whose newest record (get_session, or the
    create_session that made it) has no cs-build:lane tag is judged by its step leases alone. A lane with a cs-topic tag is judged by the
    brief's Topic, an older lane without one by the brief's step against its cs-step tags (topic_hit). A target the tags pass is
    judged by every live step lease it holds on `cwd`'s origin too (_brief_lease_hit): the brief's Topic must be the topic of the
    lease on its step, or, when that step's lease holds none, one of the topics the leases hold. A
    create_session call that is a lane start (is_lane_create_session: a lane tag, or a Lane brief line) is judged the
    same way, by its prompt against its own tags, with no transcript read. Fails closed: any error in the reads is a refusal, because the guard-wide crash path fails open."""
    if not isinstance(tool_input, dict):
        return None
    if tool == BRIEF_TOOL:
        text = tool_input.get("message")
    elif is_lane_create_session(tool, tool_input):
        text = tool_input.get("prompt")
    else:
        return None
    lines = [line.strip() for line in text.splitlines() if line.strip()] if isinstance(text, str) else []
    grant = None
    if lines and lines[0].startswith(LANE_GRANT_MARKER):  # a lane brief opens with the owner's Grant line; the marker line follows it
        grant, lines = lines[0], lines[1:]
    first = lines[0] if lines else ""
    if not _BRIEF_MARKER_LINE.match(first):
        if tool != BRIEF_TOOL and any(_BRIEF_MARKER_LINE.match(line) for line in lines[1:]):  # a start's marker past its first line is read by no one
            return "lane start whose brief marker is not on the first line after the Grant line", BRIEF_PLACE_REASON
        return None
    if grant is not None and not grant_line_holds_words(grant):
        return "lane brief under an empty or placeholder Grant line", BRIEF_GRANT_REASON
    if tool != BRIEF_TOOL:
        return topic_hit(first, lane_tags(tool_input), start=True)
    target = tool_input.get("session_id")
    try:  # cost: one transcript read per brief
        tags, tagged_after = _own_session_read(transcript, target, created=True) \
            if transcript and isinstance(target, str) and target else (None, False)
    except Exception:
        tags, tagged_after = None, False
    if tags is None:
        return "lane brief to a target with no record", BRIEF_NO_RECORD_REASON
    if ARCHIVE_LANE_TAG in tags:
        if tagged_after:  # a set_session_tags call on the target followed its record, so the topic or steps may have changed
            return "lane brief to a target whose record is stale", BRIEF_STALE_REASON
        hit = topic_hit(first, tags)
        if hit:
            return hit
    return _brief_lease_hit(first, target, tags, cwd)  # beside the tags, never in place of them: a live step lease makes a lane too


# ---- one lane per step (rule lane-step-dup)
STEP_DUP_TAIL = " (decision session-tiers, a step has one lane)"  # glossary-ok: session-tiers is the decision's file name
STEP_DUP_REASON = (
    "session %s is live and carries cs-step:%s in the same repo, so this would start a second lane on one step. "
    "Send the work to that session with send_message instead." + STEP_DUP_TAIL
)
STEP_DUP_UNKNOWN_REASON = (
    "this session's transcript does not prove that no other live session carries cs-step:%s in this repo: it holds "
    "no whole list_sessions read (a read with no cursor, then reads that each pass the last session id of the page "
    "before as after_id, the last with has_more false, none with tags or mine), the brief's target has no current "
    "record, or the subject has no repo (no cs-repo tag and no source_url). Run list_sessions in its own turn that way, run get_session on the "
    "target alone, check that the target carries a cs-repo tag, or the new lane a cs-repo tag or a source_url, then retry." + STEP_DUP_TAIL
)


STEP_DUP_LEASE_REASON = (
    "the lease on step %(step)s is live, so a lane already holds the step and this would start a second lane on it. Send the work to "
    "that lane (`lease show %(lease)s` prints its holder and topic). When that lane is dead, the owner frees its lease "
    "(debt lane-lease-never-given-back: only the lane gives a step lease back, so a lane that ended without it keeps the step held). "
    "Retry once the lease is free." + STEP_DUP_TAIL
)
STEP_DUP_LEASE_UNKNOWN_REASON = (
    "the lease on step %(step)s could not be read from this checkout's origin, so the guard cannot tell whether a lane holds the "
    "step. Run `lease show %(lease)s` to see why, and retry once origin answers." + STEP_DUP_TAIL
)
STEP_PR_REASON = (
    "open pull request #%(pr)s of this repo has the head of step %(step)s, so a lane already holds the step. Send the work to "
    "that lane, or say in the brief that it `continues #%(pr)s` or `replaces #%(pr)s`, then retry." + STEP_DUP_TAIL
)
STEP_PR_READ_REASON = (
    "the open pull requests of this repo, or the subject's record, could not be read, so the guard cannot tell whether "
    "a lane pull request holds cs-step:%s. Retry once gh answers and the target has a current record." + STEP_DUP_TAIL
)
_STEP_CONTINUES = re.compile(r"\b(?:continues|replaces)\s+#(\d+)", re.IGNORECASE)  # a brief that names the pull request it takes over


def _tag_values(tags, prefix: str):
    """The lower-cased, non-empty values of the tags that start with `prefix`, stripped."""
    return [v.lower() for v in (str(t)[len(prefix):].strip() for t in tags if str(t).startswith(prefix)) if v]


def _step_call(tool: str, tool_input):
    """(steps, target) of a lane brief (a send_message whose first non-blank line after any Grant line is `Lane brief:
    <step>. Topic: <topic>.`) or of a create_session: the steps of its cs-step tags, and with none, the step of its own
    brief line (lane_brief_step). A start's tag names the step when both are there. Else None. Steps are lower case;
    `target` is the brief's session id, None for a create."""
    if not isinstance(tool_input, dict):
        return None
    if tool == BRIEF_TOOL:
        found = _BRIEF_LINE.match(lane_brief_first_line(tool_input, "message"))
        return ([found.group("step").lower()], tool_input.get("session_id")) if found else None
    if tool == CREATE_SESSION_TOOL:
        steps = _tag_values(lane_tags(tool_input), ARCHIVE_STEP_PREFIX) or ([lane_brief_step(tool_input)] if lane_brief_step(tool_input) else [])
        return (steps, None) if steps else None
    return None


def _step_subject(tool_input, transcript: str, target):
    """(tags, mine) of the subject of a step call: the create's own tags, or the target's newest record in the
    transcript, and the steps that subject carries. A start with no cs-repo tag carries the repo its source_url names
    (lane_source_repo), as a tag; a start with no cs-step tag carries the step of its brief line. Raises ValueError when
    a brief's target has no current record."""
    if target is None:
        tags = [str(t) for t in lane_tags(tool_input)]
        if not _tag_values(tags, ARCHIVE_REPO_PREFIX) and lane_source_repo(tool_input):
            tags.append(REPO_TAG + lane_source_repo(tool_input))
        steps = _tag_values(tags, ARCHIVE_STEP_PREFIX)
        return tags, steps or ([lane_brief_step(tool_input)] if lane_brief_step(tool_input) else [])
    tags, tagged_after = _own_session_read(transcript, target, created=True) \
        if transcript and isinstance(target, str) and target else (None, False)
    if tags is None or tagged_after:
        raise ValueError("no current record of the target")
    return tags, _tag_values(tags, ARCHIVE_STEP_PREFIX)


def _step_lease_hit(steps, repos, cwd, target=None):
    """(matched, reason) when a live step lease of this checkout's origin holds one of `steps`, else None. Judged only when that origin
    is a repo of the subject (`repos`, lower case; a brief's target with none is judged by its lease alone); with no checkout, no origin
    or another repo, the tags decide. With no `target` (a
    create) there is no id compare: the lease of the caller itself refuses too. A brief's `target` is not refused when it is the holder
    (its `session_X` holder line or its `local_` local line), or when the record has no send id (own_session.record_send_id): the tags
    decide. A lease that cannot be read (lease.Unknown or any error) refuses. Cost: one lease read per step, at most 4 git starts each,
    and at most two local starts to name the checkout's repo."""
    try:
        root, here = _lease_checkout(cwd)
    except (Exception, SystemExit):
        return "lane step with an unreadable lease", STEP_DUP_LEASE_UNKNOWN_REASON % {"step": steps[0], "lease": step_lease_name(steps[0])}
    if root is None or (repos and here not in repos):
        return None
    for step in steps:
        name = step_lease_name(step)
        try:
            record = lease.read(root, LEASE_REMOTE, name)
            held = record is not None and lease.live(record, name)
        except (Exception, SystemExit):
            return "lane step with an unreadable lease", STEP_DUP_LEASE_UNKNOWN_REASON % {"step": step, "lease": name}
        if held and target is not None and (target in (record.fields.get("holder"), record.fields.get("local"))
                                            or not own_session.record_send_id(record.fields)):
            continue
        if held:
            return "lane step " + step + " held by a live lease", STEP_DUP_LEASE_REASON % {"step": step, "lease": name}
    return None


def step_dup_hit(tool: str, tool_input, transcript: str, cwd: str = ""):
    """Return (matched, reason) when this call would put a second live session on a step, else None. The call is a lane
    brief or a create_session tagged cs-step:<step> (_step_call). It is refused when another live session, not the
    brief's target, carries that step and shares a cs-repo tag with the subject (_step_subject); the reason names that
    session. A brief to a target that carries the step itself needs no list read: the lease alone judges it.
    Steps and tags match without case. A session is live unless its newest row in the transcript's list_sessions reads
    is archived (own_session.list_sessions_read). A session an earlier create_session of this transcript started and no
    archive_session archived is live too, with the create's tags, when no list row shows it or its row is live and holds no tags (own_session.created_sessions). A carrier on any page, whole read or not, is refused. With no
    carrier found, no whole list read, a brief whose target has no current record, or a subject with no cs-repo tag is
    refused too: unknown is never an allow, and the guard-wide crash path fails open, so any error here is a refusal.
    A call the tags pass is refused too while the lease on its step is live on `cwd`'s origin (_step_lease_hit): for a
    create whoever holds it, for a brief only when the target is not the holder.
    Known limit: only this transcript is read, so a session another transcript started after its newest list read is not seen.
    Cost: one transcript read per brief or create with a step, plus one for the target's record; no file written. A brief or create
    in a checkout with a GitHub origin adds at most two local git starts to name its repo and one lease read per step, at most
    4 git starts each."""
    call = _step_call(tool, tool_input)
    if call is None:
        return None
    steps, target = call
    try:
        subject, mine = _step_subject(tool_input, transcript, target)
        repos = set(_tag_values(subject, ARCHIVE_REPO_PREFIX))
        asked, steps = steps, [s for s in steps if target is None or s not in mine]  # a start's own steps are the ones to judge
        if not steps:
            return _step_lease_hit(asked, repos, cwd, target)  # the target carries the step: only the lease can refuse
        if not repos:
            raise ValueError("no cs-repo tag")
        rows, whole = own_session.list_sessions_read(transcript)
        live = [(sid, tags) for sid, (tags, archived) in rows.items() if not archived]
        # A session a create_session of this transcript started is no row unless a later read showed it. An archived row, or a
        # row with tags, is newer than the create and decides. A live row with no tags does not say what the session carries.
        live += [(sid, tags) for sid, tags in own_session.created_sessions(transcript).items() if rows.get(sid, ([], False)) == ([], False)]
        for sid, tags in live:
            if sid == target:
                continue
            for step in steps:
                if step in _tag_values(tags, ARCHIVE_STEP_PREFIX) and repos & set(_tag_values(tags, ARCHIVE_REPO_PREFIX)):
                    return "lane step " + step + " carried by " + sid, STEP_DUP_REASON % (sid, step)
        if not whole:
            raise ValueError("no whole list read")
    except (Exception, SystemExit):
        return "lane step with no proof", STEP_DUP_UNKNOWN_REASON % steps[0]
    return _step_lease_hit(steps, repos, cwd, target)


def step_pr_hit(tool: str, tool_input, transcript: str):
    """Return (matched, reason) when this call would start a second lane on a step an open lane pull request holds, else
    None (rule lane-step-dup, part two). The call is a step call (_step_call). An open pull request in a cs-repo of the
    subject whose head is lane_head_refs(step) refuses it, and the reason names the pull request. The brief's own text
    (the message of a brief, the prompt of a create) lifts it when it says `continues #N` or `replaces #N` and N is
    such an open pull request, whichever the list reads first; any other N lifts nothing. A brief to a target that carries the step passes too. The
    read is open_pull_rows, the one reader lane-closes-after-records uses. A failed read, a repo tag that is no
    owner/name, or a brief target with no current record is a refusal: the guard-wide crash path fails open.
    Cost: one paged gh read per cs-repo tag, for each step call."""
    call = _step_call(tool, tool_input)
    if call is None:
        return None
    steps, target = call
    text = tool_input.get("message" if tool == BRIEF_TOOL else "prompt")
    taken = set(_STEP_CONTINUES.findall(text)) if isinstance(text, str) else set()
    try:
        subject, mine = _step_subject(tool_input, transcript, target)
        steps = [s for s in steps if target is None or s not in mine]  # a start's own steps are the ones to judge
        if not steps:
            return None
        module = merge_module()
        if module is None:
            raise RuntimeError("the merge tool could not be loaded")
        first = None
        for repo in dict.fromkeys(_tag_values(subject, ARCHIVE_REPO_PREFIX)):
            if not _REPO_NAME.fullmatch(repo):
                raise ValueError("not an owner/name repo tag")
            pulls = open_pull_rows(module, repo)
            for row in pulls:
                ref = str(row["head"]["ref"]).lower()
                for step in steps:
                    if ref in lane_head_refs(step):
                        if str(row.get("number")) in taken:
                            return None
                        first = first or (row, step)
        if first:
            row, step = first
            return ("lane step " + step + " has open pull request " + str(row.get("number", "?")),
                    STEP_PR_REASON % {"pr": row.get("number", "?"), "step": step})
    except (Exception, SystemExit):
        return "lane step with an unreadable pull request list", STEP_PR_READ_REASON % steps[0]
    return None


# ---- a Workflow agent() call or a lane names the prior work it searched (rule spawn-searches-existing-builds)
# An Agent or Task call needs no line: the guard adds the hits of its own search to the brief (hooks/guard_inject.py).
# The line is `Prior work: #N (state) | <branch>` or `Prior work: none found for <words>`, on a line of its own, with some
# text after the colon. A line that is only `n/a`, a dash, `tbd` or a placeholder names nothing and is refused. A line that
# names something, and a none (`none found for <words>`), pass only when the session's transcript (or its agents') shows a
# `bin/item-search --prior-work` run (lint/search_claims.py, prior_run_backs) whose words share two roots with the brief (a
# none: with its own words, and a root with each term) and whose `sources searched: N/N` read in full. A run with a source
# unknown backs a named line that names that source. A none stands on a run that showed every hit (no `showing K of N` line),
# and, when that run's last line names a closest step (`... for <words> (closest: <id>)`), the none names that id:
# `none found for <words> (closest: <id>, unrelated because ...)`. A line that names work needs no closest id. A run counts
# only when its record is of the call's session (the payload's session_id, else the id the transcript's head holds) and no older than the transcript's first timestamp. A
# test-author's none is the exception: it needs an item-search of a test suite with 0 hits. An unreadable or missing
# transcript lets the spawn through, as a hook timeout does (decision guard-hooks-fail-closed). A line inside a ``` fence is a
# quoted example and does not count. The marker
# matches without case, after optional markdown lead characters. A blind brief skips the check: its first non-blank line is
# `Designer kind: blind` (a designer only) or `Blind: <reason>` (any agent, with a reason this module's prior_work_lines reads as
# named, and no quote or heading mark in front); blind_brief.is_blind reads it. A blind_brief that cannot load or run refuses the
# spawn (PRIOR_WORK_BLIND_REASON), as the guard fails closed on a missing part.
PRIOR_WORK_LINE = "Prior work:"
PRIOR_WORK_REASON = (
    "this is a Workflow agent() spawn not on the exempt list, or a lane start or brief, and it has no `Prior work:` "
    "line that names anything. Run "
    "`bin/item-search --prior-work <words of the brief>` first: it searches the pull requests in every state, the branches, "
    "the commit messages, the decisions, debts, notes, concept pages, the glossary and the roadmap in one run. Then add one "
    "line to the brief: `Prior work: #N (state) | <branch>`, or `Prior work: none found for <words>`. A bare `Prior work:` "
    "line, a placeholder, `n/a`, a dash and `tbd` name nothing. "
    "(decision spawn-searches-existing-builds, a build spawn names the prior work it searched)"
)
PRIOR_WORK_RUN_REASON = (
    "this spawn's brief has a `Prior work:` line, but this session shows no `bin/item-search --prior-work <words>` run that backs "
    "it. Run it with words that share a root with the brief and read its `sources searched: N/N` line: N/N is a full read. A "
    "source it prints as `unknown` stands only when the line names that source. A one-keyword grep, a run of other words and a "
    "bare name do not count. (decision spawn-searches-existing-builds, a build spawn names the prior work it searched)"
)
PRIOR_WORK_NONE_REASON = (
    "this spawn's brief says `none found` for its prior work, but this session shows no run that backs it. Run "
    "`bin/item-search --prior-work <words>` in this session with the words of the line and of the brief: the run must share two roots with each term of the none (every root of a term that holds fewer) and with the brief. It reads the every-state pull-request "
    "listing (`gh pr list --state all --search \"<words>\"`), the branches (`git branch -a`, as `git for-each-ref`), the "
    "commit messages (`git log --all --grep \"<words>\"`) and the stores in one run. Read its `sources searched: N/N` "
    "line (N/N is a full read). The run must show every hit: a run that printed `showing K of N` backs no none, so add words until it does. If the "
    "run printed a hit line, name the FIRST printed hit inside the parenthesis and say why it is unrelated: `Prior work: none found for <words> (hit: <first hit>, unrelated because <why>)`. "
    "The first hit is the text before `:<line>: ` of a file hit line, `#N` of a pull request, the short hash of a commit, or the name of a branch. If the "
    "last line of the run reads `(closest: <id>)`, name that id too, in the same parenthesis: `(closest: <id>, hit: <first hit>, unrelated because <why>)`. "
    "Run it with no pipe: a pipe that cuts the hit lines (such as `| tail -2`) shows no first hit, and backs no none of a run that found hits. "
    "A run with 0 hits needs no hit: write `Prior work: none found for <words>`. A bare `none found` does not "
    "count. (decision spawn-searches-existing-builds, a build spawn names the prior work it searched)"
)
PRIOR_WORK_NONE_TEST_REASON = (
    "this test-author spawn says `none found` for its prior work, and this session shows no item-search of the test suite "
    "with 0 hits that backs it. Run `bin/item-search --in <the test suite> <words>`, read its last line "
    "(`0 hits in <suite> for <words>`), then write the line as `Prior work: none found for <words>`. A bare `none found` "
    "does not count. (decision spawn-searches-existing-builds, a build spawn names the prior work it searched)"
)
PRIOR_WORK_BLIND_REASON = (
    "this spawn is not on the exempt list, and the guard cannot read whether its brief is tagged blind, because the part that "
    "reads the tag is missing or broken. It refuses the spawn rather than skip the prior-work check. Remedy: run "
    "install.sh from the claude-settings checkout in your own terminal, outside any Claude session (Windows: install.ps1), then retry. "
    "(decision spawn-searches-existing-builds, a build spawn names the prior work it searched)"
)
TEST_AUTHOR_ROLE = "test-author"  # the role whose none means no covering case, so an item-search of the suite backs it
# The colon may sit outside bold (`**Prior work**: x`), and a numbered-list lead (`1. `) may come before the marker.
_PRIOR_WORK_LINE = re.compile(
    r"[-#*_>\s]*(?:\d+[.)]\s+)?[-#*_>\s]*" + re.escape(PRIOR_WORK_LINE[:-1]) + r"[*_]*:[ \t*_]*(?P<text>\S.*)?$",
    re.IGNORECASE)
# An unfilled template placeholder (`<what you searched>`) names nothing.
_PLACEHOLDER = re.compile(r"<[^<>]*>")
# What a Prior work piece may say and still name nothing: `n/a`, a dash, `tbd`, a question mark.
_PRIOR_WORK_NOTHING = re.compile(r"(?:|n/?a|-+|\u2013|\u2014|tbd|tba|todo|\?+)$")
# A none: `none found ...` or the bare word. Another line that starts with a word of its own names something.
_PRIOR_WORK_NONE = re.compile(r"none(?:\s+found\b|\s*[.!]?$)", re.IGNORECASE)


def split_prior_work_qualifiers(text: str) -> tuple:
    """(the cut text, the qualifiers) of `text`. The cut text has each parenthesised qualifier (`n/a (new area)`, `none (checked
    open PRs)`) cut to one space, as it adds no name. The qualifiers are the texts those parentheses held, in order, less their outer
    parentheses. A qualifier follows a word, so `(#3560)` alone names the number and stays. It ends at its balancing `)`, so a
    parenthesis inside it (`(closest: a, unrelated because b (not c))`) stays in the cut; an unclosed one runs to the end.
    The one home of this cut: cut_prior_work_qualifiers and lint/search_claims.py `prior_none_gap` read it."""
    out, held, i = [], [], 0
    while i < len(text):
        start = i
        while start < len(text) and text[start] == " ":
            start += 1
        follows_word = i > 0 and text[i - 1] not in " ("
        if start < len(text) and text[start] == "(" and follows_word:
            opened, depth = start, 0
            while start < len(text):
                depth += (text[start] == "(") - (text[start] == ")")
                start += 1
                if depth == 0:
                    break
            held.append(text[opened + 1:start - 1 if depth == 0 else start])
            out.append(" ")
            i = start
            continue
        out.append(text[i])
        i += 1
    return "".join(out), held


def cut_prior_work_qualifiers(text: str) -> str:
    """`text` with each parenthesised qualifier cut to one space (split_prior_work_qualifiers, the one home of this cut):
    lint/search_claims.py `none_claim` calls it."""
    return split_prior_work_qualifiers(text)[0]


def prior_work_lines(text) -> list:
    """The Prior work lines of `text` outside a fence, as (kind, text) pairs. `text` is what follows the marker, with the
    angle-bracket placeholders cut. `kind` is "empty" (nothing, or only `n/a`, a dash, `tbd`), "none" (`none found ...`, or a
    bare `none`) or "named" (anything else: it names something). No line, or a non-string, gives []."""
    if not isinstance(text, str):
        return []
    lines, fenced = [], False
    for line in text.split("\n"):
        if opens_fence(line.strip()):
            fenced = not fenced
            continue
        found = None if fenced else _PRIOR_WORK_LINE.match(line.rstrip())
        if not found:
            continue
        held = _PLACEHOLDER.sub("", found.group("text") or "").strip(" \t|,;")
        bare = cut_prior_work_qualifiers(held).strip(" \t|,;")
        pieces = [piece.strip(" \t*_`.").lower() for piece in re.split(r"[|,;]", bare)]
        if all(_PRIOR_WORK_NOTHING.match(piece) for piece in pieces):
            lines.append(("empty", held))
        elif _PRIOR_WORK_NONE.match(bare):
            lines.append(("none", held))
        else:
            lines.append(("named", held))
    return lines


def _guarded(read):
    """`read(search_claims)` for the guard: what it returns (a gap sentence, or None when the line stands). A failed read, and a
    transcript that exists but cannot be opened, is unknown, not a refusal: the guard prints a note and the line stands."""
    try:
        lint = lint_dir()
        if lint not in sys.path:
            sys.path.insert(0, lint)
        import search_claims
        return read(search_claims)
    except Exception as error:
        print("prior-work check failed open (unknown, not refused): %s: %s" % (type(error).__name__, " ".join(str(error).split())[:100]),
              file=sys.stderr)  # unknown is not clear
        return None


def _suite_gap(transcript, claim):
    """None when the session transcript backs a test-author's none (an item-search of a test suite with 0 hits, read whole,
    the agents' transcripts only when the session's own leave it unbacked), or when it cannot be read; else a sentence."""
    if not isinstance(transcript, str) or not os.path.isfile(transcript):
        return None

    def read(sc):
        from _transcript import read_transcript
        found = sc.searches(read_transcript(transcript))
        if sc.suite_none_backed(claim, found) or sc.suite_none_backed(claim, found + sc.agent_searches(transcript)):
            return None
        return "no item-search of a test suite with 0 hits backs it"
    return _guarded(read)


def _run_gap(transcript, make_gap, session=""):
    """None when a --prior-work run in the session transcript backs, or when the transcript cannot be read; else the sentence
    that names what is missing. `make_gap(search_claims, runs)` is None when the runs back, else that sentence. The runs are
    read newest first and the read ends at the first run that backs; the agents' transcripts are read only when the session's
    own leave it unbacked (search_claims.prior_run_in_session). A transcript that exists but cannot be opened raises OSError
    here, which _guarded reads as unknown."""
    if not isinstance(transcript, str) or not os.path.isfile(transcript):
        return None

    return _guarded(lambda sc: sc.prior_gap_in_transcript(transcript, lambda runs: make_gap(sc, runs), session))


def _none_gap(held, transcript, test_author, session="", brief=""):
    """None when a none's line text `held` stands, else a sentence for the refusal: it names no words, or the session
    transcript shows no search that backs it (see the header above): for a test-author an item-search of a test suite with 0
    hits, for any other role a --prior-work run that shares roots with each term of the none and with the brief
    (search_claims.prior_none_gap). An unreadable or missing transcript stands."""
    try:
        lint = lint_dir()
        if lint not in sys.path:
            sys.path.insert(0, lint)
        import search_claims
        claim = search_claims.none_claim(held)
    except Exception as error:
        print("prior-work none check failed open (unknown, not refused): %s: %s" % (type(error).__name__, " ".join(str(error).split())[:100]),
              file=sys.stderr)  # unknown is not clear
        return None
    if claim is None:
        return "the none names no words (`none found for <words>`)"
    if test_author:
        return _suite_gap(transcript, claim)
    return _run_gap(transcript, lambda sc, runs: sc.prior_none_gap(claim, runs, brief), session)


def _brief_text(brief) -> str:
    """The brief less its Prior work lines: the text a run's words must share roots with."""
    return "\n".join(line for line in (brief or "").split("\n") if not _PRIOR_WORK_LINE.match(line.rstrip()))


def _named_gap(held, brief, transcript, session=""):
    """None when the session transcript shows a --prior-work run that backs a line that names something, or cannot be read;
    else a sentence for the refusal. `held` is the line's text, `brief` the spawn's brief."""
    words = _brief_text(brief)
    return _run_gap(transcript, lambda sc, runs: sc.prior_run_gap(runs, [words], held), session)


def brief_search_words(brief) -> list:
    """The words to search for `brief`, read from the brief less its Prior work lines by search_claims.brief_key_words (the
    one home of the stop-word and root reader). The refusal's ready command and hooks/guard_inject.py both search these.
    Empty when the reader cannot load or the brief holds no word that names work."""
    return _guarded(lambda sc: sc.brief_key_words(_brief_text(brief))) or []


def ready_command(brief) -> str:
    """A sentence with the exact command to run on the brief's words (brief_search_words). Empty when there are none."""
    words = brief_search_words(brief)
    return " Ready command: `bin/item-search --prior-work %s`." % " ".join(words) if words else ""


def _prior_work_verdict(text, what, transcript, test_author, session=""):
    """(matched, reason) when the Prior work line(s) of `text` do not stand, else None. `what` names the call in the
    matched text. A line that names something, and a none, stand on a --prior-work run in the transcript (_named_gap,
    _none_gap); the refusal names what the run lacks."""
    lines = prior_work_lines(text)
    named = [held for kind, held in lines if kind == "named"]
    named_gaps = [_named_gap(held, text, transcript, session) for held in named]
    if any(gap is None for gap in named_gaps):
        return None
    nones = [held for kind, held in lines if kind == "none"]
    if named and not nones:
        return what + " whose Prior work line rests on no --prior-work run", PRIOR_WORK_RUN_REASON + " Missing: " + named_gaps[0] + "." + ready_command(text)
    if not nones:
        return what + " with no Prior work line that names anything", PRIOR_WORK_REASON + ready_command(text)
    none_gaps = [_none_gap(held, transcript, test_author, session, _brief_text(text)) for held in nones]
    if any(gap is None for gap in none_gaps):
        return None
    return (what + " whose none found rests on no search",
            (PRIOR_WORK_NONE_TEST_REASON if test_author else PRIOR_WORK_NONE_REASON) + " Missing: " + none_gaps[0] + "."
            + (ready_command(text) if not test_author else ""))


def spawn_role_of(tool_input) -> str:
    """The role word of a spawn's subagent_type: lower case, less a plugin prefix (`my-plugin:reviewer`); "" for the default."""
    return str(tool_input.get("subagent_type") or "").strip().lower().rsplit(":", 1)[-1]


def prior_work_agent_hit(tool: str, tool_input, exempt_roles, transcript="", session="", line_checked=True):
    """Return (matched, reason) when a Workflow agent() call (shaped as an Agent spawn) to any role but an exempt one names no prior work or rests a
    none on no search (rule spawn-searches-existing-builds), else None. `exempt_roles` is guard_core.PRIOR_WORK_EXEMPT_ROLES,
    the one home of the readers, passed in by guard.py. An empty role is the default role and is judged. The lane forms
    are prior_work_lane_hit. `line_checked` is False for an Agent or Task call, which needs no Prior work line, since the
    guard adds the hits block itself (hooks/guard_inject.py): it is then refused only when its blind tag cannot be read."""
    from guard_rule9 import SPAWN_TOOLS  # lazy: a later family
    if tool not in SPAWN_TOOLS or not isinstance(tool_input, dict):
        return None
    role = spawn_role_of(tool_input)
    if role in exempt_roles:
        return None
    try:
        from blind_brief import is_blind  # the one home of the blind tag
        blind = is_blind(tool_input.get("prompt"), role)
    except Exception:  # a stale or missing blind_brief: judge() fails open on a raise, which would skip every spawn rule
        return "spawn whose blind tag cannot be read", PRIOR_WORK_BLIND_REASON
    if blind or not line_checked:
        return None
    return _prior_work_verdict(tool_input.get("prompt"), "spawn not on the exempt list", transcript,
                               role == TEST_AUTHOR_ROLE, session)


def prior_work_lane_hit(tool: str, tool_input, transcript="", session=""):
    """Return (matched, reason) when a lane start or a lane brief names no prior work or rests a none on no search, else
    None. A lane start is a create_session that is_lane_create_session names (its prompt). A lane brief is a send_message whose first
    non-blank line after any Grant line starts the Lane brief marker (its message), read as _step_call reads it. The
    Agent side of the rule is prior_work_agent_hit."""
    if not isinstance(tool_input, dict):
        return None
    if tool == BRIEF_TOOL:
        message = tool_input.get("message")
        lines = [line.strip() for line in message.splitlines() if line.strip()] if isinstance(message, str) else []
        if lines and lines[0].startswith(LANE_GRANT_MARKER):
            lines = lines[1:]
        if not (lines and _BRIEF_MARKER_LINE.match(lines[0])):
            return None
        text, what = message, "lane brief"
    elif is_lane_create_session(tool, tool_input):
        text, what = tool_input.get("prompt"), "lane start"
    else:
        return None
    return _prior_work_verdict(text, what, transcript, False, session)


# ---- A lane brief names a slug or a role, never a session id (rule brief-ids-in-roster)
# A session id as a brief types it, in any case: the `session_` form, or a local id (own_session._LOCAL_ID, the one home of
# that shape). SESSION_ID_RE (guard_shared_tree) is a full match, so this scans: a `session_` id is `session_`, a digit, then
# letters and digits, so a parameter name such as `session_id` is no id, and a `.md`, a dot or a dash after the id is not
# part of it.
_BRIEF_ID = re.compile(r"(?<![A-Za-z0-9_])(?:session_[0-9][A-Za-z0-9]*|" + own_session._LOCAL_ID + ")", re.IGNORECASE)
_DATA_QUOTES = "`\""  # an id with one of these right before it and right after it is data (an incident quote)
# A line that opens a brief: an optional markdown lead, then Grant: or Lane brief:. The lead is _MARKDOWN_LEAD plus the
# list dash, which the other readers of the lead do not take.
_BRIEF_LEAD = r"[-#*_>\s]*"
# The standing sessions' briefs open with a role word (decision brief-ids-in-roster): `Brief:`, `Triage brief:`, `Batch runner brief:`.
ROLE_BRIEF_MARKERS = ("Brief:", "Triage brief:", "Batch runner brief:")
_BRIEF_OPENER = re.compile(_BRIEF_LEAD + r"(?:" + re.escape(LANE_GRANT_MARKER) + r"|(?i:"
                           + "|".join(re.escape(m) for m in (LANE_BRIEF_MARKER,) + ROLE_BRIEF_MARKERS) + r"))")
BRIEF_ID_REASON = (
    "this brief names a session id. A hand-typed id can wake the wrong session or none. Name the lane's slug or the "
    "session's role instead, and the lane looks the id up in the roster. "
    "(decision brief-ids-in-roster, a lane brief names a slug or a role, never a session id)"
)


def _bare_ids_in(text: str) -> list[str]:
    """The ids not wrapped in a quote on both sides. A quote elsewhere on the line hides nothing."""
    bare = []
    for found in _BRIEF_ID.finditer(text):
        before = text[found.start() - 1] if found.start() else ""
        after = text[found.end()] if found.end() < len(text) else ""
        if not (before and before in _DATA_QUOTES and after and after in _DATA_QUOTES):
            bare.append(found.group(0).lower())
    return bare


def brief_roster_hit(tool: str, tool_input, cwd: str):
    """Return (matched, reason) when a session brief names a bare session id, else None. Read: a create_session that is a
    lane start (is_lane_create_session; its prompt), and a send_message with a line that starts LANE_GRANT_MARKER, LANE_BRIEF_MARKER or a role-word
    marker (ROLE_BRIEF_MARKERS), whatever session it goes to (its message). An id inside backticks or double quotes is
    data and passes. The send_message target is judged by target_roster_hit. No git read and no file written: the text alone decides. Fails open on any error in the read. `cwd` is unused; the call site passes it."""
    if not isinstance(tool_input, dict):
        return None
    if tool == BRIEF_TOOL:
        text = tool_input.get("message")
        if not isinstance(text, str) or not any(_BRIEF_OPENER.match(ln) for ln in text.splitlines()):
            return None
    elif is_lane_create_session(tool, tool_input):
        text = tool_input.get("prompt")
    else:
        return None
    if not isinstance(text, str) or not any(word in text.lower() for word in ("session_", "local_")):
        return None
    try:
        bare = _bare_ids_in(text)
    except Exception:
        return None
    if not bare:
        return None
    return "session brief naming " + ", ".join(sorted(set(bare))), BRIEF_ID_REASON


# ---- A send_message goes to an id the roster knows (rule target-id-in-roster)
TARGET_ROSTER_REASON = (
    "the target session id is in no roster source: not the id of a live hat lease, and not in "
    "what your own list_sessions, get_session and create_session results show for this repo. A hand-typed id can wake "
    "the wrong session or none. {rows} Copy the id from a row, or run list_sessions (every page, tag cs-repo:<owner>/<name>) "
    "and take it from there, then send again. "
    "(decision brief-ids-in-roster, every session knows the right ids from the harness)"
)
TARGET_UNKNOWN_LINE = ("target-id-in-roster: the roster is unknown (the hat lease refs and the transcript could not be "
                       "read), so the target session id is not checked")


def _parent_targets():
    """PARENT_TARGETS of lint/layout.py, the one home of the send targets that name the parent."""
    lint = lint_dir()
    if lint not in sys.path:
        sys.path.append(lint)
    import layout
    return layout.PARENT_TARGETS


def _sender_facts(transcript: str, own_id):
    """(slugs, parent, made) from one read of the sender's transcript. slugs: the owner/name repos named by the cs-repo
    tags of the sender's own newest record, lowercased, or None when that record is unread or carries none. The
    checkout's origin is not used: a session may coordinate one repo from another's checkout, so only its own record
    says which repo its sessions belong to. parent: the parent_session_id of that record, or None. made: the lanes
    the sender created, {id: tags}. Each is empty or None when the transcript does not read."""
    if not (own_id and transcript):
        return None, None, {}
    try:
        tags, parent, made = own_session.own_record_and_created(transcript, own_id)
    except Exception:
        return None, None, {}
    slugs = {t[len(REPO_TAG):].lower() for t in tags or () if isinstance(t, str) and t.startswith(REPO_TAG)}
    return slugs or None, parent, made


def target_roster_hit(tool: str, tool_input, cwd: str, transcript: str = ""):
    """Return (matched, reason) when a send_message names a target session id that is in no roster source, else None.
    The parent alias (layout.PARENT_TARGETS) passes with no read. The roster is the live hat
    leases (own_session.lease_rows_read), the sender's parent id (parent_session_id of its own get_session record),
    every lane the sender created whatever its cs-repo tag, and every id the sender's own transcript shows from
    list_sessions, get_session and create_session with a cs-repo tag of the sender's repo (the cs-repo tags of its own
    record; with none read, every sighting counts). A lane has no row, so it counts only when the sender saw or made
    it. The reason prints the leases' rows and never the target. Cost: one local git read of the lease refs, two
    transcript reads (own_session.own_record_and_created, own_session.sessions_seen), on a send_message only; no
    network, no file. Fails open with one stderr line when neither source reads, and on any error: the roster is advice
    about an id."""
    if tool != BRIEF_TOOL or not isinstance(tool_input, dict):
        return None
    target = tool_input.get("session_id")
    if not isinstance(target, str) or not target:
        return None
    try:
        from override import remote_session_id
        if target in _parent_targets():
            return None
        rows = own_session.lease_rows_read(cwd)
        slugs, parent, made = _sender_facts(transcript, remote_session_id())
        seen = None
        if isinstance(transcript, str) and transcript:
            seen = own_session.sessions_seen(transcript)
        if rows is None and seen is None:
            print(TARGET_UNKNOWN_LINE, file=sys.stderr)
            return None
        known = {row[2] for row in rows or () if row[2]} | set(made)
        if parent:
            known.add(parent)
        known |= {sid for sid, tags in seen or () if (slugs is None or any(repo_tag_names(t, s) for t in tags for s in slugs))}
        if target in known:
            return None
        if rows is None:
            listing = "The hat lease refs could not be read."
        elif not rows:
            listing = "No hat lease is live in this checkout's fetched lease refs."
        else:
            listing = "The standing sessions: " + "; ".join(
                "%s%s %s" % (role, " " + title if title else "", sid or "(lease held, id not recorded)")
                for role, title, sid in rows) + "."
        return "send_message to a session id in no roster source", TARGET_ROSTER_REASON.format(rows=listing)
    except Exception:
        return None


# ---- sends: a header stamp matches the clock (rule message-time-matches-clock)
# Outside an `Owner` header and a forward target, a stamp is refused from STAMP_LIMIT_MINUTES behind the clock onward: `@@NOW@@` is filled.
STAMP_LIMIT_MINUTES = 1  # a header stamp this far ahead of the clock passes; one more minute ahead is refused
STAMP_QUOTE_MINUTES = 60  # an undated stamp more than this far ahead reads as a quote from an earlier day, and passes
# The send tools the desktop app forwards a filled SendMessage to: there a filled time is not judged as typed.
FORWARD_TARGETS = (BRIEF_TOOL, "mcp__ccd_session_mgmt__send_message")
# A header is a label of 1 to 4 words, then an optional `,` or `:` or a dash spaced on both sides (a plain space also
# separates), an optional `[` or `(` before the time, an optional date, then `H:MM` or `HH:MM`, an optional `:SS`, and
# `CST` or `CDT` in any case. Anything may follow. The label is lazy so a date after it is read as the date, and its
# first word is never date-shaped, so a line that opens with a date is no header. A list marker (`-`, a bullet, a dash,
# `N.`) before the label is read past. The first word holds a letter, so a bullet `-` or a table bar `|` before a time
# is no label.
_HEADER_LIST_MARKER = r"(?:(?:[-\u2022\u2014\u2013]|\d+[.)])\s+)?"
_STAMP_HEADER = re.compile(
    _MARKDOWN_LEAD + _HEADER_LIST_MARKER + r"(?!\d{4}-\d{2}-\d{2})(?=[^\s,:]*[^\W\d_])[^\s,:]+(?:\s+[^\s,:]+){0,3}?(?:[,:]\s*|\s[-\u2014\u2013]\s*|\s+)[\[(]?"
    r"(?:(?P<date>\d{4}-\d{2}-\d{2})\s+)?"
    r"(?P<hour>\d{1,2}):(?P<minute>\d{2})(?::\d{2})?\s+(?P<zone>CST|CDT)\b", re.IGNORECASE)
# A header that opens with the word `Owner` or `Owner's` relays a quote, so its time is not the sender's own.
_OWNER_HEADER = re.compile(_MARKDOWN_LEAD + _HEADER_LIST_MARKER + _MARKDOWN_LEAD + r"Owner(?:'s)?(?=[\s,:*_])", re.IGNORECASE)
_STAMP_OFFSET_HOURS = {"CST": -6, "CDT": -5}
STAMP_REASON = (
    "this message's header time is wrong for the clock: {why}. "
    "Write `@@NOW@@` where your own time goes, and the clock fills it. The time is {now}. Read a later one with "
    "`~/.claude/bin/now-central`, never from memory. If the first line quotes "
    "someone else's time in header form, open the message with your own label first. "
    "If the first line names a future time, such as a deadline or an ETA, move it off the first line. "
    "(decision local-time-central, sessions speak times in US Central)"
)
OFF_CLOCK_WHY = "it is a typed time {off:+d} minutes from the clock"
STAMP_ZONE_WHY = "it says {zone}, and the clock's zone now is {name}"


def _minutes_ahead(then, now) -> int:
    """Whole minutes an instant is ahead of the clock: negative when it is behind. Both are cut to the minute
    first, so the header stamp and an ISO instant compare one way (rule message-time-matches-clock)."""
    return int((then.replace(second=0, microsecond=0) - now.replace(second=0, microsecond=0)).total_seconds() // 60)


def header_time_hit(tool: str, tool_input):
    """Return (matched, reason) when this send, a tool in SEND_TOOLS, opens with a header stamp that is wrong for the
    clock, else None. The text test is header_text_hit. A tool in FORWARD_TARGETS is judged
    as `forwarded`."""
    if not isinstance(tool_input, dict) or not isinstance(tool_input.get("message"), str):
        return None
    try:
        from guard_core import lint_dir  # lazy: only a call with a message pays for the import
        if lint_dir() not in sys.path:
            sys.path.append(lint_dir())
        from _transcript import SEND_TOOLS
    except ImportError:
        return None
    if tool not in SEND_TOOLS:
        return None
    return header_text_hit(tool_input["message"], forwarded=tool in FORWARD_TARGETS)


def header_text_hit(message, forwarded=False):
    """Return (matched, reason) when the text opens with a header stamp that is wrong for the clock, else None. The one
    test both the send tools and the `mail send` path call. Only the first non-blank line is read, and only
    its header stamp. Wrong means one of three things. The
    zone name is not the clock's own (local_time's DST rule names the current zone), whatever the minutes. A dated
    stamp, compared as an instant with its zone's offset, is STAMP_LIMIT_MINUTES behind the clock or later, with no
    upper limit. An undated stamp is from STAMP_LIMIT_MINUTES behind to STAMP_QUOTE_MINUTES ahead, both inclusive, as
    a signed minute-of-day offset modulo 1440 in [-720, 720). An undated stamp further ahead is read as a quote from
    an earlier day and passes, as does a stamp further behind. A header that opens with `Owner` or `Owner's` relays a
    quote, so it is refused only more than STAMP_LIMIT_MINUTES ahead, as is every header when `forwarded` is true.
    The clock is local_time.clock(), and the reason's time comes from local_time.central_hhmm: one home of the
    clock and its DST rule. Cost: at most one clock read, no transcript, no file, no process. Fails open: the stamp is
    advice about a time, so a missing clock module or an impossible date lets the message through."""
    first = next((ln.strip() for ln in message.splitlines() if ln.strip()), "") if isinstance(message, str) else ""
    found = _STAMP_HEADER.match(first)
    if not found:
        return None
    try:
        import local_time
        now = local_time.clock().replace(second=0, microsecond=0)  # whole minutes: both forms compare one way
        clock_zone = local_time.central_hhmm(now).split()[1]
        stamp_zone = found.group("zone").upper()
        hour, minute = int(found.group("hour")), int(found.group("minute"))
        if hour > 23 or minute > 59:
            return None
        if stamp_zone != clock_zone:
            why = STAMP_ZONE_WHY.format(zone=stamp_zone, name=clock_zone)
        else:
            earliest = STAMP_LIMIT_MINUTES + 1 if forwarded or _OWNER_HEADER.match(first) else -STAMP_LIMIT_MINUTES  # glossary-ok: the constant's name on main
            zone = timezone(timedelta(hours=_STAMP_OFFSET_HOURS[stamp_zone]))
            if found.group("date"):
                stamped = datetime.fromisoformat(found.group("date")).replace(hour=hour, minute=minute, tzinfo=zone)
                off = _minutes_ahead(stamped, now)
                late = off >= earliest
            else:
                there = now.astimezone(zone)
                off = (hour * 60 + minute - (there.hour * 60 + there.minute) + 720) % 1440 - 720
                late = earliest <= off <= STAMP_QUOTE_MINUTES  # glossary-ok: the constant's name on main
            if not late:
                return None
            why = OFF_CLOCK_WHY.format(off=off)
        return "header stamp " + found.group(0).strip(), STAMP_REASON.format(why=why, now=local_time.central_hhmm(now))
    except (ImportError, ValueError, OverflowError):
        return None


# Written values: an ISO instant with an offset, in three places (rule message-time-matches-clock). The Bash scan
# reads the command as text, not as tokens: a quote-aware reader skips a literal inside a quoted string or after
# a lone apostrophe, which is where an incident's literal sat. It reads the key `updatedAt`, bare or quoted, with
# an optional `]` after it. Then `:`, `=` or jq's `|=`, then a single- or double-quoted value, closed by the
# same quote. It skips `==`, `!=` and `>`.
_ISO_INSTANT = r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::\d{2}(?:\.\d+)?)?(Z|[+-]\d{2}:?\d{2})"
_ISO_FULL = re.compile(_ISO_INSTANT)
_UPDATED_AT = re.compile(r"""updatedAt\\?["']?\]?\s*(?:\|=|:|=(?!=))\s*\\?(["'])""" + _ISO_INSTANT + r"\\?\1")
# A str_replace of `added` may carry only the time part of the value, such as `T20:24:00Z`.
_TIME_FRAGMENT = re.compile(r"T(\d{2}):(\d{2})(?::\d{2}(?:\.\d+)?)?(Z|[+-]\d{2}:?\d{2})")
WRITTEN_ITEMS = "items"  # the ArtifactData collection whose `added` is judged
WRITTEN_REASON = (
    "this written time ({what}) is {off} minutes ahead of the clock, and the limit is " + str(STAMP_LIMIT_MINUTES) + ". "
    "The time is {now}, which is {central} and {utc}: write that time, then run the call again. "
    "Read the time with `~/.claude/bin/now-central --iso`, never from memory. "
    "(decision local-time-central, sessions speak times in US Central)"
)


def _offset(zone):
    """The timezone of an ISO offset, `Z` or `[+-]HH[:]MM`. Raises ValueError for an impossible offset."""
    if zone == "Z":
        return timezone.utc
    digits = zone[1:].replace(":", "")
    return timezone(timedelta(hours=int(digits[:2]), minutes=int(digits[2:])) * (-1 if zone[0] == "-" else 1))


def _instant(found):
    """The aware datetime of an _ISO_INSTANT match, or None for an impossible date or offset."""
    year, month, day, hour, minute, zone = found.groups()
    try:
        return datetime(int(year), int(month), int(day), int(hour), int(minute), tzinfo=_offset(zone))
    except ValueError:
        return None


def _fragment_ahead(found, now):
    """Minutes a _TIME_FRAGMENT match is ahead of `now`, or None for an impossible time or offset. The guard reads
    no page, so the date the fragment lands on is unknown. It takes the day that puts the time nearest the clock,
    a signed offset in [-720, 720) as an undated header stamp has. So a behind fragment passes, and yesterday's
    late time does not read as almost a day ahead after UTC midnight. It is not refused outright, because a value
    behind the clock passes."""
    hour, minute, zone = int(found.group(1)), int(found.group(2)), found.group(3)
    if hour > 23 or minute > 59:
        return None
    try:
        there = now.astimezone(_offset(zone))
    except ValueError:
        return None
    return (hour * 60 + minute - (there.hour * 60 + there.minute) + 720) % 1440 - 720


def _document_added(entry, cwd):
    """The `added` string of one ArtifactData write's document, or None. The document is the inline `data` (a dict,
    or a JSON string), else the local JSON file named by `file_path`, read against `cwd` when the path is relative:
    the one file read this rule costs, made only for a write to collection items with no inline data. A file that
    does not read or parse holds nothing to judge."""
    data = entry.get("data")
    path = entry.get("file_path")
    try:
        if data is None and isinstance(path, str) and path:
            with open(os.path.join(cwd, path) if cwd else path, encoding="utf-8") as handle:
                data = json.load(handle)
        elif isinstance(data, str):
            data = json.loads(data)
    except (OSError, ValueError):
        return None
    added = data.get("added") if isinstance(data, dict) else None
    return added.strip() if isinstance(added, str) else None


def _any_step_file(paths):
    """True when a path is a roadmap step file (lint/ruled_store.py is_step_file, the one home). A failed import reads as no."""
    try:
        from guard_core import lint_dir  # lazy: only a write to a `.json` path pays for the import
        if lint_dir() not in sys.path:
            sys.path.append(lint_dir())
        import ruled_store
        return any(ruled_store.is_step_file(p) for p in paths)
    except ImportError:
        return False


def _written_texts(tool: str, tool_input: dict, cwd: str = ""):
    """The text of each written value this call carries that holds an ISO instant or time fragment to judge: an
    `added` alone, each offset instant in a step edit's new text, or each literal `updatedAt` in a step's content
    or a command."""
    if tool == DATA_TOOL:
        action = tool_input.get("action")
        writes = [(w.get("op") or w.get("action"), w) for w in tool_input.get("writes") or [] if isinstance(w, dict)] \
            if action == "batch" else [(action, tool_input)]
        for op, entry in writes:
            if entry.get("collection") != WRITTEN_ITEMS:
                continue
            if op == "str_replace":  # the new text of the `added` field is the value the document ends with
                new = entry.get("new_str")
                added = new.strip() if entry.get("field") == "added" and isinstance(new, str) else None
            else:
                added = _document_added(entry, cwd) if op in ("set", "update") else None
            if added:
                yield "added " + added, added
        return
    if tool in WRITE_TOOLS:
        paths = [v.replace("\\", "/") for k in ("file_path", "path") if isinstance(v := tool_input.get(k), str)]
        if any(p.endswith(".json") for p in paths) and _any_step_file(paths):
            content = tool_input.get("content")
            if isinstance(content, str) and "updatedAt" in content:
                for found in _UPDATED_AT.finditer(content):
                    yield found.group(0), found.group(0)
            # An edit can replace the value alone, with no key in its new text. Every time a step holds is past
            # by nature (createdAt, updatedAt), so each offset instant an edit writes is judged.
            news = [tool_input.get("new_string")]
            news += [e.get("new_string") for e in tool_input.get("edits") or [] if isinstance(e, dict)]
            for new in news:
                if isinstance(new, str):
                    for found in _ISO_FULL.finditer(new):
                        yield found.group(0), found.group(0)
        return
    command = tool_input.get("command")
    if tool in SHELL_TOOLS and isinstance(command, str) and "updatedAt" in command:
        # Only the last literal is judged: the new value comes last in `s/old/new/`, `.replace(old, new)` and an
        # assignment, so a repair that rewrites an ahead value to the right time passes.
        last = None
        for last in _UPDATED_AT.finditer(command):
            pass
        if last:
            yield last.group(0), last.group(0)


def written_time_hit(tool: str, tool_input, cwd: str = ""):
    """Return (matched, reason) when a written ISO instant is more than STAMP_LIMIT_MINUTES ahead of the clock,
    else None. A value behind the clock passes: a kept old value is always behind. Judged: `added` in an
    ArtifactData set, update or batch write to collection items (the document inline or through `file_path`), and
    the new text of a str_replace on `added`, a whole instant or a time fragment such as `T20:24:00Z`. In a
    roadmap/data/steps/<name>.json file: `updatedAt` in a Write, and each instant in an Edit's or MultiEdit's new
    text. In a shell command: the last literal `updatedAt` key with a single- or double-quoted value. Only a value
    with an offset is read. Cost: one clock read, and only when a judged value is present; one local file read,
    only for an items write that carries `file_path` and no inline data; no transcript or process. Fails open, like header_time_hit."""
    if not isinstance(tool_input, dict):
        return None
    judged = []
    for what, text in _written_texts(tool, tool_input, cwd):
        found = _ISO_FULL.search(text)
        if found:
            then = _instant(found)
            if then:
                judged.append((what, then))
        elif fragment := _TIME_FRAGMENT.fullmatch(text):
            judged.append((what, fragment))
    if not judged:
        return None
    try:
        import local_time
        now = local_time.clock().replace(second=0, microsecond=0)
        for what, then in judged:
            off = _minutes_ahead(then, now) if isinstance(then, datetime) else _fragment_ahead(then, now)
            if off is not None and off > STAMP_LIMIT_MINUTES:
                return what, WRITTEN_REASON.format(
                    what=what, off=off, now=local_time.central_hhmm(now), central=local_time.central_iso(now, seconds=False),
                    utc=now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"))
    except (ImportError, ValueError, OverflowError):
        return None

# ------------------------------------------------------------------ hook-bypass
#
# A git commit, merge or push that points git's hooks elsewhere or skips them. Read off the parsed tokens
# of a segment whose COMMAND WORD is git, so a quoted mention, a commit message value and a heredoc body
# are never read. The forms: `-c core.hooksPath=...` before the verb, `--no-verify` on commit, merge or
# push, `-n` on commit alone (on push it is --dry-run, on merge --no-stat), the key set in the environment
# through GIT_CONFIG_KEY_<n> or GIT_CONFIG_PARAMETERS, and a `git config` write of the key followed by a
# commit, merge or push anywhere later in the command. A shell, `eval`, `env -S` or runner text is read by
# the same walk (inner_commands); words an `echo` pipes to `xargs git` count as the call's last words. The
# key is read without case, as git reads it. Known limits: `--config-env`, and an environment set in one
# segment and used in another. hooks/mutate_shared.py sets the key inside Python, which no segment shows.
HOOK_BYPASS_REASON = (
    "Rule (Git): {what}. Git hooks are the checks that run before a commit, merge or push lands, and a "
    "call that points them elsewhere lets a defect through unseen. "
    "Remedy: run the {verb} with the repo's own hooks on. If a hook fails wrongly, fix the hook, or "
    "report the hook to the owner. "
    "(decision commit-hook-bypass-refused, a hook skip or redirect is refused)"
)
_HOOKS_KEY = "core.hookspath"
_HOOK_VERBS = ("commit", "merge", "push")
_HOOK_VALUE_LETTERS = {"commit": _COMMIT_VALUE_LETTERS, "merge": "mFsX", "push": "o"}   # short flags that take a value
_HOOK_VALUE_FLAGS = {
    "commit": _COMMIT_VALUE_FLAGS,
    "merge": {"--strategy", "--strategy-option", "--message", "--file", "--into-name"},
    "push": {"--repo", "--receive-pack", "--exec", "--push-option"},
}
_HOOKS_PARAMETER = re.compile(r"(?:^|['\s])core\.hookspath(?:['=\s]|$)", re.IGNORECASE)
_CONFIG_READ_FLAGS = {"--get", "--get-all", "--get-regexp", "--get-urlmatch", "--unset", "--unset-all", "--list", "-l",
                      "--edit", "-e", "--remove-section", "--rename-section"}
_CONFIG_VALUE_FLAGS = {"-f", "--file", "--blob", "--type", "--default", "-t"}


def _env_hooks_path(assignments) -> bool:
    """True when the `NAME=value` words name core.hooksPath through GIT_CONFIG_PARAMETERS or a
    GIT_CONFIG_KEY_n whose value is that key."""
    for word in assignments:
        name, _, value = word.partition("=")
        if name == "GIT_CONFIG_PARAMETERS" and _HOOKS_PARAMETER.search(value):
            return True
        if name.startswith("GIT_CONFIG_KEY_") and value.lower() == _HOOKS_KEY:
            return True
    return False


def _verb_bypass_flag(verb: str, args) -> str:
    """The flag in a commit, merge or push argument list that skips the hooks, else ''. A flag's value
    is skipped, so `-m "-n"` and `-mn` name a message; `--` ends the flags."""
    letters, value_flags = _HOOK_VALUE_LETTERS[verb], _HOOK_VALUE_FLAGS[verb]
    skip = False
    for arg in args:
        if skip:
            skip = False
            continue
        if arg == "--":
            return ""
        if arg.startswith("--"):
            if arg.split("=", 1)[0] in value_flags:
                skip = "=" not in arg
            elif len(arg.split("=", 1)[0]) >= len("--no-v") and "--no-verify".startswith(arg.split("=", 1)[0]):
                return "--no-verify"
            continue
        if arg.startswith("-") and len(arg) > 1:
            for at, letter in enumerate(arg[1:], 1):
                if letter in letters or letter in "uS":   # the rest of the cluster is the value
                    skip = letter in letters and at == len(arg) - 1
                    break
                if letter == "n" and verb == "commit":
                    return "-n"
    return ""


def _config_writes_hooks_path(args) -> bool:
    """True when the arguments of `git config` set core.hooksPath: the key is the first word that is no flag
    and no flag's value, and a value word follows it. A read, `--get`, `--unset` and a list write nothing."""
    words, skip = [], False
    for arg in args:
        if skip:
            skip = False
        elif arg in _CONFIG_READ_FLAGS:
            return False
        elif arg in _CONFIG_VALUE_FLAGS:
            skip = True
        elif not arg.startswith("-"):
            words.append(arg)
    if words[:1] == ["set"]:   # `git config set <key> <value>`
        words = words[1:]
    return len(words) >= 2 and words[0].lower() == _HOOKS_KEY


def _fed_words(tokens, index: int, fed: str):
    """The words an `echo` or `printf` in the pipe's previous segment hands `xargs`, when the git word at
    `index` runs under xargs: xargs puts them after the call's own words. Else []."""
    if not fed or not any(basename(word) == "xargs" for word in tokens[:index]):
        return []
    feeder = segment_tokens(fed)
    at = resolve_command(feeder) if feeder else None
    if at is None or basename(feeder[at]) not in ("echo", "printf"):
        return []
    return [word for word in feeder[at + 1:] if word not in ("-n", "-e", "-E")]


def _segment_events(segment: str, fed: str = ""):
    """The hook-relevant act of one segment whose command word is git, as a tuple: ("bypass", matched, verb,
    what), ("config", matched) for a core.hooksPath write, ("run", verb) for a commit, merge or push that
    skips nothing, else (). A segment shlex cannot parse judges nothing (the fail-open stance)."""
    tokens = segment_tokens(segment)
    if not tokens:
        return ()
    index = resolve_command(tokens)
    if index is None or basename(tokens[index]) not in ("git", "git.exe"):
        return ()
    cursor = _git_subcommand_index(tokens, index)
    if cursor >= len(tokens):
        return ()
    verb = tokens[cursor]
    if verb == "config":
        if _config_writes_hooks_path(tokens[cursor + 1:]):
            return ("config", " ".join(tokens[index:cursor + 1]) + " " + _HOOKS_KEY)
        return ()
    if verb not in _HOOK_VERBS:
        return ()
    matched = " ".join(tokens[index:cursor + 1])
    options = tokens[index + 1:cursor]
    for at, word in enumerate(options):
        if word == "-c" and at + 1 < len(options) and options[at + 1].partition("=")[0].lower() == _HOOKS_KEY:
            return ("bypass", matched, verb, "this " + verb + " points git's hooks at another folder (core.hooksPath on the command)")
    if _env_hooks_path(tokens[:index]):
        return ("bypass", matched, verb, "this " + verb + " points git's hooks at another folder (core.hooksPath in the environment)")
    flag = _verb_bypass_flag(verb, tokens[cursor + 1:] + _fed_words(tokens, index, fed))
    if flag:
        return ("bypass", matched + " " + flag, verb, "this " + verb + " skips the git hooks (" + flag + ")")
    return ("run", verb)


def _hook_events(text: str):
    """The events of a command text in order: each segment's own, then the texts it hands on (`bash -c`, `sh -lc`,
    `eval`, `env -S`, runners: inner_commands is the one reader), each judged as a command with its heredoc
    bodies dropped and its `$( )` texts as commands of their own."""
    ends = []
    segments = split_segments(text, ends)
    for number, segment in enumerate(segments):
        if not segment.strip():
            continue
        fed = segments[number - 1] if number and number - 1 < len(ends) and ends[number - 1] == "|" else ""
        event = _segment_events(segment, fed)
        if event:
            yield event
        tokens = segment_tokens(segment)
        if tokens:
            from guard_env import substitution_commands   # imported late: a family reads only the families before it
            for inner in inner_commands(tokens):
                stripped = strip_heredoc_bodies(inner)
                for each in (stripped, *substitution_commands(inner, stripped)):
                    yield from _hook_events(each)


def hook_bypass_hit(texts):
    """Return (matched text, verb, what) for the first call in `texts` (the command and its `$( )` texts) that
    skips or redirects the git hooks, else None. A `git config` write of core.hooksPath counts when a commit,
    merge or push runs after it, anywhere later in the command. A lone write is allowed on purpose: setting a
    repo's own hooks path is a normal setup step. A later commit in another call passes, a known limit
    (decision commit-hook-bypass-refused)."""
    for text in texts:
        written = ""
        for event in _hook_events(text):
            if event[0] == "bypass":
                return event[1], event[2], event[3]
            if event[0] == "config":
                written = event[1]
            elif written:
                return written, event[1], "this " + event[1] + " runs after core.hooksPath is written, so git's hooks point at another folder"
    return None


# The installer swaps the next line for `INSTALL_ID = "<id>"` at copy time; guard.py compares the
# ids across the modules it loads. In the repo it stays a comment, which counts as a match.
# INSTALL_ID = "uninstalled"
