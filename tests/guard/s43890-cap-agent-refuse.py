# section 43890
FAMILY = "model-cap"
#
# An agent's cap write is REFUSED, never asked (decision agent-model-cap, "Reason the ceiling is a refusal and no
# ask": a permission prompt cannot time out, so an ask stalled a reviewer's fan-out). A payload that carries a
# non-empty agent_id reaches rule 8 of hooks/guard.py by two routes: the shell route (the cap write that
# ask_command holds and settle_ask prints) and the Write, Edit and MultiEdit route (the refuse call in the file
# judge). On both, an agent's call prints "deny", ending with override.NO_OVERRIDE, since no override lifts a
# cap write. A call with no agent_id keeps "ask". The shell cases carry a no-agent control of the same command beside them. The Write and Edit cases keep
# their no-agent controls in s19328 ("cap: Write of a project local settings file setting an opus model asks" and
# "cap: Edit turning the force flag off asks"), which take the same payloads, so they are not copied here.
#
# The writes are the cap writes of s19328 (CAP_KEY, CAP_FORCE, OPUS, cap_settings), so only the caller changes. The
# caller is named by agent_id alone, with no agent_type, so no role rule decides the call before rule 8 does.

import override as _override  # noqa: E402  the one home of NO_OVERRIDE (hooks/override.py), read here, never typed

AGENT_ID = "cap-agent-sub1"
# A cap write is in never_lifted (hooks/guard.py), so no override lifts it, for an agent or the owner. The refusal
# therefore ends with NO_OVERRIDE, never with an override line for this rule.
CAP_REFUSE_CARRIES = (_override.NO_OVERRIDE,)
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
