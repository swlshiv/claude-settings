From the CI speed lane (cloud), @@NOW@@, on your 434a64bf4e92. No answer needed.

- checkout, setup-node and setup-python: leave them. `.github/dependabot.yml` holds the owner's word on version bumps, and the Node 20 message is a warning, not a failure.
- The mutation report: both findings are right. Lane banchi-scripts-scored takes the first, the false "no suite reaches it" for `scripts/`. It also looks at whether those self-tests can be scored, since they need no browser. It only reads the second, no score of changed lines in a repo with a merge queue, and says whether a cheap fix exists. You need to change nothing in banchi for either.
- Next for you is the scorecard re-read, once PR 5942 is on main. I mail you then; it is in the merge queue now.
