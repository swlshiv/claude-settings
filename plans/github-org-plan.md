# GitHub org move: plan (in progress since 17:21 CST Nov 26)

Planning session. Owner approved all phases 17:21 CST Nov 26; see Port status.
Earlier plan: `org-move-plan.md` (Nov 25, Team tier). This draft replaces it for the tier and the name.

## Settled
- **Tier:** GitHub Enterprise, paid ($21 per user per month, github.com/pricing, read 01:13 CST). Cap 500 jobs at once, 50 macOS (docs: actions/reference/limits). The trial gave no raise; the owner bought the paid plan at about 01:32 CST.
- **Enterprise:** `swlshiv`. **Org:** `swlshiv` (plan `enterprise`, made 01:30 CST). Owner login stays `shivinate7`.
- **New addresses:** `swlshiv/<repo>`. Your personal account is not converted (it would lose its sign-in and strand the enterprise).
- **Apps on the org:** Claude, Cloudflare Workers and Pages, Render, each on all repos (`gh api orgs/swlshiv/installations`). The owner finished the Cloudflare and Render sign-ins and accepted the Claude app's new permissions.
- **Renovate (owner via Sim Manager, 01:48 CST):** every repo carries its own `renovate.json`. Install Renovate on the org with all repos after claude-settings moves. Today it is installed on `shivinate7/claude-settings` only, and no child repo has a config.

## Tested (throwaway repos)
| What | Result | Gold standard |
|---|---|---|
| `tile-windows` moved | open PR, issues, Actions settings, approval rule kept | all kept |
| Old address after a move | web 301, API redirect, `git ls-remote`/fetch/push all work | works |
| `org-move-probe`: secret, variable, environment, webhook, ruleset, branch protection, label, approval rule `all_external_contributors` | all came across | all kept |
| Secret in a post-move run | PR run read it (`secret present`, `var=hello`) | read |
| Merge queue on the org | PR 1 queued, `merge_group` run green, merged 07:47 UTC | works |
| Org defaults | workflow token read-only, all actions allowed, first-time-contributor approval | match claude-settings today |
| Stable mover with `GITHUB_TOKEN` under org defaults (item 4) | passed: a `workflow_run` job with `contents: write` created `stable` at the merged head cd7c61d (07:51 UTC) | stable branch moves |
| CI wake (item 6) | `hooks/ci_wake.py` polls runs with `gh`, no event listen; event subscriptions are not enabled for this account at all (403) | wakes on either address |

## Not yet tested (Sim Manager's list, 01:44 CST)
1. `bin/merge:5` regex `OK` names `shivinate7/claude-settings`, so a `swlshiv` remote stops every merge. Same: `bin/merge:28,36`, `install.sh:24,41-43`, `cloud-setup.sh:9`.
2. Guard and merge tests in a clone whose origin is `swlshiv` (`hooks/test_guard.py`, `merge/test_merge.py`). `hooks/shared_names.py:100` `GH_DEFAULT_LOGIN` stays `shivinate7`, since the login does not change. The owner part of each repo name must split from the login.
3. Main's ruleset and the merge tool's ruleset read (step merge-reads-ruleset): rulesets survive (tested); the merge tool's read under the new name is untested.
5. `merge/install_from_main.sh` and the pinned installed checkout: fetch, pin move, remote URL check.
7. Cloud sessions: clone by repo name; the Claude app now reaches the org. Untested from a cloud session.
8. Private children: decision `private-repos-no-ci`. Enterprise includes 50,000 Actions minutes a month (trial page; Pro has 3,000). Recheck that decision after the move.
9. Mac runner (PR 3409, variable `MAC_RUNS_ON`): re-register as an org runner limited to claude-settings, with approval for outside contributors.
10. The merge queue stays off on claude-settings until a plan fits it to the merge tool.
11. Session tags `cs-repo:shivinate7/claude-settings` and the Standing sessions record.
12. Measure jobs running at once, and queue wait, before and after.

