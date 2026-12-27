**Goal.** A session never tells the owner a privacy stance that his rulings contradict, and never holds work back for it. Build the check that does this, in every repo that loads our rules.

**The owner's words.**
- 15:21 CST Dec 24, 2026, on decision `public-paths-no-scrub`: "can you spawn another cloud sesison this to ensure this is somehow mechanizable i raelly dislike being told a wrong stance on this thing it causes unwanted issues for me". This is his ask for the check (rule `building-guard-needs-mistake-or-grant`).
- 15:20 CST Dec 24, 2026: "no my stance on privacy is relatively okay when it comes to these sort of things only thing that should be private is obvious stuff like secrets/token keys etc, names/etc are totally okay". File this ruling in docs/decisions/public-paths-no-scrub.md in your pull request. You are its only writer.

**The incident.** 15:18 and 15:19 CST Dec 24, 2026, the CI speed lane (a cloud session). While it planned a review of skill `ci-hygiene`, it told him: "`claude-settings` is public and six of these repos are private, so nothing from the private ones can end up in the skill." It also wrote that limit into the briefs of its agents. No ruling says so: decisions `public-paths-no-scrub` and `child-list` say the reverse. It read neither first. He had to correct it, and a workflow was stopped and restarted. He has ruled on this subject at least five times since Dec 3 (the record lists them).

**What I found, unproven as the whole cause.**
- `lint/layout.json` "cautions", levels `unknown` and `public`, is the text a session gets on public repos. It says "Keep tokens, passwords, keys and personal data out", and exempts only a local folder path and a machine user name. It leaves out private repo names, work tool names and work item names. The record itself lists that as open: "A builder adds those words". Find out where that text is shown, and whether the session above got it.
- No hook reads a reply or an agent brief for a stance against a ruling, as far as my search went. `hooks/question_form.py` vets questions against past rulings, not statements. Decision `reply-judge-samples-never-refuses` holds the reply judge.

**Do.**
1. Reproduce the mistake: name what a session on a public repo is told about privacy today, and why the wrong stance follows from it.
2. Fix the source first: the caution text says his stance in one short line, with what is fine (names, private repo names, paths, lessons and examples from private repos) and what is not (tokens, keys, passwords, certificates). Keep one home and point to it.
3. Then build the check for what still slips through: a statement in a reply, a question or an agent brief that calls something private, or holds it back, when it is none of the secret kinds. Prefer a mould that exists (the reply judge, the question vetting, the spawn guard) to a new hook. Consider whether the same mould can hold any standing stance of his, from its record, and not only this one. Say so if it can at no real cost, and do not build the wider form without his word.
4. Judge false alarms hard: a true warning about a real secret, a client's personal data (names of people, billing figures), or an email address must still pass, and so must quoting his ruling. A check that cries wolf is spent.

**Not in scope.** No scrub, no check that refuses names or paths in files (he declined both, same record). No change to the waiting-page export's refusals.

**Prior work.** `bin/item-search --prior-work reply states wrong privacy stance ruling judge` found none; pull requests: unknown to the search. Read the open pull requests by REST before you build.

**Files.** docs/decisions/public-paths-no-scrub.md, child-list.md, repo-kind-and-caution.md, reply-judge-samples-never-refuses.md, haiku-prompt-hooks.md, question-form.md; lint/layout.json; hooks/question_form.py; hooks/guard_agent_spawn.py.

**Failure classes** (`outcomes-tests-are-statements`): a failing test is a claim. Re-point it red then green, or fix the defect it found.

**Done when.** The exact two sentences of the incident, and an agent brief that holds them, go red on main's code and are caught or prevented on yours, with green controls for each case under 4. The cost is stated in the record. One draft pull request, a fresh agent's review recorded with the merge tool, ready, then merge on green.

**Report** to the owner in your own chat, short and plain: what a session is told now, what is caught, what can still slip through. Send one line to triage by `mail send` when it merges.
