# Refuter verdict on hook-output-cap-plan.md (word for word; refuter done Dec 2, 2026)

**Verdict: revise.** The plan works and the helper is sound, but two premises fail in part, the design leaves one point open, and the order and file list need changes.

Extra parts in my input: the 13:58 line in the plan section, which passed the owner's 13:56 words to the planner mid-run. I judged it as part of the brief, not as reasoning from the planner.

**Premises**
- The cap covers additionalContext, systemMessage, initialUserMessage and plain stdout: **holds.** The 2.1.319 bundle reports the size of exactly these four fields, plus `num_outputs_persisted`. In the same bundle, `permissionDecisionReason` is handed on as `hookPermissionDecisionReason` with no length step. This supports "deny reasons are not cut". I did not read the persist call itself.
- The feedback guard's hold path (hooks/feedback_guard.py:1784 and :1787-1788) is the highest risk: **fails on harm.** The code says a top-level systemMessage reaches the owner only, not the model (hooks/stall_watch.py:1647; note `stop-message-owner-docstring`). Past the cap, the owner sees a file path and a 2,000-character preview, and the deferred items still block at the next Stop (:1791). The risk to the model is in additionalContext and plain stdout. Several emitters of those are not in the plan's sizes at all: hooks/agent_brief.py:124, hooks/start_check.py:54, hooks/start_session_audit.py:130 and the hooks/local_time.py emits.
- The line numbers, the emit points (`emit_stop`, lint/report_guard.py:341; `refuse`, hooks/guard_core.py:2409) and decision_watch :1018-1028 (only `#N` labels): **hold.**
- session_start.sh "already starts Python at :33": **fails in part.** Lines 26-33 run only outside the cloud, and their Python only writes the role file. Piping all stdout through hook_text.py adds a Python start to every session, and that start can be missing (:32 skips WindowsApps Python).
- "The reader accepts unknown keys": **holds in code** (hooks/limits.py `_check_row` checks only the required fields). But decision `outsider-fixed-numbers` lists the allowed row fields (lines 39-40), so a new `fields` key needs that record amended. The plan does not list the record.

**Gaps**
1. **`emit` cannot keep the tail.** `fit(head, items, tail, pointer)` needs the parts, but `emit(payload)` only gets flat strings. `emit_stop` only gets a dict, and feedback_guard main() adds notes after the systemMessage (:1729). Each site must pass its parts, or emit can only cut from the end and lose the remedy. The plan must name which sites pass parts.
2. **No rule for a failing reader.** `limits.rows()` raises when the file is missing or malformed (on purpose). Inside `refuse`, that crash would make the deny fail open. The plan must say: if the reader fails, print the text uncut and note it on stderr.
3. **Missing from the file list:** the `outsider-fixed-numbers` decision edit, and probably the catalog render of the new key (lint/hook_catalog.py, which the fixed-numbers branch also changes).
4. **Bare ids:** P1, P2, P3, P8, P11 and M7 have no names.

**Simpler routes**
- **Act 1:** read the installed 2.1.319 bundle to see whether JSON stdout is cut before it is parsed. That costs no model call, and a deny test needs a model-made tool call anyway. Run the paid test only if the bundle read gives no answer. What this gives up: the code read is for 2.1.319, not 2.1.330.
- **Make step 3 (`refuse`) wait on act 1.** If stdout is parsed before any cut, deny reasons are not capped. `lift_notice` grows by one rule name per lift, so it stays tiny, and `refuse` needs the helper only to pass the scan.
- **Put the remedy first in capped fields.** Claude Code already saves the full text to a file and shows 2,000 characters, so this keeps the remedy in view with no cutting. What it gives up: the owner's "one source of truth" helper and a check that enforces it.

**Order I would use:** the bundle read, then the helper with additionalContext and stdout emitters first, then the feedback guard's owner-facing systemMessage. `refuse` only if act 1 calls for it, then the wider scan.

**Unknown:** how big cloud session_start output is, the 23-script and 42-call counts (I found 31 script names in settings.json, not all of them hooks), and whether the second table (2,000 characters or 20 lines) skips settings hooks.