## Port status (updated 07:00 CST Nov 27)
| Step | State | Done looks like |
|---|---|---|
| Move 18 repos | DONE; only the fork `rea` stays personal | all at swlshiv |
| Name PR claude-settings#4018 | MERGED ce36357 | merged |
| Move claude-settings, stable, reinstall | DONE 02:41 CST Nov 27 | at swlshiv |
| Child ref PRs (7) + Pages fixes | ALL MERGED (mailaudit#415 earlier; #414 at 03:38 CST) | merged |
| Renovate on org, personal install removed | DONE | all repos |
| Mac runner in org group `mac` | DONE, online, same labels | online |
| Main ruleset | none before or after (record: no repo has one yet) | unchanged |
| Sim Manager resumes sessions | TOLD 03:22 CST | resumed |
| Follow-up PR #4019 drop old owner | ready, review round 2 PASS, CI running | merged |
| Cloudflare/Render relinks, cloud environments, concurrency measure | NOT DONE | checked |

## Your settings walkthrough (owner clicks)
Each step: where, what to set, why. Pages read live at 01:56 CST unless marked. "Me" steps need only your yes.

**Before the move (tonight or morning)**
1. **Spending cap. DONE** (owner; read 14:14 CST Nov 26: enterprise budget, Actions, $5.00, $0.00 spent). https://github.com/enterprises/swlshiv/billing/budgets, then New budget, product Actions, $0 or a small amount, with alerts on. Why: the page says "If no budget is set, usage for that product is unlimited". Public repos run free. Private repos draw on the 50,000 included minutes, then bill.
2. **Fork PR approval (org default). DONE** (set by API 14:15 CST Nov 26, reads `all_external_contributors`). https://github.com/organizations/swlshiv/settings/actions, under "Approval for running fork pull request workflows", pick **Require approval for all external contributors**, then Save. Why: claude-settings uses that today (read 01:37 CST), but the org default is first-time contributors only. A repo's own setting moves with it (tested), so this only covers new repos.
3. **Workflow token.** Same page, Workflow permissions: leave **Read repository contents** on. It already matches. Leave "Allow GitHub Actions to create and approve pull requests" off unless a workflow needs it.
4. **Delete the probe repo. DONE** (owner passkey, 14:22 CST; API reads 404). https://github.com/swlshiv/org-move-probe/settings, Danger zone, Delete.
5. **Second email (optional).** GitHub's banner warns you have one verified email. If you lose it, you lose the enterprise too. https://github.com/settings/emails

**During the move**
6. **Transfers.** Me, one yes per repo (`gh api .../transfer`). Or you, at each repo's Settings, Danger zone, Transfer ownership, to `swlshiv`.
7. **Renovate on the org.** https://github.com/apps/renovate/installations/new, pick `swlshiv`, **All repositories**. Why: your ruling is a renovate.json in every repo. Repos without one get a setup PR. After that, remove the old personal install: https://github.com/settings/installations/170158781 (Uninstall).

**After the move**
8. **Mac runner.**
   - Runner group: https://github.com/organizations/swlshiv/settings/actions/runner-groups, New runner group `mac`, repository access **Selected: claude-settings**, and tick **Allow public repositories**. The Default group reads "excluding public repositories", so a public repo can't use it without that tick.
   - Re-register: me, on your yes. I get an org registration token (`admin:org` is on the token now), re-run `config.sh` on this Mac with `--url https://github.com/swlshiv --runnergroup mac`, and remove the old repo-level registration. Then set the `MAC_RUNS_ON` variable on claude-settings if its labels change.
9. **Cloudflare and Render projects.** Open the project that deploys from each moved repo, and reconnect its GitHub repo if it shows broken. Known: Cloudflare serves joyous's worker (decision `github-apps-keep-access`). Unknown which repos Render deploys. Cloudflare: https://dash.cloudflare.com (Workers and Pages, project, Settings, Build). Render: https://dashboard.render.com (service, Settings, Repository).
10. **Claude cloud environments.** At https://claude.ai/code, any environment that names `shivinate7/<repo>` should be re-picked as `swlshiv/<repo>`. Untested: the Claude app reaches the org, but a saved environment may keep the old name.
11. **Main's protection on claude-settings.** Its ruleset and branch protection move with it (tested). Check them at https://github.com/swlshiv/claude-settings/settings/rules. Optional later: an org ruleset at https://github.com/organizations/swlshiv/settings/rules, which covers every repo at once.

**Merge queue: how it works, and when**
- **What it is:** "Merge when ready" puts a PR in a line. GitHub tests each PR merged onto the ones ahead of it, then merges in order, so main never breaks from two PRs that pass alone.
- **Turn it on per repo:** Settings, Rules, Rulesets, New branch ruleset, target the default branch, tick **Require merge queue**. Pick the method (Merge), build and merge group sizes, and the required checks. In the probe it took 1 entry, the MERGE method and a 10-minute timeout.
- **Workflows must listen for it:** each required check's workflow needs `merge_group:` under `on:`, or the queue waits forever. Today no claude-settings workflow has it (`grep merge_group .github/workflows`).
- **Hold for claude-settings:** keep it off until the merge tool fits it (Sim Manager item 10; the merge tool merges directly today, decision `push-skip-on-proven-tree`). A child repo with simple CI could try it first.

**Leave alone for now**
- Larger runners (they bill per minute even on public repos), Advanced Security, SAML single sign-on, and enterprise owners and members: you're the only person in the enterprise.

## Cleanup
- Delete `swlshiv/org-move-probe` once the item 4 result is read. My token lacks `delete_repo`, so do it on the web page (Settings, Danger zone).
