# Mechanize shared savings across routes: brief and plan (Plan opus, 10:35 CST Dec 2, 2026)

## Brief, word for word

Plan only, no edits. Repo: C:\Users\ShivamSemwal\Clones\claude-settings (branch main; do not switch; `git fetch -q origin main`, then `MSYS_NO_PATHCONV=1 git show origin/main:<path>`). Read docs/map/ first, then docs/decisions/shared-savings-mandate.md whole.

The owner's words (Dec 2, 2026). 09:49 CST: "so it's more like there's gaps my *shared savings* in a sense of wanting the right outcomes applied everywhere should've filled this and it didnt". 10:27 CST, on my answer that each check "was built for one place and not called from the others": "so how can we further mechanize shared savings to clear these gaps".

The gaps that bit, each a check built for one route and never called from a sibling route:
1. hooks/question_form.py vets a question to the owner against past rulings (decision and debt records, the ruled store). A plain statement to a lane about what a rule does (a SendMessage) gets no such check; hooks/sendmessage_state.py runs a past-ruling check, a wording judge and a busy judge. A session told a lane a false thing about a rule twice in one day.
2. The session handoff (hooks/precompact_handoff.py, hooks/guard_handoff.py) has a size limit, a whole-rewrite rule and a drop check. A session's ledger sheets (Markdown outside the repo, pushed to a branch by a script) had none: one line grew to 126 KB of stacked history.
3. The owner's prose rules (rule speak-rewrite-superseded-in-place; skill fresh-prose) bind tracked records; plan files in the ledger were never checked: 11 of 52 rule restatements audited were false against main.
4. Time stamps: rule message-time-matches-clock (hooks/guard_merge.py written_time_hit) checks a stamp in a message; a sheet write got no check.
5. Agent fan-out: rules say fan out in parallel; a session did independent work in sequence.

Task: design how to make "one home per capability, called from every route" mechanical, so that when a check exists for one route, its sibling routes either call it or are listed as a known gap. Weigh at least: (a) a route registry: one table of the routes by which text or acts leave a session (question box, reply, SendMessage, brief to an agent, record edit, ledger write, handoff write, PR body, commit message) against the checks (past-ruling, time stamp, size, rewrite-in-place, word-for-word quote), with a test that fails when a check's record names a route the table marks uncovered and no debt names the gap; (b) a rule for every new guard's record: it lists the sibling routes and says called, or debt; a lint reads it (extend the existing rule audit, lint/test_rule_audit.py, or the hook catalog, docs or lint for it); (c) moving each check's core into one function that takes text and a route name, so adding a route is one call; (d) something better. For the pick: home (extend an existing home; rule building-one-home-per-capability), cost per tool call (rule outcomes-mechanize-rules: never a new process on every tool call; a log needs a named reader), false-alarm risk (rule verification-cry-wolf-guard-is-spent; guard-guards-mistakes-only), the red test that proves it, and the first two gaps to close with it. Say what already exists that is close (the hook catalog, docs/decisions/hook-catalog-page.md; the rule audit; stamp.json) and why it did not catch these.
Rulings to weigh as arguments: shared-savings-mandate; building-guard-needs-incident (met, five incidents above); the owner's 09:33 words "why are my words allowed to get twisted to where something i never consented to gets quietly included/excluded in builds" (a build adds nothing beyond his words without a question first).

Report at most 40 lines: what exists, the pick and why the others lose, each change with home, cost and red test, risks, and open questions for the owner as options with a recommendation.

## Plan, word for word

**Plan: make "one home per capability, called from every route" mechanical** (read-only; nothing edited)

**What exists, and why it missed**
1. `lint/rule_audit.py` + `lint/rule_mechanisms.json` hold one row per CLAUDE.md anchor, keyed by rule and never by route. The docstring says a citation is not coverage and that other surfaces are "ungoverned here". Guard names `past-ruling`, `handoff-too-big` and `message-time-matches-clock` are not anchors, so they have no row.
2. `docs/catalog.md` (`lint/hook_catalog.py`) has one row per hook registration, with text from the docstring. It says what runs on which tool, not which check covers which route.
3. The where-else judge (`merge/merge.py` `where_else_landed`) asks the right question at merge, but it prints candidates only, names repo paths, and forces no debt. Ledger sheets are outside the repo.
4. `hooks/answered_claims.py` `TEXT_FIELDS` is the only route table today: four send tools mapped to a text field, read by two guards. It has no question box, record edit, sheet, handoff, PR body or commit.
5. Past-ruling already has two homes. `question_form.past_rulings` reads records and the ruled store for a model judge. `sendmessage_state.past_ruling_hit` is a regex that fires only on a "settled"-type phrase plus a cited decision. Gap 1 is that second, narrower home.
6. `.github/stamp.json` and `actions/stamp`: I saw the file list only and did not read them. They stamp tracked records on a PR, and a sheet is not tracked.

