"""The guard's rule 9 family: the agent model floor, the lane-start field rules, and the agent-call script reader.

guard.py is the only entry point, and it calls these checks in its fixed order. The family holds the spawn and
session tool names, the agent MCP allow-list reader, the Haiku floor and the owner's model hold, the lane effort,
repo-tag, start-settings and title checks, and the reader that finds agent() calls in a Workflow script.
Other files reach these names through `guard`. The rule index stays in guard.py's header.
"""
# INSTALL_ID = "uninstalled"

import json
import os
import re

import git_reads
import guard_core
from guard_core import HOOKS_HOME as _HERE
from guard_mask_script import mask_script
from shared_names import (
    CREATE_SESSION_TOOL, LANE_EFFORT, LANE_SOURCE_HOST, LANE_TITLE_EXAMPLE_OPENING, LANE_TITLE_FORM, LANE_TITLE_OPENING, REPO_TAG,
    grant_line_holds_words, is_lane_create_session, lane_source_repo, lane_tags, repo_tag_names,
)


SPAWN_TOOLS = ("Agent", "Task")
# The desktop start. No PreToolUse matcher in settings.json lists it: any hook on it makes the desktop app show the
# "Allow Claude to start the session?" card on every start, even in Bypass (anthropics/claude-code#103832; decision
# start-session-not-pretooluse). hooks/start_session_audit.py judges it after the call with unread_handoff only. The
# judge() branches below that name it run only if a matcher is added again, and the guard's cases call them directly.
SESSION_TOOL = "mcp__ccd_session__start_session"
AGENT_NO_REMOTE_REASON = (
    "An agent never starts, messages, tags, interrupts or archives sessions, and never sets scheduled tasks, "
    "watches, pull request subscriptions, repos, computer folders or the owner's trust card. The session that spawned this agent does "
    "that. Finish your own work and put the request in your report so that session can act on it. "
    "(decision lanes-start-as-agents, an agent is not a lane)"
)
AGENT_NO_MCP_REASON = (
    "An agent cannot answer a permission prompt, and the permission allow list does not cover this MCP tool, so the "
    "call would wait with no one to answer it. An agent may call only the MCP tools on that allow list. Do the work "
    "with the shell and file tools, and put what you needed in your report. The session that spawned you then reads "
    "the source the refused call would have read, with its own tools, writes what you need to a file, and passes that "
    "file's path in the brief of the next agent it sends. "
    "(decision agent-no-remote-tools, an agent calls no session or MCP tool the allow list leaves out)"
)


def mcp_allow_entries():
    """The MCP entries of `permissions.allow` in settings.json: the install root's copy first, then the config folder's.
    An unreadable file gives (), so nothing is covered and an agent's call is refused. Cost: one file read per agent MCP call."""
    from shared_names import install_root
    for folder in (install_root(_HERE), guard_core.config_dir()):
        try:
            with open(os.path.join(folder, "settings.json"), encoding="utf-8-sig") as handle:
                entries = json.load(handle)["permissions"]["allow"]
        except Exception:
            continue
        return tuple(item for item in entries if isinstance(item, str) and item.startswith("mcp__") and "(" not in item)
    return ()


def mcp_allow_covers(tool: str, entries) -> bool:
    """True when an allow entry covers the MCP tool: the tool's own name, its server's name, or a glob that ends in `*`."""
    return any(tool == item or tool.startswith(item + "__") or (item.endswith("*") and tool.startswith(item[:-1]))
               for item in entries)


