"""The guard's pr-close family: a session's close of a pull request with no reason line, or a branch delete that closes one.

guard.py is the only entry point, and it calls these checks in its fixed order. Other files reach
these names through `guard`.

Rule index:

  pr-close-needs-reason
      deny. A call that closes a pull request unmerged (`gh pr close`, `gh issue close`, a `gh api` PATCH of
      `pulls/<n>` or `issues/<n>` to closed, a GraphQL close, or the connector's update_pull_request or issue_write) when
      neither its own literal `--comment` nor the newest status line in the pull request's comments names why. The forms are
      the merge tool's STATUS_POINTERS, read by its sort_status_pointer. A failed read, an unnamed pull request and a merge
      tool that cannot load refuse. A real issue, a reopen, a body edit and quoted or heredoc text pass. A delete of a
      branch of a GitHub repo (a push with a delete flag or an empty source, or a `gh api` DELETE of its ref) is a close of
      each open pull request whose head or base it is, and needs that pull request's reason line. A GraphQL deleteRef
      refuses. An owner override lifts it.
"""
import json
import os
import re
from urllib.parse import unquote

from guard_core import basename, segment_tokens, split_segments
import guard_core  # attribute call keeps `refuse` readable by rule_audit
from guard_merge import READY_PAGE_MCP_TOOL as PR_TOOL, _gh_mark, _gh_root_repo_flag, _push_calls, gh_api_parts, gh_call_of, gh_root_repo_value, merge_module, read_cause
from guard_push_delete import _colon_delete, _is_local_path, _push_config, _push_parse, _push_url_is_network, push_target, push_verdict
from guard_run_cancel import _repo_name

# Why it refuses, where it passes and what it does not cover: decision pr-close-needs-reason.
# Cost: a substring test per shell call. Only a close loads the merge tool; it reads GitHub only when the call's own comment
# names no reason: the comment pages, one `issues/<n>` read for an issue form, and the number of a branch selector. No file
# beyond the guard log, no timer, no process beside those reads. A call that deletes a remote branch adds one git config
# read of the remote's URL, one open pull request list, and the comments of each pull request that the delete closes.
ISSUE_TOOL = "mcp__github__issue_write"
CLOSE_HINTS = ("close", "CLOSED", "--input", "graphql", "git/refs")
REST_ROUTE = re.compile(r"^(?:https?://api\.github\.com)?/?(?:repos/([^\s?#]+?)/)?(pulls|issues)/([^/\s?#]+)/?(?:[?#].*)?$")
REF_ROUTE = re.compile(r"^(?:https?://api\.github\.com)?/?repos/([^\s?#]+?)/git/refs/heads/([^\s?#]+?)/?(?:[?#].*)?$")
# A cheap test for a push that can delete: `--delete` or a prefix of it, a short flag with `d`, or a `:branch` word.
PUSH_DELETE_HINT = re.compile(r"""(?:\s|^)["']?(?::[^\s=]|--de|-[A-Za-z0-9]*d|\+:)""")
URL_HOST = re.compile(r"^(?:[A-Za-z][A-Za-z0-9+.-]*://(?:[^/@]*@)?([^/:]+)(?::\d*)?(/.*)?|(?:[^/@:]*@)?([^/:]+):(.*))$")
URL_SELECTOR = re.compile(r"github\.com/([^/\s]+/[^/\s]+)/(?:pull|issues)/(\d+)")
GRAPHQL_CLOSE = re.compile(r"\bclosePullRequest\b")
GRAPHQL_UPDATE = re.compile(r"\bupdatePullRequest\b")
GRAPHQL_REF = re.compile(r"\bdeleteRef\b")
UNREAD = ("$", "`", "\x01")  # \x01 is _gh_mark's place of a double-quoted expansion
CITE = "(decision pr-close-needs-reason, a pull request closes unmerged only with a reason line)"
NO_TOOL_REASON = (
    "Rule (Git): the merge tool could not be loaded, so no reason line can be judged, and a close that cannot be judged is "
    "refused. Remedy: run the installer from the claude-settings checkout, then try again. " + CITE
)
REASON = (
    "Rule (Git): %s. A pull request closes unmerged only when a whole comment line starts with one of these: %s. "
    "Remedy: post that line as a comment on the pull request in a separate call, then run this call again. " + CITE
)
GRAPHQL_WHY = "a GraphQL close names no pull request number, so its reason cannot be read; close it by its number instead"
GRAPHQL_REF_WHY = "a GraphQL deleteRef names no branch, so the pull requests it closes cannot be read; delete the branch by name instead"


def _refuse(tool: str, why: str, matched: str):
    module = merge_module()
    forms = getattr(module, "STATUS_FORMS", None)
    text = NO_TOOL_REASON if module is None or not forms else REASON % (why, ", ".join("`%s`" % form for form in forms))
    guard_core.refuse(tool, "deny", "pr-close-needs-reason", text, matched)


