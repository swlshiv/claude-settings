# Cull dead-list audit: shared brief (Roles lane, 10:33 CST Nov 29 2026)

Read-only. Repo swlshiv/claude-settings, `origin/main` at 8dc2126d70. Run `git fetch` first. Do not edit or write any file.

The rule: `docs/decisions/cull-rules.md` on origin/main. Read it whole first. A record is dead only when it is one of three things:
- (s) superseded: a later record or store ruling answers the same question and replaces it. Name that record or ruling.
- (f) finished act: a one-time act that is done and governs nothing now, such as a migration or a one-off cleanup. Name the commit or PR that did it.
- (c) fully enforced by code: every ruling sentence in the record is enforced by a named check or guard, and nothing else in the record is a ruling still in force. Name the file and function.

When you are unsure, mark the record kept. A record that holds any owner quote not repeated word for word in its live home is kept.

Always kept, never list them as dead (the owner rules on these): sim-reuse-lease-336a, sim-drive-needs-lease, precompact-handoff, design-agents, agent-model-cap, map-facts-are-checked. Also keep cull-rules itself.

Inputs:
- Your prompt gives a chunk file of record slugs. Judge every slug in it.
- The concept pages are in `docs/concepts/` on origin/main. The members files and audit notes are in /Users/shivinate/Developer/claude-settings-group-plans/*-members.md and concept-census.md. They help you find a record's concept and its rivals.
- The store is on `origin/roadmap`: `roadmap/rulings/*.json`.

Report, 30 lines at most:
- `Dead:` one line per dead record: `slug | concept | s/f/c | live home (record slug, store id, or file:function) | one-line reason`.
- `Unsure (kept):` slugs only, each with a reason of 5 words or fewer.
- `Counts:` judged N, dead N (s N, f N, c N), unsure N.
- `Unknown:` any read that failed.
