# Only secrets are private, and no scrub removes anything else

## The ruling

Owner, 2026-12-24, 15:20 CST: "no my stance on privacy is relatively okay when it comes to these sort of things only thing that should be private is obvious stuff like secrets/token keys etc, names/etc are totally okay"

Owner, 2026-12-24, 15:21 CST, his ask for the check below: "can you spawn another cloud sesison this to ensure this is somehow mechanizable i raelly dislike being told a wrong stance on this thing it causes unwanted issues for me"

Owner, 2026-12-03, 17:04 CST, on a proposed scrub: "like this is a cry wolf scenario + unnecessary work".

Owner, 2026-12-03, 17:23 CST: "i dont feel keen on wanting a scrub there's too much best practices that occur earlier to make one in my view"

Owner, 2026-12-05, 21:47 CST, waiting-page item 991 ("none of these"), on whether to remove or keep the names of work tools and work items that the old ledger sheets on this public repo carry: "I'm pretty sure I literally have a ruling on file describing my stance on what actually is considered private or not, and this is not at all a concern of my privacy standards"

Owner, 2026-12-16, 21:47 CST, on whether to remove the unredacted group plans (an employer name and link, client names, billing figures) from the branches that still hold them, after a redacted copy reached the record branch: he picked "b: leave them" and wrote "this is fine dismiss it".

Owner, 2026-12-27, 15:31 CST, waiting-page item 313 c (banchi), relayed by a banchi session: "Claude settings I believe has my stance on public facing items, I want you to point all your privacy doctrine to the same levle don't be more witholding of public data than I ask."

Owner, 2026-12-30, 17:43 CST, relayed by the banchi lead: "Spawn a session under you to address both in your repo and probs claude-settings the point of self interjecting privacy concerns into public repos where I asked for none"

Owner, 2026-12-30, 19:10 CST, on the waiting page. Item 1476, on a rule against unasked privacy work: "Rule only and/or a judge that we already have can probably find this". Item 1477, on the public-repo warning: option a, "Shrink it".

Owner, 2026-12-30, 20:21 CST, item 1476, option c (ruling `own-unasked-privacy-rule-and-judges`): the rule line, and one sentence in the check that the reply, question and brief judges share. His ask with it: "use a shared helper".

- A session never raises, proposes or adds privacy work the owner did not ask for, in a public repo or on his Mac. Keeping secrets out, and the warning before a home address, email address or phone number goes public, still apply.
- The public and unknown caution levels warn before a home address, an email address or a phone number lands in the repo, and before no other personal data.
- Private means secrets: tokens, keys, passwords and certificates. They stay out of every repo.
- These are fine in any repo, a public one too: names, private repo names, local folder paths, machine user names, work tool names, work item names, and lessons or examples from a private repo.
- A session never calls one of these private, and never holds work back for it.
- No scrub removes any of them.
- The unredacted group plans stay as they are: on the ledger branch `ledger/sim-manager`, its archive `archive/ledger-sim-manager`, and in the history of lane branch `lucidity-plans-move` (commit 5d47800e92).
- No check refuses a name or a path in a file. The check below reads what a session says and orders, not files.

The stance has one home, the `privacy-stance` line in `lint/layout.json`. Session start prints that line in every caution level, and the check judges by it.

## The check

It looks for two things. One is a statement that calls one of the fine things private, or holds work back for it. The other is privacy work that nobody asked for. The one home of the rule is `hooks/privacy_stance.py`. Each finding carries this record's slug.

| Where | What happens | Cost |
|---|---|---|
| A reply (`hooks/reply_judge.py`) | A note at the session's next prompt. It asks for a visible correction line, and for the held work to go on. It never refuses (decision `reply-judge-never-refuses`). | No new model call, process or file. A reply with a privacy word carries a longer prompt. |
| A question box or a waiting-page item (`hooks/call_judge.py`) | A refusal. | No new model call. The same longer prompt. |
| An agent brief or a Workflow script (`hooks/call_judge.py`) | A refusal before the agent starts. | One model call, only when a sentence with a privacy word makes a flat claim, or when that sentence or a neighbour sentence holds a hold word such as "not" or "replace". This check makes none for any other brief. Each Workflow call starts the hook once. How often a brief matches is unmeasured. |

An override lifts each refusal, except on an Explore whose model is neither Sonnet nor Opus (decision `agent-model-cap`). A model error lets a reply or a brief through. A question is then refused as unchecked, as before (decision `question-form`).

These still pass: a warning about a secret, a client's personal data, an email address, a phone number or a postal address; a quote of this ruling; a correction of a wrong claim; a plain fact about which repo is public; and a limit the owner set.

Measured with the real models on Dec 24, 2026: main's code let the incident's sentence through in a reply, a brief and a Workflow script, 3 of 3. This code caught it in all three, in each run. The six hardest wrong texts ran three times in each form: 50 of 54 were caught. Ten right ones ran twice in each form: none of 60 was flagged.

Known limits:

- The note on a reply comes after the owner has read the reply.
- A brief or a script reaches the check only when its words match the prefilter (`limits`), so "this is a privacy gap" with no flat claim and no hold word beside it is not judged, nor is "mask the user name in the local log", which has no privacy word.
- A claim with no privacy word is not judged, such as "I left the repo names out".
- A message to another session, a session start brief, a pull request text and a saved workflow started by name are not judged.
- One model answer can be wrong. All four misses above were in a brief or a script, none in a reply.

## Why

- A check on paths or user names fires on normal work, so it would cry wolf. A guard that fires when nothing is wrong is spent (decision `guard-that-cries-wolf-is-spent`, rule `verification-cry-wolf-guard-is-spent`).
- The repo already holds these. 43 tracked files on main hold the owner's user name. No check refuses a local path today. A scrub would rewrite text the repo already accepts.
- The trigger, 2026-12-03: Windows found 53 of 223 files on the public ledger branch that hold a local folder path with the Windows user name. Windows proposed a scrub and a name check in the push tool. The owner declined both.
- The trigger, 2026-12-05: the old ledger sheets on this public repo carry work tool names and work item names. The owner's ruling above covers them too.
- The trigger, 2026-12-11: a lane copied the group plans from the ledger branch to a new public branch before a full read. No guard is built against that copy: the source is public on the same repo, so a copy exposes nothing new.
- The trigger, 2026-12-24, 15:18 CST: a session on this repo told the owner "`claude-settings` is public and six of these repos are private, so nothing from the private ones can end up in the skill." It wrote that limit into its agents' briefs. A workflow was stopped and started again. The likely source is the session start text. It said to keep "personal data" out of a public repo and named only two exceptions, a local folder path and a machine user name. So a private repo name read as private.

## Extends

Decision `child-list` (owner, 2026-11-25 14:27 CST): private repo names and ids may appear in this public repo. It stands.

## Amends

Decision `repo-kind-and-caution`: each caution level in `lint/layout.json` prints the stance line. The public and unknown levels also say to warn the owner before a home address, an email address or a phone number lands in the repo.

## Does not cover

- The waiting-page export's refusals (decision `waiting-data-in-repo`): secrets, an email address, a phone number and a postal address. They stay as they are.

## Outcome

Two outcomes are protected. The owner is not told a stance that is not his, and no work is held back for it: the stance line and the check above protect that. No secret reaches a public repo: the waiting-page export's scan protects that (decision `waiting-data-in-repo`). It covers that export only, and it reads shapes, not meaning, so a secret can pass. The Known limits section of decision `waiting-data-in-repo` names the gaps of that scan.

Kind: process
Home: lint/layout.json
Home: hooks/privacy_stance.py
