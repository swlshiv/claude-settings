# The Central clock fill builds only the fill mark

## The ruling

The owner ruled 40a on question 40. The Sim Manager picked where to file that ruling: a new record, not inside `local-time-central`. That placement is not an owner ruling.

Owner, 20:14 CST Dec 2, 2026, on question 40: "40a, but i think can easily build more than the simpler part but while im gone just 40a is fine."

Option 40a, as offered: "40a (my pick): only the fill-in mark. Gain: small build. Lose: a typed time is still possible."

Built: the fill-in mark only. A session writes `@@NOW@@`, `@@NOW:full@@` or `@@NOW:iso@@`, and `now-central --fill` fills it with the Central time. A send call and `mail send` fill it too. The mark is described in the Central time decision (`local-time-central`).

Not built, left for the owner to rule on when he is back:

- the sheet guard
- an `--append` form
- an ahead-only check

Known miss, as the option states: a typed clock time still passes until a guard change, which is a later PR.

Ground: the one-record-per-question rule (`git-one-record-per-question`) opens a record only for a new question. The prose guard's remedy for a second ruling section in a record (`rulings-declare-kind`) is to move that ruling to its own record, with its own Kind, Home and Plan lines. This record is that own record.

Kind: build
Plan: docs/decisions/clock-fill-mark-only.md#the-ruling (all)
Home: hooks/local_time.py
Home: bin/now-central
