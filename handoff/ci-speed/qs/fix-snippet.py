"""In checkout touched-tests-shards: the sharded edited-tests snippet gets the hang stop that the skill asks of each run: step."""
p = 'skills/ci-hygiene/snippets.md'
s = open(p, encoding='utf-8').read()
i = s.index('## Hang stop in a child repo')
j = s.index('defaults:\n', i)
k = s.index('```', j)
block = s[j:k]
assert block.count('\n') == 3 and '    shell: python3' in block, block[:80]
a = s.index("Replace `touched` with these two jobs:")
old = '```yaml\njobs:\n  count:\n'
at = s.index(old, a)
s = s[:at] + '```yaml\n' + block + 'jobs:\n  count:\n' + s[at + len(old):]
out = '      - id: count\n        run: |\n'
at = s.index(out, a)
down = ('      - name: Download hang-shell\n'
        '        if: false\n'
        '        uses: swlshiv/claude-settings/actions/push-skip@stable\n')
s = s[:at] + down + s[at:]
s = s.replace("Replace `touched` with these two jobs:",
              "The `count` job has a\n`run:` step, so the file takes the hang stop's `defaults:` too (\"Hang stop in a child repo\"). Replace `touched` with these two jobs:", 1)
open(p, 'w', encoding='utf-8').write(s)
