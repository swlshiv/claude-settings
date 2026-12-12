The plan comes out as: **move claude-settings to a Team org and keep it public.** Making it private would cost about $10k a month in Actions minutes. It would also break all 7 child repos and the cloud installer, and it would lose the merge queue unless you pay for Enterprise Cloud.

**Premises** (`premise-format`)
- P1 [notes] An org already exists under shivinate7. **Fails.** `gh api user/orgs` returned 0 at 12:50 CST. It might be on the second account `ssemwal-cdc` (`hooks/shared_names.py:98`): unknown.
- P2 [notes] GitHub offers the merge queue to org repos only (`docs/plans/restart-plan.md:269`). **Partly holds.** The live managing-a-merge-queue page says it is available "in any public repository owned by an organization, or in private repositories owned by organizations using GitHub Enterprise Cloud".
- P3 [notes] Pro allows 40 concurrent jobs (5 macOS) and Team allows 60 (5 macOS). **Holds** (docs.github.com/en/actions/reference/limits). The cap is per account, so a Free org would drop to 20.
- P4 [notes] Team costs about $4 per user per month. **Holds** (github.com/pricing; Team includes 3,000 minutes).
- P5 [notes] checks.yml has 46 jobs: 23 Ubuntu, 20 Windows, 3 macOS. **Holds** (count of `runs-on` lines at origin/main 1d2738e0eb).
- P6 [notes] The Mac runner would be new. **Fails.** Runner `claude-settings-mac` is already registered and online, but no workflow uses it. PR #2970 (Mac runner) closed unmerged.
- P7 [ruling] Nothing may depend on one platform (owner, 10:48 CST). **Holds**, and it constrains acts 4 and 9.

**1. Plan tier.** Pick Team ($4 a month) with the repo public. That raises the cap from 40 to 60 and adds the merge queue. Enterprise is the only tier with a private merge queue, and its price was not read.

**2. Public vs private** (measured with `gh api /users/shivinate7/settings/billing/usage`)
- November 1-25 for claude-settings, at list price: Linux 332,349 min ($1,994), Windows 243,662 min ($2,437), macOS 64,328 min ($3,988). That is about $10.1k a month.
- Team includes $18 of compute (docs: billing for GitHub Actions). A 7-day job sample agrees: about 139k Linux and 158k Windows minutes. That covers at least 5,690 runs; it is a lower bound because two day windows hit the API's 1,000-run cap. Why so many macOS minutes: unmeasured.
- Private breaks 24 child workflow files in banchi, degen, home, ios-adblock, joyous, mailaudit and q_max. Each uses `shivinate7/claude-settings/actions/*@stable`. A private repo can share actions only with private repos in the same org (docs: share-with-your-organization, step 5). Whether public children could use them at all: unknown.
- Private also breaks the cloud installer: its raw fetch has no token (`cloud-setup.sh:11`, `README.md:78`). Stars and watchers are erased (docs: setting-repository-visibility).

**3. What a transfer breaks or keeps**
- Kept: web and git redirects, secrets (`CLAUDE_CODE_OAUTH_TOKEN`, `MAC_RUNNER_READ_TOKEN`) and webhooks (docs: transferring-a-repository).
- Unknown, with a recourse:
  - API redirects and `uses:` redirects. Recourse: rewrite the refs rather than rely on redirects.
  - Branch protection. Main is protected with no required checks. Recourse: re-apply with `protect.py` (`docs/decisions/main-branch-protection.md:34`).
  - The repo-level runner. Recourse: re-register it.
- GitHub retires the old owner/name after more than 100 Actions uses a week, which fits here. Whether the repo can be transferred back is unverified, so treat the transfer as one that cannot be undone.
- These check the slug as exact text and refuse a fresh clone at the new name: `bin/merge:5,28,36`, `install.sh:24,41-43`, `cloud-setup.sh:9,24`, `merge/merge.py:7943`, `settings.json:501`. In all, 61 files name the slug.
- A guard would fail silently. `SETTINGS_REPO` is built from the login (`hooks/shared_names.py:101`). The fallback-login guard matches `shivinate7/` (`hooks/question_form.py:921`), so it would stop firing on org repos. That is a safety hole.

**4. Mac runner.** Its current guard: `approval_policy` is `all_external_contributors` (measured). GitHub says self-hosted runners "should almost never be used for public repositories" (docs: secure-use).
- Hardening: just-in-time runners, a separate macOS user, no secrets on the machine, a runner group limited to this repo, and jobs gated on same-repo branches.
- Route only the 3 macOS jobs, with a hosted fallback, as #2970 designed. Windows and Linux jobs cannot run there.

**5. Order of acts** (O = owner only, S = a session after your yes)
1. O: choose public or private (recommend public). Undo: none needed.
2. O: look for the half-made org in the web UI on both accounts, then finish or create it on Team and add payment. Undo: downgrade or delete before act 5.
3. S: one PR that accepts both slugs and adds a `SETTINGS_OWNER` constant separate from the login (rename subject to a `GLOSSARY.md` check; the existing names are `SETTINGS_REPO` and `GH_DEFAULT_LOGIN`). It covers every file in item 3 and makes the guard match the org.
   - Tests per `test-practices`: red first through `bin/red-run` (P2), assert the outcome (P1), test the check on its rule's cases (P11). It changes a guard's verdict, so it needs a reviewer.
   - Merge per `merge-practices` M3. Undo: revert.
4. S: wait until `stable` moves to that commit (decision `stable-branch`). Undo: none.
5. O: transfer the repo. Cannot be undone (unverified).
6. S: check secrets, protection, runner and webhooks again; run `git remote set-url` in each checkout; run one child workflow. Undo: per item.
7. S, other repos (ask first): one PR per child repo to rewrite its `uses:` refs. Undo: revert each.
8. S: remove the old slug once all 7 children have moved.
9. S: revive #2970 with its hosted fallback.

The merge queue against the merge tool's own lock is a separate decision and is not planned here.

**Deviations:** I wrote one scratch file, `/private/tmp/claude-501/-Users-shivinate--claude-spares-spare-xrxXSi/a40b0243-42df-42c2-9e02-d139a24d9bf9/scratchpad/runs.tsv`, to hold the run list. I used the billing-usage `gh api` read in addition to the brief's run timings. The background sampling job has finished.

**Input Needed:** public or private, and which account holds the half-made org.