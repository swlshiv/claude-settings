# The glossary meets the owner halfway

## The ruling

Owner, 2026-11-01 18:46 CST: a session reads what the owner types by meaning, and the glossary keeps one name per thing. The owner's statement, verbatim:

```
"while i want to keep a strict glossary, if the word i say doesn't match the word u know of an item in the repo, but semantically they are synonyms, you need to be able to catch that breadth ... i'm not saying ur glossary shd be able to expand, it should not have multiple words for the same thing, im saying im human so you need to meet me halfway."
```

Three incidents, all on 2026-11-01:

- He said "test groups" for CI test shards.
- He said "time limits" for CI job caps.
- He said "outcomes based test audits" for the test and CI standard plan, roadmap step `test-ci-standard`.

`lint/check_glossary.py` reads added paths and lines, the glossary table and the rule files. It never reads what the owner types.

`lint/rule_mechanisms.json` maps this rule to check_glossary.py, which holds the Not-name slice of the write half: Not names in added paths, identifiers, anchors, slugs and hook messages, guard case names (`tests/guard/*.py`) and comments of code files. A kept spelling, a platform name, `Fix check` and `(fix check)` are cut from a case name or comment before it is read, and so is a repo file path or a record slug that a comment cites. Docstrings, strings and Markdown are a reviewer read. The compliance check (`lint/compliance_probes.py`) does not read comments or case names, and does not flag a backticked Markdown slug that names a record the checked repo tracks. The read half is a judgment read.

Owner, 14:28 CST Dec 21, 2026, typed in the spawn-model-pick lane's chat, "approved", to the option "Build both now" (Gain: the gates land sooner. Lose: the false alarms are unmeasured, and a plan that restates a row as history would fail): the check judges Not names in added case names and comments. Cause: a reviewer, not a check, found Not names in case names and comments of two merged PRs. Measured with the built check on every code file of the change's tree at c93dbfbf0aa: 897 findings in Python comments and 166 in other code comments. Case names, measured at origin/main fc6a16c: 124. Only added lines are judged, so history needs no baseline.

The rule has copies: the style file serves replies, and the GLOSSARY.md header serves table readers.

Why: the owner should not have to learn the vocabulary. The glossary stays one name per thing.

Kind: process
Home: rule:speak-one-name-per-thing
