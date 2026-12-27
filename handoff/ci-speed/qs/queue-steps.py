"""Each step behind a `a step may not run on merge_group` line: queue-steps.py <claude-settings checkout> <root>..."""
import os, sys, re, inspect
CS = sys.argv[1]
sys.path[:0] = [os.path.join(CS, 'lint'), os.path.join(CS, 'hooks')]
import compliance_probes as c
from all_jobs_passed_rules import step_key, yaml_scalar
for root in sys.argv[2:]:
    folder = os.path.join(root, '.github', 'workflows')
    for name in sorted(os.listdir(folder)):
        text = open(os.path.join(folder, name), encoding='utf-8').read()
        if 'all-jobs-passed' not in text: continue
        try: flow = c.CiWorkflow(text)
        except TypeError:
            print(inspect.signature(c.CiWorkflow.__init__)); raise
        jobs = re.findall(r'^  ([\w-]+):[ \t]*$', text[text.index('\njobs:'):], re.M)
        for job in jobs:
            if flow.runs(job, 'merge_group', False) is False: continue
            for step in flow.steps(job):
                answer = flow.step_runs(job, step, 'merge_group', False)
                if answer is True: continue
                if answer is None and (flow.scope_narrowing(job, step) or flow.matrix_leg_runs(job, step)): continue
                if flow.push_only(job, step) or c.ci_light_step(step, False): continue
                cond = ' '.join((step_key(step, 'if') or '').split())
                if re.search(r'^\W*(failure|cancelled)\(\)', cond): continue
                label = yaml_scalar(step_key(step, 'name') or '') or yaml_scalar(step_key(step, 'uses') or '') or c.ci_script(step).strip().split('\n')[0]
                print('%-11s %-22s %-5s %-60s if: %s' % (os.path.basename(root), job[:22], answer, label[:60], cond[:170]))