**Pick: (a) the table, fed by (b)'s forcing step, with (c) done only per gap closed**
- (b) alone loses: `check_ruling_kind.py` checks only records a diff touches, so the five existing checks would never be gridded, and trailers across 325 records give no single view.
- (c) alone loses: it makes a call easy, but nothing goes red when the call is missing, and moving five cores at once is a large diff with no failing test behind it.
- (d) widening the where-else judge loses: it is a model, print-only, and varies run to run. Keep it as is.

**Changes**
- **C1, the table.** New data file `lint/route_checks.json`, read by a new function in `lint/rule_audit.py` in the existing CI step.
  - Shape: rows are the five checks you named, columns are the nine routes.
  - Cells: `called: <test id>` (resolved by the existing `citation_problem` and `link_problem` against the check's home), `debt: <slug>` (the file `docs/debts/<slug>.md` must exist), or `na: <reason of 8+ words>`.
  - Cost: nothing per tool call, CI only.
  - Red tests in `lint/test_rule_audit.py`:
    - an empty cell fails and names the check and route;
    - a `debt:` with no debt file fails;
    - a new route column fails every row until each has a cell (the sibling mechanic);
    - a `called:` test that does not import the check's home fails;
    - a pinned count of debt cells, as an equality like `UNMECHANIZED_EXPECTED`, so a deleted debt fails;
    - every `TEXT_FIELDS` tool maps to a route.
- **C2, the forcing step.** A change that adds a guard rule name (`rule_audit.guard_rule_names`, head against base, as `check_ruling_kind.py --base` does) must add a table row or an `acts_only` line with a reason.
  - Cost: CI only.
  - Red test: a fixture head adds `refuse(..., "x", ...)` with no row, and the lint fails naming `x`.
- **C3, gap 1 (first to close).** In `hooks/sendmessage_state.py`, when a message names a rule id or record slug, add `question_form.past_rulings(message, cwd)` candidates to the existing wording-judge prompt. Fold `past_ruling_hit`'s own store read into that one home.
  - Cost: no new process and no new model call, since the wording call already runs on every send. The git reads run only on the cue.
  - False alarms: start with `record()` only, measure on a labelled set as `lint/prove_route_judge.py` does, then switch to `refuse()`. The log's reader is `lint/guard_log_report.py`.
  - Red test: the two incident messages refuse, and true statements pass.
- **C4, gap 4 (second to close).** In `hooks/guard_merge.py` `_written_texts`, add one branch: a Write or Edit whose path matches `search_claims.SHEET_FILE_RE` (the existing home of the sheet path) yields the stamps of the new text.
  - Cost: one regex per Edit or Write, and one clock read on a match.
  - False alarms: low, because only a stamp more than one minute ahead of the clock refuses and old stamps pass.
  - Red test: a `tests/guard` case where a sheet edit stamped 10 minutes ahead is denied and one behind passes.
- **Gaps 2 and 3** enter the table as `debt:` cells. **Gap 5** is an act, not a text route, so it stays `unmechanized` in the `parallelism-*` rows and the table does not claim it.

**Risks**
- A lazy `na:` reason passes; the lint checks length, not truth, the same limit as `unmechanized` today.
- C3 is a model judge on every cued send, so it must fail open and be measured before it refuses.
- I could not see a sheet, the two incident messages, or the script that pushes sheets; that script is not on main. C3 and C4 each need one sample first.
- Mandate clause 7 ("No size budget and no growth check") argues against closing gap 2 with a size limit.

**Open questions for the owner**
1. Table scope: (A, recommended) the five checks and nine routes you named, nothing more; (B) every guard that reads text.
2. Gap 2: (A, recommended) check rewrite-in-place on a sheet line, with no size number, per clause 7; (B) a per-line byte cap as a backstop, like the handoff limit.
3. C2: (A, recommended) new guard names only; (B) sort every guard name on main now.
4. The sheet-push script: (A, recommended) bring it into the repo so the route has a home and a test; (B) leave it outside and guard only Edit and Write.
5. Gap 5: (A, recommended) leave it unmechanized and outside this table; (B) a separate design.
6. Hand the where-else judge the route list so it prints uncovered routes: (A, recommended) not now; (B) yes.

### Critical Files for Implementation
- C:\Users\ShivamSemwal\Clones\claude-settings\lint\rule_audit.py
- C:\Users\ShivamSemwal\Clones\claude-settings\lint\test_rule_audit.py
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\sendmessage_state.py
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_merge.py
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\answered_claims.py
