import sys

W = '/home/user/claude-settings/.claude/worktrees/compliance-rows-rest/'


def swap(rel, old, put):
    s = open(W + rel).read()
    assert s.count(old) == 1, (rel, s.count(old), old[:70])
    open(W + rel, 'w').write(s.replace(old, put))


if sys.argv[1] == 'text':
    swap('docs/decisions/strict-run.md',
         '- Runs every probe in `GROUPS` except `scorecard` and `lag`, plus `lint/find_copies.py`. `hooks` runs on the parent.',
         '- Runs every probe in `GROUPS` except `scorecard` and `lag`, plus `lint/find_copies.py`, and `lint/check_agent_models.py` on\n'
         '  each tracked `.claude/agents/*.md` of the child. `hooks` runs on the parent.')
    swap('docs/decisions/strict-run.md',
         'Lane 1, the command, lane 3, the hand readings,', 'Lane 1, the command, lane 2, the exception list, lane 3, the hand readings,')
    swap('skills/compliance-check/probes.md',
         '| a Haiku model in agent frontmatter. A child that tracks',
         '| in agent files: a Haiku model, a missing `model:` pin or one that differs from its role\'s row, a wrong or missing `effort:`, an MCP tool the agent may not reach, and a fixed model name in the text. A child that tracks')
elif sys.argv[1] == 'idtest':
    swap('lint/test_compliance_probes.py',
         '''        with self.subTest(case="plainly for a push, with an output that the rollup's chain reads"):
            step = "      - id: p\\n        if: github.event_name == 'push'\\n        run: npm test\\n"
            text = self.job(self.green(), "made", "    outputs:\\n      v: ${{ steps.p.outputs.v }}\\n", run=None,
                            more=HANG_DOWNLOAD + step)
            text = self.job(text, "takes", "    needs: made\\n", run="echo ${{ needs.made.outputs.v }}")
            self.judge(self.repo(text), 2, "unknown", queue_ready="unknown")
''',
         '''        for name in ("p", '"p"'):
            with self.subTest(case="plainly for a push, with an output that the rollup's chain reads", id=name):
                step = "      - id: %s\\n        if: github.event_name == 'push'\\n        run: npm test\\n" % name
                text = self.job(self.green(), "made", "    outputs:\\n      v: ${{ steps.p.outputs.v }}\\n", run=None,
                                more=HANG_DOWNLOAD + step)
                text = self.job(text, "takes", "    needs: made\\n", run="echo ${{ needs.made.outputs.v }}")
                self.judge(self.repo(text), 2, "unknown", queue_ready="unknown")
''')
elif sys.argv[1] == 'idcode':
    s = open(W + 'lint/compliance_probes.py').read()
    a = s.index('    def push_only(self, job, step):')
    b = s.index('\n    def ', a + 10)
    f = s[a:b]
    old_i = '        from all_jobs_passed_rules import step_key, unwrap\n'
    old_n = '        number = step_key(step, "id")\n'
    assert f.count(old_i) == 1 and f.count(old_n) == 1
    f = f.replace(old_i, '        from all_jobs_passed_rules import step_key, unwrap, yaml_scalar\n')
    f = f.replace(old_n, '        number = yaml_scalar(step_key(step, "id") or "")\n')
    open(W + 'lint/compliance_probes.py', 'w').write(s[:a] + f + s[b:])