# Rule agent-browser-file-open: the one home of the built-in browser's names, in full because settings.json's guard matcher
# lists each name whole (lint/test_settings_matcher.py). The first three are the desktop app's own, the last three the cloud
# session's computer link. A browser_batch item names its tool short or in full.
BROWSER_URL_TOOLS = (
    "mcp__Claude_Browser__navigate", "mcp__Claude_Browser__preview_start",
    "mcp__remote-devices__Claude_Browser__navigate", "mcp__remote-devices__Claude_Browser__preview_start",
)
BROWSER_BATCH_TOOLS = ("mcp__Claude_Browser__browser_batch", "mcp__remote-devices__Claude_Browser__browser_batch")
BROWSER_URL_SHORT_NAMES = ("navigate", "preview_start")
BROWSER_BATCH_ITEM_NAMES = BROWSER_URL_SHORT_NAMES + BROWSER_URL_TOOLS
BROWSER_FILE_OPEN_REASON = (
    "The desktop app asks the person before it opens some local files, and that card has no timeout. An agent has "
    "no one to answer it, so the call would wait for hours. To see a local HTML file, run `shoot --file <path>` "
    "and read the PNG it writes. A page served on a localhost or https address needs no such card. "
    "(decision browser-prompts-are-the-apps, the app's file-open card cannot be disabled)"
)


def _is_file_url(url) -> bool:
    return isinstance(url, str) and url.lstrip().lower().startswith("file:")


def _browser_file_url(tool: str, tool_input) -> str:
    """The `file:` URL (cut to 120 characters for the log) that this browser call opens, else ''. A navigate or
    preview_start names it in `url`. A browser_batch holds `actions`, each judged by its input `url` when its name
    is navigate or preview_start."""
    if not isinstance(tool_input, dict):
        return ""
    if tool in BROWSER_URL_TOOLS:
        url = tool_input.get("url")
        return url[:120] if _is_file_url(url) else ""
    if tool in BROWSER_BATCH_TOOLS:
        actions = tool_input.get("actions")
        for item in actions if isinstance(actions, list) else []:
            if not isinstance(item, dict) or item.get("name") not in BROWSER_BATCH_ITEM_NAMES:
                continue
            item_input = item.get("input")
            url = item_input.get("url") if isinstance(item_input, dict) else None
            if _is_file_url(url):
                return url[:120]
    return ""


def early_hit(call):
    """Rule agent-browser-file-open: refuse an agent's call that opens a `file:` URL in the built-in browser. The app's
    card for it has no timeout and no one answers it for an agent. The main session passes: a person sees its card.
    guard.py runs this ahead of agent-no-mcp-tools, so an agent's file: open on a cloud-linked name gets this remedy;
    a `hit` would run after it. An override lifts it."""
    if not call.payload.get("agent_id"):
        return
    file_url = _browser_file_url(call.tool, call.tool_input)
    if file_url:
        guard_core.refuse(call.tool, "deny", "agent-browser-file-open", BROWSER_FILE_OPEN_REASON, file_url)


