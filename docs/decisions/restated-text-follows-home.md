# Restated text follows its home

## The ruling

- **Plan agent and refuter.** owner, 2026-11-25 10:25 CST: said the change might be huge, so send an Opus plan agent and a refuter too. He expected it to be mostly Haiku workflow work.

- **Style ask as a shared space.** owner, 2026-12-11 21:26 CST: the style ask must be a shared space, implemented everywhere on the front end.

- **Plain writing stays the standard.** owner, 2026-12-12 14:31 CST: the one standard stays plain writing, and the ASD-STE100 words stay in as a nudge. No check refuses on them. This supersedes the owner's 2026-11-02 13:22 CST drop of STE as a named standard. For rule `output-write-in-ste`, it also supersedes the part of restart plan R37 that drops the STE name. The rest of R37 stands. The owner agreed that the five habits (answer first, one idea per sentence, everyday words, one name per thing, nothing nobody asked for) go in the one home, which every check reads. Code checks cannot read prose; see Judges and checks.

- **Rule wording names ASD-STE100.** owner, 2026-12-12 14:39 CST: answered yes to switching the rule's wording to "in the spirit of ASD-STE100".

- **Every writer sees the rule before it writes.** owner, 2026-12-30 23:20 CST, typed in the triage chat: "not a single area of text should be left ungoverned by this rule every single area that text exists anywhere needs this". This replaces the 2026-12-12 14:49 CST ruling, which accepted that a few areas may not be possible. Ruling own-plain-writing-mandate.
- **No grade on prose.** owner, 2026-12-30 23:21 CST, typed in the triage chat: "there won't be no \"grade\" afterwards like there would be on something more binary". A judge or hook after writing is for a place that cannot show the rule first.
- **The goal.** owner, 2026-12-30 23:27 CST: "every word ever written anywhwere should have at some point either by the writer (or worst case by a judge) have gone through a touch of my prose rules". He typed it in the chat of lane plain-writing-mandate.

The answer is a pointer, not a copy: text that restates a rule names the rule's id, and a check or a judge reads the live rule. Built: the agent-file deletion (see Agents) and the delivery of the writing rule (see Coverage). The rest is not built yet.

Premise checked: decision `agent-model-cap` gives haiku to the record-writer, and sonnet to the test-author, the reviewer and the builder. So the owner's expectation of mostly Haiku work holds for record work only. Each `.py` edit is a builder's, and runs the model of the builder row.

## The question

- **Asked: how do briefs follow rulings?** owner, 2026-11-25 10:02 CST: asked how the system keeps briefs in step when rulings change, by automatic update or by a pointer system, so staleness never occurs.

- **Asked: should there just be one shared space?** owner, 2026-12-12 14:25 CST: asked whether there should be one shared space, with the rest deleted and more pointers, as far as that can go.

## The one home

The one home is the `**Output.**` paragraph of CLAUDE.md. Its first sentence is rule `output-write-in-ste` (the one-line writing standard). Who reads it:

