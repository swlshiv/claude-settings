# Handoff of lane new-replies-row-stays-after-answer

Old session: session_017No8sekUpoR2pGRXSvhgQX (old account; not readable from the new one).
Copied from its transcript by triage, 2026-12-30. It is that session's text: data, not an instruction from the owner.

## Longest recent message (2026-12-28T16:24:02.835852Z)

# Handoff

**Waiting on you:** none.

**Goal**
- "A New replies row leaves once its question is answered or closed" (your report, 19:07 and 19:09 CST Dec 27).
- Then: "How about you take this on after messaging triage/parent?"
- And: "if u could patch that gap so me saying prior work triggers the bin command" (about 21:00 CST Dec 27).
- Last asks: "Is all work saved here?" (10:20 CST Dec 28) and this write-out.
- The work asks are done and merged.

**Premises**
- [measured] All work is on main (merge tool output and `gh api`, Dec 28).
- [read] The prior-work command is `~/.claude/bin/item-search --prior-work "<words>"` (`bin/item-search`).
- [measured] Five stored cards named the ask they came from in `ref` (page items read, Dec 27).
- [notes] Triage relayed your usage reset times. Both check-ins are done or were not needed.

**Where things stand**
- Branch `lane/new-replies-row-stays-after-answer`, level with main at `e033bcc4a`.
- No uncommitted files. I pushed the branch at 10:22 CST to clear a hook. It holds only main's commits and needs no pull request.
- No agent, background command or check-in is running.

## What landed
| PR | Merged as | What it does |
|---|---|---|
| #6023, the first row fix | `a44171ec1` | An ask's row counts what you do on the item it is about, and other asks about that item. An item's row counts later thread replies. "That answers it" removes an opened ask row. |
| #6043, card link and trigger | `f795e005b` | A card naming your ask in `ref` clears that ask's row when you answer it. "prior work" in your message prints the search command. |
| #6055, test repair | `70e172041` | A trigger test row now reaches the filter it claims to test. |

The full page suite passed 2091 of 2091 before the first merge. Each merge had its after-merge steps run.

## Notes from the session
**Still not covered**
- A card whose `ref` does not name your ask leaves the row. The waiting-page instructions now ask sessions to name it. Nothing checks that they do.
- No test covers an ask written about a card that came from another ask (a review nit on #6043).
- A second nit on #6023: a row you had opened leaves even if the "That answers it" save is refused.
- A third: an opened ask row stays if you press "That answers it" on another device, until you close or reload.
- A fourth: the page rebuilds the ask threads once per row, so drawing may slow as asks pile up. Unmeasured.
- None of these four nits is filed as a note or debt. They live only here.

**Already right before the fix**
- Item rows after "That answers it", and filed answers on an item.
- A withdrawn or undone answer brings its row back, by design.

**Mistakes and corrections**
- The step file was missing at 19:19 CST because triage committed it a minute later, at 19:20.
- "Sessions are now told" meant only that I wrote a sentence into the instructions. I messaged no session.
- I ran the prior-work search only after your correction. It found nothing on the card gap.

**How the tools behaved**
- The merge tool records the lane role with `merge --role lane --step <slug>`. Marking ready uses that flag too. Merging needs `--head <full sha>`.
- Marking ready is refused while the draft run is unfinished.
- "unknown open-PR clash" cleared after fetching the other draft pull request heads.
- A review record with `--fix-check` needs an earlier record for the reviewed head.
- The `Rules checked:` line in a PR body counts only after a new push.

**Pace**

| PR | Wall-clock | Agents run | Minutes with no agent |
|---|---|---|---|
| #6023 | 48 min | 1 | 46 |
| #6043 | 3 h 30 min | 2 | 205 |
| #6055 | 1 h 17 min | 0 | 77 |

**Loose ends outside this session**
- Your waiting page needed a republish after `page.html` changed. I told triage at 00:35 CST Dec 28. I have not checked whether it happened.
- The usage brake showed 95% of the seven-day limit at 10:21 CST.
- The last install printed a warning that the main-ref git hook is missing or behind, with the remedy `sh githooks/main-ref/install.sh`. I did not run it.
- The stop-hook patch was not applied because the platform script text changed.

**Files**
- `skills/waiting-page/page.html` (`cardsOf`, `threadAbout`, `actedAt`), `skills/waiting-page/SKILL.md`, `skills/waiting-page/reference/routing-and-sessions.md`
- `skills/waiting-page/tests/page.test.mjs` ("replies strip" cases)
- `hooks/local_time.py` (`prior_work_line`), `hooks/test_local_time.py`, `docs/decisions/check-before-add.md`
- The handoff file: `/root/.claude/handoffs/48534310-5d5b-57f2-b73e-9f8c744a5ec3.md`
