# gh's active login is shared by every session on this PC

- **What.** All Claude sessions on this PC share gh's one active login. At 11:25 CST on 2026-12-14 a session switched it to shivinate7, and at 12:08 CST it read ssemwal-cdc again. No installed hook or tool runs `gh auth switch`, so another session most likely made the switch; which one is unknown. Counted harm: the desktop app refused Auto-fix for pull requests 4872 and 4736 while ssemwal-cdc was active, and the review log of pull request 4736 was posted under ssemwal-cdc. Time cost: unmeasured.
- **Where.** A grep of the hooks, bin, merge and lint folders, and of install.sh and install.ps1, at the stable branch commit 8f2881909b found no run of `gh auth switch`. Two hook files mention it in hand-off text only. On this PC, gh's config sits under the app's AppData folder. A switch from the app's Bash may reach only the app's private copy. That cause is unverified; the machine-local note is the rule file this-machine-msix-appdata in the user's rules folder, not in this repo. In `merge/merge.py`, `post_comment` sends one post with one login's token when `post_as` names it, and `sort_comment` takes a review log from any author.
- **Decision.** none. Related, not the same question: `act-in-place`, which makes shivinate7 the default login for gh commands handed to the owner; and the debt `windows-lane-lint-cannot-pass`, which holds the owner's Dec 3 ruling on posting a lane-lint PASS as shivinate7 with a per-command token.
- **Retire.** Not built. Each gh call of a session carries its login's token in its own environment (`gh auth token --user <login>`), so no session changes the shared account. The debt closes when that holds and a runnable test file names it. No runnable test file exists yet.

Seen: 2026-12-14 x1

## Ruling

- owner, 2026-12-14 11:25 CST: shivinate7 is the default gh login on this PC.
