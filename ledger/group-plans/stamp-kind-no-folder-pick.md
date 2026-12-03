# Pick: the merge tool crashes on a stamp kind with no `folder`

Repo: C:\Users\ShivamSemwal\Clones\claude-settings (read origin/main with `git fetch -q origin main` then `MSYS_NO_PATHCONV=1 git show origin/main:<path>`; no edits, no branch switch).

## Question

`~/.claude/bin/merge 1161 --confirm` in the banchi repo exits 1 with KeyError 'folder'. merge/merge.py:2500 (`is_record`, inside `claim_only` at :2478) reads `k["folder"]` for every kind of the repo's .github/stamp.json. Banchi's config has `"format": "heading"` kinds with `"file": "docs/specs/code-cards.md"` and no `folder`. It blocks every banchi PR that has a claim commit. What should merge.py do?

## Facts read on origin/main

- actions/stamp (the shared stamp tool) documents a third config shape, `"format": "heading"`, whose kinds hold `file` and no `folder`: actions/stamp/README.md :166, :180, :222; actions/stamp/examples/heading.stamp.json :39; PR 135 "Add banchi's heading format to actions/stamp", merged Sep 24, 2026.
- actions/stamp/stamp.mjs:43-54: `loadConfig` hands a `format: "heading"` config to `headingFormat.normalizeConfig` and requires `folder` only for the other shapes.
- merge/merge.py `base_stamp` (:2447) loads the config with no shape check. The lane found no other unguarded read of a kind's folder (hooks/agent_brief.py:75 and lint/check_layout.py:171 use .get).
- docs/notes/llrcc-claim-only-keyerror.md records this KeyError as dead code; that is now stale.
- Owner ruling in force: "a repo changes to fit a shared tool, never the tool to fit a repo". A change to the shared tool that every repo gets alike, with no repo named as its reason, is not widening.

## Options

- (a) `is_record` reads both documented shapes: a path under `folder` for a frontmatter kind, a path equal to `file` for a heading kind. Any other shape is refused with one plain reason that names the kind and the two shapes. Same split as stamp.mjs:51-54.
- (b) Refuse any kind with no `folder` with a plain reason. Banchi stays blocked until it changes a config the stamp tool documents as valid.

## The session's lean

(a). The first lean was (b), on the premise that the `file` kind was banchi's own drift. That premise is wrong: the shape is the shared stamp tool's own documented format, so merge.py is the part that is out of step with its own tool. (a) is not widening for one repo, since the shape already ships for every repo.

## What to judge

Is (a) right under the owner's ruling, or is it widening in disguise? Is there a simpler or safer route (for example, merge.py asking the stamp tool's own loader which paths are records, so there is one home for the shapes)? What does (a) risk in `claim_only` (a claim commit judged as touching only records when it touches a heading file that also holds other text)? One verdict.
