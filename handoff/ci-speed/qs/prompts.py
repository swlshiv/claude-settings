"""Adds what tonight's checks found to each child repo's prompt, under FOUND HERE BY THE REVIEW, and tidies banchi's note."""
D = '/tmp/claude-0/s/536499221305/scratchpad/child-prompts/'
SLOW = 'The picker is slow: `scripts/tests-for.py`'
FOUND = {
    'degen': [
        'Two groups of tests run in no CI job: `native/DegenTests/` and `tools/fetch-blocklists_test.sh`. Give each a job, or say in a note why it runs by hand.',
        'The test-pick check names 11 files with no test over the newest 20 changes. Nine are workflow files: degen runs zizmor its own way, so the check cannot see it. Call the shared `zizmor` action.',
    ],
    'mailaudit': [
        'The test-pick check names 54 files with no test over the newest 20 changes. 35 are Swift files under `native/` for which `scripts/tests-for.mjs` names no Swift test: teach it that link. 11 are mockups that lie outside the mockups folder.',
    ],
    'q_max': [
        'The start line says that a merge runs no test. The steps `Tests` and `Tests that read documents` take their shard from the matrix, so the local gate cannot run them: do not list those two. Name a step that runs without a matrix, then list it in `merge.readyChecks`.',
    ],
    'home': [
        'The start line says that a merge runs no test. The test steps of jobs `test` and `addon` have no name, so they cannot be listed: name them, then list them in `merge.readyChecks`.',
    ],
    'banchi': [],
    'ios-adblock': [],
}
LAST = '- Run `python3 ~/.claude/lint/compliance_probes.py lag .` first: it prints each piece of setup that this repo still lacks, with its fix.'
for name, items in FOUND.items():
    p = D + name + '.md'
    s = open(p).read()
    if name == 'banchi':
        line = next(x for x in s.split('\n') if x.startswith(SLOW))
        s = s.replace(line + '\n\n', '', 1).replace('REPORT\n\nTell', 'REPORT\nTell', 1)
        items = [line]
    head = 'FOUND HERE BY THE REVIEW\n'
    assert s.count(head) == 1, name
    at = s.index(head) + len(head)
    if LAST not in s:
        s = s[:at] + LAST + '\n' + ''.join('- %s\n' % i for i in items) + s[at:]
    open(p, 'w').write(s)
    block = s[s.index(head):].split('\n\n', 1)[0]
    print(name, block.count('\n- '), 'items;', 'slow note in REPORT' if SLOW in s[s.index('REPORT'):] else 'ok')
