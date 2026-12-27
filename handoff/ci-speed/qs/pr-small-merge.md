Two faults left a pull request stuck, and no honest act could clear them.

- **A pull request that merged inside another one now gets its after-merge steps.** GitHub can still show such a one as a draft. `merge N --confirm` then took the draft step and ended, so the steps never ran. Seen twice on banchi. It now asks first whether the pull request is merged. A draft that is not merged gets the same answer as before.
- **A draft that is closed and opened again no longer gets a red check.** The cancel script found no return to draft, called that a read error and went red on the head, so `merge N --ready` refused until a new commit. It now sees that the draft was opened again, cancels nothing and stays green. A read that really failed stays red.

Not fixed: in the cloud, a lane is still refused on a merged draft by its role check. Note `merged-draft-cloud-refused` holds it.

Both debt records stay for now, with a narrower closing test. The next records pull request deletes them, because a debt is judged by its text on main.

**Tests:** each fault has a case that was red before and is green after. A real close, a real return to draft and a failed read keep their answers.

Rules checked: draft-until-reviewed — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