def _comment_names_reason(module, text: str) -> bool:
    """True when `text`, the call's own comment, holds a status line. A line is read only up to its first expansion."""
    body = "\n".join(line.split("\x01")[0] for line in text.split("\n"))
    notes = {}
    module.sort_status_pointer({"body": body, "issue_url": "/issues/0"}, notes)
    return bool(notes.get(0, [None])[-1])


def _reasoned(module, host, number: int) -> bool:
    """True when the newest status line in the pull request's comments names why it closes. A failed read raises."""
    notes = {}
    for note in host.pages("issues/%d/comments" % number):
        module.sort_status_pointer(note, notes)
    return bool(notes.get(number, [None])[-1])


def judge_delete(tool: str, branches, repo: str, where: str):
    """Refuse the delete of `branches` of `repo` (OWNER/NAME, or "" for the folder `where`) when it closes an open pull
    request, as that branch's head or base, that has no reason line."""
    matched = "delete of branch %s" % ", ".join(branches)
    module = merge_module()
    if module is None:
        _refuse(tool, "", matched)
        return
    try:
        if any(mark in name for name in branches for mark in UNREAD):
            raise ValueError("a branch is a variable, so write the branch in the call")
        if not repo and not where:
            raise ValueError("the repo or folder of the call cannot be told, so write them out")
        host = module.Host(required="protection", cwd=where or None, repo=repo or None)
        slug = (host.named_repo() or "").lower()
        bare = []
        for row in host.pages("pulls", fields={"state": "open"}):
            head_repo = ((row["head"].get("repo") or {}).get("full_name") or "").lower()
            own_head = row["head"]["ref"] in branches and not (slug and head_repo and head_repo != slug)
            if (own_head or row["base"]["ref"] in branches) and not _reasoned(module, host, row["number"]):
                bare.append("#%d" % row["number"])
    except Exception as e:  # as in judge: all unread
        _refuse(tool, "the pull requests of the deleted branch could not be read (%s), and unknown counts as none"
                % guard_core.cap_safe(read_cause(e), 120), matched)
        return
    if bare:
        _refuse(tool, "this delete closes pull request %s, and no comment on it names why" % " and ".join(bare), matched)


def _deleted_branches(args):
    """(remote, branch names) that a push with these arguments deletes. A tag and any other ref is left out."""
    parsed = _push_parse(args)
    delete, remote, plain = parsed[6], parsed[8], parsed[9]
    names, tag = [], False
    for spec in plain:
        name = spec.lstrip("+")
        if name == "tag" and not tag:
            tag = True
            continue
        if tag or not _colon_delete(delete, [name]):
            tag = False
            continue
        name = name.removeprefix(":")
        if name.startswith("refs/") and not name.startswith("refs/heads/"):
            continue
        name = name.removeprefix("refs/heads/").removeprefix("heads/")
        names.append("$" if "{}" in name else name)  # an xargs placeholder is unread, as a variable is
    return remote, [name for name in names if name]


def _holds_pull_requests(url: str) -> bool:
    """True for a github.com remote, or the cloud's git proxy (`http://...@127.0.0.1:<port>/git/<owner>/<name>`)."""
    found = URL_HOST.match(url)
    if not found:
        return False
    host, path = (found.group(1) or found.group(3) or "").lower(), found.group(2) or found.group(4) or ""
    if "." not in host and "github" in host:
        return True  # an ssh host alias, such as `github-work`
    return host in ("github.com", "www.github.com", "ssh.github.com") or (
        host in ("127.0.0.1", "localhost") and path.startswith("/git/"))


def _judge_push(tool: str, args, where: str, overrides, fed: bool):
    """judge_delete() for one push, when it deletes a branch of a remote that reaches the network. `fed` is a push that
    `xargs` runs: it appends words the call does not spell, so the branches of its delete are unread."""
    from guard_write import read_verb  # a later family, read at call time
    from git_reads import origin_slug
    remote, branches = _deleted_branches(args)
    if fed and _push_parse(args)[6]:
        branches = ["$"]
        if not remote:  # the remote is appended too
            judge_delete(tool, branches, "", "")
            return
    # A forced push that may reach the default branch is rule force-push's refusal, which this one must not speak over.
    if not branches or read_verb("push", args) or push_verdict(args, where, overrides) == "ask":
        return
    url = remote
    if not (_is_local_path(remote) or ":" in remote or any(mark in remote for mark in UNREAD)):
        url = _push_config(where, "remote.%s.pushurl" % remote, overrides)
        if url == "":
            url = _push_config(where, "remote.%s.url" % remote, overrides)
        if url == "":
            return  # no such remote: git refuses the push itself
    slug = None
    if url is not None and not any(mark in url for mark in UNREAD):
        if not (_push_url_is_network(url) and _holds_pull_requests(url)):
            return
        slug = origin_slug(url)
    # no slug is an unread remote: judge_delete refuses it, as it gets no repo and no folder
    judge_delete(tool, branches, slug or "", where if slug else "")