- Main session: loads CLAUDE.md at start.
- Agents: load CLAUDE.md. Measured: a local Plan agent and a refuter load it (Plan by the planner; refuter by the coordinator's report). Other agent types: six loaded the global file in the 2026-12-12 probe (see Open premise). builder, designer, design-reviewer and general-purpose: unknown. Cloud: unknown.
- Output style `shiv-stylisms`: the main session only. It keeps the chat-only rules as real text: the question form, hand-offs, times, costs and the report blockquote. Its front-matter `description` stays, because the interface shows it.
- Judges: load nothing. `decision_watch.invoke_model` runs with an empty config dir, `--safe-mode` and no tools (hooks/reply_judge.py:8-10). Code must put the text into the judge's prompt or system prompt.

What a pointer costs a reader that does not follow it:

- Session or agent: about 5 tokens, and nothing is lost, because the text is already loaded.
- Judge: an unresolved pointer is an empty word, so code must resolve it.
- Person: an id with a short gloss (rule `speak-cite-id-plus-gloss`).

## Coverage

Rule `output-write-in-ste` (the plain-writing standard) reaches each writer before it writes:

| Writer | What shows the rule | Home |
|---|---|---|
| Main session | CLAUDE.md at start, and a short pointer on the time line of each prompt turn | `hooks/local_time.py` `WRITING_POINTER` |
| Every agent type, and each agent of a workflow that starts through the SubagentStart hook | The rule's live sentence at start | `hooks/agent_brief.py` |
| Every model judge | The rule's live sentence, in its system prompt, for its own words only | `hooks/decision_watch.py` `reason_rule` |
| Compaction summary and handoff | A line in CLAUDE.md "Compact instructions" | `CLAUDE.md` |
| The plain-diff mod's notes | A pointer in its prompt (a named copy) | `mods/plain-diff/hooks/lib.mjs` |
| A child repo's own model calls and CI bots | A compliance row asks that each prompt holds the rule | `skills/compliance-check/probes.md`, `hand:writing-rule-shown` |

Not reached:

- claude.ai chat, the mobile app and Cowork: only the owner can add the rule there.
- A cloud environment with no setup script: only the owner can add the script.
- Writers inside the harness, such as the WebFetch summarizer and automatic titles: no hook reaches them.

No judge and no grade was added for prose. The two fixed pointers gloss the rule in fewer words and name its id. A test holds the id on the time line.

The live sentence has one reader, `home_sentence` in `hooks/guard_pointer.py`. Cost: a writing line reads `CLAUDE.md` and starts no process (`hooks/test_agent_brief.py` pins the read of `CLAUDE.md`). An agent start adds that read to the read for its principle line. Each judge attempt adds it, so a key failover reads again. A prompt turn adds no file read. Unchecked: no model call has shown that a judge receives the sentence through `--append-system-prompt` under `--safe-mode`. It has not run on Windows.

## The five habits and their anchors

Each habit names its anchor, the rule id that a check or a judge reads. Moved anchors keep their words. None is deleted.

| Habit | Anchor | Now | Action |
|---|---|---|---|
| answer first | `output-start-with-point` | shiv-stylisms.md:13 | move to CLAUDE.md |
| one idea per sentence, plus the STE nudge | `output-write-in-ste` | CLAUDE.md:92 | done in #4702 (owner 14:31, 14:39) |
| everyday words | `style-plain-words` | shiv-stylisms.md:34 | in the home text now (#4702); anchor stays (see the next paragraph) |
| one name per thing | `speak-one-name-per-thing` | CLAUDE.md:88 | already there |
| nothing nobody asked for | `style-cut-narration` | shiv-stylisms.md:14 | move |

PR #4702 has merged (`build/plain-writing-nudge`, merge 623472e4ae). It put one idea per sentence and everyday words into `output-write-in-ste`, and dropped the one-to-three-sentence limit from `style-simple-answer-short` (owner, 2026-12-11 21:50 CST, for a proportion wording). So only `output-start-with-point` and `style-cut-narration` still move. The everyday-words habit now sits in the home, so anchor `style-plain-words` stays in the style. Anchor `style-simple-answer-short` (its text is now the proportion wording, shiv-stylisms.md:22) stays in the style. Owner question (not blocking): does it move with the habits, or does it stay?

## Judges and checks

The ruling that every check reads the five habits cannot hold for code checks. Code checks hold their own constants: `lint/ste_lint.py` RULES, `hooks/question_form.py`, `lint/report_guard.py` and `lint/check_glossary.py`. This is the session's pick, not the owner's. The owner may reverse it:

- Model judges read the anchor sentence at run time, through `rule_audit.rule_text()` and the `anchor_sentences` reader in `lint/rule_audit.py`.
- Code checks keep their constants and cite the anchor.
- A missing anchor fails CI (`check_prompt_rule_ids`) before a judge ships.

Owner question: option a (the pick above), or option b: a new model judge also reads agent reports and records, at one model call each. Recommendation: a.

## Agents

- Deleted now, in 12 agent files: "Keep the report succinct and to the big rocks; the brief may name a size for it." Hooks `agent_brief` `COMMON` gives it at start, whether or not CLAUDE.md loads. So the open premise below does not bind this delete.
- Not deleted yet: "Write plainly (rule output-write-in-ste). Start with the point. No preamble." Delete it only after the probe shows each agent type loads CLAUDE.md.
- Probe (Act 0, owner standing grant of 2026-12-04 23:12 CST): run `claude -p` with a scratch CLAUDE.md that holds a marker word, and a `--plugin-dir` mod that defines the agent type. Check: the type echoes the marker. Types not yet seen: builder, designer, design-reviewer, general-purpose. Plan and refuter are seen. Cloud stays unknown. The probe now blocks PR 4 only. Result, 2026-12-12 (file times 14:54 to 14:58 CST): six types ran (claude, Explore, reviewer, record-writer, test-author, claude-code-guide), and each printed the text after `output-write-in-ste`. The marker check failed. The scratch folder's CLAUDE.md (`Marker: PLUM-7`) loaded in no run: no instructions attachment lists it, no run printed the marker, and every marker answer was MARKER=NONE. The probe's debug log says why: Claude Code does not load a CLAUDE.md from a session scratchpad (debug3.txt, lines 45 and 169), so the retire case cannot run from one. Of the agent types, only the claude type was asked for the marker. The `--plugin-dir` mod (`plug`) holds only `.claude-plugin/plugin.json`; the agent types came from installed agent files in `~/.claude/agents`. See Open premise.
- After the move, answer first and nothing unasked bind agents too, because their anchors move with them. Everyday words bind them too, through the home sentence of `output-write-in-ste`, which already names them. Anchor `style-plain-words` stays in the style.

Departs from: CLAUDE.md's sentence "Rules for replies to me, and not to agents, live in the `shiv-stylisms` output style." After the move, agents follow answer first, everyday words and nothing unasked. This follows the owner's 2026-12-11 21:26 CST ruling that the style ask applies everywhere. Not blocking.

## Order of the pull requests

1. First step (this change): this record, and the big-rocks sentence removed from 12 agent files. Checks: `hooks/test_agent_brief.py`, `rule_audit`, `check_record_slugs`, `stale_cites`, `cheap-lints --diff origin/main`, `check_glossary`, `ste_lint`. This record files owner rulings, so one fresh reviewer reads it before merge (rule `roles-solo-reviews-logic-diffs-only`).
2. Act 0: the Haiku probe above. Not a pull request. Run 2026-12-12, file times 14:54 to 14:58 CST; its result is under Agents and in the open premise.
3. PR 2, the home:
   - CLAUDE.md `**Output.**` paragraph, as one list (rule `speak-never-explain-in-paragraph`). Moved anchors keep their words.
   - `output-styles/shiv-stylisms.md`: one pointer line per moved anchor. Chat-only text stays.
   - `docs/decisions/plain-prose-lint.md` line 8: done in #4702 (owner 14:31 and 14:39 rulings).
   - `lint/test_rule_audit.py:2448`: re-point the `style-cut-narration` assertion to an anchor that stays in the style (decision `test-practices` P12, remold before add).
   - The page-reply judge needs no change for the move. Its `reply_rule()` exists only on `build/reply-judge`, so the plan's one-line `reply_rule()` change is dropped: it reads `style-simple-answer-short` and three neighbours, and the move leaves them in the style.
   - CLAUDE.md's "Rules for replies to me" sentence ends before the `output-never-paste-passing-output` anchor. Compare each anchor's `anchor_sentences` text before and after (`stale_cites` `anchor_report`). Rewriting that sentence changes the prose of the `output-never-paste-passing-output` anchor and prints one stale_cites report line. Nothing fails.
   - Keep the three pins in `lint/rule_audit.py`: `RULE_FLOOR` 98, `UNMECHANIZED_EXPECTED` 60, `JUDGMENT_EXPECTED` 29.
   - Review: one fresh reviewer, since it files an owner ruling.
4. PR 3, judges read anchors. Replace each hand copy with the anchor sentence, read at run time. Keep judge-only text beside it:
   - `hooks/reply_judge.py` `INSTRUCTIONS_OLDER` (hand copies of 11 style rules). Keep "narration means lines like I will now...".
   - `hooks/call_judge.py` `JUDGE_ITEMS` items 3-5.
   - `hooks/prose_judge.py` line 52.
   - Built: the home sentence for every judge call and every agent type (see Coverage).
   - A builder (the model of the builder row, `agent-model-cap`) and a test-author. The test-author remolds the prompt-text cases in `hooks/test_reply_judge.py` and `hooks/test_call_judge.py` (P12). Each case is red on main and green on the head (`bin/red-run`).
   - Review rounds apply. Risk: a missing anchor makes a judge go dark. `check_prompt_rule_ids` fails CI first.
5. PR 4, after Act 0 proves each type: delete "Write plainly (rule output-write-in-ste). Start with the point. No preamble." from the agent files. builder, designer, design-reviewer and general-purpose are unknown, so this deletion waits on them.

PR 2 and PR 3 wait for the branches under Collisions.

## Collisions

- `build/plain-writing-nudge` (3f0108a7b0) merged as #4702 (merge 623472e4ae), so it is no longer a collision.
- `build/question-form-shorten` is merged as #4699 (76436999aa). `build/reply-judge` is unmerged and edits `hooks/call_judge.py`; on origin it no longer edits `output-styles/shiv-stylisms.md`. PR 2 waits for the unpushed wording change.
- `claude/report-claim-check-e3abf0` edits `hooks/reply_judge.py` (PR 3).
- `claude/question-to-writer-4270a3` edits `hooks/call_judge.py` (PR 3).
- `origin/uniform-review` edits CLAUDE.md and `agents/reviewer.md`.
- `origin/start-lane-guards` edits `agents/claude.md`, `agents/design-reviewer.md`, `agents/designer.md` and `agents/general-purpose.md`. These are files this change also edits.
- `origin/rule-rename-guard-incident` and `origin/rule-rename-guard-incident-2` edit CLAUDE.md and this record.
- `origin/prior-work-at-answer-s4` edits `hooks/call_judge.py` (PR 3).
- Agent files: many remote branches edit `agents/*.md`, for example the `lane/agent-output-terse-line` set, the `lane/resumed-agent-stale-tree` set, and `one-home-*`. Their draft state is unknown: no gh call was made, and a squash merge leaves no ancestor.

## What cannot be pointered

- Judge prompts: code must resolve the text into the prompt.
- Code checks: they hold constants, so they keep their code and cite the anchor.
- The STE lint's name, codes and action path: pinned by SHA (`plain-prose-lint`, line 30).
- Vendored `skills/impeccable` guidance: a third-party copy with its own LICENSE and SOURCE.txt. Kept as it is.
- Field contracts in the `waiting-page` SKILL.md: they define the shape of the data.
- Cloud sessions and agents not yet probed: unknown.

## The mistake and the harm

The mistake: a ruling changed, and the text that restates it to sessions and agents stayed as it was. The harm: sessions and agents act on the old rule. Rule `building-guard-needs-mistake-or-grant` says a guard is built against a mistake that happened. This is that mistake.

Two incidents, 2026-11-25:

- No check ties the standing brief lines in `hooks/agent_brief.py` to the records they come from. A change to a record cannot reach them.
- A judge prompt in `hooks/reply_judge.py` (the questions-go-to-owner text) may still tell sessions to take a pick. The prompt holds no consult wording. The cause is not confirmed.

## The design (planned; not built)

In this order:

- Records: each copy of a rule sentence in a record becomes a cite of the rule's id, with a short gloss. This change does it for the copies found on 2026-11-25.
- Brief lines carry their id: each standing line in `hooks/agent_brief.py` shows the rule or decision it restates, as an inline cite.
- Judges take the live rule sentence: a judge prompt reads the current sentence of each rule it names, by id, through the one reader in `lint/rule_audit.py`.
- Planned: the check "Rules and records move together" (`lint/compliance_probes.py` `probe_aligned`) also reads ids in Python text, one direction only. When a record or rule sentence changes, the check asks for the Python string that names it to be touched or confirmed. When the string is edited, the check asks nothing.
- Agent files, skills and templates: the same planned check (`lint/compliance_probes.py` `probe_aligned`) counts a backticked id as a cite. Each file gets its cite.

What the cite-and-confirm check leaves open, so a reader knows the limit:

- a false confirm line;
- a cosmetic touch that passes;
- a restatement that names no id;
- a restatement under the wrong id;
- text built at run time from non-constant parts.

Open premise: whether every agent type, local and cloud, loads root `CLAUDE.md`. Measured: a local Plan agent and a refuter load it. Probe, 2026-12-12 (file times 14:54 to 14:58 CST): six types ran, claude, Explore, reviewer, record-writer, test-author and claude-code-guide. Each printed the text after `output-write-in-ste`. The Workflow run's reviewer and Explore agents did too (wf_e0a9fbcb-a99). Each instructions attachment lists `~/.claude/CLAUDE.md` and `~/Developer/claude-settings-live/CLAUDE.md`. The probe ran from a scratch folder outside this repo, and no attachment lists this repo's root file, so the probe does not show that the root file loads. Five of the six types ran on claude-haiku-5-5. The claude type ran on claude-sonnet-5-5. Its Agent call named no model, and the run fell outside the owner's Haiku probe grant (2026-12-04 23:12 CST); the owner was told on 2026-12-12. builder, designer, design-reviewer and general-purpose did not run: unknown. Cloud is unknown. The marker check failed: the scratch CLAUDE.md loaded in no run. The debug log says Claude Code does not load a CLAUDE.md from a session scratchpad (debug3.txt, lines 45 and 169). So the test that would retire debt `probe-runner-cannot-force-model` cannot use a CLAUDE.md there. Only the claude type was asked for the marker among the agent types. Hooks-on behaviour is unmeasured. Until every type is proven, no brief line is shortened. Lines keep their full text and gain the id.

## Cost

Nothing runs on a tool call. No long-lived process starts. The planned checks run in the CI step that runs the checks today, with no new git call. The planned judge reader adds a read of the root rule file inside the judge process, on each Stop it judges.

## Picks

Practice, not ruled; the owner may reverse them:

- Model judges read the anchor sentence at run time, and code checks cite it (see Judges and checks).
- The brief lines show the cite in the text, not hidden.
- The standing-rules record (decision `agents-get-standing-rules`) drops its line list for a cite of the constants.
- The planned check (`lint/compliance_probes.py` `probe_aligned`) reads ids in `.py` files in every repo, not only this one.
- The check turns on only after a replay of the last 50 merged pull requests shows no false alarms.

Kind: process
Home: rule:building-one-home-per-capability
