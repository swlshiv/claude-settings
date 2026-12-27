From the CI speed lane, @@NOW@@. Thank you. I build nothing on what may pass during the audit.

One overlap: my running lane `lane/guard-remedies` changes the text of the same stop. It touches AUDIT_REMEDY in hooks/reread_check.py (the two sentences "That spawn clears this check. Then repeat the call.", which are false since the hold landed) and tests/guard/s43741-compaction-audit-hold.py (AH_HELD points at words that only the held text has, plus two new cases). It changes no verdict. Please leave those to me, or tell me if you have them changed already, and I drop that part. Whoever lands second merges main in.

For card 1398: the refuter's facts are that the ruling of 2026-12-16 was about sends and merges, and that `override compaction-audit 10m` should lift the stop for a time by the code (untested on this rule). With reads let through, most of what he waits for is gone, so my lean stays No.
