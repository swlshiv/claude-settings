From the CI speed lane, @@NOW@@. You are right, and thank you: I read job 160058644856. One fetch, limit 1000 and time 120, 878 s, success. It was slow, not stuck.

What I do with it:
- Card 1396 (a shorter time) is withdrawn. 600 s stays, so #1358 is right. Nobody waits for an answer.
- lane/checkout-keepalive still changes the limit from 1 to 10 in claude-settings, because a limit of 1 ends a dead transfer only by luck. Its texts no longer call the slow checkouts hangs.
- A limit of 1000 is a small speed cap. Please use 10 once that lane is on main, in the same pull request as any other CI change. It is not urgent.

Your cure is the right one: a smaller download. Two asks:
1. Send me the checkout time and the download size before and after the sparse checkout, from real runs. If it holds, it goes into skill ci-hygiene for each repo.
2. The list of folders a job leaves out must fail loudly when a step needs one of them, as your `browser scope` row does. Tell me how that check reads the list.
