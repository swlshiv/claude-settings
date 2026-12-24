"""Print, or with --write apply, the re-points of cites to names that PR 2 moves."""
import re, subprocess, sys
ROLE = "LANE_ROLE STANDING_ROLE MERGE_ROLES LANE_MERGE_REPO role_path read_merge_record lane_role_record read_merge_role own_lane_head lane_own_pr_refusal write_merge_role standing_draft_refusal draft_records_refusal standing_refusal LOCAL_LEASE_REMOTE lane_on_another_head".split()
TESTS = {"merge/test_merge_role.py": ("merge/test_merge.py", "MergeRoleCheck OwnSessionLinkReads StandingMergeRole LaneOwnMerge LaneRefusals GuardRoleNamesMatch LaneRoleWriter StandingGrantSwitch LocalSessionRoleCheck UnparsedRecordStanding".split()),
         "merge/test_merge_lane_pass.py": ("merge/test_lane_lint.py", "LintPostsPassComment LintCheckReviewed LintCheckJoin LintCheckRollup ReplacedAtHandIn ReplacedUsage ReplacedDocs".split()),
         "merge/test_merge_lane_resume.py": ("merge/test_lane_lint.py", "MergedLintTree LintResumesPassedJobs LintResumesPushedMerge CarriedVerdictLine".split()),
         "merge/test_merge_lane_mutate.py": ("merge/test_lane_lint.py", "MutateReportReader MutateLoadCap MutateLegVerdictDir BatchHeadMutation test_mutation_test_\\w*".split())}
files = subprocess.run(["git", "ls-files", "docs", "janitor", "skills", ".claude", "lint", "hooks", "merge", "GLOSSARY.md", "README.md", "tests", ".github"], capture_output=True, text=True).stdout.split()
rows = [("merge/merge.py", "merge/merge_role.py", n) for n in ROLE] + [(old, new, n) for new, (old, ns) in TESTS.items() for n in ns]
for f in files:
    if not f.endswith((".md", ".py", ".yml", ".json")) or f in TESTS or f in ("docs/debts/notes.md", "merge/merge_role.py"):
        continue
    try:
        s = open(f, encoding="utf-8").read()
    except (UnicodeDecodeError, FileNotFoundError):
        continue
    for i, line in enumerate(s.split("\n"), 1):
        if "merge.py" not in line and "test_lane_lint.py" not in line:
            continue
        for old, new, name in rows:
            short = old.split("/")[1]
            if short not in line or name.split("\\")[0] not in line:
                continue
            for path in (old, short):
                if not re.search(r"(?<![\w/])%s" % re.escape(path), line):
                    continue
                m = re.search(r"(?<![\w/])%s\W{1,14}(class |classes |read )?\W?%s\b|\b%s\b\W{1,4}(in|\()\W{0,3}(?<![\w/])%s" % (re.escape(path), name, name, re.escape(path)), line)
                if m:
                    print("%s:%d  %s -> %s  | %s" % (f, i, name, new, line[max(0, m.start() - 40):m.end() + 40]))
