# Pick for a refuter: how a stopped background job loses its child programs on Windows

Repo swlshiv/claude-settings. Step `step:stop-kills-child-tree`. The machine lane asked this as its question A. The Sim Manager means to take the pick itself (rule `questions-go-to-owner`: a pick that can be undone is taken after a consult), unless you find it stakes a rule, money or an act that cannot be undone.

## The question, as the lane wrote it

Goal: a stopped background job never leaves child programs running.
Problem (risk): a bare background command (one not run through verdict) still leaves its children after TaskStop, and the Dec 3 incident (a python child ran 24 h, 23 CPU hours, after its starter was stopped) may have been one. Only a TaskStop hook can reach those.
Based on (read): debt `taskstop-leaves-tree` measured survivors on Nov 30; settings.json has no TaskStop hook today.
Departs from: main has no TaskStop hook — (a) adds one; (b) changes decision `background-check-through-verdict`.

Options:
(a) A TaskStop hook on Windows ends the stopped task's leftover children. It ends only processes it can show that task started. Gain: covers every starter, including Dec 3's kind. Lose: one more hook on each TaskStop; how a task's children are found is unmeasured until a test run.
(b) Every Windows background command must run through verdict. Gain: no new hook. Lose: a rule Claude can forget; a bare command still leaks.
(c) Leave bare commands as they are. Gain: nothing new to build. Lose: the Dec 3 kind can happen again.

## What the Sim Manager read and measured

- Probe: `git show origin/main:docs/debts/taskstop-leaves-tree.md` (Dec 4). The debt says: "Guard wanted: after TaskStop of a background Bash on Windows, kill the tree with `taskkill /T`, or warn"; and its Retire line: "Closes when a background Bash stopped on Windows leaves no process under its shell, or when a warning names each survivor."
- Probe: `git show origin/main:settings.json | grep -c TaskStop` prints 0.
- The lane's act 0 measure (one run, 04:12 CST Dec 4, this PC): a TaskStop of a background verdict run ended both bash shells; env.exe, verdict, the command and its child kept running (4 processes). verdict's direct parent is env.exe, which survives; the link from env.exe up to the shell was already broken at start because a Git Bash stub exits. So a watch on verdict's parent cannot work.
- Counted incidents: Nov 30 (the debt's), Dec 3 (PC, 23 CPU hours), Dec 4 03:41 (Mac, a simulator test's children).
- Rule `shared-trees-no-machine-wide-kill`: kill only yours; others' servers and processes are not yours to stop.
- Rule `outcomes-mechanize-rules`: what we build reads on demand inside a process already running, never on every tool call; a hook states its cost in its record and a test proves it.

## The Sim Manager's lean

(a), built as a PostToolUse hook matched on TaskStop only (so it costs one process start per TaskStop, none on other calls), Windows only, that ends only processes it can prove the stopped task started; when it cannot prove ownership it warns and names each survivor (the debt's second retire route) and kills nothing. The verdict part shrinks to the kill-on-close job. The Mac's simulator half stays the Mac lane's.

## What to refute

1. Is this the owner's pick (a rule, money, or an act that cannot be undone), or one the Sim Manager may take?
2. Is there a simpler route than (a) that still covers a bare background command?
3. How can a hook prove which processes a stopped task started, given the broken parent link the act 0 measure found? If it cannot, is "warn only" the honest first build?
4. Any premise above that is wrong.
