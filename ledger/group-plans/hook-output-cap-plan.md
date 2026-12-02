# One shared helper for hook messages against Anthropic's 10,000-character cap (brief, then plan)

## Brief, word for word

Plan only, no edits. Repo: C:\Users\ShivamSemwal\Clones\claude-settings (branch main; do not switch; `git fetch -q origin main`, then `MSYS_NO_PATHCONV=1 git show origin/main:<path>`). Read docs/map/ first.

Prior work, read whole first (outside the repo): C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hook-output-cap-audit.md (today's audit: which hooks can pass the cap, with file and line). Also on branch origin/outsider-fixed-numbers, if it exists: the decision record `outsider-fixed-numbers` and hooks/limits.json (the one data file for outsider numbers, being built now; the cap's value must come from its reader, never a second literal).

The outsider fact (https://code.claude.com/docs/en/hooks.md): a hook's additionalContext, systemMessage and initialUserMessage strings, and its plain stdout, are capped at 10,000 characters, with no setting; over the cap the session gets a file path and a preview of up to the first 2,000 characters. Whether a Stop `{"decision":"block","reason"}` and a PreToolUse `permissionDecisionReason` are covered is not stated.

The owner's words, US Central, Dec 2, 2026:
- 13:25, on the cap: "ah i see -- this is probably still a worthwhile number to keep tucked away somehwere cuz im sure its applicable somewhere of ours?"
- 13:29: "yeah agreed and i wonder if that also means we need to ensure what already is there abides well by this too what if there's alrdy real problems from this guy?"
- 13:52, on the option "one shared helper that every hook sends its message through. Past the cap it keeps the remedy lines and says how many items it left out. A test fails any hook that skips it. The number comes from the one data file.": "the helper for sure osunds valuable as a one source of truth for knowing what the rule sets so that way we're not blindly/unknowningly missing details yano" and "id send a plan/refute pair first tho"
- 13:52, on the audit's "no hook message measured over 10,000 characters today": "but aren't some of our hooks an inclusion of like actual prose underneath it dynamically so if the hook itself isn't part of what the hook willl dynamically include might push it over? or no"
- 10:27, the fixed-numbers ruling: the only fixed numbers are ones an outsider enforces on us; noted in one referenceable place that others point to.

Task: plan the helper and its proof.
1. Settle the unknown first, by measure or by source: are the block-reason and permissionDecisionReason channels cut at 10,000 too? Say how to find out cheaply (the docs, the app's changelog, or one bounded local test that emits a long reason and reads what the session receives), and what the plan does while it is unknown.
2. Measure the dynamic parts the audit left unmeasured: for each hook that joins a list, quotes a file or prints a model's reason, say the largest real output you can find or derive (guard.log, saved hook outputs, a dry call of the function with real inputs where that is read-only), and which have already passed 10,000 in practice. Name what cannot be measured without running a hook.
3. Design the one home: where the helper lives, its signature, what it does past the cap (which lines it keeps: the remedy and the override line must survive; how it says what it left out; whether it writes the full text to a file and names the path), and how each emitter calls it (Python hooks, the shell script hooks/session_start.sh, JSON emitters). One home per capability: extend an existing emit function if one exists; name it.
4. The check that keeps it true: a test or lint that fails a registered hook whose emit path skips the helper. Scan with the language's own parser. Red first. Say what a false alarm would look like.
5. Order and size: the smallest first change that removes the highest risk (hooks/feedback_guard.py:1791), then the rest; which lane files conflict with the fixed-numbers build on branch outsider-fixed-numbers.
6. Simpler routes to weigh and reject or adopt: cap each list at its source instead of at the emit point; shorten the messages; do nothing but the data-file row.
Add nothing beyond the owner's words; where they do not decide, list the question with options and a recommendation.

Report at most 40 lines: the channel answer, the measured sizes, the design, the check, the order, risks, open questions.

## Plan, word for word

(to come)
