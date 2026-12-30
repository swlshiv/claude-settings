# Move to a new account, 2026-12-30

Written by the old triage session (session_017No8sevQdBeDWAJ3Ggdver). Everything a new account needs is in this folder, in `waiting/` and in `roadmap/` on this branch, and in the mailbox repo `swlshiv/session-mailbox`. Old sessions and the old claude.ai page are not readable from the new account.

## Before the first new session
1. Connect GitHub and install the Claude GitHub App on the owner's repos.
2. Make a cloud environment: network unrestricted; repositories `swlshiv/claude-settings` and `swlshiv/session-mailbox` (write); setup script = `environment-setup.sh` in this folder. The old one was named "Claude Settings".
3. Connectors used here: Cloudflare (page host, read only).
4. No check-ins or scheduled tasks exist on the old account, so none need moving.

## Start prompt for the new triage session
Paste as the first message:

> You are taking over triage and the waiting-page writer role for swlshiv/claude-settings. The old cloud session ended because I switched accounts.
> 1. git fetch origin roadmap, and work on a checkout of the roadmap branch.
> 2. Read handoffs/port-2026-12-30/README.md and triage.md there, all of both.
> 3. Run ~/.claude/bin/lease take triage.
> 4. My old waiting page is not on this account. Rebuild it from git: skill waiting-page, reference/republish.md, "Rebuild a page from the repo". The data is in waiting/ on the roadmap branch. Attachments on asks are new (PR 6068): run declare_capabilities with `assets` first, then publish. Then point .claude/layout-extras.json on main at the new link.
> 5. Start the mail watcher, then read the unanswered mail to repo/swlshiv-claude-settings and repo/swlshiv-claude-settings/triage.
> 6. Tell me the new page link, what waits on me, and anything that differs from the handoff. Start no new building work until I say so.

## Lanes: which need a new session
Start one only when the owner wants its work. Brief: "Take over lane <name>. Read handoffs/port-2026-12-30/<name>.md on branch roadmap. It is the old session's notes: check each fact before you act on it."

| Lane file | Open work | Open PR or branch |
|---|---|---|
| child-repo-pass | CI in child repos; home CI question; drafts in other repos | see file |
| ci-speed | two measures owed, small record edits, step receipt-reads-clock | see file |
| grants-review | one-time yes lives in one area: review round 2, three record lines | 6073 (claude/exciting-faraday-grnoi9) |
| lanes-clash-same-files | parts three and four | see file |
| page-moves-off-artifacts | the owner's deploy, Status tab, then the switch; holds Degen's triage lease | lane/off-artifacts-save (older notes) |
| token-lane | waits on card 1438 | none |
| page-ask-takes-images | done (PR 6068 merged); only the publish is owed | none |
| sweep-and-proof-line, lane-brings-main-in-when-behind, new-replies-row-stays-after-answer, mail-waiter-test, mail-waiter-receiver | done or throwaway; read only if a question comes up | none |

## Lost with the old containers
Scratch folders and unpushed local files of the old sessions: each lane file names its own. This triage session's card-writing scripts (go15.py, go27.py) and its feedback log are not saved; the skill waiting-page holds the card rules.
