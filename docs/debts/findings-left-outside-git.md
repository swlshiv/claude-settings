# A finding left in the app's shared notes folder never reaches git

- **What.** The desktop app gives a session a notes folder outside the repo (`side-session-notes`), and a brief can send large findings there. A session that stops there leaves them on one computer, where a cloud session cannot read them, and nothing warns. Seen on 2026-12-27: the lists of presses that wait in banchi, degen and q_max sat there overnight, until the owner asked why.
- **Where.** `lint/report_guard.py`, the report checks at Stop. None reads a cited path.
- **Decision.** none
- **Retire.** The Stop hook asks for a tracked copy when a report hands over a file under `side-session-notes`. A case in `lint/test_report_guard.py` shows it red.
- Seen: 2026-12-28 x1
