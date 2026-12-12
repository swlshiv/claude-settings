# Concept page audit: shared brief (Roles lane, 09:00 CST Nov 29 2026)

Each audit agent gets a concept id and purpose line in its own prompt and reads this file for the rest.

Read-only. Repo swlshiv/claude-settings; read from a fresh `origin/main` (git fetch first) and `origin/roadmap` (`roadmap/rulings`). Do not edit or write any file.

Inputs
- The census: /Users/shivinate/Developer/claude-settings-group-plans/concept-census.md. It lists each record and store id with its main concept and any others. It is a first cut built from keywords, so judge each candidate by its content.
- Model pages: `docs/concepts/roles.md` and `docs/concepts/guards.md` on origin/main. The member test: /Users/shivinate/Developer/claude-settings-group-plans/roles-members.md, line 3.
- The concept list with each purpose line: /Users/shivinate/Developer/claude-settings-group-plans/decisions-by-concept-plan.md. The list itself is in the Roles lane's plan, and your prompt repeats your concept's line.

Picks
- Q3 (a): a record or ruling that fits several concepts is listed whole on each page.
- Q1 (a): a page over 40 KB splits by purpose. Estimate the size at about 220 bytes per store id and about 250 per record. If your page would pass 40 KB, propose the split: two ids, a purpose for each, and which members go where.
- Rule out a member whose subject is another concept's main subject, unless it truly fits both.

Task
1. Read every census row naming your concept, main or other.
2. Read every other record or store id whose text plainly fits your purpose, even if the census missed it. Grep titles and ruling text.
3. Decide each member by its content.

Report, capped at 40 lines:
- `Members:` the record slugs, comma-separated, main members first.
- `Rulings:` the store ids, comma-separated.
- `Left out:` the census rows for this concept you dropped, each with a reason of 5 words or fewer.
- `Added:` the members the census missed.
- `Probes:` 2 rulings a planner would look for on this page, each as id plus 8 words.
- `Size:` the estimated bytes, and the split proposal if one is needed.
- `Test:` one line saying what belongs on this page.
- `Unknown:` any read that could not run.
