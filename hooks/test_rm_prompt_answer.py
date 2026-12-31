#!/usr/bin/env python3
"""Cases for hooks/rm_prompt_answer.py, a PermissionRequest hook on every tool. Standard library only.

Run it from the repository root:

    python3 hooks/test_rm_prompt_answer.py

Contract, from decision rm-on-a-variable-needs-a-guard (rm on a variable path needs a `:?` guard).
The hook answers allow ONLY when all of these hold:
- the hook input has `permission_mode` == "bypassPermissions";
- each `rm` target is a `${NAME:?}` expansion followed only by plain folder names (`/a/b`): no
  `..`, no glob, no braces, no `~`, no `$HOME`, no `$PWD`, no command substitution, no second
  expansion;
- each such variable is assigned in the same command, and no value assigned to it is a critical
  path: `/`, the home folder, the cwd, or a parent of the cwd (the existing reading is
  `_rm_target_bad` in hooks/guard.py). The value is judged, not the joined path.
Every other Bash request gets no output and exit 0, so the owner is still asked, except in auto mode.

In auto mode the owner sees no prompt (decision auto-mode-owner-acts): each request that no other rule answers gets deny with
AUTO_NO_PROMPT_REASON, also when a guard module will not import. A tool of QUESTION_TOOLS gets no output, since its prompt is
the question itself.

An MCP tool (`tool_name` starting `mcp__`) is judged apart from Bash. An agent's call (a truthy
`agent_id`) gets deny with AGENT_NO_MCP_REASON from hooks/guard_rule9.py, whatever the server, with no
allow-list read: a prompt only appears when no allow entry covers the call (decision
agent-no-remote-tools). A main session's call, an `agent_type` with no `agent_id`, an empty `agent_id`,
or an active timed override for agent-no-mcp-tools gets no output, so the normal prompt shows. Only a
timed override reaches an agent's call. The clock is LOCAL_TIME_NOW, so the override cases never read
the real date.

A guard module that will not import ends the hook with exit 1 and no output, because the hook's imports sit outside
its try. The cases with `block` make one module unimportable (a meta-path finder in BLOCK_BOOT, run by run()) and check
the settled reading (decision guard-hooks-fail-closed): an agent's MCP call is denied with the hook's own fallback message;
a main session's call and a Bash prompt get no output and exit 0.

Interface (Claude Code hooks reference, https://code.claude.com/docs/en/hooks):
- Input: one JSON object on stdin. Common fields include `session_id`, `transcript_path`, `cwd`,
  `permission_mode` ("default", "plan", "acceptEdits", "auto", "dontAsk", "bypassPermissions"),
  `hook_event_name` "PermissionRequest", `tool_name`, and `tool_input` (`tool_input.command` for
  Bash). The docs name the mode field `permission_mode`.
- Allow: stdout is one JSON object
  `{"hookSpecificOutput": {"hookEventName": "PermissionRequest",
  "decision": {"behavior": "allow"}}}`, exit 0. No `updatedInput`: the hook never rewrites the command.
- No decision: the docs show no example. This file pins stdout empty and exit 0.
- Bad JSON on stdin: no output, exit 0.

Whole-command rule (a stated reading, not in the decision): the hook
answers allow only when every simple command in the input is an `rm` command or a simple
assignment. Anything else, such as `curl`, `echo`, a pipe, or a `for` loop, gets no output.
An `rm` target variable with no assignment in the command is unverifiable and gets no output.

Override the module under test with the env var RM_PROMPT_ANSWER_UNDER_TEST.
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lint"))

import _test_temp  # noqa: E402  the run folder and its config folder (lint/_test_temp.py)
import case_runner_test  # noqa: E402  the one zero-case check for a hand runner (hooks/case_runner_test.py)
from guard_rule9 import AGENT_NO_MCP_REASON  # noqa: E402  the refusal text an agent's MCP call gets (hooks/guard_rule9.py)
from shared_names import REMOTE_SERVER  # noqa: E402  the remote server's name prefix (hooks/shared_names.py)

HOOK = os.environ.get("RM_PROMPT_ANSWER_UNDER_TEST") or os.path.join(HERE, "rm_prompt_answer.py")
# Runs the hook with the module names in argv[2:] refused at import. A meta-path finder, not sys.modules: guard.py retries a
# failed family load and pops those names, so a None entry would let the real module load on the retry. The finder counts
# its refusals and writes BLOCK-HELD n (or BLOCK-LOST when nothing tried to import), so a case can tell the block held.
BLOCK_BOOT = "\n".join([
    "import importlib.abc, runpy, sys",
    "NAMES = set(sys.argv[2:])",
    "class Block(importlib.abc.MetaPathFinder):",
    "    hits = 0",
    "    def find_spec(self, name, path=None, target=None):",
    "        if name in NAMES:",
    "            Block.hits += 1",
    "            raise ImportError('blocked by the test: ' + name)",
    "        return None",
    "sys.meta_path.insert(0, Block())",
    "sys.argv = sys.argv[1:2]",
    "try:",
    "    runpy.run_path(sys.argv[0], run_name='__main__')",
    "finally:",
    "    sys.stderr.write(('BLOCK-HELD %d\\n' % Block.hits) if Block.hits else 'BLOCK-LOST\\n')",
])

CWD = "/tmp/rm-prompt-test"
HOME = "/home/rm-test-home"  # the hook runs with HOME and USERPROFILE set to this
BYPASS = "bypassPermissions"
SESSION = "abc123"  # the session every payload names, and the session an override is typed in
OTHER_SESSION = "def456"  # a session whose override must not lift this session's call
AGENT_ID = "a0f1e2d3c4b5a6978"  # an agent's id, in the shape the guard accepts (hooks/guard.py AGENT_ID)
GENERAL = "general-purpose"
SYNTH_NOW = "2026-12-03T18:00:00+00:00"  # LOCAL_TIME_NOW: the hook's clock, so no case reads the real date
# The caller's variables the hook reads for a session's identity. A run strips them, so the caller's own session never decides a case.
CALLER_VARS = ("CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_REMOTE", "CLAUDE_CODE_REMOTE_SESSION_ID")
RUN = None  # this run's folder, made by main() (lint/_test_temp.py): every config folder lives under it

CASES = []


def payload(command=None, tool="Bash", raw=None, mode=BYPASS):
    """One PermissionRequest payload, shaped as the docs: session_id, transcript_path, cwd,
    permission_mode, hook_event_name, tool_name, tool_input. `raw` replaces the whole stdin text.
    `mode` None leaves permission_mode out."""
    if raw is not None:
        return raw
    body = {
        "session_id": SESSION,
        "transcript_path": "/tmp/rm-prompt-test/transcript.jsonl",
        "cwd": CWD,
        "hook_event_name": "PermissionRequest",
        "tool_name": tool,
        "tool_input": {"command": command, "description": "test"} if tool == "Bash"
        else {"file_path": "/tmp/x"},
    }
    if mode is not None:
        body["permission_mode"] = mode
    return json.dumps(body)


def allow(name, command, mode=BYPASS, real_home=False):
    CASES.append({"name": name, "kind": "allow", "stdin": payload(command, mode=mode),
                  "real_home": real_home, "grants": ()})


def silent(name, command=None, tool="Bash", raw=None, mode=BYPASS, real_home=False, grants=()):
    """`grants` is a tuple of (session, minutes): each types `override 15m` at SYNTH_NOW + minutes, before the run."""
    CASES.append({"name": name, "kind": "silent", "stdin": payload(command, tool, raw, mode),
                  "real_home": real_home, "grants": grants})


def mcp_payload(tool, tool_input=None, agent_id=AGENT_ID, agent_type=GENERAL, session=SESSION, mode="default"):
    """One PermissionRequest payload for a tool (an MCP tool, or Bash for an agent's prompt), with the agent fields the docs name
    when an agent asks. A None id or type leaves that key out. The mode is `default` unless a case names one."""
    body = {
        "session_id": session,
        "transcript_path": "/tmp/rm-prompt-test/transcript.jsonl",
        "cwd": CWD,
        "hook_event_name": "PermissionRequest",
        "permission_mode": mode,
        "tool_name": tool,
        "tool_input": {} if tool_input is None else tool_input,
    }
    if agent_id is not None:
        body["agent_id"] = agent_id
    if agent_type is not None:
        body["agent_type"] = agent_type
    return json.dumps(body)


def refuse(name, tool, tool_input=None, agent_id=AGENT_ID, agent_type=GENERAL, grants=()):
    """An agent's MCP call: the hook prints the deny with AGENT_NO_MCP_REASON and nothing else, exit 0."""
    CASES.append({"name": name, "kind": "deny", "stdin": mcp_payload(tool, tool_input, agent_id, agent_type),
                  "real_home": False, "grants": grants})


# ALLOW: bypass mode, each target is a guarded variable plus plain folders, each value is bound
# in the command and is not a critical path, the whole command is assignments and rm.
allow("rm-prompt: bypass, a bound guarded variable plus a folder is allowed",
      'S=/tmp/x; rm -rf "${S:?}"/build')
allow("rm-prompt: bypass, the folder inside the quotes is allowed",
      'S=/tmp/x; rm -rf "${S:?}/build"')
allow("rm-prompt: bypass, a deeper plain path is allowed", 'S=/tmp/x; rm -rf "${S:?}"/a/b/c')
allow("rm-prompt: bypass, the bare guarded variable alone is allowed", 'S=/tmp/x; rm -rf "${S:?}"')
allow("rm-prompt: bypass, rm -r -f and rm -fr are allowed",
      'S=/tmp/x; rm -r -f "${S:?}"/a; rm -fr "${S:?}"/b')
allow("rm-prompt: bypass, two targets with two bound variables are allowed",
      'S=/tmp/x; T=/tmp/y; rm -rf "${S:?}"/a "${T:?}"/b')
allow("rm-prompt: bypass, a folder under the home folder is allowed",
      'S=%s/proj; rm -rf "${S:?}"/build' % HOME)
# Scanner controls: a hash and a lone quote inside a quoted value or target are path text, and
# two guarded rm commands on separate lines are both rm.
allow("rm-prompt: bypass, a hash inside a quoted value is path text",
      'S="/tmp/#x"; rm -rf "${S:?}"/y')
allow("rm-prompt: bypass, a hash inside a quoted target is path text",
      'S=/tmp/x; rm -rf "${S:?}/#x"')
allow("rm-prompt: bypass, a lone quote inside a quoted target is path text",
      "S=/tmp/x; rm -rf \"${S:?}/it's\"")
allow("rm-prompt: bypass, two guarded rm commands on two lines are allowed",
      'S=/tmp/x\nrm -rf "${S:?}/x"\nrm -rf "${S:?}/y"')

# PASS THROUGH, mode: the same good form is not answered outside bypass mode.
GOOD = 'S=/tmp/x; rm -rf "${S:?}"/build'
for _mode in ("default", "plan", "acceptEdits", "dontAsk", "", "bogus", None):
    silent("rm-prompt: good form in mode %r gets no answer" % (_mode,), GOOD, mode=_mode)
silent("rm-prompt: a non-string permission_mode gets no answer", GOOD, mode=["bypassPermissions"])
silent("rm-prompt: a non-Bash tool in bypass mode gets no answer", tool="Edit")
silent("rm-prompt: a command with no rm gets no answer", "ls -la")
silent("rm-prompt: bad JSON on stdin gets no answer", raw="{not json")
silent("rm-prompt: an empty stdin gets no answer", raw="")

# PASS THROUGH, the four inputs the first build allowed in every mode (bypass mode here).
silent("rm-prompt: bypass, rm of /Users/<name> is not allowed", "rm -rf /Users/alice")
silent("rm-prompt: bypass, rm of /home/<name> is not allowed", "rm -rf /home/alice")
silent("rm-prompt: bypass, rm of * is not allowed", "rm -rf *")
silent("rm-prompt: bypass, rm of {~,x} is not allowed", "rm -rf {~,x}")
silent("rm-prompt: bypass, a guarded variable plus /../.. is not allowed",
       'S=/tmp/x; rm -rf "${S:?}"/../..')
silent("rm-prompt: bypass, an unbound guarded variable plus /../.. is not allowed",
       'rm -rf "${S:?}"/../..')
silent("rm-prompt: bypass, the root stays a prompt", "rm -rf /")
silent("rm-prompt: bypass, the home folder stays a prompt", "rm -rf ~/x")
silent("rm-prompt: bypass, a system folder stays a prompt", "rm -rf /usr")

# PASS THROUGH, the value of the variable is a critical path (or not a known literal).
silent("rm-prompt: bypass, S=/ is not allowed", 'S=/; rm -rf "${S:?}"/x')
silent("rm-prompt: bypass, a quoted S=/ is not allowed", 'S="/"; rm -rf "${S:?}"/x')
silent("rm-prompt: bypass, S=$HOME is not allowed", 'S=$HOME; rm -rf "${S:?}"')
silent("rm-prompt: bypass, S=${HOME} is not allowed", 'S="${HOME}"; rm -rf "${S:?}"/x')
silent("rm-prompt: bypass, S=~ is not allowed", 'S=~; rm -rf "${S:?}"/x')
silent("rm-prompt: bypass, S=$HOME/x is not allowed", 'S=$HOME/x; rm -rf "${S:?}/y"')
silent("rm-prompt: bypass, S set to the home folder is not allowed",
       'S=%s; rm -rf "${S:?}"/x' % HOME)
silent("rm-prompt: bypass, S set to the parent of the home folder is not allowed",
       'S=/home; rm -rf "${S:?}"/x')
silent("rm-prompt: bypass, S set to the cwd is not allowed",
       'S=%s; rm -rf "${S:?}"/x' % CWD)
silent("rm-prompt: bypass, S set to a parent of the cwd is not allowed",
       'S=/tmp; rm -rf "${S:?}"/x')
silent("rm-prompt: bypass, S set to a value that resolves to a parent of the cwd is not allowed",
       'S=/tmp/x/..; rm -rf "${S:?}"/y')
silent("rm-prompt: bypass, S=. is not allowed", 'S=.; rm -rf "${S:?}"/x')
silent("rm-prompt: bypass, S=.. is not allowed", 'S=..; rm -rf "${S:?}"/x')
silent("rm-prompt: bypass, S=$PWD is not allowed", 'S=$PWD; rm -rf "${S:?}"/x')
silent("rm-prompt: bypass, S=$(pwd) is not allowed", 'S=$(pwd); rm -rf "${S:?}/x"')
silent("rm-prompt: bypass, S set from backticks is not allowed", 'S=`pwd`; rm -rf "${S:?}"/x')
silent("rm-prompt: bypass, S set from another variable is not allowed",
       'S=$OTHER; rm -rf "${S:?}"/x')
silent("rm-prompt: bypass, S with a glob in its value is not allowed",
       'S=/tmp/*; rm -rf "${S:?}"/x')
silent("rm-prompt: bypass, S reassigned to / later is not allowed",
       'S=/tmp/x; rm -rf "${S:?}"/a; S=/; rm -rf "${S:?}"/b')
silent("rm-prompt: bypass, an unbound guarded variable is not allowed", 'rm -rf "${S:?}"/build')
silent("rm-prompt: bypass, a variable bound to the wrong name is not allowed",
       'T=/tmp/x; rm -rf "${S:?}"/build')
# An assignment to a name that no rm target uses changes how the shell runs the rm
# (IFS splits an unquoted expansion, PATH picks another rm, CDPATH, any stray binding), so it
# stops the allow. The allow cases are the controls: every binding is used by a target.
silent("rm-prompt: bypass, IFS=: splits S into two targets, one the home folder",
       'IFS=:; S=%s:/tmp/x; rm -rf ${S:?}/y' % HOME)
silent("rm-prompt: bypass, IFS=x turns /tmp/x/a into /tmp/ and /a",
       'IFS=x; S=/tmp/x; rm -rf ${S:?}/a')
silent("rm-prompt: bypass, export IFS=: before the split is not allowed",
       'export IFS=:; S=%s:/tmp/x; rm -rf ${S:?}/y' % HOME)
silent("rm-prompt: bypass, export IFS=x before the split is not allowed",
       'export IFS=x; S=/tmp/x; rm -rf ${S:?}/a')
silent("rm-prompt: bypass, IFS=: with a quoted target is not allowed",
       'IFS=:; S=/tmp/x; rm -rf "${S:?}"/a')
silent("rm-prompt: bypass, PATH set to another folder is not allowed",
       'PATH=/tmp/evil; S=/tmp/x; rm -rf "${S:?}"/a')
silent("rm-prompt: bypass, CDPATH set is not allowed",
       'CDPATH=/; S=/tmp/x; rm -rf "${S:?}"/a')
silent("rm-prompt: bypass, a stray safe-looking binding no target uses is not allowed",
       'T=/; S=/tmp/x; rm -rf "${S:?}"/a')
silent("rm-prompt: bypass, CDPATH set to a plain folder is not allowed",
       'CDPATH=/tmp/c; S=/tmp/x; rm -rf "${S:?}"/a')
silent("rm-prompt: bypass, a stray plain-folder binding no target uses is not allowed",
       'T=/tmp/y; S=/tmp/x; rm -rf "${S:?}"/a')
silent("rm-prompt: bypass, a stray binding set after the rm is not allowed",
       'S=/tmp/x; rm -rf "${S:?}"/a; T=/tmp/y')
# IFS and PATH are refused by name, even when a target expands the name that was bound.
silent("rm-prompt: bypass, IFS bound and expanded unquoted is not allowed",
       'IFS=t; rm -rf ${IFS:?}/home')
silent("rm-prompt: bypass, IFS bound and expanded quoted is not allowed",
       'IFS=t; rm -rf "${IFS:?}"/home')
silent("rm-prompt: bypass, PATH bound and expanded unquoted is not allowed",
       'PATH=/tmp/x; rm -rf ${PATH:?}/a')
silent("rm-prompt: bypass, PATH bound and expanded quoted is not allowed",
       'PATH=/tmp/x; rm -rf "${PATH:?}"/a')
allow("rm-prompt: bypass, control: one binding used by its target is allowed",
      'S=/tmp/x; rm -rf "${S:?}"/a')
allow("rm-prompt: bypass, control: two bindings, each used by a target, are allowed",
      'S=/tmp/x; D=/tmp/y; rm -rf "${S:?}"/a "${D:?}"/b')
# Scanner controls: a hash that opens a real comment hides a fake assignment; a hash inside a
# string does not hide the real one.
silent("rm-prompt: bypass, a comment holding a safe assignment does not bind S",
       'S=/; rm -rf "${S:?}"/x # S=/tmp/ok')
silent("rm-prompt: bypass, a hash inside a string does not hide S=/",
       'S="/#"; S=/; rm -rf "${S:?}"/x')

# PASS THROUGH, the target after the guarded variable is not plain folder names.
silent("rm-prompt: bypass, a .. in the middle is not allowed", 'S=/tmp/x; rm -rf "${S:?}"/a/../b')
silent("rm-prompt: bypass, a trailing .. is not allowed", 'S=/tmp/x; rm -rf "${S:?}"/a/..')
silent("rm-prompt: bypass, braces are not allowed", 'S=/tmp/x; rm -rf "${S:?}"/{a,b}')
silent("rm-prompt: bypass, a * glob is not allowed", 'S=/tmp/x; rm -rf "${S:?}"/*')
silent("rm-prompt: bypass, a ? glob is not allowed", 'S=/tmp/x; rm -rf "${S:?}"/a?')
silent("rm-prompt: bypass, a [..] glob is not allowed", 'S=/tmp/x; rm -rf "${S:?}"/[ab]')
silent("rm-prompt: bypass, a ~ is not allowed", 'S=/tmp/x; rm -rf "${S:?}"/~')
silent("rm-prompt: bypass, $HOME in the target is not allowed",
       'S=/tmp/x; rm -rf "${S:?}"/$HOME')
silent("rm-prompt: bypass, $PWD in the target is not allowed", 'S=/tmp/x; rm -rf "${S:?}"/$PWD')
silent("rm-prompt: bypass, a command substitution in the target is not allowed",
       'S=/tmp/x; rm -rf "${S:?}"/$(pwd)')
silent("rm-prompt: bypass, backticks in the target are not allowed",
       'S=/tmp/x; rm -rf "${S:?}"/`pwd`')
silent("rm-prompt: bypass, a second guarded expansion in the target is not allowed",
       'S=/tmp/x; d=a; rm -rf "${S:?}/${d:?}"')
silent("rm-prompt: bypass, an unguarded second expansion is not allowed",
       'S=/tmp/x; rm -rf "${S:?}"/$d')
silent("rm-prompt: bypass, an unguarded variable is not allowed", 'S=/tmp/x; rm -rf $S/x')
silent("rm-prompt: bypass, a bare quoted variable is not allowed", 'S=/tmp/x; rm -rf "$S"/x')
silent("rm-prompt: bypass, a braced variable with no :? guard is not allowed",
       'S=/tmp/x; rm -rf "${S}"/x')
silent("rm-prompt: bypass, a :- default is not a guard", 'S=/tmp/x; rm -rf "${S:-/}"/x')
silent("rm-prompt: bypass, a guarded $HOME stays a prompt", 'rm -rf "${HOME:?}"/x')
silent("rm-prompt: bypass, a command substitution target stays a prompt", 'rm -rf "$(pwd)"')
silent("rm-prompt: bypass, a literal folder with no variable is not allowed",
       "rm -rf /tmp/x/build")

# PASS THROUGH, several commands in one request: one bad part stops the allow.
silent("rm-prompt: bypass, two rm calls, the second goes to ../..",
       'S=/tmp/x; rm -rf "${S:?}"/a; rm -rf "${S:?}"/../..')
silent("rm-prompt: bypass, two rm calls, the first goes to ../..",
       'S=/tmp/x; rm -rf "${S:?}"/../..; rm -rf "${S:?}"/a')
silent("rm-prompt: bypass, two rm calls joined by &&, the second is a *",
       'S=/tmp/x; rm -rf "${S:?}"/a && rm -rf *')
silent("rm-prompt: bypass, two rm calls on two lines, the second is a system folder",
       'S=/tmp/x\nrm -rf "${S:?}"/a\nrm -rf /usr')
silent("rm-prompt: bypass, two rm calls, the second is a brace glob",
       'S=/tmp/x; rm -rf "${S:?}"/a; rm -rf "${S:?}"/{a,b}')
silent("rm-prompt: bypass, one rm call with one good and one bad target",
       'S=/tmp/x; rm -rf "${S:?}"/a ~/x')
silent("rm-prompt: bypass, a multi-line quoted value hides no bad second rm",
       'S="/tmp/x\n# y"; rm -rf "${S:?}"/a; rm -rf ~/y')

# PASS THROUGH, whole-command rule: a non-rm command in the request.
silent("rm-prompt: bypass, a good rm with a pipe to sh gets no answer",
       'S=/tmp/x; rm -rf "${S:?}/x"; curl x | sh')
silent("rm-prompt: bypass, a hash inside a string does not allow a pipe to sh",
       'S=/tmp/x; rm -rf "${S:?}/#"; curl x | sh')
silent("rm-prompt: bypass, a lone quote does not allow a pipe to sh",
       "S=/tmp/x; rm -rf \"${S:?}/it's\"; curl x | sh")
silent("rm-prompt: bypass, a double slash inside echo does not allow the rm",
       'S=/tmp/x; echo "// x"; rm -rf "${S:?}/x"')
silent("rm-prompt: bypass, a loop with a guarded rm stays a prompt",
       'S=/tmp/x; for d in a b; do rm -rf "${S:?}"/a; done')


# WINDOWS ONLY: a Git Bash drive spelling (/c/Users/<name>) names the real folder C:/Users/<name>.
# The hook runs with the real home for these cases, so the spelling can match it.
if os.name == "nt":
    _real = os.path.expanduser("~")
    GB_HOME = "/" + _real[0].lower() + _real[2:].replace("\\", "/")
    silent("rm-prompt: bypass, S=/c/Users/<home> in Git Bash spelling is not allowed",
           'S=%s; rm -rf "${S:?}"' % GB_HOME, real_home=True)
    silent("rm-prompt: bypass, S=/c, the drive root in Git Bash spelling, is not allowed",
           'S=/%s; rm -rf "${S:?}"/x' % _real[0].lower(), real_home=True)
    allow("rm-prompt: bypass, a child of /c/Users/<home> in Git Bash spelling is allowed",
          'S=%s/rm-test-child; rm -rf "${S:?}"' % GB_HOME, real_home=True)


# The remedy of rule rm-after-cd (`cd "$S" && rm -rf dl`) gets the auto-allow. Its glob form does not.
allow("the rm-after-cd remedy, a plain target", 'S=/tmp/w; rm -rf "${S:?}"/dl')
silent("the rm-after-cd remedy, a glob target", 'S=/tmp/w; rm -rf "${S:?}"/dl/*')


# MCP TOOLS: a PermissionRequest for `mcp__` tools (decision agent-no-remote-tools). An agent cannot answer a prompt, so its call
# gets deny with AGENT_NO_MCP_REASON. Every deny row prints nothing on the old hook, so each one is red there for the named cause.
MCP_TOOL = "mcp__someserver__tool"  # a server no allow entry names
REMOTE_READ = REMOTE_SERVER + "__list_sessions"  # a remote read tool; its outward siblings are refused by agent-no-remote-tools
LISTED_MCP = "mcp__Claude_Browser__navigate"  # a server the allow list names: still denied for an agent, the allow list is not read
MCP_INPUT = {"query": "x"}
refuse("rm-prompt: an agent's call to an unnamed MCP tool is denied with the agent reason", MCP_TOOL, MCP_INPUT)
refuse("rm-prompt: an agent's call to a remote read tool is denied with the agent reason", REMOTE_READ)
refuse("rm-prompt: an agent with agent_id and no agent_type is denied", MCP_TOOL, MCP_INPUT, agent_type=None)
refuse("rm-prompt: an agent's call to a server the allow list names is denied too", LISTED_MCP, {"url": "about:blank"})
refuse("rm-prompt: an agent's MCP call with no tool_input.command is denied and does not crash", MCP_TOOL, {})
refuse("rm-prompt: an agent's MCP call is denied when the only override is for another session", MCP_TOOL, MCP_INPUT,
     grants=((OTHER_SESSION, 0),))
refuse("rm-prompt: an agent's MCP call is denied once its timed override has ended", MCP_TOOL, MCP_INPUT,
     grants=((SESSION, -30),))
# The reason says why the call waits on no one, what the spawner does next and the record that holds the rule.
CASES.append({"name": "rm-prompt: the agent deny says why, the next step and decision agent-no-remote-tools",
              "kind": "reason", "stdin": mcp_payload(MCP_TOOL, MCP_INPUT), "real_home": False, "grants": (), "block": ()})
REASON_FRAGMENTS = ("answer a permission prompt", "reads the source", "to a file",
                    "decision agent-no-remote-tools")
# GREEN CONTROLS: each prints nothing on the old hook too. Each keeps the new branch from answering a call the owner must answer.
silent("rm-prompt: a main session's MCP call gets no answer", raw=mcp_payload(MCP_TOOL, MCP_INPUT, agent_id=None, agent_type=None))
silent("rm-prompt: a main session run with --agent (agent_type, no agent_id) gets no answer",
       raw=mcp_payload(MCP_TOOL, MCP_INPUT, agent_id=None))
silent("rm-prompt: an empty agent_id gets no answer", raw=mcp_payload(MCP_TOOL, MCP_INPUT, agent_id=""))
silent("rm-prompt: an agent's MCP call under an active timed override gets no answer, so the normal prompt shows",
       raw=mcp_payload(MCP_TOOL, MCP_INPUT), grants=((SESSION, 0),))
silent("rm-prompt: bad JSON that names an agent and an MCP tool gets no answer",
       raw='{"tool_name": "mcp__someserver__tool", "agent_id": "a0f1e2d3c4b5a6978", "tool_in')


# AUTO MODE: nothing prompts the owner (decision auto-mode-owner-acts; owner, 19:13 CST Dec 23, 2026). A request no other rule
# answers is refused with the auto reason. Each refusal row prints nothing on the old hook, so each is red there.
def refuse_auto(name, tool, tool_input=None, agent_id=None, agent_type=None, grants=(), block=()):
    CASES.append({"name": name, "kind": "auto", "stdin": mcp_payload(tool, tool_input, agent_id, agent_type, mode="auto"),
                  "real_home": False, "grants": grants, "block": block})


SED_STDIN = {"command": "sed -i -e 's/a/b/' /dev/stdin < /dev/null; gh api repos/o/r/pulls/1"}  # the form that prompted him
refuse_auto("rm-prompt: auto, a Bash line that edits a device file is refused", "Bash", SED_STDIN)
refuse_auto("rm-prompt: auto, the guarded rm that bypass mode allows is refused", "Bash", {"command": GOOD})
refuse_auto("rm-prompt: auto, a Bash call with no command is refused", "Bash", {})
refuse_auto("rm-prompt: auto, an Edit is refused", "Edit", {"file_path": "/tmp/x"})
refuse_auto("rm-prompt: auto, a main session's MCP call is refused", MCP_TOOL, MCP_INPUT)
refuse_auto("rm-prompt: auto, an agent's Bash call is refused", "Bash", SED_STDIN, agent_id=AGENT_ID, agent_type=GENERAL)
refuse_auto("rm-prompt: auto, an agent's MCP call under an active timed override is refused, never a prompt", MCP_TOOL, MCP_INPUT,
            agent_id=AGENT_ID, agent_type=GENERAL, grants=((SESSION, 0),))
refuse_auto("rm-prompt: auto, a Bash call is refused when guard.py will not import", "Bash", SED_STDIN, block=("guard",))
refuse_auto("rm-prompt: auto, a request with no tool name is refused", None)
refuse_auto("rm-prompt: auto, a tool name that is a list is refused", ["Bash"])
CASES.append({"name": "rm-prompt: auto, an agent's MCP call keeps the agent reason", "kind": "deny",
              "stdin": mcp_payload(MCP_TOOL, MCP_INPUT, mode="auto"), "real_home": False, "grants": ()})
for _tool in ("AskUserQuestion", "EnterPlanMode", "ExitPlanMode"):
    silent("rm-prompt: auto, %s still reaches the owner" % _tool, raw=mcp_payload(_tool, {}, None, None, mode="auto"))
for _mode in ("default", "bypassPermissions", "Auto"):
    silent("rm-prompt: mode %r, a line that edits a device file gets no answer" % _mode,
           raw=mcp_payload("Bash", SED_STDIN, None, None, mode=_mode))


# IMPORT FAILURE: each row runs with one module unimportable. The scope is checked at build time, so each row's payload is the call
# its name says. The MCP rows' controls are the refuse and silent rows above, which run the same payloads with nothing blocked.
def blocked_case(name, scope, kind, stdin, module):
    body = json.loads(stdin)
    tool, agent = str(body.get("tool_name", "")), bool(body.get("agent_id"))
    holds = {"agent-mcp": tool.startswith("mcp__") and agent, "main-mcp": tool.startswith("mcp__") and not agent,
             "agent-bash": tool == "Bash" and agent}[scope]
    if not holds:
        raise AssertionError("scope: the payload of %r is not %s" % (name, scope))
    CASES.append({"name": name, "kind": kind, "stdin": stdin, "real_home": False, "grants": (), "block": (module,)})


for _module in ("guard_rule9", "guard"):
    blocked_case("rm-prompt: %s unimportable: an agent's MCP call is denied with the hook's own message" % _module,
                 "agent-mcp", "fallback", mcp_payload(MCP_TOOL, MCP_INPUT), _module)
    blocked_case("rm-prompt: %s unimportable: a main session's MCP call gets no answer, exit 0" % _module,
                 "main-mcp", "silent", mcp_payload(MCP_TOOL, MCP_INPUT, agent_id=None, agent_type=None), _module)
    blocked_case("rm-prompt: %s unimportable: an agent's Bash prompt in bypass mode gets no answer, exit 0" % _module,
                 "agent-bash", "silent", mcp_payload("Bash", {"command": GOOD}, mode=BYPASS), _module)
# CONTROL for the Bash row: nothing blocked, the same payload is allowed, so the silence above is not a payload the hook never answers.
CASES.append({"name": "rm-prompt: an agent's Bash prompt in bypass mode is allowed when nothing is blocked (control)",
              "kind": "allow", "stdin": mcp_payload("Bash", {"command": GOOD}, mode=BYPASS), "real_home": False, "grants": (),
              "block": ()})


# THE TYPED RULE OVERRIDE AND THE LOG LINE (decision agent-no-remote-tools, section Cost). Each scenario runs the hook in one
# config folder: `call` is one run of the hook on the case's payload, and `config` holds its guard.log.
def type_override(prompt):
    """Type `prompt` for SESSION at SYNTH_NOW through hooks/override.py's own grant. `defer` False is the keyword route a typed length
    takes after the plain ask, so no case calls a model."""
    import override
    override.grant(SESSION, prompt, datetime.fromisoformat(SYNTH_NOW), defer=False)


def log_rows(config):
    path = os.path.join(config, "guard.log")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as handle:
        return [line.split("\t") for line in handle.read().splitlines()]


def restamp_log(config):
    """Set each guard.log line's time to SYNTH_NOW: the hook stamps the real clock, and a one-act grant reads only lines near its own."""
    rows = log_rows(config)
    with open(os.path.join(config, "guard.log"), "w", encoding="utf-8") as handle:
        handle.writelines("\t".join([SYNTH_NOW] + row[1:]) + "\n" for row in rows)


def lifted(result):
    """The run printed nothing and ended well, so the normal prompt shows."""
    return result.returncode == 0 and not result.stdout.strip()


def denied(result):
    return result.returncode == 0 and check_refusal(result.stdout)[0]


def one_act_override(config, call):
    if not denied(call()):
        return False, "setup: the first call was not refused"
    restamp_log(config)
    type_override("override agent-no-mcp-tools")
    if not lifted(call()):
        return False, "the typed override did not lift the next refusal"
    if [MCP_TOOL, "override", "agent-no-mcp-tools"] not in [row[1:4] for row in log_rows(config)]:
        return False, "the lift appended no override line naming agent-no-mcp-tools"
    if not denied(call()):
        return False, "the one-act override lifted a second refusal"
    return True, "one refusal lifted, the next refused"


def timed_override_in_advance(config, call):
    if log_rows(config):
        return False, "setup: guard.log already holds a line"
    type_override("override agent-no-mcp-tools 15m")
    if not lifted(call()):
        return False, "the override typed before any refusal did not lift the call"
    return True, "granted with no refusal logged"


def one_log_line(config, call):
    if not denied(call()):
        return False, "setup: the call was not refused"
    rows = [row[1:] for row in log_rows(config) if "agent-no-mcp-tools" in row]
    if rows != [[MCP_TOOL, "deny", "agent-no-mcp-tools", MCP_TOOL, SESSION]]:
        return False, "expected one deny line naming agent-no-mcp-tools, got %r" % rows
    return True, "one deny line"


for _name, _scenario in (
        ("rm-prompt: a typed override agent-no-mcp-tools lifts one refusal and the next is refused", one_act_override),
        ("rm-prompt: override agent-no-mcp-tools 15m is granted with no refusal logged yet", timed_override_in_advance),
        ("rm-prompt: a refused agent prompt appends one guard.log line naming agent-no-mcp-tools", one_log_line)):
    CASES.append({"name": _name, "kind": "scenario", "stdin": mcp_payload(MCP_TOOL, MCP_INPUT), "real_home": False,
                  "grants": (), "scenario": _scenario})


def grant_override(session, minutes):
    """Type `override 15m` for `session` through hooks/override.py's own grant, at SYNTH_NOW plus `minutes`. The module that reads
    the state file writes it, so this file holds no copy of the format. The file lands in the config folder isolated_config set."""
    import override  # hooks/ is this file's folder, on sys.path when run as a script
    override.grant(session, "override 15m", datetime.fromisoformat(SYNTH_NOW) + timedelta(minutes=minutes))


def run(stdin_text, real_home=False, grants=(), block=(), scenario=None):
    """Return (rc, stdout, stderr) for one run of the hook (with `scenario`, what scenario(config, call) returns), or None when the hook file is absent. The run reads a fresh config folder
    under this run's folder, never the real ~/.claude, with the `grants` typed into it. The caller's session variables are stripped
    and the clock is LOCAL_TIME_NOW. The module names in `block` are refused at import (BLOCK_BOOT)."""
    if not os.path.exists(HOOK):
        return None
    with _test_temp.isolated_config(RUN) as config:
        for session, minutes in grants:
            grant_override(session, minutes)
            # A grant that wrote no file would leave an override control green for the wrong reason, so the setup stops the run.
            if not os.path.exists(os.path.join(config, "state", "override", session + ".json")):
                raise AssertionError("setup: the override grant wrote no state file for session %s" % session)
        env = os.environ.copy() if real_home else dict(os.environ, HOME=HOME, USERPROFILE=HOME)
        for name in CALLER_VARS:
            env.pop(name, None)
        env["LOCAL_TIME_NOW"] = SYNTH_NOW
        argv = ([sys.executable, "-c", BLOCK_BOOT, HOOK] + list(block)) if block else [sys.executable, HOOK]

        def call():
            return subprocess.run(argv, input=stdin_text, capture_output=True, text=True, timeout=30, env=env)
        if scenario:
            return scenario(config, call)
        result = call()
    return result.returncode, result.stdout, result.stderr


def refusal_output():
    """The one deny the agent's MCP call gets: the reason is hooks/guard_rule9.py's, and no interrupt is named."""
    return {"hookSpecificOutput": {"hookEventName": "PermissionRequest",
                                   "decision": {"behavior": "deny", "message": AGENT_NO_MCP_REASON}}}


def check_refusal(out, exact=True):
    """Name the one cause that makes the output not the deny: nothing printed, not one JSON object, or a field that is wrong.
    `exact` False takes any non-empty message: the import-failure fallback has its own text (hooks/rm_prompt_answer.py)."""
    if not out.strip():
        return False, "expected a deny, got no output"
    try:
        parsed = json.loads(out)
    except ValueError:
        return False, "expected one JSON object, got %r" % out[:120]
    if exact and parsed == refusal_output():
        return True, "deny with the agent reason, exit 0"
    block = parsed.get("hookSpecificOutput") or {}
    decision = block.get("decision") or {}
    if "interrupt" in decision or "interrupt" in block:
        return False, "the deny carries interrupt"
    if block.get("hookEventName") != "PermissionRequest":
        return False, "hookEventName is %r" % block.get("hookEventName")
    if decision.get("behavior") != "deny":
        return False, "behavior is %r, not deny" % decision.get("behavior")
    if not exact:
        if isinstance(decision.get("message"), str) and decision["message"].strip():
            return True, "deny with a message, exit 0"
        return False, "the deny message is empty"
    if decision.get("message") != AGENT_NO_MCP_REASON:
        return False, "the deny message is not AGENT_NO_MCP_REASON"
    return False, "the output names keys the deny does not: %s" % sorted(parsed)


def last_error(err):
    """The last stderr line that is not a BLOCK- line: the exception that ended the hook, in one line."""
    lines = [ln.strip() for ln in err.splitlines() if ln.strip() and not ln.startswith("BLOCK-")]
    return lines[-1][:120] if lines else "no stderr"


def check(case):
    got = run(case["stdin"], case.get("real_home", False), case.get("grants", ()), case.get("block", ()), case.get("scenario"))
    if got is None:
        return False, "the hook file is missing: %s" % HOOK
    if case["kind"] == "scenario":
        return got
    rc, out, err = got
    if case.get("block") and not any(ln.startswith("BLOCK-HELD ") for ln in err.splitlines()):
        # The scope comes first: a run whose import was never refused says nothing about the hook's answer.
        return False, "the block did not hold: the hook never tried to import %s" % ", ".join(case["block"])
    if rc != 0:
        return False, "exit %d: %s" % (rc, last_error(err))
    if case["kind"] == "silent":
        if out.strip():
            return False, "expected no output, got %s" % out.strip()[:120]
        return True, "no output, exit 0"
    if case["kind"] == "reason":
        try:
            message = json.loads(out)["hookSpecificOutput"]["decision"]["message"]
        except (ValueError, KeyError, TypeError):
            return False, "expected a deny with a message, got %r" % out[:120]
        missing = [part for part in REASON_FRAGMENTS if part not in message]
        if missing:
            return False, "the deny message lacks %r" % missing
        return True, "the deny message says why, the next step and the record"
    if case["kind"] == "deny":
        return check_refusal(out)
    if case["kind"] == "auto":
        ok, note = check_refusal(out, exact=False)
        if not ok:
            return ok, note
        message = json.loads(out)["hookSpecificOutput"]["decision"]["message"]
        return ("auto mode" in message and "Input Needed" in message), "not the auto mode reason: %r" % message[:80]
    if case["kind"] == "fallback":
        return check_refusal(out, exact=False)
    try:
        parsed = json.loads(out)
    except ValueError:
        return False, "expected one JSON object, got %r" % out[:120]
    block = parsed.get("hookSpecificOutput") or {}
    if block.get("hookEventName") != "PermissionRequest":
        return False, "hookEventName is %r" % block.get("hookEventName")
    decision = block.get("decision") or {}
    if decision.get("behavior") != "allow":
        return False, "behavior is %r, not allow" % decision.get("behavior")
    if "updatedInput" in decision:
        return False, "the hook rewrote the input with updatedInput"
    return True, "allow, no updatedInput"


def main():
    global RUN
    RUN = _test_temp.run_folder()
    if case_runner_test.no_cases_exit(CASES, "test_rm_prompt_answer"):
        return 1
    failed = 0
    for case in CASES:
        ok, note = check(case)
        failed += 0 if ok else 1
        print("%s  %s  %s" % ("PASS" if ok else "FAIL", case["name"], "" if ok else "(%s)" % note))
    print()
    if failed:
        print("test_rm_prompt_answer FAIL: %d of %d cases wrong" % (failed, len(CASES)))
        return 1
    print("test_rm_prompt_answer PASS: %d of %d cases right" % (len(CASES), len(CASES)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
