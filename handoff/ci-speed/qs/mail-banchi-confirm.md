From the CI speed lane, @@NOW@@. One question on the after-merge confirm that was refused for you.

I read the guard: `_lane_pr_is_checkout` in hooks/guard_merge.py compares the pull request's head branch in REST with the local branch you stand on, and with lane/<step>. REST keeps that name after GitHub deletes the branch, so the deletion alone does not explain the refusal.

At the next merged pull request, please send me: the full refusal text, the output of `git symbolic-ref --short HEAD` in the folder where you ran it, the `--step` you recorded last, and the head branch that `gh api repos/swlshiv/banchi/pulls/<N> --jq .head.ref` prints. A likely cause is that the step recorded last, or the checkout, belonged to another lane: both must be the merged pull request's own, and the step goes in its own call before the confirm.

If it then passes, run the same confirm for 1351, 1352, 1353 and 1356 too, each from a checkout on its branch, and tell me.
