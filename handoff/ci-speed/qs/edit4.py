def sub(p, o, n):
    s = open(p, encoding='utf-8').read()
    assert s.count(o) == 1, (p, o[:60], s.count(o))
    open(p, 'w', encoding='utf-8').write(s.replace(o, n))


K = 'skills/ci-hygiene/SKILL.md'
sub(K, "    List when each job ends, not only the longest one. Jobs that end close together are one group.\n",
    "    Expect less than the model says, and judge a cut on five full runs or more. One suite on one kind of runner can take\n"
    "    half as long again in the next run: a Windows half took 534 to 881 s over 8 full queue runs of claude-settings\n"
    "    (51643829403 to 51655933441). There a model gave 12.9 min for the longest job. Eight full runs after the cuts\n"
    "    (51655929340 to 51659642038) gave 13.5 on average, 11.7 to 15.0.\n"
    "    List when each job ends, not only the longest one. Jobs that end close together are one group.\n")
sub(K, "    When the same case turns two unrelated queue runs red, it is flaky:",
    "    A merge queue run holds the changes of the entries ahead of it, so a red may not be its own. Before you call a red\n"
    "    yours or a flake, read the failing cases of the entries ahead. Example: claude-settings PR 5721 went red (run\n"
    "    51653596021) on cases that the runs of PR 5672 (51653585145) and PR 5720 (51653592055), both ahead of it, had\n"
    "    failed. The queue dropped those two and built it again, and it merged unchanged.\n"
    "    When the same case turns two unrelated queue runs red, and no entry they share caused it, it is flaky:")
sub('docs/decisions/ci-job-caps.md', "One half took 328 s against 578 s for the whole family, one run each on a cloud box.",
    "On a runner the halves took 416 and 386 s (run 51647303110), against 741 s for the whole family (queue run 51643829403). `checks-shoot` went from 5.3 to 12.1 min in the same two runs.")
print('edited')
