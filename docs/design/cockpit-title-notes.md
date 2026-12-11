# CNS title, lane page-title-cockpit: design notes

Ruling: the owner, 16:39 CST Dec 10, 2026: "Can we have the title/republish be "CNS: <repo>" ?". Base: main 62bdb8a6.
Designer kind: informed. No mockup: no visible text changes (items 2 and 4).

## Per page

| Page | Tab | Title now | Title after |
|---|---|---|---|
| `skills/waiting-page/page.html` | Questions | "<repo> Cockpit" | "CNS: <repo>" |
| same | Status | "<repo> Cockpit" | "CNS: <repo>" |
| same, no repo name | Questions | "Cockpit" | "CNS" |
| same, no repo name | Status | "Cockpit" | "CNS" |
| same, static `<title>` (line 2) | none | "Cockpit" | "CNS" |
| `skills/roadmap/page/index.html` (the roadmap viewer) | all | "claude-settings Roadmap" | no change, keeps its title (item 3) |

## Design choices

1. Live pages take the new name at their next republish. The gallery name is the page's static
   `<title>`. `splice.carry` copies the live page's title into each republish. A republish renames an
   old "Queue", "Roadmap", "Cockpit" or "Queue · Status" title, bare or after a repo name, to
   "CNS: <repo>" (bare "CNS" when there is no repo name). `splice.renamed_title` does the rename,
   from `PAGE_NAME`. A title already in the new form, and any other title, carries as is.
   `stale_pages.carries_data` reads a live title through the same
   rename, so an untouched live page titled "Queue" with empty blocks is still refused. `setTitle()`
   sets the browser tab after the script runs.
   Gain: every repo renames with no hand step. Loss: one more title rule in the carry path.
2. `page.html`: no visible text changes. No visible text names the page "Queue". The header h1
   (line 778, `<h1 class="repo" id="repoName">Questions</h1>`) shows the repo name, or the tab's
   part name for a screen reader (line 974, `$("repoName").textContent = name || part;`). The tab
   row shows part names ("Questions", "Status", "Designs"). "Saved on the waiting page." (line
   1858), "Asked on the waiting page." (line 2069) and the copy-ask at line 2695 are messages to a
   session through `notifyClaude` or a copied ask. They use the glossary term "waiting page".
   Gain: sessions keep one term. Loss: none for the owner, who does not read these as a page name.
   Pick: keep.
3. `skills/roadmap/page/index.html`: no change (coordinator ruling, 2026-11-02 12:10 CST). It is the
   roadmap viewer, not the CNS page. The roadmap skill publishes no page, the old URL retires, and
   "Nothing publishes it" (`skills/roadmap/SKILL.md`, intro and `--block`). Its title and `--repo-name`
   hard-code `claude-settings`, so no repo builds it per repo. Its one visible page name is line 337,
   `<div class="brand"><b></b><span>roadmap</span></div>`.
   Gain: no second page named "CNS" that is not the repo's page. Loss: the retired read-only page
   keeps the old name. Carry still renames a live "<X> Roadmap" title on the waiting page, because
   a waiting page once held that title. Pick: keep.
4. One title on every tab, with no part suffix. Gain: one name, as the ruling says. Loss: the
   browser tab no longer says which part is open; the tab row still does. Pick: one title.

## Changes outside the design folder

- Landed in code on this branch: `skills/waiting-page/page.html` (line 2 `<title>CNS</title>`, the
  line 1356 comment, line 1360 `document.title`, with no " · Status" suffix), `hooks/guard_pages.py`
  `PAGE_EMPTY_REASON` (remedy says "CNS: <repo>"), and `skills/waiting-page/splice.py` (`PAGE_NAME` is
  "CNS").
- Optional: add "CNS" to `GLOSSARY.md` as the page's title, with "waiting page" kept as the term
  (`speak-one-name-per-thing`). Open: note `cns-page-glossary-row` asks the owner to pick the term.
