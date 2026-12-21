# Merge tool texts name the batch route

**What.** The merge tool still prints removed things.
- Stale text: `LANE_LINT_REMEDY` and a comment tail in the merge tool say "join it to a batch". The draft step message says "a run resumes at the wait".

**Where.** The merge tool's script, in the texts named above.

**Retire.** Reword each text to the per-lane flow. Check: a case in the merge tool's test file that finds none of the named phrases in the merge tool's script. Red on the current text, green after the fix. (The cite half of this debt closed with the retirement of the batch-CI decision. Owner ruling, 21:05 CST Dec 16, 2026, on option 2 "Drop the brake in code": "this sounds largely correct? it's not even relevant for abtching anymore either right".)
