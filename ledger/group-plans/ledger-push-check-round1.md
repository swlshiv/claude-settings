# PR 4251 round 1 review: FAIL (head fee576291f, against origin/main)

Must fix, each with a red case first:
- F1 (bypass): lint/check_ledger.py about :119-120 `parse_item` keeps only bare PR numbers. `<repo>#<n>` is read as another repo's PR, so `swlshiv/claude-settings#3354` and `claude-settings#3354` (this repo, closed) pass L3, while `PR 3354` refuses. Fix: judge entries whose repo part is this repo. Case in PrReadTests.
- F2 (remedy conflict): about :292-293 the SHAPE remedy says "or delete it"; about :356-357 L5 refuses that delete. The real open sheet has 61 bullets that start with an id-shaped word and carry no field. Fix: the SHAPE remedy names the owner-decisions sheet and `--dropped <word>=owner <time>`. L5 keeps counting these lines.
- F3 (cite is format only): about :65 and `has_cite` (about :191-200). "the decision was" and "PR 99999" pass. Fix: a decision cite must name a file in the base tree's docs/decisions, read in the one cat-file batch the check already makes; the record says a PR cite is checked for not-open only.
- F4 (L4 refuses a correct shrink): about :164-170 keys a non-item line by its first 60 bytes, so a plan line cut from 3,000 to 2,500 bytes with new opening words is refused "grew from 0". Fix: ratchet per file on the summed excess over 2,000 bytes.
- F5 (ruled step not built): the approved 42d L3 change, "refuse a PR field that drops a not-open PR while the id stays open" (ledger-push-rules-holes-plan.md, Fix line). Base `PR 3354` to head `PR none` is clean today. Build it.
- F6 (Sim Manager's pick after the reviewer's Input Needed; the record already says "the done sheet only grows", which nothing enforces): the push replaces the whole tree, so a base file the folder lacks is deleted. Add: (i) the done sheet and the owner-decisions sheet are append-only against the base (a base line missing at the head refuses); (ii) a base file absent from the folder refuses unless named with `--dropped <path>=<cite>`. Cases: a deleted done sheet, a deleted owner-decisions sheet, a deleted owner line, an absent base plan: each refuses; a named drop passes.

Nits, fix in the same pass:
- N1 record vs code in docs/decisions/gripe-loop.md: name every UNKNOWN source (merge read, base read about :307, handoff about :245, transcript about :261); "Git starts: one" covers the check only, say what bin/push-ledger starts; restore the dropped `Home: rule:questions-go-to-owner` line or say why it went.
- N2 about :286 skips any line starting with `#`, so `#3354 closed` passes SHAPE: skip only real headings (`#` followed by a space, or `##`...). A `--dropped` for an id that is not gone is refused.
- N3 the L5 remedy (about :357) names the owner-decisions sheet and `--dropped id=owner <time>`.
- N4 `--transcript`: require the transcript's basename to equal the handoff's session id. The L1 remedy says "move it out of the ledger folder", not "delete it".
- N5 a folder with no README.md refuses in the check (not a crash in bin's blob()); `ledger_files` and `tree_of` treat a symlinked folder the same way (refuse it).
- N7 name `restart/` under Unguarded in the record (a plan moved there leaves L2); docs/decisions roles.md about :197 quotes "that file" where the record now says "that sheet": fix the quote.
- N8 the record says the 3.5 bytes per token behind FILE_CAP is unmeasured.

Not a finding: `check_red_run` shows OBSERVE on 23becb9 only; no fix without a history rewrite, so none.
