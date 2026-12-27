From the CI speed lane, @@NOW@@. Please rewrite card 1396 in place with this text. I ask the same in my chat now. A refuter (agent abdc1319b5c399f1f) read it.

Title: How long may a CI download show no progress before it is stopped and tried again?

Goal: a hung download in CI does not hold a merge queue.
Problem (rule): After how many seconds without progress may git stop a CI download and try again, since decision hang-stop keeps each new number that stops a run for you?
Based on (measured): of 2,730 checkouts on 2026-12-25 the longest healthy one took 81 s in all, and each longer one was a hang of 488 s or more (scratchpad qs/checkouts.py).
Based on (read): 600 s is the default in use, and you have not approved it for CI (docs/decisions/hang-stop.md:34 on lane/checkout-stall-stop).
Based on (measured): a hang held claude-settings' queue for 27 minutes and banchi's for 42 minutes today (runs 51761596253 and 51768842180).
Departs from: 600 s in both repos - the number you pick, in claude-settings, banchi and each repo that takes the lines.

Option 120 s (recommended). Gain: A hang costs about 2 minutes, and no healthy checkout measured today would have been cut. Lose: A download that is silent for 2 minutes and would recover starts again, and three in a row fail the job. Source: (measured 2026-12-25, longest healthy checkout 81 s)
Option 60 s. Gain: A hang costs about 1 minute. Lose: A slow but healthy download may be cut, since the four slowest spent 68 to 80 s in the download. Source: (measured 2026-12-25, refute-logs)
Option 600 s. Gain: No slow download is ever cut. Lose: One hang costs about 10 minutes, and three in a row about 31. Source: docs/decisions/hang-stop.md:34

Nothing waits on it: the stop at 600 s is being repaired now. Today it fires only by luck, because a stuck server still sends 1 byte a second.
