def sub(p, o, n):
    s = open(p, encoding='utf-8').read()
    assert s.count(o) == 1, (p, o[:50], s.count(o))
    open(p, 'w', encoding='utf-8').write(s.replace(o, n))


w = '.github/workflows/checks.yml'
sub(w, "split from checks-shoot after it ran 9.5 min there. Same install and same scope conditions as checks-shoot.",
    "split from checks-shoot after it ran 9.5 min there. Same install as checks-shoot. Every step waits on the shoot flag alone.")
sub(w, "3.1 min or less since run 42826151332.\n    # The browser install is the only network step.",
    "3.1 min or less since run 42826151332.\n    # All of them predate the guard fixtureless shard, the last suite here. The browser install is the only network step.")
sub('docs/debts/lane-builds-open-pr-twin.md', "its read is `gh pr list`, which uses GraphQL, and the cloud answers HTTP 403.",
    "its read is `gh pr list` (read `_prior_pull_requests` in lint/search_claims.py), which uses GraphQL, and the cloud answers HTTP 403.")
sub('docs/debts/suite-stage-whole-runs-pass.md', "The simulator suite has no switch for one case, and decision",
    "The simulator suite has no switch for one case (read lint/test_sim_test.sh, which takes no argument), and decision")
print('edited')