LANE_EFFORT_REASON = (
    "A lane starts with the effort field set to `%s` and the whole brief as its prompt. The prompt's "
    "first non-blank line is `Grant: <the grant>, <time>`, the owner's grant that starts this lane. Set the "
    "effort field, and put the Grant line first in the prompt (decision agent-model-cap)." % LANE_EFFORT
)
# A template: %s is the tag the call must carry, `cs-repo:` plus the checkout's repo, or `cs-repo:<owner>/<name>`
# when no repo reads. A start with no tags is judged by its source_url instead (lane_repo_tag_hit).
LANE_REPO_TAG_REASON = (
    "A lane carries the full `cs-repo` tag of the checkout that starts it. Add `%s` to the lane's "  # glossary-ok: session-tiers is the decision's file name, and Tier tags its heading
    "tags. A roll-out lane carries this repo's tag beside its target's (decision session-tiers, Tier tags). "
    "A lane start with no tags carries that repo in its `source_url` instead: `" + LANE_SOURCE_HOST + "<owner>/<name>` of the checkout that starts it."
)
# A lane start names the model and the repo it works in. The reason names both fields and says why.
LANE_START_SETTINGS_REASON = (
    "A lane's start names `model` and `source_url`. With no repo a lane has nothing to work in; with no "
    "model it starts on the coordinator's model, not the model its row in decision agent-model-cap names. Pass "
    "`model` (the model that row names) and `source_url` (the repo) on create_session."
)
# A template: %s is the title form, LANE_TITLE_FORM, so the remedy and the check read one string.
LANE_TITLE_REASON = (
    "A lane's title opens with `%s`, where the slug is the lane's branch slug, then the task: for example "
    "`%s fix the thing`. The slug is lower-case letters and digits joined by single hyphens, so a branch with an "
    "underscore or a capital needs those changed in the title. The owner's session list shows that title, so it "
    "tells him which branch a lane runs. Set `title` on create_session (decision agent-model-cap, The lane title)."
    % (LANE_TITLE_FORM, LANE_TITLE_EXAMPLE_OPENING)
)
# A repo tag with no origin to compare to: the full form, one owner and one name.
FULL_REPO_TAG = re.compile(r"[^/\s]+/[^/\s]+")
# The one list of roles that may run Haiku. lint/check_agent_models.py reads it from here.
HAIKU_ROLES = ("Explore", "claude-code-guide", "test-author", "reviewer", "record-writer")
MODEL_FLOOR_REASON = (
    "Sonnet is the floor for this role. Start the agent or session with model sonnet, "
    "or name no model and let the default apply."
)
# A lane start may not drop the model (rule lane-start-settings), so its remedy names both required inputs.
LANE_MODEL_FLOOR_REASON = (
    "Sonnet is the floor for a lane. Start the lane with model sonnet and the source_url of its repo. "
    "(decision agent-model-cap, the lane start)"
)
AGENT_CALL = re.compile(r"\bagent\s*\(")
SCRIPT_PAIR = re.compile(r"(?:(\w+)|\x00(\d+)\x00)\s*:\s*\x00(\d+)\x00")


def script_opts(text: str, start: int):
    """Yield the string-valued keys of each object literal that is a direct argument of the call
    whose arguments open at `start`."""
    depth, top, i = 1, [], start
    while i < len(text) and depth:
        ch = text[i]
        if ch in "([{":
            if ch == "{" and depth == 1:
                top.append([i + 1, ""])
            depth += 1
        elif ch in ")]}":
            depth -= 1
            if ch == "}" and depth == 1 and top and top[-1][1] == "":
                top[-1][1] = text[top[-1][0]:i]
        i += 1
    for _, body in top:
        flat, level = [], 0
        for ch in body:
            level += ch in "([{"
            flat.append(ch if level == 0 else " ")
            level -= ch in ")]}"
        yield "".join(flat)


SCRIPT_KEY = re.compile(r"(?:(\w+)|\x00(\d+)\x00)\s*:(.*)\Z", re.DOTALL)
SCRIPT_TOKEN = re.compile(r"\s*\x00(\d+)\x00\s*\Z")
SCRIPT_FIRST_ARG = re.compile(r"\s*\x00(\d+)\x00")
SCRIPT_ARG_END = re.compile(r"\s*[,)]")
SCRIPT_ESCAPE = re.compile(r"\\(.)", re.DOTALL)
SCRIPT_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "v": "\v", "f": "\f", "b": "\b", "0": "\0", "\n": ""}


def script_group_end(text: str, i: int) -> int:
    """The index after the balanced "(...)" group that opens at i, or -1."""
    if i < 0 or not text.startswith("(", i):
        return -1
    depth = 0
    for j in range(i, len(text)):
        depth += {"(": 1, ")": -1}.get(text[j], 0)
        if depth == 0:
            return j + 1
    return -1