def judge(tool: str, selector: str, repo: str, where: str, issue_form: bool, comment=None):
    """Refuse the close of pull request `selector` (a number, or for `gh pr close` a branch or "" for the current one) of
    `repo` (OWNER/NAME, or "" for the folder `where`) unless a reason line exists. `issue_form` is a call that closes an
    issue too, so a real issue passes."""
    matched = "close of pull request %s" % (selector or "of the current branch")
    module = merge_module()
    if module is None:
        _refuse(tool, "", matched)
        return
    if comment is not None and _comment_names_reason(module, comment):
        return
    try:
        if any(mark in selector for mark in UNREAD):
            raise ValueError("the number is a variable, so write the number in the call")
        if not repo and not where:
            raise ValueError("the repo or folder of the call cannot be told, so write them out")
        if issue_form and not selector.isdigit():
            raise ValueError("the number cannot be read from the call")
        host = module.Host(required="protection", cwd=where or None, repo=repo or None)
        number = host.pr_number(selector)
        if issue_form:
            code, out = host.api("issues/%d" % number)
            if code:
                raise ValueError(out)
            row = json.loads(out)
            if row["number"] == number and "pull_request" not in row:
                return  # a real issue
        reasoned = _reasoned(module, host, number)
    except Exception as e:  # a hang, a Stop, a missing gh, malformed JSON: all unread
        _refuse(tool, "the reason could not be read (%s), and unknown counts as none" % guard_core.cap_safe(read_cause(e), 120),
                matched)
        return
    if not reasoned:
        _refuse(tool, "no comment on this pull request names why it closes", matched)


def close_args(args):
    """(selector, repo flag or None, comment or None) of the tokens after `gh pr close` or `gh issue close`, else None for
    help. The last comment flag wins, as gh reads it."""
    selector, repo, comment, index = None, None, None, 0
    while index < len(args):
        arg = args[index]
        taken = _gh_root_repo_flag(args, index)
        if taken:
            repo = gh_root_repo_value(args, index, taken)
            index += taken
            continue
        index += 1
        following = args[index] if index < len(args) else ""
        if arg in ("-h", "--help"):
            return None
        if arg == "--comment":
            comment, index = following, index + 1
        elif arg.startswith("--comment="):
            comment = arg[len("--comment="):]
        elif arg in ("--reason", "--duplicate-of"):
            index += 1
        elif re.match(r"-[A-Za-z]", arg):
            for at, letter in enumerate(arg[1:], 1):
                if letter in "cr":  # the short flags that take a value
                    value = arg[at + 1:].removeprefix("=")
                    if not arg[at + 1:]:
                        value, index = following, index + 1
                    comment = value if letter == "c" else comment
                    break
        elif not arg.startswith("-") and selector is None:
            selector = arg
    return selector or "", repo, comment


def _file_text(name: str, folder: str) -> str:
    """The text of a request or query file a `gh api` call names, or "" when it cannot be read."""
    import guard_cite  # later families, read at call time: the one reader of a message file
    import guard_env
    if not name or name == "-" or guard_env.is_env(name) or not (folder or os.path.isabs(name)):
        return ""
    path = os.path.join(folder, os.path.expanduser(name))
    return (guard_cite._read_message(path) or "") if os.path.isfile(path) else ""


def api_close(args, folder: str):
    """What the tokens after `gh api` close: ("graphql", why), ("rest", owner/name or "", "pulls"|"issues", number,
    -R value), ("ref", owner/name or "", branch, -R value), or None for a call that closes nothing the guard can read."""
    values = []
    parts = gh_api_parts(args, values)
    if parts is None:
        return None
    method, has_fields, route, repo = parts
    method = method or ("POST" if has_fields else "GET")
    fields = [value.partition("=")[::2] + (kind,) for kind, value in values if kind in ("raw", "typed")]
    inputs = [_file_text(value, folder) for kind, value in values if kind == "input"]
    if (route or "").strip("/").endswith("graphql"):
        texts = [_file_text(value[1:], folder) if kind == "typed" and value.startswith("@") else value
                 for _key, value, kind in fields] + inputs
        text = "\n".join(texts)
        closes = GRAPHQL_CLOSE.search(text) or GRAPHQL_UPDATE.search(text) and re.search(r"\bCLOSED\b", text)
        if closes:
            return "graphql", GRAPHQL_WHY
        return ("graphql", GRAPHQL_REF_WHY) if GRAPHQL_REF.search(text) else None
    found = REF_ROUTE.match(route or "")
    if found and method == "DELETE":
        slug, branch = found.groups()
        return "ref", "" if slug == "{owner}/{repo}" else slug, unquote(branch), repo
    found = REST_ROUTE.match(route or "")
    if not found or method != "PATCH":
        return None
    states = [value for key, value, _kind in fields if key == "state"]
    for text in inputs:
        try:
            data = json.loads(text)
        except (ValueError, RecursionError):
            continue
        if isinstance(data, dict):
            states.append(str(data.get("state")))
    if not any(state.lower() == "closed" for state in states):
        return None
    slug, kind, number = found.groups()
    named = "" if slug in (None, "{owner}/{repo}") else slug  # a variable stays in it, so the caller reads it as unknown
    return "rest", named, kind, number, repo


