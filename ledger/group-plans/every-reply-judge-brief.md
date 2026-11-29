# Brief: judge every reply to the owner for findings not acted on and weak waits (Sim Manager, 11:10 CST 2026-11-25)

Owner 11:08 CST: "im strongly open to this send an opus plan/refuter here first". Plan only. Read only. Edit nothing. Message no session. No git fetch or any git write.

Idea (owner's, from 10:59 CST "maybe we keep a perpetual haiku agent for every one of my messages?"): a Haiku judge reads every reply a session gives the owner, not one in five. It flags (1) a finding the reply names but nobody acts on or files (owner 10:19 CST, gripes:83) and (2) a weak wait, a reply that waits or holds on nothing named (owner 10:47 CST, gripes:84). Sim Manager's reshape: no long-lived process (rule outcomes-mechanize-rules, owner 2026-10-21: no new long-lived process; watching must cost less than what it watches); a Stop-hook judge that runs once per reply and exits.

Hard constraint, owner 10:48 CST: "nothing should ever be dependent on only one form of system i work on cloud and local too often". It must work in local desktop, terminal and cloud sessions, with a recourse when it cannot run.

Read: claude-settings at origin/main via `git -C /Users/shivinate/Developer/claude-settings show origin/main:<file>`: hooks/reply_judge.py (SAMPLE_EVERY at :76, the triggers), docs/decisions/reply-judge-samples-never-refuses.md, CLAUDE.md rule outcomes-mechanize-rules. /Users/shivinate/Developer/claude-settings-gripes.md lines 80-90. Never read /Users/shivinate/Downloads/session-export-1795233747954/.

Weigh: cost per reply (measure or say unmeasured; Haiku call count per day from any log you can read), latency added to each Stop, false alarms (a judge that cries wolf is spent), whether it refuses or only notes, whether to fold into reply_judge.py (one home per capability) or stand alone, what it reads (the reply only, or the turn), and what a "finding not acted on" means concretely enough to test.

Output, at most 35 lines: the decision (build or not, which shape), what it reads and returns, cost, where it lives, how it works on each platform with recourse, the red tests, risks. Cite path:line; "unknown" for a read you could not run.
