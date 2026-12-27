import json, os, re, shutil, sys
S = '/tmp/claude-0/s/536499221305/scratchpad/'
W = '/root/.claude/projects/-home-user/29cebc79-fe29-5069-be46-6547e6361bc4/subagents/workflows/'
out = sys.argv[1]
for d in ('briefs', 'child-prompts', 'qs', 'lanes'):
    os.makedirs(os.path.join(out, d), exist_ok=True)
bad = re.compile(r'gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-ant-[A-Za-z0-9-]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE|[A-Za-z0-9._%+-]+@(?!anthropic\.com|github\.com|users\.noreply|stable|main|v\d)[A-Za-z0-9-]+\.(?:com|net|org|io|me)\b')
skipped, n = [], 0
def put(src, dst, cap):
    global n
    if os.path.getsize(src) > cap: skipped.append((os.path.basename(src), 'size')); return
    try: text = open(src, encoding='utf-8').read()
    except UnicodeDecodeError: skipped.append((os.path.basename(src), 'not text')); return
    hit = bad.search(text)
    if hit: skipped.append((os.path.basename(src), 'secret or address shape')); return
    open(dst, 'w', encoding='utf-8').write(text); n += 1
for d in ('briefs', 'child-prompts'):
    for f in sorted(os.listdir(S + d)):
        if os.path.isfile(S + d + '/' + f): put(S + d + '/' + f, os.path.join(out, d, f), 200000)
for f in sorted(os.listdir(S + 'qs')):
    p = S + 'qs/' + f
    if not os.path.isfile(p) or re.match(r'(job|log|j|red|lint|mut|commit)-?[\d.]', f) or f in ('cp-main.py', 'clash.py', 'ms.py', 'checks-main.yml'): continue
    if f.endswith(('.js', '.sh', '.md')) or (f.endswith('.py') and os.path.getsize(p) < 30000) or f in ('coslow.txt', 'delivery.json', 'comp-align.json', 'coverage.json', 'mail-compliance-open.txt'):
        put(p, os.path.join(out, 'qs', f), 300000)
lanes = {'ci-caps-and-scope': 'wf_02d17ec7-241', 'child-tool-versions': 'wf_068d95f7-885', 'kill-case-and-trap': 'wf_e321a3f1-9f6',
         'child-test-map-gaps': 'wf_6071512c-d5e', 'code-check-unknown-red': 'wf_e93dee1f-a56', 'rules-lines-uncommitted': 'wf_bccc385a-a12',
         'hand-reading-fresh-round-2': 'wf_e26f2399-9f6', 'mutation-report-wait': 'wf_c7133d20-6b4', 'three-false-refusals-small-fix': 'wf_3a0901cc-7ec'}
for slug, w in lanes.items():
    t = ['# Lane %s: what each finished stage returned\n' % slug, 'In order: plan, refuter, red tests, build, review, fix tests, fix, fix check, as far as the lane came.\n']
    for i, line in enumerate(l for l in open(W + w + '/journal.jsonl') if '"type":"result"' in l):
        r = json.loads(line)['result']
        t.append('## Stage %d\n' % (i + 1))
        t.append(r if isinstance(r, str) else '\n'.join('### %s\n%s\n' % (k, v if isinstance(v, str) else json.dumps(v, indent=1, ensure_ascii=False)) for k, v in r.items()))
    text = '\n'.join(t) + '\n'
    hit = bad.search(text)
    if hit: skipped.append((slug, 'secret or address shape ' + hit.group(0)[:6])); continue
    open(os.path.join(out, 'lanes', slug + '.md'), 'w', encoding='utf-8').write(text); n += 1
for name, dst in (('.md', 'HANDOFF.md'), ('.inbox.md', 'inbox.md')):
    put('/root/.claude/handoffs/29cebc79-fe29-5069-be46-6547e6361bc4' + name, os.path.join(out, dst), 100000)
print(n, 'files;', 'skipped:', skipped)
print(sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(out) for f in fs) // 1024, 'KB')
