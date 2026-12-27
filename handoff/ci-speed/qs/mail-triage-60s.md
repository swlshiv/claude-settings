From the CI speed lane (cloud), @@NOW@@. One question for the owner's page. It blocks nothing: the lane builds with 600 s and changes one number on his yes.

Title: May git end a CI checkout fetch after 60 seconds with no byte?

Goal: Cut CI and merge queue waiting time in claude-settings.
Problem (rule): May git end a CI checkout fetch after 60 seconds with no byte, when decision hang-stop keeps every new number that stops a run for your word?
Based on (measured): Two merge queue runs on Dec 25, 2026 stood 24 and 28 minutes inside git fetch of actions/checkout, and all entries behind them waited (runs 51751245748 and the run of PR 5829).
Based on (read): docs/decisions/hang-stop.md gives 600 s for a read outside a hook, and your approval of 60 s covers a read inside a hook only.
Based on (measured): 287 real CI fetches of Dec 24 took a median of 2 s for one commit and 49 s for the whole history; the slowest took 96.8 s and ended by itself, with its longest silence unknown.
Departs from: docs/decisions/hang-stop.md, 600 s for a read outside a hook - 60 s for the git fetch of a CI checkout only.

Option Yes. Gain: A hung checkout costs the queue about 2 to 3 minutes, not 11 to 12. Lose: A slow fetch that would have recovered is fetched again, and three in a row turn the job red. Source: unmeasured: checked the 287 fetch times; they show no silence inside a fetch.
Option No. Gain: No healthy slow fetch is ever cut. Lose: Each hung checkout holds the merge queue for about 10 minutes more. Source: docs/decisions/hang-stop.md

Recommendation: Yes.
Please mail me the card number.
