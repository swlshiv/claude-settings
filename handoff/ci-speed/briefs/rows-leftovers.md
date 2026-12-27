# Lane `lane/compliance-leftovers`: small findings of the compliance reviews of Dec 24

Read briefs/common.md first. Base: 91094633484cf9f434182c17bfe64561782a8d84, the head of PR 5834 (reviewed, on its way to main). Build on that commit. All findings come from passed reviews: none is a bug that lets a gap pass, so change nothing beyond them.

## The start line of a child repo (what a session reads and then does)

1. **A fix that does not work.** `lag_items`, item `no test on merge`, says "list the test steps in merge.readyChecks". In q_max the test steps take `env` values from `matrix.shard` and `strategy.job-total`: bin/ci-job reads such a named step as unknown, so listing it clears the item and makes every ready pass unknown. In home the test steps have no name, so they cannot be listed. The fix must say what works: name a step that runs the tests with no `matrix`, `strategy` or `needs` value, then list it. When the repo's only test steps are of a kind that ci-job cannot run, the item says that. Read bin/ci-job for what it cannot run, and use its reader if one exists.
2. **The printed command.** `hooks/child_start.py` prints `compliance_probes.py lag .`, which fails with "no GitHub origin to read" from a subfolder. Print the quoted top folder of the checkout.
3. **The word floor.** `lag_pins` wants four words. `# pinned: signing keys` follows the printed advice and stays an item. The `pinned: <reason>` form needs one word of reason, no more.
4. **The failed-install notice** (cloud-setup.sh `failed_notice`). When it is appended to a file that holds the pointer to CLAUDE.md, the rules are loaded, yet the text says that no rule is active. In that case say that the install did not finish, and that guards, agents and hooks may be missing.
5. **The cost** in the hook's comment says 0.45 s. Reviewers measured on banchi a median of 0.99 s at load 9.6 and 0.96 to 1.26 s at load 13 to 15. Measure five runs, and state the figure with its repo, load and date.

## The probes

6. **A private repo with CI off reads as out for doing what decision `private-repos-no-ci` says.** `ci: queue-ready: gap - no merge_group trigger` and `ios: ci checks: gap - no pull_request workflow` get the grade that `pull-request` already gives such a repo: `known gap - waits for compliance: private repo, no required check`. Use the one test that decides this today, for both. home, ios-adblock and degen are the real cases. A public repo, or a private one with CI on, keeps its gap.
7. `CiWorkflow.step_if`: a plain `if:` whose value goes on to a deeper line is read by its first line only. Treat it as unread, as `condition()` does for a job.
8. `CiWorkflow.step_if`: an `env:` value that is a bare or chosen-text expression (`W: ${{ github.event_name }}`) is guessed as an output. Return the guess only when the expression reads an output or a `needs` result. Else `env.W` stays unread.
9. `MACOS_IMAGE`: its comment says that the match ends at the first label, and it now runs to the end of the line. Read a flow list over several lines, a block list under `os:` or `labels:`, and `- {os: macos-latest}`.
10. `ci_make_weight`: a rule line with `/` that names a walked target loses its prerequisite. Return None there. `ci_shared_checks`: a pin at another ref says "pinned at <ref>, not @stable". `lint/find_copies.py`: "no longer copied from" and "the idea is copied from" are no copy.
11. Cases that no test holds yet: Make prerequisites, npm `pre` and `post` scripts, `if: false` and a local action in `shared-checks`, `working-directory`.
12. The two Duo device ids are typed in lint/compliance_probes.py, hooks/blind_brief.py and lint/check_ios_mockup.py. Give them one home in lint/layout.py. hooks/blind_brief.py must load no more than today when a brief has no device list.

## The texts

13. skills/compliance-check/probes.md: the rows `ship path`, `ci checks` and `playwright` say what gives `unknown`. `ci checks` also says that a compile behind a test of the branch's name is `unknown`, on purpose.

Prove it on the six child clones (read-only): the probes `ci`, `ios`, `playwright` and `lag`, base against head, and list each line that changes. Only the lines of points 1, 3 and 6 should.
