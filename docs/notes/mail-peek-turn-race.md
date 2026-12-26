# A turn that starts during a mail check keeps the old tip

`deliverMail` in `mods/session-board/hooks/register.mjs` clears its last tip at a turn start. A check that is still running then sets it again when it ends with no new mail. A lease taken or a folder changed in that one turn is then seen only when the mail ref next moves. The window is about one second in each 30 s beat. Comparing the turn count before and after the check would close it. Found by review, 2026-12-26; not seen in use.
