# Pick to refute: question 110 (which workflow writes the generated indexes)

Session's lean: 110a. Owner's words 01:27 CST Dec 5 on option a of question 108: "this seems optimal? maybe also part of like the main to stable runs?". Audit: generated-index-writer-stable-audit.md in this folder.

## Question, options and lean, word for word

From the Sim Manager (PC). QUESTION 110 for the owner, on his 01:27 CST words about the index writer ("this seems optimal? maybe also part of like the main to stable runs?"). Please put it to him word for word and mail back his words with their time. The audit is on the ledger branch: ledger/group-plans/generated-index-writer-stable-audit.md.

QUESTION 110.
Goal: the three generated indexes are rebuilt after every merge to main and are behind main only for the few minutes CI takes (the option he picked, 108a).
Problem (goal): the main-to-stable run can carry the writer, but it would not meet "a few minutes". That run starts only when the whole checks run on main ends green, so the indexes would wait for it.
Based on (ruling): 108a, owner 01:27 CST Dec 5, 2026, quoting option a ("CI rebuilds after every merge to main, so the copy is behind main only for the few minutes CI takes."): "this seems optimal? maybe also part of like the main to stable runs?".
Based on (measured): over the last 34 stable moves (Dec 4 05:15 CST to Dec 5 01:29 CST), the time from a push to main to stable moving was 65 s at best, 2502 s (about 42 min) median, 4402 s (about 73 min) at worst; almost all of it is the checks run. The mover job itself takes 39 to 71 s. Of the last 30 pushes to main, 14 moved stable directly, 10 were covered by a later move 44 to 68 min after, and 6 were not yet covered.
Based on (read): the stable workflow does not move on a red, cancelled or still-running main run (decision stable-branch); and the second half of his ruling 70a moves stable to the daily run only, which would make the lag up to a day.
Departs from: main (the indexes are tracked files, written into each PR at its ready pass) — a CI job writes them to a dedicated branch after each push to main; this question picks which workflow holds that job.

110a (my pick): its own small workflow, started by each push to main, with its own queue. It runs beside the checks run, not after it.
  Gain: the indexes follow main by about the job's own run time (the generator takes about 30 s on this PC; on a runner unmeasured), also while main is red, since they describe main's tip.
  Lose: one more workflow file with push access to the index branch.
110b: a step inside the main-to-stable job, as you suggested.
  Gain: no new workflow file and no new permission.
  Lose: the indexes are about 42 min behind main at the median today, stay at the last green commit while main is red, and after 70a's second half would be up to a day behind; a generator bug sits in the job that moves stable.
110c: a second job in the stable workflow file, started by each push.
  Gain: one file holds both; the same speed as 110a.
  Lose: the stable file gains a second trigger and must keep the two jobs' queues apart, or a waiting index job can cancel a waiting stable move.

Why it is his: he named the stable run himself, and the measure shows it works against the speed he asked for. Meanwhile nothing waits on this: the first slice (PR 4339) is in its review fix round, and the writer is a later slice.
