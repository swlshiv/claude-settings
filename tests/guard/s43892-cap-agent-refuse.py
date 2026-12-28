# section 43892
FAMILY = "model-cap"
#
# An agent's cap write is REFUSED, never asked (decision agent-model-cap, "Reason the ceiling is a refusal and no
# ask": a permission prompt cannot time out, so an ask stalled a reviewer's fan-out). A payload that carries a
# non-empty agent_id reaches rule 8 of hooks/guard.py by two routes: the shell route (the cap write that
# ask_command holds and settle_ask prints) and the Write, Edit and MultiEdit route (the refuse call in the file
# judge). On both, an agent's call prints "deny", ending with override.offer's line, since an override the owner
# typed lifts a cap write (ruling own-override-lifts-two-never-stay, 14:34 CST Dec 26, 2026). A call with no agent_id keeps "ask". The shell cases carry a no-agent control of the same command beside them. The Write and Edit cases keep
# their no-agent controls in s19328 ("cap: Write of a project local settings file setting an opus model asks" and
# "cap: Edit turning the force flag off asks"), which take the same payloads, so they are not copied here.
#
# The writes are the cap writes of s19328 (CAP_KEY, CAP_FORCE, OPUS, cap_settings), so only the caller changes. The
# caller is named by agent_id alone, with no agent_type, so no role rule decides the call before rule 8 does.

import override as _override  # noqa: E402  the one home of the override line (hooks/override.py), read here, never typed

AGENT_ID = "cap-agent-sub1"
# The owner's typed override lifts a cap write, so the refusal ends with the line that names this rule.
CAP_REFUSE_CARRIES = (_override.offer("agent-model-cap"),)
# The refusal never invites an approval the agent cannot give.
CAP_REFUSE_LACKS = ("Approve it",)

# THE SHELL ROUTE. A Bash call by an agent that writes the cap into a project settings file is denied.
sh("cap agent: a Bash redirect writing the cap into .claude/settings.json by an agent is denied, not asked",
   "echo '{\"env\":{\"" + CAP_KEY + "\":\"" + OPUS + "\"}}' > .claude/settings.json",
   "deny", "agent-model-cap", cwd=PROJ, agent_id=AGENT_ID, carries=CAP_REFUSE_CARRIES, lacks=CAP_REFUSE_LACKS)
sh("cap agent: the same Bash redirect with no agent_id still asks [green control]",
   "echo '{\"env\":{\"" + CAP_KEY + "\":\"" + OPUS + "\"}}' > .claude/settings.json",
   "ask", "agent-model-cap", cwd=PROJ, carries=(CAP_KEY,))

# The cap write as a quoted argument of a probe script, redirected into the settings file. The key sits only in the
# quoted argument, so the redirect is the write that names the file.
sh("cap agent: a quoted probe.py argument holding the cap, redirected into a settings file, by an agent is denied",
   "python3 probe.py '{\"env\":{\"" + CAP_KEY + "\":\"" + OPUS + "\"}}' > .claude/settings.json",
   "deny", "agent-model-cap", cwd=PROJ, agent_id=AGENT_ID, carries=CAP_REFUSE_CARRIES, lacks=CAP_REFUSE_LACKS)
sh("cap agent: the same probe.py call with no agent_id still asks [green control]",
   "python3 probe.py '{\"env\":{\"" + CAP_KEY + "\":\"" + OPUS + "\"}}' > .claude/settings.json",
   "ask", "agent-model-cap", cwd=PROJ, carries=(CAP_KEY,))

# A cap write chained with a harmless output tail is still one ask command. The agent's call denies on the cap rule
# itself, not as an ask-alone chain: the ask is never held for an agent.
sh("cap agent: a cap write with an && echo tail, by an agent, is denied as agent-model-cap",
   "printf '%s' '" + cap_settings(compact=True) + "' > .claude/settings.json && echo done",
   "deny", "agent-model-cap", cwd=PROJ, agent_id=AGENT_ID, carries=CAP_REFUSE_CARRIES, lacks=CAP_REFUSE_LACKS)

# THE WRITE AND EDIT ROUTE. A Write of a project settings file that sets an opus model, by an agent, is denied.
add("cap agent: a Write of a project local settings file setting an opus model by an agent is denied",
    "deny", "agent-model-cap", tool="Write", cwd=NOGIT, file_path=PROJ_LOCAL, content=cap_settings(),
    agent_id=AGENT_ID, carries=CAP_REFUSE_CARRIES, lacks=CAP_REFUSE_LACKS)

# An Edit that turns the force flag off, by an agent, is denied.
add("cap agent: an Edit turning the force flag off by an agent is denied",
    "deny", "agent-model-cap", tool="Edit", cwd=NOGIT, file_path=PROJ_SETTINGS,
    old_string='"' + CAP_FORCE + '": "1"', new_string='"' + CAP_FORCE + '": "0"',
    agent_id=AGENT_ID, carries=CAP_REFUSE_CARRIES, lacks=CAP_REFUSE_LACKS)

