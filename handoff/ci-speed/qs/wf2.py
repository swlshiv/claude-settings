p='/root/.claude/projects/-home-user-claude-settings--claude-worktrees-windows-stamp--claude-worktrees-fixtureless/29cebc79-fe29-5069-be46-6547e6361bc4/workflows/scripts/ci-hygiene-coverage-review-wf_38f3c54a-408.js'
s=open(p).read()
def r(o,n):
    global s
    assert s.count(o)==1,(o,s.count(o)); s=s.replace(o,n)
r("the general lesson in one to three plain sentences, with no detail of a private repo","the general lesson in one to three plain sentences; naming the repo and its file as the example is welcome")
r("${vis === 'private' ? 'This repo is PRIVATE and the skill is public: `teach` holds no name, host, path, secret name or detail of it.' : ''} ","The owner allows repo names, paths and lessons of private repos in the public skill (15:20 CST Dec 24, 2026); only secrets (tokens, keys, certificates, passwords) stay out. ")
r("No private repo detail may appear in \\`text\\` (home, ios-adblock, degen and q_max are private).","Repo names, paths and lessons may appear in \\`text\\`, private repos included; secrets may not.")
r("Does it leak a private repo's detail into a public file?","Does it hold a secret (names and paths are fine)?")
r("ci-container-earns-its-pull.\nReport","ci-container-earns-its-pull, private-repos-no-ci.\nReport")
open(p,'w').write(s); print('ok')
