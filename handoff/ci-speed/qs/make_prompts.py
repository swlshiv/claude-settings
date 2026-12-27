"""Write one start-up prompt per child repo, from one shared text and each repo's own findings."""
import os
OUT = "/tmp/claude-0/s/536499221305/scratchpad/child-prompts"
os.makedirs(OUT, exist_ok=True)
COMMON = """You are a lane in {repo}. Step: ci-hygiene-fixes. Topic: ci-hygiene.

First call the EnterWorktree tool with name ci-hygiene-fixes. Then run `git switch -c lane/ci-hygiene-fixes` and `git branch --show-current`. Then run `~/.claude/bin/lease take step-ci-hygiene-fixes --topic=ci-hygiene`. If it prints anything but `taken` or `own`, stop and tell me. I approve you working on and pushing to that branch. Keep `~/.claude/bin/mail wait` running in the background.

GOAL
This repo's CI follows the current ci-hygiene skill, so it is fast, cheap and trusted, and drops no test that can catch a break.

MY WORDS
15:23 CST Dec 24, 2026: "once the skill is fixed/finished btw you may actually start implementing those fixes in the aforementoined child repos (maybe a cloud session for each of them will be better suited)".

THE RULES THAT DECIDE
- {ci_state}
- What to copy: a child repo takes claude-settings' split of draft, ready and merge queue runs (decision child-ci-split).
- Names of repos, paths and people may appear anywhere. Only secrets stay out: tokens, keys, passwords, certificates.

DO
1. Run skill ci-hygiene on this repo: the whole audit list, and pick_check.py (step 22). Read `platforms.md` in that skill{ios}. Read this repo's own CLAUDE.md, .claude/rules and decision records first: a ruling of mine there wins over the skill.
2. Check each finding below on main before you touch it. They were read on Dec 24, 2026, from a clone that may be behind.
3. Fix what is real, smallest first. Put the high-value fixes in one draft pull request, or in several if they do not belong together. A gap that you leave becomes a debt or a note here.
4. A gap in the skill itself goes to claude-settings triage: `mail send --to repo/swlshiv-claude-settings`.

FOUND HERE BY THE REVIEW
{findings}

ALREADY GOOD HERE, keep it
{good}

NOT IN SCOPE
App features, and any change of a ruling of mine. Ask me first for those{extra_scope}.

DONE WHEN
Each audit item reads yes, n/a, or has its debt or note. Each new check was seen red once. Time figures come from real runs, never guesses. Each pull request had CI or this repo's own local gate, a fresh agent's review recorded with the merge tool, and then merged with the merge tool.

REPORT
Tell me here, short and plain: what changed, what it saves or protects, what is left, and what only I can do.
"""
OFF = "This is a private repo and its CI is off on purpose: `merge.requiredChecks` is \"none\". Read decision private-repos-no-ci in claude-settings first. Turn no trigger on. When the repo passes a strict compliance-check and this skill, tell me and wait for my answer. Until then the gate is a lane-lint PASS{gate}"
ON = "CI is on here and `all-jobs-passed` is the check that decides. Read whether main has a merge queue before you change a trigger. Turning a queue on needs a session on my computer"
IOS = ", and `ci.md` in skill ios-apps"
R = {
 "q_max": dict(repo="compassdc/q_max", ci=OFF.format(gate="."), ios="",
  f=["The Dockerfile has a base image with no digest, and no CI job builds the image.",
     "checks.yml, browser.yml and stamp.yml set `timeout-minutes` and have no hang-shell line (skill step 5).",
     "Render deploys each push to main and runs the database migrations. No Actions run shows that, and nothing holds a merge back. Say so where a session that merges will read it.",
     "A nightly was ruled out here. Do not add one."],
  g=["The database beside the tests: pinned by digest, health check, no password.",
     "The browser tier on a production build, split by measured seconds, with proof that no check is skipped.",
     "The runner that kills a hung test file and fails it by name, with no force-exit."], x=""),
 "ios-adblock": dict(repo="swlshiv/ios-adblock", ci=OFF.format(gate=", and `make native-check` on my Mac for the app."), ios=IOS,
  f=["pin-bump.yml asks for auto-merge although main requires no check, then waits for a pull request run that no trigger starts any more. So it can merge with no CI, and it never starts export-lists. That already left the lists unpublished from Oct 12 to Oct 21.",
     "Decision ci-push-skips-macos says a nightly Mac run is the backstop. checks.yml has only a manual trigger now, so no backstop runs and its alarm job is dead.",
     "The Mac job also runs shell, Node and rule-limit suites that need no Mac. Move them to Linux (ubuntu-24.04 has no zsh).",
     "Live feeds are downloaded in the build, so a change upstream can turn an unrelated pull request red.",
     "The real-browser extension runs work only on my Mac: the browser path is typed by hand and no lockfile pins Playwright."],
  g=["The Mac starts only when the scope asks for it.", "The check that a test really ran, and the list of skipped tests.",
     "The publish job that is apart from the build and holds the key alone."], x=""),
 "degen": dict(repo="swlshiv/degen", ci=OFF.format(gate=", and `make native-check` on my Mac for the app."), ios=IOS,
  f=["phone.yml installs with its own tools/phone_install.py. The shared action is swlshiv/claude-settings/actions/phone-install@stable.",
     "With CI on manual, native_run_check.py exits 0 without judging anything (debt native-gate-no-pr-run). Check what guards a native change today.",
     "A comment in milestone.yml says the account has 5 Mac slots. Another repo's record says 50. Read the real plan before anyone sizes a job by it.",
     "No CI job builds the add-on image when its Dockerfile changes: addon-image.yml starts by hand only."],
  g=["The matrix that a cheap Linux job builds, so an unwanted Mac never starts.", "The shard script that fails on an empty list or on zero tests.",
     "The image built on native arm, with a registry cache, and a smoke run that waits for real behaviour."], x=""),
 "home": dict(repo="swlshiv/home", ci=OFF.format(gate=", and `make native-check` on my Mac for the app."), ios=IOS,
  f=["Four of five workflows are switched off on GitHub, the manual TestFlight and screen-check ones too. A switched-off workflow cannot be started by hand. Tell me which ones a session needs, and I will say yes or no.",
     "An app change merges with no iOS build at all (debt pr-gates-off-private-ci).",
     "In checks.yml the Mac job picks its label by `== 'true'`. When the scope job fails, it picks Linux and skips the tests green. It must pick Linux only on an exact 'false'.",
     "A manual run of checks.yml sets every flag true, so a web or records check starts a Mac.",
     "The two add-on images are never built in CI, and their base images hold digest placeholders that nobody filled in.",
     "The TestFlight job goes on with an empty certificate secret, and then makes a new Apple certificate on each run. It should stop there."],
  g=["The scope script that is read from the base branch.", "The screen check with its identical-image test and its scan for the token.",
     "The stored signing identity with the count before and after."],
  x=". Change nothing on the live Home Assistant box"),
 "banchi": dict(repo="swlshiv/banchi", ci=ON + ".", ios="",
  f=["The design-check job runs in a container, and whether that saves time was never measured. Decision ci-container-earns-its-pull asks for 10 or more runs of each way, back to back. Measure it, or say why not.",
     "A pull request event that GitHub dropped cost 1,309 s and 4,141 s of waiting. Your own alarm workflow covers that. The shared `ci-alarm` action now has the same as `dropped-start`: use the shared one if it fits.",
     "mac.yml runs on macos-latest, which changes with no commit of ours."],
  g=["The container pinned by digest, with the test that it matches the lockfile.", "The trace kept on a red browser run.",
     "The secret scan that looks for values, not names.", "The path list that is checked against what the suite loads."], x=""),
 "mailaudit": dict(repo="swlshiv/mailaudit", ci=ON + ".", ios=IOS,
  f=["Seven of eight workflows set `timeout-minutes`, and none has the hang-shell line (skill step 5).",
     "The header of scripts/screen-check.sh tells a session to start screen-check.yml on the pull request's branch. A red run there blocks the merge (snippets.md, section 5b). Correct the header.",
     "Two of four split UI test runs hung for 47 to 60 minutes and left no log (debt duo-ui-job-hang-unexplained; runs 51441945764 and 51453567919). With the hang-shell line in place, see whether it stops such a run.",
     "The diff base in checks.yml is the pull request's `base.sha`, which goes stale when main moves. Use HEAD^1.",
     "The web screen job downloads Chromium on a Mac each time. The shared Playwright setup did not cache on a Mac until a fix that is on its way: check whether it has landed."],
  g=["The Mac label that fails safe when the scope job fails.", "The test count read from the result file, with retried tests listed.",
     "The label runs that lose nothing when they are cancelled."], x=""),
}
for name, r in R.items():
    text = COMMON.format(repo=r["repo"], ci_state=r["ci"], ios=r["ios"], findings="\n".join("- " + x for x in r["f"]),
                         good="\n".join("- " + x for x in r["g"]), extra_scope=r["x"])
    open("%s/%s.md" % (OUT, name), "w", encoding="utf-8").write(text)
    print(name, len(text))