# hooks/probe.py prints one verdict and never runs its --command value, so a single-quoted value is text for the
# guard. A redirect that writes the cap inside that value is no write: the probe call is allowed, for no agent and
# for an agent. Accepted loss: a probe.py edited to run its argument could hide a write. The probe cases run
# PROBE_HERE, a probe.py beside guard.py and guard_core.py (s18211-frozen.py), since the rule reads only that shape.
PROBE_CAP_TEXT = cap_settings(compact=True)
PROBE_CAP_WRITE = "echo " + PROBE_CAP_TEXT + " > .claude/settings.json"

# RED. A single-quoted --command value that redirects the cap into a settings file is allowed.
sh("cap probe: a single-quoted --command value redirecting the cap into a settings file is allowed, no agent",
   "python3 " + PROBE_HERE + " --command '" + PROBE_CAP_WRITE + "'", "allow", cwd=PROJ)
sh("cap probe: a single-quoted --command value redirecting the cap into a settings file is allowed, by an agent",
   "python3 " + PROBE_HERE + " --command '" + PROBE_CAP_WRITE + "'", "allow", cwd=PROJ, agent_id=AGENT_ID)

# GREEN CONTROLS. A real redirect outside the quotes still writes the file: the cap is asked for no agent and denied for
# an agent. The cap sits in a second quoted word, or in the --command value, beside that redirect.
sh("cap probe: a cap word beside the --command value and a redirect outside the quotes asks, no agent",
   "python3 " + PROBE_HERE + " --command 'x' '" + PROBE_CAP_TEXT + "' > .claude/settings.json",
   "ask", "agent-model-cap", cwd=PROJ, carries=(CAP_KEY,))
sh("cap probe: a cap word beside the --command value and a redirect outside the quotes is denied, by an agent",
   "python3 " + PROBE_HERE + " --command 'x' '" + PROBE_CAP_TEXT + "' > .claude/settings.json",
   "deny", "agent-model-cap", cwd=PROJ, agent_id=AGENT_ID, carries=CAP_REFUSE_CARRIES, lacks=CAP_REFUSE_LACKS)
sh("cap probe: a cap in the --command value and a redirect outside the quotes asks, no agent",
   "python3 " + PROBE_HERE + " --command '" + PROBE_CAP_TEXT + "' > .claude/settings.json",
   "ask", "agent-model-cap", cwd=PROJ, carries=(CAP_KEY,))
sh("cap probe: a cap in the --command value and a redirect outside the quotes is denied, by an agent",
   "python3 " + PROBE_HERE + " --command '" + PROBE_CAP_TEXT + "' > .claude/settings.json",
   "deny", "agent-model-cap", cwd=PROJ, agent_id=AGENT_ID, carries=CAP_REFUSE_CARRIES, lacks=CAP_REFUSE_LACKS)

# A probe.py outside hooks/ is no probe: its --command value is judged as the shell text it is.
sh("cap probe: a bare probe.py outside hooks/ with a quoted cap write in --command asks, no agent",
   "python3 probe.py --command '" + PROBE_CAP_WRITE + "'", "ask", "agent-model-cap", cwd=PROJ, carries=(CAP_KEY,))
sh("cap probe: a bare probe.py outside hooks/ with a quoted cap write in --command is denied, by an agent",
   "python3 probe.py --command '" + PROBE_CAP_WRITE + "'", "deny", "agent-model-cap", cwd=PROJ, agent_id=AGENT_ID,
   carries=CAP_REFUSE_CARRIES, lacks=CAP_REFUSE_LACKS)

# A hooks/probe.py with no guard.py beside it is no probe of this guard, so its --command value is judged as the shell
# text it is, as the bare probe.py above is. PROBE_ELSEWHERE holds that probe.py beside a guard_core.py, so the one
# sibling missing is guard.py.
PROBE_ELSEWHERE_CAP = "python3 " + PROBE_ELSEWHERE_PY + " --command '" + PROBE_CAP_WRITE + "'"
sh("cap probe: a hooks/probe.py with no guard.py beside it, a quoted cap write in --command, asks, no agent",
   PROBE_ELSEWHERE_CAP, "ask", "agent-model-cap", cwd=PROJ, carries=(CAP_KEY,))
sh("cap probe: a hooks/probe.py with no guard.py beside it, a quoted cap write in --command, is denied, by an agent",
   PROBE_ELSEWHERE_CAP, "deny", "agent-model-cap", cwd=PROJ, agent_id=AGENT_ID,
   carries=CAP_REFUSE_CARRIES, lacks=CAP_REFUSE_LACKS)

