"""Throwaway probe: the red runs of the late-cut tests, and two mutants, at the test commit."""
import subprocess
import sys

SPLIT, GUARD = "lint/test_windows_split.py", "lint/test_report_guard.py"
LEGS = {
    "split-red": (None, [SPLIT, "LintToolSplit", "SplitJobs"]),
    "dropped-step-green": (None, [SPLIT, "LintToolSplit.test_no_check_step_of_a_cut_lint_job_drops_out"]),
    "dropped-step-mutant": ((".github/workflows/checks.yml", "- name: Map check\n", "- name: Map check gone\n"),
                            [SPLIT, "LintToolSplit.test_no_check_step_of_a_cut_lint_job_drops_out"]),
    "shard-green": (None, [GUARD, "ShardWiring"]),
    "shard-mutant": ((GUARD, 'unittest.main(testLoader=shard_loader("REPORT_GUARD_SHARD"))', 'unittest.main() if len(sys.argv) > 1 else print("Ran 1")'), [GUARD, "ShardWiring.test_a_bad_shard_value_fails_loudly_and_runs_nothing"]),
    "pins-red": (None, None),
}
PINS = ["lint/test_check_guardset_lists.py", "lint/test_check_project_ops_roles.py", "lint/test_check_skill_model_rows.py",
        "lint/test_check_record_slugs.py", "lint/test_ready_rows_lockstep.py", "lint/test_windows_rest_split.py"]


def run(args):
    done = subprocess.run(["python3"] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    lines = [x for x in done.stdout.splitlines() if x.startswith(("FAIL:", "ERROR:", "FAILED", "OK", "Ran ", "AssertionError"))]
    print("CUTS %s exit %d\n  %s" % (" ".join(args), done.returncode, "\n  ".join(x[:300] for x in lines + ["TAIL"] + done.stdout.splitlines()[-14:])), flush=True)


mutant, args = LEGS[sys.argv[1]]
if mutant:
    path, a, b = mutant
    text = open(path, encoding="utf-8").read()
    at = text.rindex(a)
    open(path, "w", encoding="utf-8").write(text[:at] + b + text[at + len(a):])
for one in ([args] if args else [[p] for p in PINS]):
    run(one)
