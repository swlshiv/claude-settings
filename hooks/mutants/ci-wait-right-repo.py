# Mutant rows for the Stop hook's CI wait in a session of several repositories (rule git-ci-wait-checks-in;
# hooks/stall_watch.py). Each row names the case of hooks/test_stall_watch_stop.py that kills it.
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("ci-wait-right-repo: a check-in that names another repository's PR still counts",
     'return bool(repos) and not any(same_repo(named, repo) for named in repos)',
     'return False',
     "stall", "CI274."),
    ("ci-wait-right-repo: a merge or close in another repository closes the wait",
     ' or not same_repo(ev[-1], prs.repo_for(w[0], w[2])):',
     ':',
     "stall", "CI275."),
    ("ci-wait-right-repo: a merged PR is not scanned past, so it is asked for and hides each older wait",
     'while pr is not None and gone(open_target):',
     'while pr is None and gone(open_target):',
     "stall", "CI276."),
    ("ci-wait-right-repo: a wait opens on a PR read as merged or closed",
     'while wait is not None and wait[6] is not None and prs.target(wait[0], wait[2]) in gone:',
     'while False and wait[6] is not None:',
     "stall", "CI276."),
    ("ci-wait-right-repo: a read that failed counts as merged",
     'states[key] = None',
     'states[key] = "merged"',
     "stall", "CI277."),
    ("ci-wait-right-repo: a push in another repository is taken to be on a ready PR",
     'self.branch_of(ref) is None and same_repo(repo, self.repo_for(ref))',
     'self.branch_of(ref) is None',
     "stall", "CI271."),
    ("ci-wait-right-repo: a PR of an unnamed repository is read in the Stop's folder, not the ready call's",
     'return None if folder == "" else (None, number, folder)',
     'return None, number, None',
     "stall", "CI273."),
]
