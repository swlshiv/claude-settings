# Watching costs less than what it watches

## Ruling

Owner, 2026-10-21. Rule `outcomes-mechanize-rules` (root CLAUDE.md) states it as: "Watching must cost less than what it watches (owner, 2026-10-21)." The commit that wrote the "never on a timer" wording (Oct 22) gives the same reason. The owner's typed words are not in the notes this record was written from.

## What it means

- A watch costs less than what it watches. Its record states its cost: process starts, files written, and how often. A test proves that cost.
- Tracking, logging, monitoring and measuring run inside a process already running, and only when someone asks for the result. They never run on every tool call.
- A timer is allowed only when its record shows it costs less than it saves. A timer starts no new long-lived process. Owner ruling 3.15 (2026-11-11 13:22 CST) is the timer record in `session-messages.md`.
- A log needs a named reader, or it is not written.
- A one-time check-in that waits on one named outside event (a CI run, a reply) is not tracking. It fires once, closes, delays or expires nothing, starts no long-lived process, and writes no local file.
- These limits cover what we build. They never bar a tool the owner chooses to run.

## Records that state their cost under it

`stall-watch.md`, `ci-wait-reads-run-status.md`, `machine-load-brake.md`, `session-board-mod-limits.md` and `pace-numbers-reader.md` each state the cost of their watch, log or timer.

## Cost of this record

None. It is text. It starts no process, writes no file at run time and sets no timer.

Kind: process
Home: rule:outcomes-mechanize-rules