SCRIPT_IDENT = re.compile(r"[A-Za-z_$][\w$]*\Z")
SCRIPT_BOUND = "bound:%s=%s"  # an `unseen` entry: the key's value is the bare name (a shorthand key or `key: name`); script_loop_roles reads the name
SCRIPT_LOOP = r"\bfor\s*\(\s*(?:const|let|var)\s+%s\s+of\s*\[((?:\s*\x00\d+\x00\s*,?)*)\s*\]\s*\)"
# The same literal list read through a callback: `[...].map((NAME) => ...)`, `.forEach(NAME => ...)`, `.flatMap(async function (NAME) ...)`.
SCRIPT_LOOP_CALL = r"\[((?:\s*\x00\d+\x00\s*,?)*)\s*\]\s*\.\s*(?:map|forEach|flatMap)\s*\(\s*(?:async\b\s*)?(?:function\b\s*\w*\s*)?\(?\s*%s\s*[,)=]"


def script_loop_hits(script: str, name: str):
    """[(role, line)] of the string literals that a `for (const NAME of ['a', 'b'])` loop, or a `['a', 'b'].map((NAME) => ...)` or `.forEach`
    call, of the script binds to NAME, each with the 1-based script line its loop starts on; None when no such loop holds only plain string
    literals (a variable list, a template or a spread is no literal). With two such loops that bind NAME, None: a call cannot be
    paired with its own loop from the text, so the hits of both would judge each call by the other's roles."""
    text, strings = mask_script(script)
    found = []
    loops = sorted(list(re.finditer(SCRIPT_LOOP % re.escape(name), text)) + list(re.finditer(SCRIPT_LOOP_CALL % re.escape(name), text)),
                   key=lambda hit: hit.start())
    if len(loops) > 1:
        return None
    for loop in loops:
        items = re.findall(r"\x00(\d+)\x00", loop.group(1))
        if not items or not all(isinstance(strings[int(k)], str) for k in items):
            return None
        before = text[:loop.start()]  # a masked string holds its own newlines, which the masked text lost
        inside = sum(strings[int(k)].count("\n") if isinstance(strings[int(k)], str) else script[strings[int(k)][0]:strings[int(k)][1]].count("\n")
                     for k in re.findall(r"\x00(\d+)\x00", before))
        found += [(strings[int(k)], 1 + before.count("\n") + inside) for k in items]
    return found or None


def script_loop_roles(script: str, name: str):
    """The roles of script_loop_hits, or None."""
    hits = script_loop_hits(script, name)
    return [role for role, _ in hits] if hits else None


def script_agent_calls(script: str):
    """Yield (prompt, bodies) for each agent() call in a Workflow script. `prompt` is the first argument when
    it is one string literal, or the `prompt` key of a first-argument options object; else None. A template's
    `${...}` reads as a \\x00, so only its static text can hold a marker. Escapes are decoded, so a `\\n`
    starts a line. `bodies` holds (keys, unseen, literals) per options object: `keys` maps each key to its
    string-literal value; `unseen` names each key whose value is not one plain string literal, plus "..." for
    a spread, shorthand, computed key or method; `literals` maps each key whose value is one string or
    template literal to its masked entry. A key whose value is a bare name (a shorthand key or `key: name`) also adds
    SCRIPT_BOUND % (key, name) to `unseen`, which script_loop_roles reads; every other reader tests `unseen` for a named key or "..." only."""
    text, strings = mask_script(script)

    def read(k):
        v = strings[int(k)]
        return v if isinstance(v, str) else script[v[0]:v[1]]

    def plain(v):
        v = v if isinstance(v, str) else v[2]
        return SCRIPT_ESCAPE.sub(lambda m: SCRIPT_ESCAPES.get(m.group(1), m.group(1)), v)

    for call in AGENT_CALL.finditer(text):
        bodies = []
        for body in script_opts(text, call.end()):
            keys, unseen, literals = {}, set(), {}
            for name, quoted, value in SCRIPT_PAIR.findall(body):
                keys[name or read(quoted)] = read(value)
            for part in filter(None, (p.strip() for p in body.split(","))):
                pair = SCRIPT_KEY.match(part)
                token = pair and SCRIPT_TOKEN.match(pair.group(3))
                if not pair:
                    unseen.add("...")
                    if SCRIPT_IDENT.match(part):
                        unseen.add(SCRIPT_BOUND % (part, part))
                    continue
                key = pair.group(1) or read(pair.group(2))
                if token:
                    literals[key] = strings[int(token.group(1))]
                if not token or not isinstance(strings[int(token.group(1))], str):
                    unseen.add(key)
                    if SCRIPT_IDENT.match(pair.group(3).strip()):
                        unseen.add(SCRIPT_BOUND % (key, pair.group(3).strip()))
            bodies.append((keys, unseen, literals))
        first, prompt = SCRIPT_FIRST_ARG.match(text, call.end()), None
        if first:
            entry, end = strings[int(first.group(1))], first.end()
            # mask_script leaves each `${...}` of a template as one "(code)" group after its token
            for _ in range(0 if isinstance(entry, str) else entry[2].count("\x00")):
                end = script_group_end(text, end)
            if end >= 0 and SCRIPT_ARG_END.match(text, end):
                prompt = plain(entry)
        elif text[call.end():].lstrip().startswith("{") and bodies:
            _, unseen, literals = bodies[0]
            if "prompt" in literals and "..." not in unseen:
                prompt = plain(literals["prompt"])
        yield prompt, bodies


