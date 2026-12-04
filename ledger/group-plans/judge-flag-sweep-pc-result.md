# Judge start-up flag sweep, Windows PC (measure only)

Step `step:judge-flag-sweep-pc`. 98 calls: 7 variants x 2 prompts x 7 rounds, one at a time, round-robin (every variant once per round). Path: the hooks' `invoke_model` (`claude -p --model ... --output-format json --tools "" --safe-mode --permission-mode plan`), with the variant's flag or env added to the child only. Scripts: `sweep.py` (run), `agg.py` (tables). Prompts: reply judge (haiku, xhigh effort, 9280 chars) and past-ruling vetter (claude-opus-5-5, no effort flag, 82220 chars). Times in seconds. Start-up = wall minus `duration_ms`. Load = CPU percent busy read just before each call. `duration_api_ms` was nonzero this time (8.3-14.6 s), unlike Dec 3.

Flag spelling used: `--no-session-persistence`; `--system-prompt "You are a strict judge. Reply with only the JSON object the prompt asks for."`; `--setting-sources ""`; `--strict-mcp-config`; env `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`; env `DISABLE_AUTOUPDATER=1`. All six accepted by the installed CLI. `--bare` not tried.

### Prompt: reply

| variant | n | valid | wall s med (min-max) | duration_ms s med (min-max) | start-up s med (min-max) | median CPU % | wall diff vs base |
|---|---|---|---|---|---|---|---|
| baseline | 7 | 7/7 | 16.1 (13.4-17.4) | 12.8 (10.6-15.0) | 2.9 (2.5-3.7) | 85.0 | - |
| no-session-persistence | 7 | 7/7 | 14.5 (11.5-17.8) | 12.0 (8.9-14.6) | 2.8 (2.5-3.3) | 96.0 | -1.6 s; spread wider than diff: no measurable gain |
| short-system-prompt | 7 | 7/7 | 16.9 (12.4-21.1) | 14.7 (9.0-18.2) | 2.8 (2.2-3.4) | 100.0 | +0.8 s; spread wider than diff: no measurable gain |
| setting-sources-empty | 7 | 7/7 | 15.1 (13.8-19.6) | 12.3 (10.5-17.0) | 2.6 (2.4-3.6) | 96.0 | -1.0 s; spread wider than diff: no measurable gain |
| strict-mcp-config | 7 | 7/7 | 14.7 (13.4-17.0) | 11.7 (10.4-14.4) | 2.8 (2.7-3.4) | 97.0 | -1.5 s; spread wider than diff: no measurable gain |
| disable-nonessential-traffic | 7 | 7/7 | 15.0 (12.0-19.0) | 12.6 (9.8-16.8) | 2.4 (2.1-2.5) | 97.0 | -1.1 s; spread wider than diff: no measurable gain |
| disable-autoupdater | 7 | 7/7 | 15.5 (13.8-19.5) | 12.3 (10.7-16.8) | 2.9 (2.4-3.2) | 99.0 | -0.6 s; spread wider than diff: no measurable gain |

### Prompt: vetter

| variant | n | valid | wall s med (min-max) | duration_ms s med (min-max) | start-up s med (min-max) | median CPU % | wall diff vs base |
|---|---|---|---|---|---|---|---|
| baseline | 7 | 7/7 | 12.7 (11.0-15.2) | 9.8 (8.5-12.4) | 2.8 (2.5-3.0) | 96.0 | - |
| no-session-persistence | 7 | 7/7 | 12.5 (10.5-13.3) | 9.3 (7.8-10.7) | 2.8 (2.5-3.2) | 99.0 | -0.3 s; spread wider than diff: no measurable gain |
| short-system-prompt | 7 | 7/7 | 10.4 (9.3-11.7) | 7.3 (6.6-9.1) | 3.0 (2.6-3.6) | 96.0 | -2.4 s; spread wider than diff: no measurable gain |
| setting-sources-empty | 7 | 7/7 | 12.0 (10.8-12.9) | 9.3 (8.0-9.9) | 2.9 (2.6-3.2) | 99.0 | -0.7 s; spread wider than diff: no measurable gain |
| strict-mcp-config | 7 | 7/7 | 11.6 (10.0-16.9) | 8.4 (7.3-14.4) | 2.8 (2.5-3.5) | 97.0 | -1.1 s; spread wider than diff: no measurable gain |
| disable-nonessential-traffic | 7 | 7/7 | 11.8 (9.3-15.9) | 9.9 (7.3-13.7) | 2.1 (1.9-3.9) | 100.0 | -0.9 s; spread wider than diff: no measurable gain |
| disable-autoupdater | 7 | 7/7 | 11.8 (10.9-13.5) | 8.9 (8.2-10.2) | 2.9 (2.6-3.3) | 99.0 | -0.9 s; spread wider than diff: no measurable gain |

## Verdict

- Winners: none. In all 12 cells the spread of wall time is wider than the difference from baseline: no measurable gain at n=7.
- Weak signals, not winners: `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` cut start-up by about 0.5 s (reply) and 0.7 s (vetter), the only variant that moved start-up in both prompts; its start-up ranges barely overlap the baseline's on the reply prompt. Short system prompt cut the vetter's model turn by 2.5 s but raised the reply's by 1.9 s, so it is noise or prompt-dependent.
- Start-up is about 2.8 s of a 10-16 s call; the model turn is the rest. No flag shrinks it much.
- Breakers: none. All 98 calls exited 0 and returned the expected JSON shape.
- Load was 85-100 percent busy throughout, so the PC was saturated; the spread may hide small gains.
- Total calls made: 98. Spend limit held.
