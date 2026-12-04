# Brief: the judge start-up flag sweep on the PC (measure only)

Step `step:judge-flag-sweep-pc`. Owner, 01:43 CST Dec 4, 2026 (Mac mail e0972f2f34e3), on "about 100 short model calls on each machine to find which start-up flags save time: yes or no": "b for now but eventually a full mac pass too" (b: the PC only now, the winners copied to the Mac). The spend limit is about 100 model calls in total. Do not pass it.

## What to measure

The time of the hooks' real judge calls (`claude -p` through the repo's own judge path) with one start-up flag changed at a time. The plan's step 1, word for word:

"Time the real judge prompts, not a one-word call, 10 times each on the Mac, Windows and cloud. Split start-up from the model turn with the CLI's JSON timing fields. Try one flag at a time: --no-session-persistence, a short --system-prompt, --setting-sources "", --strict-mcp-config, env CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC, DISABLE_AUTOUPDATER. Record the medians in decision haiku-prompt-hooks."

Not in the list, so do not add it: `--bare`.

## How

- Scripts and the two real prompts from the Dec 3 measure are in `C:\Users\ShivamSemwal\AppData\Local\Temp\claude\650500ca57419506\fcd74fd0-e16f-4087-8b1b-a1b41ce392eb\scratchpad\judge-real\` (the reply-judge prompt and the past-ruling vetter prompt, run through the same path the hooks use; read `hooks/decision_watch.py` `invoke_model` in `C:\Users\ShivamSemwal\Clones\claude-settings` for that path and its present flags). Reuse them; write new scripts only in that scratchpad folder. Edit nothing in the repo.
- Variants: the baseline (today's flags) plus the six above, each alone: 7 variants. Two prompts. 7 calls per cell gives 98 calls. Interleave the variants (round-robin, not one variant's calls in a block), so load drift spreads evenly.
- Per call record: variant, prompt, wall seconds, the envelope's `duration_ms` and `duration_api_ms` (on this PC `duration_api_ms` read 0 on Dec 3; record it anyway), exit code, and the machine's CPU load read just before the call (percent busy; `typeperf` or `Get-Counter` once per call, short sample). Start-up time is wall minus `duration_ms` where both are present.
- A variant that makes the call fail, or changes the judge's answer shape (not valid JSON where the baseline is), is recorded as "breaks the judge" and is not a winner whatever its time.
- Run the calls in the background, one at a time, never in parallel. Never print another process's arguments. Install nothing. No registry or settings writes: pass flags and env only to the child call.
- If a flag is not accepted by the installed CLI (`claude --help`), record "not accepted" and spend no calls on it.

## Report

Write the result to `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\judge-flag-sweep-pc-result.md`: a table per prompt with, per variant, n, median and min-max of wall, of `duration_ms` and of start-up, the median load, and the difference from the baseline median with a plain note when the spread is wider than the difference (then it is "no measurable gain", not a winner). Then: the winners, the breakers, the total calls made, and the exact flag spelling used. No secrets, tokens, user names or paths under the user's home in that file (it is pushed to a public branch): name scripts by file name only.

Reply to me in 15 lines or fewer: the winners with their median gain in seconds and n, the breakers, calls made, and the result file's path.
