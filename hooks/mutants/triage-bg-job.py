# Mutant rows for the triage-bg-job rule (decision long-jobs-run-in-agents). Each row breaks the rule, so the named case
# goes red. Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("triage-bg-job: the refusal is off, so the holder's background job runs",
     'refuse(call.tool, "deny", "triage-bg-job", TRIAGE_BG_REASON, matched)',  # glossary-ok: the code's own decision word
     "pass",
     "guard", "the triage holder's background job is refused"),
    ("triage-bg-job: an agent's own call is judged too, so the agent route is shut",
     'if not payload.get("agent_id") and not payload.get("sent_tool"):',
     'if not payload.get("sent_tool"):',
     "guard", "an agent of the holder runs a background job"),
]
