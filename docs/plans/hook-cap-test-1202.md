# Hook text over 10,000 characters: one local run on CLI 2.1.334, this sign-in only

Refuter: refuter opus, 2026-12-02, HOLDS WITH CHANGES

Run: 2026-12-02 15:30 CST. CLI Claude Code 2.1.334 (`~/.local/bin/claude`; the transcript records version 2.1.334; it updated itself from 2.1.319 at the owner's sign-in), `claude -p --settings <throwaway> --setting-sources project --model haiku --max-turns 6`. One call, 3 turns, cost $0.0126. Owner's grant for this run (plan 52a, step one): 15:23 CST and 15:29 CST Dec 2.
Files: ~/.cache/hook-cap-test-1202 (hook.py, settings.json, result.json). Transcript: ~/.claude/projects/<encoded path of ~/.cache/hook-cap-test-1202>/9021be8f-ab34-406a-b2f5-6ff59c245f85.jsonl.
Each hook printed one JSON object whose text field is 11,924 characters: `HEAD-<tag>`, 11,900 filler characters, ` TAILMARK-<tag>`.

| Field | Took effect? | What the model got | Gold |
|---|---|---|---|
| PreToolUse `permissionDecision: deny` + reason | Yes: Bash did not run | Whole reason, 11,952 chars as the tool_result (prefix "PreToolUse:Bash hook error: "), tail `TAILMARK-DENY` seen | whole reason, deny honoured |
| Stop `decision: block` + reason | Yes: one more turn ran | Whole reason, ~12,038 chars ("Stop hook blocking error from command: ..."), tail `TAILMARK-BLOCK` quoted back | whole reason, block honoured |
| UserPromptSubmit `additionalContext` (control) | Partly | Saved to a file (`<persisted-output>`, "Output too large (11.6KB)"); the model saw only a 2 KB preview with `HEAD-CTX`, not the tail | whole context |

Verdict, on 2.1.334 and this sign-in only: a deny or block reason over 10,000 characters is NOT cut before parse; it is honoured and reaches the model whole. additionalContext over the cap is replaced by a persisted file plus a ~2 KB preview, so its tail is lost to the model.
For the plan's step 4 (the `guard_core.refuse` change): `guard_core.refuse` is not harmed by length on this version, so step 4's refuse change is not owed by this evidence. Plan steps 2-3 (additionalContext, plain stdout, systemMessage) stand.
Not covered: systemMessage was not in this test; only CLI 2.1.334 was tested. Plain stdout is in the section below. Note: the run still loaded the user CLAUDE.md as memory; user hooks were not observed firing.

## Bundle read (Explore, role default model), and the clash with the test
Read: ~/.local/share/claude/versions/2.1.319 (parser path) and 2.1.334 (table, persist step, parse). 2.1.330 is not on this machine.
Code says: JSON is parsed whole; then each field is cut by a table, `me={reason:2000,stopReason:2000,systemMessage:4000,additionalContext:8000,permissionDecisionReason:2000}` (2.1.334), with a line cap too; the 10,000 persist step (`ICe=1e4`) runs last. The table is skipped only when `options.personal===!0&&options.unconfirmedServer===void 0`; the reader saw the command runner pass no options, so it judged settings hooks not exempt.
Clash: the test on 2.1.334 delivered an 11,924-character deny reason and block reason whole, so on this account the table did NOT cut them. Likely reading: the `personal` path is taken for this sign-in, so the table is skipped here but may bite other sign-ins (API key, enterprise). UNKNOWN: why additionalContext still went to the persist step while reasons did not. Plain stdout and the `ge=16384` raw cap are untraced.
Consequence for plan 52a: one helper that keeps each field under its table size (reason 2,000, systemMessage 4,000, additionalContext 8,000) is safe on every path; the 10,000 cap alone is not the binding limit where the table applies.

## The additionalContext "unknown", read again (15:41 CST)
It was not saved below the 8,000 cut: the value was 11,924 characters (11.6 KB), above the 10,000 persist threshold (`ICe=1e4`). With the per-field table skipped on this sign-in (same as the reasons), nothing cut it to 8,000 first, so the persist step fired. Still UNKNOWN: why the persist step treats additionalContext but not the deny or block reason (the reasons reached the model whole at 11,9xx), and the preview length in code (docs say 2,000; observed ~2 KB).

## Plain stdout (question 55)

Ruling: QUESTION 55, owner 20:07 CST Dec 2, 2026, "55 a is approved" (option 55a: "one more one-cent test of plain output, then cut it at prompt and session start if the test shows the cap").

Windows run, read from the transcript, not the model's answer. Session cca34d70-4e8e-49ea-a6e7-8e9198d09f23. One call, 1 turn, $0.0043, haiku, `claude -p` with the throwaway settings in `~/.cache/hook-cap-test-q55`. Hook: plain stdout, no JSON: `HEAD-<kind> ` + 11,900 characters + ` TAILMARK-<kind>`, fired at SessionStart (START) and UserPromptSubmit (PROMPT).

- SessionStart: the attachment holds `<persisted-output>` ("Output too large (11.8KB)", saved to a file). The api-request blob holds HEAD-START, not TAILMARK-START.
- UserPromptSubmit: the same. The blob holds HEAD-PROMPT, not TAILMARK-PROMPT.
- The model's answer agrees: only a 2 KB preview reached it.

Verdict: over the cap, plain stdout is persisted at both events, as additionalContext is, and its tail is lost to the model. The exact boundary (10,000 against 10,001 characters) is untested.

## Mac run (relayed)

Relayed by Sim Manager from the Mac lane's mail. The transcript is on the Mac only, so these figures are relayed, not read here.

- Run: 22:38 CST Dec 2, 2026. Main 2c7e156a53, Claude Code 2.1.335, darwin, haiku, $0.0184. Script: `bin/hook-cap-test`.
- additionalContext 9,000: whole. additionalContext 11,000: persisted.
- permissionDecisionReason 6,000: whole. reason 6,000: whole.
- stopReason 6,000 and systemMessage 7,000: not seen by the model (unknown).
- Plain stdout: not in the relayed figures.
- Mac lane's read: keep the per-field table rows off, as on Windows.