def shell_hit(call):
    """Judge each close of a Bash or PowerShell call. The repo is the URL or route's own, else -R, else the GH_REPO of the
    call's prefix, an earlier `export`, or the hook's environment."""
    stripped = getattr(call, "stripped", None)
    if not stripped:
        return
    pushes = "push" in stripped and bool(PUSH_DELETE_HINT.search(stripped))
    if not pushes and not ("gh" in stripped and any(hint in stripped for hint in CLOSE_HINTS)):
        return
    import ci_wake
    from guard_env import substitution_commands  # a later family, read at call time: what `$( )` and backticks run
    exported = ""
    texts = [*substitution_commands(call.raw, stripped), stripped]
    for text, segment in [(text, segment) for text in texts for segment in split_segments(text)]:
        marked = _gh_mark(segment)[0]
        rest = gh_call_of(marked)
        tokens = segment_tokens(marked) or []
        if rest is None:
            if pushes:
                fed = any(basename(token) == "xargs" for token in tokens)
                for args, folder, overrides in _push_calls(segment, text, call.cwd):
                    _judge_push(call.tool, args, folder, overrides, fed)
            new = ci_wake.exported_repo(tokens)
            exported = exported if new is None else new
            continue
        verb = rest[:2] if rest[:1] != ["api"] else rest[:1]
        if verb not in (["pr", "close"], ["issue", "close"], ["api"]):
            continue
        where = push_target(segment, text, call.cwd)[0]
        set_repo = ci_wake.prefix_repo(tokens, exported) or os.environ.get("GH_REPO", "")
        if verb == ["api"]:
            found = api_close(rest[1:], where)
            if found and found[0] == "graphql":
                _refuse(call.tool, found[1], "a GraphQL close or ref delete")
            elif found and found[0] == "ref":
                _kind, named, branch, flag = found
                other = flag or set_repo
                repo = named or _repo_name(other)
                if (named and any(mark in named for mark in UNREAD)) or (not named and other and not repo):
                    judge_delete(call.tool, [branch], "", "")
                else:
                    judge_delete(call.tool, [branch], repo, where)
            elif found:
                _kind, named, form, number, flag = found
                _judge_named(call.tool, number, named, flag or set_repo, where, form == "issues")
            continue
        found = close_args(rest[2:])
        if found is None:
            continue
        selector, flag, comment = found
        url = URL_SELECTOR.search(selector)
        named = url.group(1) if url else ""
        selector = url.group(2) if url else selector.removeprefix("#")
        _judge_named(call.tool, selector, named, flag or set_repo, where, verb == ["issue", "close"], comment)


def _judge_named(tool: str, selector: str, named: str, other: str, where: str, issue_form: bool, comment=None):
    """judge() with the repo settled: `named` is the URL's or route's own, `other` the -R or GH_REPO text. A repo that is
    given and cannot be read is unknown, never the folder's own."""
    repo = named or _repo_name(other)
    if (named and any(mark in named for mark in UNREAD)) or (not named and other and not repo):
        repo, where = "", ""
    judge(tool, selector, repo, where, issue_form, comment)


def hit(call):
    """Judge the connector's two close calls."""
    tool_input = call.tool_input if isinstance(call.tool_input, dict) else {}
    if str(tool_input.get("state", "")).lower() != "closed":
        return
    if call.tool == PR_TOOL:
        key, issue_form = "pullNumber", False
    elif call.tool == ISSUE_TOOL and tool_input.get("method") == "update":
        key, issue_form = "issue_number", True
    else:
        return
    number, owner, name = str(tool_input.get(key, "")), str(tool_input.get("owner", "")), str(tool_input.get("repo", ""))
    repo = _repo_name("%s/%s" % (owner, name))
    number = number.removesuffix(".0")
    if not (repo and number.isdigit()):
        _refuse(call.tool, "the call names no pull request the guard can read", "a connector close")
        return
    judge(call.tool, number, repo, call.cwd, issue_form)


# INSTALL_ID = "uninstalled"
