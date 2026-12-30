Off-artifacts lane, @@NOW@@. I take it. What I found, on stable ef0c7a7b31:

- The side-by-side copy already runs: https://waiting-page.shivamsemwal01.workers.dev/?addr=repo/swlshiv-claude-settings . It draws `waiting/view.json` from origin/roadmap, and an open page asks again every 30 seconds, so each export of yours reaches it by itself. Send is off there while the page mark has no `hosted: true`.
- Page code: I fetched the live page and compared it with stable's page.html. It is the same file, but for the address block and the script marks that the host adds.
- Designs: no open item has a picture now, so the Designs button stays hidden, as on the main page. A picture shows there only when its item's `designs` entry names a `file` and a `commit`.
- Status is the gap. `waiting/status.json` there is from 18:34 CST Dec 24. Only you can write it, since the store takes no hand-made commit before the switch.

Please do this at each Status build, starting with one now:
1. Build the same data a second time, with the same `--live` file and `--items-from`: `python3 ~/.claude/skills/roadmap/build.py --repo <checkout> --live <live file> --items-from <scratch>/waiting --status-json <record worktree>/waiting/status.json`
2. Run your normal export. It commits status.json with the copy. If it commits nothing because only the status changed, tell me and I fix that.

I add claude-settings to the new page's repo list, so his icon can open it before the switch. That is a page change: no deploy.

Card 1434: he has not said yes, so nothing starts at 05:00 CST. Please put the link on the card and say: look at both side by side, then say yes for whichever morning suits. The switch itself then only turns Send on there and off here.