FLOOR_WORD = "haiku"  # the model word below the floor: below_the_floor and owner_names_model both read it


def below_the_floor(model) -> bool:
    return FLOOR_WORD in str(model).lower()


def floor_spawn(tool: str, tool_input) -> tuple:
    """(model, role) of the first spawn or start a call makes below the floor, or ("", ""). Listed roles may run Haiku. `role`
    is the role the spawn names (the agent type), "" for a session start or a spawn that names none."""
    if tool in SPAWN_TOOLS:
        model = tool_input.get("model")
        if below_the_floor(model) and tool_input.get("subagent_type") not in HAIKU_ROLES:
            return str(model), str(tool_input.get("subagent_type") or "")
    elif tool in (SESSION_TOOL, CREATE_SESSION_TOOL):
        if below_the_floor(tool_input.get("model")):
            return str(tool_input.get("model")), ""
    elif tool == "Workflow" and isinstance(tool_input.get("script"), str):
        for _, bodies in script_agent_calls(tool_input["script"]):
            for keys, _, _ in bodies:
                if below_the_floor(keys.get("model")) and keys.get("agentType") not in HAIKU_ROLES:
                    return keys["model"], str(keys.get("agentType") or "")
    return "", ""


def floor_hit(tool: str, tool_input) -> str:
    """The model a call names below the floor, or "". Listed roles may run Haiku."""
    return floor_spawn(tool, tool_input)[0]


def floor_call(tool: str, tool_input) -> tuple:
    """(model, role) the floor judges for a call. The model comes from floor_hit, the one seam that names a call's floor
    model, so a patch on it reaches every judge; the role is read only once a model fires."""
    model = floor_hit(tool, tool_input)
    return (model, floor_spawn(tool, tool_input)[1]) if model else ("", "")


# The owner's own word for a model (ruling: "if i say haiku it should work, there shouldnt be any
# guards on a FLOOR"). A spawn the floor would refuse passes when the owner's last typed turn names that model. The word
# lifts the floor only: the Opus ceiling (agent-model-cap) never reads it (consultant pick, same time). It covers a lane
# start too (lane_start_hits). A started session cannot read the word, so start_check.py flags no Haiku start. The audit
# (start_session_audit.py) can read it through transcript_path, yet flags none either: it stops a start only for an unread handoff.
def held_model(payload):
    """The session's live model hold (override.model_override: model, role, at, until, end, said), or None. It is read from
    the payload's session_id and transcript_path, on demand: one open of the session's pass file, and for a hold that ends
    at the report, the replies since it. A read that raises is no hold, so the floor and the role row refuse as they do with
    no word of his: the stricter side."""
    try:
        import override
        return override.model_override(payload.get("session_id"), payload.get("transcript_path"))
    except Exception:
        return None


