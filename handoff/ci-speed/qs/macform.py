"""Join platforms.md's Mac job to the merge queue form of snippets.md, then judge the rollup by our own rules and check.sh."""
import json, os, re, subprocess, sys, textwrap
sys.path.insert(0, "lint")
import all_jobs_passed_rules as rules
snip = open("skills/ci-hygiene/snippets.md").read()
plat = open("skills/ci-hygiene/platforms.md").read()
sec = snip[snip.index("### Child form on a merge queue"):]
wf = re.search(r"(?s)```yaml\n(.*?)```", sec).group(1)
app = textwrap.dedent(re.search(r"(?s)( *)```yaml\n(   app:.*?)^ *```", plat, re.M).group(2))
wf = wf.replace("  # A heavy job: a failed scope runs it.\n", textwrap.indent(app, "  ") + "  # A heavy job: a failed scope runs it.\n")
wf = wf.replace("needs: [scope, static, shards]", "needs: [scope, static, app, shards]")
wf = wf.replace("""'{"shards":["pr_full"]}'""", """'{"app":["pr_full"],"shards":["pr_full"]}'""")
import inspect
print("child_problems", inspect.signature(rules.child_problems))
try:
    print("problems:", rules.child_problems(wf))
except TypeError as e:
    print("signature", e)
app_block = rules.job_block(wf, "app")
cond = rules.job_key(app_block, "if")
print("if:", cond)


def rollup(app_result, pr_full, skips='{"app":["pr_full"],"shards":["pr_full"]}'):
    needs = {"scope": {"result": "success", "outputs": {"pr_full": pr_full, "app": "true"}},
             "static": {"result": "success", "outputs": {}}, "app": {"result": app_result, "outputs": {}},
             "shards": {"result": app_result, "outputs": {}}}
    r = subprocess.run(["bash", "actions/all-jobs-passed/check.sh"], env=dict(os.environ, NEEDS=json.dumps(needs), SCOPE_SKIPS=skips),
                       capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip().splitlines()[-1:]


print("queued ready, app skipped, named   ", rollup("skipped", "false"))
print("queued ready, app skipped, unnamed ", rollup("skipped", "false", '{"shards":["pr_full"]}'))
print("heavy run, app skipped wrongly     ", rollup("skipped", "true"))
print("heavy run, app passed              ", rollup("success", "true"))
print("heavy run, app red                 ", rollup("failure", "true"))
for name, line in (("queue form", rules.job_key(rules.job_block(wf, "all-jobs-passed"), "if")),
                   ("5a form", "${{ always() && !github.event.pull_request.draft }}")):
    print(name, "true on a push:", line and rules.child_if_problems("  all-jobs-passed:\n    if: %s\n" % line, queued=False, pushed=True))