# A relative hooks/probe.py after a cd is no probe of this guard: the folder move leaves the probe's folder unknown, so the
# --command value is judged as shell text and the cap write in it asks. The cd names PROBE_ELSEWHERE, outside the call's
# checkout. Dropping the folder-move check in hooks/guard_frozen.py (_own_probe) resolves the relative path in the call's
# own checkout, which holds the three probe files, and this case goes red.
sh("cap probe: a cd to another folder before a relative hooks/probe.py with a cap write in --command still asks, no agent",
   "cd " + slash(PROBE_ELSEWHERE) + " && python3 hooks/probe.py --command '" + PROBE_CAP_WRITE + "'",
   "ask", "agent-model-cap", cwd=PROBE_CHECKOUT, carries=(CAP_KEY,))

# A double-quoted --command runs its $(...) or backtick, so a cap write inside it is still a write.
sh("cap probe: a double-quoted --command with a $(...) cap write asks, no agent",
   "python3 " + PROBE_HERE + " --command \"$(printf %s '" + PROBE_CAP_TEXT + "' > .claude/settings.json)\"",
   "ask", "agent-model-cap", cwd=PROJ, carries=(CAP_KEY,))
sh("cap probe: a double-quoted --command with a $(...) cap write is denied, by an agent",
   "python3 " + PROBE_HERE + " --command \"$(printf %s '" + PROBE_CAP_TEXT + "' > .claude/settings.json)\"",
   "deny", "agent-model-cap", cwd=PROJ, agent_id=AGENT_ID, carries=CAP_REFUSE_CARRIES, lacks=CAP_REFUSE_LACKS)
sh("cap probe: a double-quoted --command with a backtick cap write asks, no agent",
   "python3 " + PROBE_HERE + " --command \"`printf %s '" + PROBE_CAP_TEXT + "' > .claude/settings.json`\"",
   "ask", "agent-model-cap", cwd=PROJ, carries=(CAP_KEY,))
sh("cap probe: a double-quoted --command with a backtick cap write is denied, by an agent",
   "python3 " + PROBE_HERE + " --command \"`printf %s '" + PROBE_CAP_TEXT + "' > .claude/settings.json`\"",
   "deny", "agent-model-cap", cwd=PROJ, agent_id=AGENT_ID, carries=CAP_REFUSE_CARRIES, lacks=CAP_REFUSE_LACKS)

# The stdin here-doc form: its body is the probe's input, never shell text, so a cap write line in it stays allowed.
sh("cap probe: a stdin here-doc to hooks/probe.py holding a cap write line is allowed, by an agent",
   "python3 " + PROBE_HERE + " <<'EOF'\n" + PROBE_CAP_WRITE + "\nEOF", "allow", cwd=PROJ, agent_id=AGENT_ID)

# THE --command= FORM. The value is one word with the equals sign, and the probe rule reads it as data, as it reads
# the spaced form. Dropping that branch of hooks/guard_frozen.py turns this case red.
sh("cap probe: a --command= value redirecting the cap into a settings file is allowed, by an agent",
   "python3 " + PROBE_HERE + " --command='" + PROBE_CAP_WRITE + "'", "allow", cwd=PROJ, agent_id=AGENT_ID)

# GREEN CONTROLS FOR A SHAPE INSIDE THE VALUE. A # in the value is text, so a redirect after the closing quote still
# writes the file. A newline, or a lone double quote, in the value is text, so the cap write beside it stays data.
sh("cap probe: a # in a --command value holding a cap write, with a redirect outside the quotes, is denied, by an agent",
   "python3 " + PROBE_HERE + " --command 'x # " + PROBE_CAP_TEXT + "' > .claude/settings.json",
   "deny", "agent-model-cap", cwd=PROJ, agent_id=AGENT_ID, carries=CAP_REFUSE_CARRIES, lacks=CAP_REFUSE_LACKS)
sh("cap probe: a # in a --command value holding a cap write, with a redirect outside the quotes, asks, no agent",
   "python3 " + PROBE_HERE + " --command 'x # " + PROBE_CAP_TEXT + "' > .claude/settings.json",
   "ask", "agent-model-cap", cwd=PROJ, carries=(CAP_KEY,))
sh("cap probe: a newline in a --command value holding a cap write is allowed, by an agent",
   "python3 " + PROBE_HERE + " --command 'x\n" + PROBE_CAP_WRITE + "'", "allow", cwd=PROJ, agent_id=AGENT_ID)
sh("cap probe: a lone double quote in a --command value holding a cap write is allowed, by an agent",
   "python3 " + PROBE_HERE + " --command 'x \" " + PROBE_CAP_WRITE + "'", "allow", cwd=PROJ, agent_id=AGENT_ID)
