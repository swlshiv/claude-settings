# Concept page build: shared brief (Roles lane, 09:03 CST Nov 29 2026)

Each builder gets a concept id in its prompt and reads this file for the rest. Builders run Sonnet and write their own model in the attribution line.

## Input
`/Users/shivinate/Developer/claude-settings-group-plans/<id>-members.md` holds:
- the purpose line
- the test line
- the `## Members` lines, in order

## Task
In your own worktree, from a fresh `origin/main`:
1. Make branch `concept-<id>`.
2. Write `docs/concepts/<id>.md` in the shape of `docs/concepts/roles.md`:
   - `# Concept: <id>`.
   - One purpose paragraph of 2-4 plain sentences, built from the purpose and test lines. Add no owner words and no claims beyond them.
   - `## Members`, copied exactly from the members file.
3. Run `python3 lint/hook_catalog.py --concepts` to write the generated block. Do not hand-edit that block.
4. Keep a member that renders `unknown: record <slug> has no ruling section`: it stays a member. Drop a member only if `--check` fails on it, for example a slug with no record or store entry, and name it in the report.
5. `bin/ste-changed` takes a base argument: `bin/ste-changed origin/main`.
6. Add the `## Rulings` heading and the empty marker pair, the way roles.md has them, before you run `--concepts`.
5. Commit. Open a draft PR with `gh pr create --draft --repo swlshiv/claude-settings`. Its body says:
   - what the page covers
   - the member count and `wc -c` of the page
   - any dropped member
   - `🤖 Generated with [Claude Code](https://claude.com/claude-code)`

## Checks
Each must PASS on the pushed head:
- `verdict python3 lint/hook_catalog.py --concepts --check`
- `verdict python3 lint/check_glossary.py`
- `verdict bin/ste-changed`

A record over 40 KB is not your call. Report its size instead of splitting it. Do not mark the PR ready, and do not merge.

## Report
Cap it at 8 lines:
- the PR number and head sha
- the bytes
- the three verdicts
- any dropped member