def lane_effort_hit(tool: str, tool_input) -> str:
    """What breaks the lane start of a create_session call that is a lane start (is_lane_create_session: it tags a lane,
    or its prompt's first non-blank line after the Grant line is the Lane brief line), or "": the effort field when it
    is not exactly LANE_EFFORT, else the prompt's first non-blank line when it is not a Grant line
    (LANE_GRANT_MARKER, then the owner's words: grant_line_holds_words). A lane tag is any tag that, stripped and casefolded, is
    LANE_TAG; `tags` may be one string. A call that is no lane start is not judged. A missing prompt has no
    Grant line."""
    if not is_lane_create_session(tool, tool_input):
        return ""
    effort = tool_input.get("effort")
    if effort != LANE_EFFORT:
        return "effort: " + str(effort if effort else "(none)")
    prompt = tool_input.get("prompt")
    first = next((ln.strip() for ln in prompt.splitlines() if ln.strip()), "") if isinstance(prompt, str) else ""
    if grant_line_holds_words(first):
        return ""
    return "prompt: " + (first[:80] or "(none)")


def lane_repo_tag_hit(tool: str, tool_input, cwd: str):
    """(tags, repo) of a lane `create_session` call that carries no repo tag for the calling checkout's GitHub repo, or
    ("", None). The repo is git_reads.github_repo of cwd, the one reading the roadmap build shares: the extras' "github"
    key first, then the origin's path. A lane start is judged as in lane_effort_hit. With no readable repo, any full
    `cs-repo:<owner>/<name>` tag passes. A start with no tags (a brief-line start) is judged by the repo its source_url
    names (lane_source_repo) the same way, and a start with tags is judged by its tags alone, whatever its source_url
    says. One read of the repo feeds both the verdict and the deny reason."""
    if not is_lane_create_session(tool, tool_input):
        return "", None
    tags = lane_tags(tool_input)
    repo = git_reads.github_repo(cwd) if isinstance(cwd, str) and cwd and os.path.isdir(cwd) else None
    if not tags:
        named = lane_source_repo(tool_input)
        if named and (repo_tag_names(REPO_TAG + named, repo) if repo else FULL_REPO_TAG.fullmatch(named)):
            return "", None
        url = tool_input.get("source_url")
        return "source_url: " + ((url.strip()[:80] if isinstance(url, str) else "") or "(none)"), repo
    # A tag is read as the roadmap reads it (repo_tag_names): exact prefix, no strip, owner/name without case.
    for tag in tags:
        if repo and repo_tag_names(tag, repo):
            return "", None
        if not repo and isinstance(tag, str) and tag.startswith(REPO_TAG) and FULL_REPO_TAG.fullmatch(tag[len(REPO_TAG):]):
            return "", None
    return ", ".join(str(t) for t in tags), repo


def lane_start_settings_hit(tool: str, tool_input) -> str:
    """The settings a lane `create_session` call leaves out, as "model", "source_url" or "model, source_url", or "".
    A lane start is judged as in lane_effort_hit. A value counts as missing when it is not text or is empty once
    stripped. A call that is no lane start is not judged."""
    if not is_lane_create_session(tool, tool_input):
        return ""
    missing = [k for k in ("model", "source_url")
               if not (isinstance(tool_input.get(k), str) and tool_input[k].strip())]
    return ", ".join(missing)


def lane_title_hit(tool: str, tool_input) -> str:
    """The title of a lane `create_session` call that does not open with LANE_TITLE_FORM, as "(none)" when it is not
    text or is empty, else its first 80 characters; "" when it opens right. The opening is read by
    LANE_TITLE_OPENING, after leading blanks. A lane start is judged as in lane_effort_hit; a call that is no lane start, and
    start_session (which has no tags), is not judged."""
    if not is_lane_create_session(tool, tool_input):
        return ""
    title = tool_input.get("title")
    text = title.strip() if isinstance(title, str) else ""
    if LANE_TITLE_OPENING.match(text):
        return ""
    return text[:80] or "(none)"
