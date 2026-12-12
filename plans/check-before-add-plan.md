# Check the list before adding, and a search whose "none" is the tool's output (brief, then plan)

## Brief, word for word

Plan only, no edits. Repo: C:\Users\ShivamSemwal\Clones\claude-settings (branch main; do not switch; `git fetch -q origin main`, then `MSYS_NO_PATHCONV=1 git show origin/main:<path>`). Read docs/map/ first. Web reads are allowed and wanted.

Two incidents today (Dec 2, 2026), both by a planning session that keeps a ledger outside the repo (C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\: claude-settings-open-work.md, its "Open gripes" section, and claude-settings-gripes-owner-decisions.md):
1. It told the owner "no inbox cleanup item found" after one regex search with the word "prune"; the sheet line says "pruning" (line 75: "Feedback inbox has no named reader for pruning and none is mechanized"). The Stop guard search-claim-matches-search refused the line, but only at the end of the turn, after the text had reached the owner.
2. It queued a "new" gripe (nothing checks at a resume that every lane has a next item) without first checking the gripes list. A related item already existed: the every-reply judge plan (gripes file, section "Every-reply judge", about line 389), which is to be the first check for rule parallelism-keep-going.

The owner's words, US Central, Dec 2, 2026:
- 14:05, on the guard catching the claim only at the end of the turn: "i imagine there's no way to have something better? if there is happy to entertain it"
- 14:14, on my two ideas (the check also runs on a "none found" in a message to a lane or a question to him; the search is a small tool that searches the plain word and prints the hits, so a "none" is the tool's output): "yeah shared savings gap good find agree, and agree on latter too but id send a subagent to verify that + surf the web + plan yannoo"
- 14:14: "im pretty sure already in the open gripes list is the item "next:" and it just says next asnd doesnt actually proceed furtehr despite it being clear whats next to  do -- also, a separate thing of value i feel would be that when you add something like this, just like how you always check for if there's open work on something before starting, it'd be useful if like before someone decides a ruling, or like here for example before you decide to add a new gripe, did u check the list? does it fit in it? is it rly new? is it not? there's no thinking yanno, but there are thinking in other areas, so its again a gap of not shared saving practices -- does this make sense?"

Task:
1. Verify, from Anthropic's Claude Code docs (https://code.claude.com/docs/en/hooks.md and the hooks reference; quote and link): the full list of hook events; whether any event runs before a reply's text is shown to the user, or can hold or rewrite assistant text; what a Stop hook can and cannot do with text already shown. Say "not documented" where silent.
2. Read what exists on main: the search-claim guard (find its code and record: rule or guard name search-claim-matches-search, lint/report_guard.py), what it checks, on which channels (reply, SendMessage, question box), and what it accepts as a backing search. Read rule building-one-home-per-capability, decision shared-savings-mandate, and how "prior work" is enforced for builder and test-author spawns (the `Prior work:` line) and for records (rule git-one-record-per-question). Read the repo's stores a new item can land in: docs/debts, docs/notes, docs/decisions, docs/todo.md, the roadmap steps, and any gripe store in the repo.
3. Search the web for how others prevent a false "not found" from an agent and duplicate tickets or records: search-before-create patterns, duplicate detection in issue trackers, retrieval with stemming or fuzzy match, "negative result needs evidence" practices for LLM agents. Cite sources. Keep what fits a file-and-git workflow with no new service.
4. Plan two things, each with its one home, its red test, and its cost (process starts, tokens, per call or per turn):
   a. A search tool whose output is the proof: it takes plain words, searches case-blind with stems (prune, pruning, pruned) across the named stores, prints each hit with file and line, and prints an explicit "0 hits in <stores>" line. The search-claim guard then accepts a "none found" only when that line is in the turn. Say whether it extends an existing tool (bin/, lint/) and where the stores list lives so each repo names its own.
   b. Check before add: before a session files a new gripe, debt, note, decision record or roadmap step, or brings the owner a ruling to decide, it runs that search and states one of three results in the item: new, fits existing item <id>, or changes existing item <id>. Say where this is checked (which guard or lint, on which act), what counts as the search, and how it avoids crying wolf on a truly new item.
5. Simpler routes to weigh: a rule line only; widen the existing guard to more channels with no new tool; nothing.
Add nothing beyond the owner's words; where they do not decide, list the question with options and a recommendation.

Report at most 40 lines: the hook-event answer with quotes, what exists, the web findings with links, the two designs, costs, risks, open questions.

## Plan, word for word

**PARTIAL: I planned both designs. Four owner questions block the build order, and one premise fails. Nothing in Claude Code can hold reply text back before you see it. One documented event can change what shows on screen while the reply streams.**

**Premises** (main at commit 900e6d0e1c):
- P1 [read] Incident 1: the search used "prune" and the sheet says "pruning". **Holds** (open-work.md:75, :331).
- P2 [read] The guard caught it only at turn end. **Holds** (report_guard.py:410: "A Stop hook cannot read a reply before it is shown"). "No better way" **partly fails**: see MessageDisplay below.
- P3 [read] A related item already existed (the every-reply judge). **Holds** (gripes file :389-390, :399).
- P4 [ruling] You recalled a "next:" item in Open gripes. **Unknown.** I searched open-work.md:620-800 for next, Next:, idle, proceed, further and "clear what", and the gripes file for the same words, plus resume, keep-going and next item. No match. Nearest items: :652 and :422.
- P5 [read] The gripe store is outside git. **Holds**: the ledger folder is not a git repo. Decision `gripe-loop` (gripe-loop.md:5) names `~/Developer/claude-settings-gripes*.md`, which does not exist. That record's paths are stale and **fail**.

**Hook events** ([hooks.md](https://code.claude.com/docs/en/hooks.md)), 34 in all: SessionStart, Setup, UserPromptSubmit, UserPromptExpansion, PreSkillShellCommand, PreToolUse, PermissionRequest, PermissionDenied, PostToolUse, PostToolUseFailure, PostToolBatch, Notification, MessageDisplay, SubagentStart, SubagentStop, TaskCreated, TaskCompleted, Stop, StopFailure, TeammateIdle, InstructionsLoaded, ConfigChange, CwdChanged, DirectoryAdded, FileChanged, WorktreeCreate, WorktreeRemove, PreCompact, PostCompact, PreModelSwitch, PostModelSwitch, Elicitation, ElicitationResult, SessionEnd.
- Stop runs "When Claude finishes responding". `decision: "block"` "prevents Claude from stopping", and `reason` "Tells Claude why it should continue". `stop_hook_active` "is `true` when Claude Code is already continuing as a result of a stop hook". A Stop hook cannot hold, retract or rewrite text already shown: no such control is documented.
- MessageDisplay "Runs while an assistant message streams… renders the hook's replacement text in their place." It "is display-only… Claude never sees the replacement". It has "no decision control", no matcher, and a 10 s timeout that "displays the original text".
- So the one way to act before you read a line: mark an unbacked "none" on screen. Cost: one process start per batch of lines, on every reply, against rule `outcomes-mechanize-rules`. The transcript "may lag", so the hook could misjudge. The repo uses this event nowhere. Not checked: whether the installed Claude Code 2.1.319 has it.

**What exists on main:**
- The Stop side (report_guard.py:4115-4141) judges `Sheet check:` lines. It demands one for a "none" in a question to you.
- The send side (guard_search_claim.py:30-32) judges sends (SendMessage, the ccd and remote sends) only when a Sheet check line is present. It never demands one for a prose "none".
- The question box (AskUserQuestion) is not judged. It reaches call_judge.py through settings.json:303, not guard.py's matcher at :283.
- Backing is any earlier grep, Grep or whole Read over `ledger/<repo>-open-work.md` (search_claims.py:228). A grep that exits 1 counts as a valid none (:317).
- Key gap: `Sheet check: prune -> none` backed by `grep prune` exit 1 **passes** today. Known gap F5 in the record says a none passes even when the grep printed hits. So adding channels alone would not fix incident 1.
- There are already two plural-only stemmers: `search_claims.stem` (search_claims.py:63) and `question_form._stem` (question_form.py:2275).
- `past_rulings` (question_form.py:2584) already word-searches decisions, debts, roadmap steps and the ruled store before any question to you. This is the "check before a ruling" half, already built. It skips notes, todo.md and the ledger.
- The `Prior work:` line accepts any text, so `n/a` passes (spawn-searches-existing-builds.md:20). Rule `git-one-record-per-question` is marked a judgment call and `building-one-home-per-capability` unmechanized (rule_mechanisms.json:281, :431).
- There is no gripe store in the repo. Store sizes: docs/notes 1337 files, docs/debts 282, docs/decisions 285, docs/todo.md, roadmap/data/steps on origin/roadmap.

**Web findings:**
- [rajiv.com](https://rajiv.com/blog/2026/08/23/not-found-is-not-does-not-exist/): record the source, terms and scope of a negative. Without coverage it "goes back for verification".
- [Claude issue 32176](https://claudeissues.com/issue/32176-model-agent-draws-false-conclusions-from-empty-tool-results-instead-of-questioni): agents accept empty results at face value.
- [Codex retrieval analysis](https://codex.danielvaughan.com/2026/08/01/core-bench-code-retrieval-agentic-coding-codex-cli-grep-embedding-search-retrieval-funnel/): grep's false positives are cheap to filter. Missed hits are the dangerous case.
- [YouTrack](https://www.jetbrains.com/help/youtrack/server/find-similar-issues.html) and [Bugzilla](https://bugzilla.redhat.com/show_bug.cgi?id=489461) show similar issues while the summary is typed. Search-before-create is the norm.
- [Elastic](https://www.elastic.co/guide/en/elasticsearch/reference/current/stemming.html): suffix stemmers over-stem and miss irregular forms. A prefix match with a 4-letter minimum fits a file-and-git workflow.

**Design (a), search tool:**
- New `bin/item-search`, with its body in lint/search_claims.py. No current bin/ or lint/ tool searches stores.
- One stemmer replaces both existing ones: strip s, es, ed, ing, er and e, then match `\b<root>\w*`.
- Prints `path:line: text`, up to 40 hits, then always `N hits in <stores> for <words> (forms …)`.
- Stores list: repo stores in a per-repo file; out-of-repo stores such as the ledger in a user-level file.
- The guard accepts a none only when an `item-search` result holds `0 hits`. This closes F5 for the tool.
- Departs from: decision `search-claim-matches-search`, which says a grep exit 1 is a valid none and that a different word form is refused. Both change.
- Cost: one process and one `git grep` per search, about 1-2k tokens. The guard adds no process.
- Red test (test-practices P2 via `bin/red-run`, P3 names the rule, P11): the prune exit-1 none passes on main and must refuse. Controls: a tool `0 hits` passes; a tool `3 hits` with a none refuses; the stemmer unit test is red on main.
- Honest limit: in chat replies this prevents the miss itself but still fires at Stop. It acts before you read only on sends, plus the question box once that is added.

**Design (b), check before add:**
- Reuse the Sheet check line with the results `new`, `fits <id>` or `changes <id>`, parsed by `search_claims.sheet_check_claim` (search_claims.py:82). `prior_work_named` (guard_merge.py:3827) is a second, similar reader to fold in.
- Backing is an item-search call covering the target store.
- Where: a guard on a Write that creates a new store file, and on an Edit that adds a top-level bullet under `## Open gripes` on the sheet path.
- Rulings: extend `past_rulings` to the item-search stores and require the line on page items and question boxes.
- Cry-wolf: the guard proves the search ran. It never judges `new`, so a truly new item passes. That is the P11 red test.
- Cost: one regex per Write or Edit, and a transcript read only on a guarded act.

**Simpler routes:**
- A rule line only: it was already in force when incident 2 happened, so no.
- Widening channels with no tool: it covers sends and the question box, but the prune case still passes.
- Doing nothing: leaves both incidents open.

**Questions** (meanwhile nothing is built):
- Q1 Where (b) applies: (a) gripes and rulings, (b) all five stores. Recommend (a): gating 1337 notes would cry wolf.
- Q2 How fresh the backing search must be: (a) this turn, (b) this session as today. Recommend (b).
- Q3 MessageDisplay screen mark: (a) skip, (b) a one-day measured trial. Recommend (a) on cost.
- Q4 Back the `Prior work:` line with the tool too? Recommend yes, later.

Unstarted: none (I planned only). No Monitor or background task was started.
