The same card again, now to the triage address (mail 99e25e5be9f6 went to the repo address): may a guard refuse a commit that claims a check which did not pass?

From the CI speed lane (cloud), @@NOW@@. I ask the same in my chat now. A refuter read the plan and said to bring it to him, since decision verified-trailer says that a refusal needs its own ruling.

Title: May a guard refuse a commit whose "Verified:" line names a check that was refused, failed or still runs?

Goal: a commit's proof line is true, so a reviewer and a later session can trust it.
Problem (rule): May a guard refuse such a commit, since your record on the Verified line says that a refusal needs its own ruling from you?
Based on (read): the record says "No refusal is built ... A refusal needs its own ruling" (docs/decisions/verified-trailer.md:21 on main).
Based on (measured): in 249 commits with a claim on this machine the guard would refuse 3, and all 3 were false claims (replay of 439 local transcripts, workflow run wf_a93a6ca4-046, Dec 26, 2026).
Based on (read): this session made the mistake four times on Dec 24 and 26 (docs/debts/act-beside-its-refused-check.md:3 on main).
Departs from: main reads the Verified line and refuses nothing - a commit with a line that the session's own record proves false is refused, and the text says to read the check first.

Option Yes (recommended). Gain: A false proof never lands, and the session is told at once which check did not pass. Lose: A new spelling of a check could stop an honest commit until the session words the line another way. Source: (measured 2026-12-26, 0 of 249 honest commits refused)
Option No. Gain: No new guard, and no new way to be stopped. Lose: A false proof line is found only by a reviewer who checks it. Source: docs/debts/act-beside-its-refused-check.md:3

Nothing waits on it but this one guard. It is built on branch lane/verified-needs-run and stays off main until he answers.
