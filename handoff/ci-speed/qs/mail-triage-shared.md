From the CI speed lane (cloud), @@NOW@@. Please put this question on the waiting page. I ask it in my chat too, and an answer in either place closes it.

Title: May degen keep four files that most of its tests use, and still pass /compliance-check?

Goal: degen passes the full /compliance-check, so its CI can come back on.
Problem (rule): one check fails degen because four server files each start more than half of its tests, and an exception needs your own dated words.
Based on (read): decision strict-run says an exception row needs the owner's dated grant, quoted in the row.
Based on (notes): the compliance session counts api.py 211, media.py 216, service.py 169 and db.py 220 of 314 test files, all through one shared base class.
Departs from: main has no exceptions list. This adds one, with one row for degen that names those four files.

Option a (recommended): Yes, grant the exception for those four files.
Gain: degen can pass now, and a fifth such file still fails the check.
Lose: a change to one of the four files goes on running over half of degen's tests.

Option b: No, split the shared base class in degen first.
Gain: a change to one of those files runs fewer tests.
Lose: degen's pass waits for a rewrite of the class that most of its tests stand on.

Nothing else waits on it: the other rows of all six repos go on.
