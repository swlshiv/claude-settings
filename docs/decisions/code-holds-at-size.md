# Work grows with what it touches, not with the whole store

## The ruling

Owner, 2026-12-30, 16:59 CST, relayed by the banchi lead session: "probs at the claude-settings level or repo wide we need something that keeps good server scalability code practices i guess".

Owner, 2026-12-30, 23:06 CST, relayed by the same session: "let the one child session you have know to ensure whatever u did if there's some distilled scalable best practices on server side work for claude-settings to have ensure it gets them (if claued-settings doesnt have them already)".

## The practices

They apply to code that reads, saves or draws stored things: a route, a query, a press or a list. Each comes from a fault found in banchi on 2026-12-30: 1 to 6 on its Pricing page at a few thousand cards, 7 in a code review. They are practices with reasons, not measured results of a fix.

1. **The work of one request or press grows with what it touches.** It never grows with one count times another, such as cards times runs. Build an index once per read, and load what it needs in one query. The index keeps every grouping that a caller filters on, or its counts are wrong. Fault: every run's keys were joined for every product on each load.
2. **Read a thing once per request and pass it down.** Do not work out in full what the answer then throws away. Fault: one run was opened more than once in one read.
3. **A press answers with what it changed**, not with the whole list again. Fault: one tick read the whole worklist.
4. **Keep a cap on a press, and set it above the largest list the screen can draw.** An outside service's limit and a safety cap stay. Fault: the clear of one list was refused above 5,000 items.
5. **A screen reads all sizes, then writes all styles**, never row by row. Fault: a height was read after each write.
6. **Scope a style rule to its own part.** Fault: a rule for another screen was tried on every button, and took 40% of the selector time of one clear.
7. **A diagnostic log line never stops, slows or changes what it reports on.** A money or audit record that must be written before its act is not such a line. Fault: a failed write on a full disk could stop a server from starting.

The screen does not wait for a save: `docs/design/principles.md`, section "Saves and speed", already holds that.

## The lasting check

A repo that lists stored things tests the work of its loads on a made-up store far larger than the real one:

- One run loads every screen and route that lists stored things, at sizes S, 2S and 4S.
- It fails when the work of one added thing rises as the store grows.
- It counts work (steps, queries, rows, bytes, elements), never seconds.
- It takes its routes from the app's own route table, so a new route is checked with no edit. A route that does not grow with the store fails until it says why.

It tests loads only. It does not see a slow press (practices 3 and 4) or style and layout cost (5 and 6). Work inside the language or the browser, such as a set union, adds no step: rows, bytes and elements catch only some of it. Those need their own tests.

No shared check is built.

## Where it is read

`agents/builder.md` and `agents/reviewer.md` name this record. It costs one line in each, and a read of this record by an agent whose change reads, saves or draws stored things, or adds a log line. No process starts and no file is written.

Kind: process
Home: agents/builder.md
Home: agents/reviewer.md
