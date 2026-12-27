# Lane `lane/strict-exceptions`: the list of named exceptions that a strict run reads

Read common.md first. Design: decision `strict-run`, section "The exception list (lane 2)" and its red cases. This lane builds the reader and lands it with an EMPTY list. It adds no row.

Files: lint/compliance_exceptions.json (new), lint/compliance_probes.py (`strict_child`, `judge` and what they call), lint/test_compliance_probes.py (class Strict or its neighbour), docs/decisions/strict-run.md, one sentence in skills/compliance-check/SKILL.md ("The strict command").

The owner's words, to go into decision strict-run beside his 19:11 CST words. Typed at 19:32 CST Dec 24, 2026 to the Mac compliance session 7268413f, relayed by mail bce6f10dcfad and dea1edf22dd8: "as long as we've been able to split the test as much as we can / particleize it as much as we can and map tests as best as we can ie after two refuters have looked at how the server's setup and th etests that run and at the frequency they run and those all are of consensus that this needs to occur then ok ill allow a named execption". The Mac session read it back to him as: degen's server/api.py and server/db.py by name, after the split, the map and two new refuters who agree; no other file and no other repo.

What to build:
1. The file: a JSON list. Each row has `row` (exact group and item), `grade` (the one grade it excuses), `repo` (a name in docs/children.txt; `all` stays refused until the owner rules on it, which the decision lists as open), `reason`, `grant` (his words, date and time). For `test-pick` `shared`, a row also has `paths`: the exact files it excuses. A new shared file, or a listed one with another grade, is still a miss.
2. `strict` reads the list from the parent only, never from the child. An excused line prints as `excepted: <line> (grant <date>)`, so the reader still sees it, and it is no miss.
3. Strict fails on: a row name it does not know, a repo not in docs/children.txt, an empty or undated grant, a missing `paths` where it is needed, a row whose item now passes (a stale row, named with the remedy "delete the row"), and a file that is not valid JSON. With an empty list, every verdict stays as it is today.
4. The two older exemption forms keep today's reading: a child's own exemption counts as a miss.

Red cases: those the decision lists for lane 2, plus a row for one repo that must not excuse another, and a row for api.py that must not excuse media.py. Green controls: a repo that passes on exactly one listed row, and an empty list.

Added 19:53 CST, for decision strict-run (agreed with the session that holds degen):
- State the four conditions that his 19:32 CST words set: the tests are split as far as it goes; the tests are mapped; two refuters have looked at the server's setup, the tests that run and how often they run; both agree that the exception is needed.
- "server/api.py and server/db.py by name" is a session's reading of his words. Write it as that, never as his words.
- No degen row exists until both refuters agree.
