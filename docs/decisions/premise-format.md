# A premise names its source

## Question

How does a session write down a fact its work leans on, so that a weak source is checked before anyone acts on it?

## Ruling

A premise is a statement, not a fact. It is one line: `- P<n> [<kind>] <statement>. Source: <where>. Checked <date or never>.` The kind says how far the source is trusted. The kinds, strongest first:

| Kind | Means | Strength |
|---|---|---|
| `ruling` | The owner said it. Quotes his words, with the date and time he said them, and names its home: a record that resolves (a decision, debt, step or ruling slug, or a file path some branch holds). `NO HOME YET` stands only with the branch that writes the record. | Strong |
| `measured` | A command ran and showed it. Names the command, the time, the commit, and the log while one exists. | Strong while the commit is current for the files it covers |
| `read` | Read in a file. Names `path:line` and the commit. | Strong while that file has not changed since the commit |
| `notes` | From a handoff, a summary, a digest, memory, a brief, a roadmap note, or an agent report not yet checked. | Weak |
| `assumed` | No source. | Weak |

- Every fact in a compaction summary counts as `notes` until checked.
- A `read` or `measured` premise goes stale when its files change. Run `git fetch origin` first. Cheap check: `git log <commit>..origin/main -- <path>` and `git log <commit>..HEAD -- <path>`. Both print nothing when the file has not changed on origin/main or in this checkout. If the fetch or either command exits non-zero, or origin/main is missing, the check is unknown, never fresh.
- Act on a weak or stale premise only after a check upgrades it. A check that confirms a premise rewrites its line with the new source and date. A check that refutes it deletes the line or replaces it with the true fact and its source. Keep no "was wrong" note. Fix the same fact in any brief, decision or plan that holds it. If work already rested on it, say so under Deviations in the next report.
- A premise that becomes a ruling moves to its home. The premise line then cites that home as `ruling`.
- A `ruling` premise whose Source resolves to no record is refused when the handoff is written (rule `handoff-ruling-home`, `hooks/guard_handoff.py`, `handoff_ruling_hit`). It judges a premise a write adds or changes; a ruling left as it was passes. A Source resolves when a token of it is a file under the repo's decision, debt or plan folder (`lint/layout.py`, read at the checkout root), `roadmap/data/steps/` or `roadmap/rulings/` that some branch's tree holds, or a slug of one such file (one word is enough, as in `lease`). A path to code or to `CLAUDE.md` is no record. `NO HOME YET` needs a named branch, not `TBD`. A Write is compared with the handoff on disk, an Edit with its own before text. A PR number or URL alone is no record. The check allows the write when an import fails, or when the checkout is not a git work tree. The reader is `ruling_home.resolve_values`, the one reader of whether a path is held (decision `shared-savings-every-surface`, slice S3; owner page item 1160, pick A, 18:55 CST Dec 11, 2026). Mistake it stops: a ruling kept only in a handoff (the 13:13 CST Dec 6 over-ask). Proved by family `handoff-ruling-home` in the guard cases. Cost: a scan of the premises on each handoff write, a read of the handoff on disk for a Write, and, when a ruling premise is new or changed, a `resolve_values` call per text judged, which starts git processes (unmeasured). No new log, hook, file or process; a refusal writes its `guard.log` line only (unmeasured).
- A kind outside this table is weak: the handoff reorient lists it with the weak ones.
- One home. The table above is the meaning of each kind. `PREMISE_KINDS` in `hooks/swlshiv_precompaction.py` is the list the parser reads. The kinds run strongest first, and the first one is the kind a compaction reorient leaves out of its list. An installed prompt cannot point at `docs/decisions/`, so `hooks/precompact_handoff_prompt.md` lists the kinds itself. `hooks/question_form.py` imports `PREMISE_KINDS` and checks each `Based on` line of a question against it, so the question prompt lists none. `case_premise_kinds_one_home` in `hooks/test_precompact_handoff.py` keeps `PREMISE_KINDS` and the handoff prompt equal to this table. Class `QuestionReviewer` in `lint/test_settings_matcher.py` keeps `question_form.PREMISE_KINDS` equal to it.

Owner, 2026-10-21: the handoff holds the premises. Raw evidence lives in the record that uses it.

Reason: after a compaction every belief arrives with no source, so a guess reads like a measurement.

Kind: process
Home: hooks/swlshiv_precompaction.py
