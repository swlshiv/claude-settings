# Lane `lane/desktop-close-branch`: a finished desktop chat can be closed when its record names no real branch

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main.

**The false alarm.** Rule `lane-closes-after-records` (hooks/guard_merge.py, the desktop arm `_desktop_archive_hit`; decision session-tiers, bullet "Lane closes after records"). Reported by the lead banchi session on the owner's Mac, 16:32 CST Dec 26, 2026: a desktop chat whose record names a branch that is no local branch can never be closed. `pricing-blind-ef747e` is the app's label; the real branch is `worktree-pricing-blind-ef747e`, with no commit of its own. Neither way out that the refusal names can clear it, since the compare cannot run. Four finished chats and the two chats over them wait for that. A copy under `archive/` clears it in the cloud arm (the "Stranded branch" bullet), and the desktop arm says that it does not.

**The harm the rule stops** (keep it whole): a lane closed while its records pull request is open, or while a branch with commits of its own has no pull request, so the work is lost.

**The wish.** The desktop arm finds the branch that the chat really used: the branch that the record's own folder has checked out, or had. A branch with no commit of its own beside the default branch strands nothing. An archive copy at the branch's tip clears it, as in the cloud arm. When no branch can be found at all, the refusal names a way out that a session can really take.

**What the plan must settle.**
- What does a desktop record hold (the fields of the app's session record: folder, branch label, worktree name)? Read how `_desktop_archive_hit` gets it, and the fixtures in the guard suite that copy a real one.
- The folder may be gone. Then: does git still know the worktree (`git worktree list`, `.git/worktrees/<name>`), or a local or remote branch by the app's own naming (`worktree-<label>`)? Is that naming the app's, or a guess? A guess may not clear a refusal by itself: it may only name a branch whose compare then clears it.
- A branch that is found nowhere: what evidence shows that nothing is lost? Never read "not found" as "covered" without it.
- The cost per archive call: a few git reads, no timer, no file.

**Files.** hooks/guard_merge.py, only this rule's desktop arm; its cases in the guard suite (families of `lane-closes-after-records`); hooks/mutants/lane-closes-after-records.py. Check the open pull requests' files over REST before you start, since other sessions edit guard_merge.py.

**Records.** decision session-tiers, the bullets under "Lane closes after records", in place.

**Done when:** red first: the record above (label with no branch, the real branch with no commit of its own) closes; an archive copy at the tip closes. Controls still refuse: a real branch ahead of the default branch with no pull request, under the label or under the real name; an open records pull request; a folder that is gone with a branch that is ahead; a read that fails.
