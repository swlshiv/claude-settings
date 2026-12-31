# Work grows with what it touches, not with the whole store

## The ruling

Owner, 2026-12-30, 16:59 CST, relayed by the banchi lead session: "probs at the claude-settings level or repo wide we need something that keeps good server scalability code practices i guess".

Owner, 2026-12-30, 23:06 CST, relayed by the same session: "let the one child session you have know to ensure whatever u did if there's some distilled scalable best practices on server side work for claude-settings to have ensure it gets them (if claued-settings doesnt have them already)".

## The practices

They apply to code that reads, saves or draws stored things: a route, a query, a press or a list. Each comes from a fault found in banchi's Pricing page at 3,000 cards. They are practices with reasons, not measured results of a fix.

1. **The work of one request or press grows with what it touches.** It never grows with one count times another, such as cards times runs. Build an index once per read, and load what it needs in one query. Fault: every run's keys were joined for every product on each load.
2. **Read a thing once per request and pass it down.** Do not work out in full what the answer then throws away. Fault: one run was opened more than once in one read.
3. **A press answers with what it changed**, not with the whole list again. Fault: one tick read the whole worklist.
4. **A limit on a press is above the largest list the screen can draw.** Fault: a clear was refused above 5,000 items, with no way on.
5. **A screen reads all sizes, then writes all styles**, never row by row. Fault: a height was read after each write.
6. **Scope a style rule to its own part.** Fault: a rule for another screen was tried on every button, and took 40% of the selector time of one clear.
7. **A log line never stops, slows or changes what it reports on.** Fault, found in review: a failed write on a full disk could stop a server from starting.

The screen does not wait for a save: `docs/design/principles.md`, section "Saves and speed", already holds that.

## The lasting check

A repo that lists stored things tests this on a made-up store far larger than the real one:

- One run loads every screen and route that lists stored things, at sizes S, 2S and 4S.
- It fails when the work of one added thing rises as the store grows.
- It counts work (steps, queries, rows, bytes, elements), never seconds.
- It takes its routes from the app's own route table, so a new route is checked with no edit. A route that does not grow with the store fails until it says why.

No shared check is built.

## Where it is read

`agents/builder.md` and `agents/reviewer.md` name this record. It costs one line in each, and a read of this record by an agent whose change reads, saves or draws stored things. No process starts and no file is written.

Kind: process
Home: agents/builder.md
Home: agents/reviewer.md
