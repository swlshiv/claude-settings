# gh's active login is shared by every session on this PC

- **What.** All Claude sessions on this PC share gh's one active login. At 11:25 CST on 2026-12-14 a session switched it to shivinate7, and at 12:08 CST it read ssemwal-cdc again. No installed hook or tool runs `gh auth switch`, so another session most likely made the switch; which one is unknown. Counted harm: the desktop app refused Auto-fix for pull requests 4872 and 4736 while ssemwal-cdc was active, and the review log of pull request 4736 was posted under ssemwal-cdc. Time cost: unmeasured.
- **Where.** A grep of the hooks, bin, merge and lint folders, and of install.sh and install.ps1, at the stable branch commit 8f2881909b found no run of `gh auth switch`. Two hook files mention it in hand-off text only. On this PC, gh's config sits under the app's AppData folder. A switch from the app's Bash may reach only the app's private copy. That cause is unverified; the machine-local note is the rule file this-machine-msix-appdata in the user's rules folder, not in this repo. In `merge/merge.py`, `post_comment` sends one post with one login's token when `post_as` names it, and `sort_comment` takes a review log from any author.
- **Decision.** none. Related, not the same question: `act-in-place`, which makes shivinate7 the default login for gh commands handed to the owner; and the debt `windows-lane-lint-cannot-pass`, which holds the owner's Dec 3 ruling on posting a lane-lint PASS as shivinate7 with a per-command token.
- **Retire.** Built for the Bash tool only. The hook `hooks/session_gh_login.py` runs at SessionStart and CwdChanged. It writes one marked line to the file in `CLAUDE_ENV_FILE`. Bash runs that line before each Bash call. The line reads the token of the default login (`gh auth token -u <login>`) into `GH_TOKEN`, so each session's gh calls carry their own login and nothing changes the shared account. `CLAUDE_GH_LOGIN` picks the fallback login. The line holds a command, never a token, and the hook writes no other file.
  - Not built yet: the PowerShell tool gets no token. Its env-file lines must be plain `export NAME=value`, and this line is not.
  - Side effect: the `bin/gh` shim steps aside when `GH_TOKEN` is set. So on non-Windows a session with this token skips the App reads. On Windows the shim already passes through; that is another lane's work.
  - Cost: no new long-lived process. One `gh auth token` process per Bash call. No file is written beyond the env file.
  - The debt closes when the PowerShell tool is covered too, or when the owner accepts Bash only. Runnable test file: `hooks/test_session_gh_login.py`.

Seen: 2026-12-14 x1

## Ruling

- owner, 2026-12-14 11:25 CST: shivinate7 is the default gh login on this PC.
- owner, 2026-12-17 15:23 CST, pick A ("seems A"): each session's own gh calls carry their own login token, so no session depends on gh's shared active login. Bash path first, no token on disk.
