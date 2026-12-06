# Status tab three lists: design notes

Mockup: `status-tab-three-lists.html`. Screen: the waiting page's Status tab
(`skills/waiting-page/page.html`, Status script). Step status-tab-three-lists. Ruling: owner, page
item 988, 18:25 CST Dec 5: the tab shows only work in progress, recently landed (a rolling log)
and open items, and open long notes stay whole. Plan: the revised plan, section 1.

Designer kind: informed (the brief names no kind). This is a redesign of an existing screen, so
today's code is the default (rule building-port-keeps-behaviour). The page CSS in the mockup is an
excerpt of page.html at 66a75e227, default brand. Sizes: 390, 800 and 1280, light and dark, from
`one-page-notes.md`; this repo's device list reads unknown. The answer bar is not drawn; it stays
as it is (one-page-notes item 7). All figures are samples, on a fixed clock (18:30 CST, Dec 5).

Deep links: `#s=full|note|seed|seed0|dbfail|unk|notread|noplan`, `&rows=edge|tint`,
`&lp=beside|stack`, `&lf=fold|all`, `&find=on|off`, `&w=all|1280|800|390`, `&t=both|light|dark`,
`&lab=off`, `&hide=<option>`. Focus ids: `pick-tint`, `pick-landed`, `pick-fold`, `pick-find`.

| State | Link | What it draws |
|---|---|---|
| All loaded | `#s=full` | 1,455 open, 12 stalled, 2 paused, 50 landed. |
| Long note open | `#s=note` | A 20 KB note, open and whole. |
| Loading steps | `#s=seed` | 300 rows of 1,455: "1,155 steps not loaded yet". |
| No step loaded yet | `#s=seed0` | 0 rows: the not-loaded line only. |
| Steps not read | `#s=dbfail` | The database read failed. |
| Parts unknown | `#s=unk` | No stalled read; landed rows with no title or no merge time; one step with an unknown status. |
| Live file not read | `#s=notread` | No live file: no Steps part; threads, pull requests and the landed log unknown. |
| No roadmap | `#s=noplan` | `ROADMAP_DATA` null. |

## Items

1. **The tab's order.** Read-at stamps, Work in progress, Recently landed, Open items. The Now
   card, the view switch, the phase rail, the Plan, Changes, Reference and Records views, the
   stalled band and the health tiles go (`build`, `renderNow`, `renderRail`, `renderSide`,
   `renderLog`, `renderRef`, `renderRec`, `stalledBand`). The read-at disclosure lists one stamp per
   list (`readAt`). Pick: as drawn.

2. **Work in progress is a section, not a closed disclosure.** Its steps show on load: stalled
   first, then in progress (each with its lane and pull request), then paused. Today's Live work
   body (threads, open pull requests with their acts, branches) follows in a disclosure named
   "Threads and pull requests", closed on load, as Live work is today. Its summary keeps today's
   counts, and adds the red mark with the red count.
   Gain: the steps that need an act show first, and the phone reaches Recently landed after about
   one screen of steps. Loss: a red pull request row is one press away; the summary's red mark
   says it is there.
   Departs from: `liveWork` (one `details.live`, closed) and `stalledBand` (its own box above).
   Pick: as drawn.

3. **Stalled steps fold after 5.** "Show 7 more stalled steps" opens the rest. The plan counts 507
   `doing` steps, many stale, so the stalled list can be long. The lead line says the act once:
   "12 stalled: no live lane and no open pull request. Triage resumes, pauses or closes each."
   (today's `stalledBand` lead). Pick: as drawn.

4. **Paused steps are rows, not a fold.** Each shows why, who decides and when. Departs from:
   `stalledBand`'s `details.pz`, closed while a step is stalled. Gain: the brief asks for paused
   steps marked inside work in progress. Loss: two to ten more rows. Pick: as drawn.

5. **Waiting items whose lane is gone stay.** Today's stalled band lists them (`stall.items`). The
   plan moves only stalled steps, so these would drop silently. They show under the steps, with the
   stalled red edge. A builder keeps `B.stalled.items` in the block. Pick: as drawn.

6. **Row marks: Edge and mark, or Tint as today.** Focus id `pick-tint`.
   - *Edge and mark* (pick): a stalled row and a lane-gone item get the 3px `--holds` edge, a
     paused row the 3px `--muted` edge. No row has a tint. In Open items a row carries its mark
     only.
     Gain: one box, one red: an open pull request's red row in the same box is already edge and
     mark with no tint (`status-tab-next-act-notes` item 3). Five tinted rows in a row read as one
     red block (seen at 1280 with Tint).
     Loss: a stalled row and an in-progress row differ by the mark, the edge and the bold title,
     not by fill.
   - *Tint as today*: the phase list's tints (`.rsteps .stl-row`, `.pzd-row`, `.active`, `.blocked`)
     move to both lists.
   Departs from: `status-stalled-row-tint-notes.md` item 1 (red tint on a stalled row). Owner
   grant: yes (it reverses a recorded pick). Not blocking.
   Test list: the 8 row-tint cases (page.test.mjs :7817-7918) pin `.rsteps` rows, which go with the
   phase list. Re-point the cases that pin the stalled red edge and the paused grey edge to the
   work-in-progress rows. Delete the cases that pin a background or the in-progress accent. Add
   one: no work-in-progress row and no open-items row has a background other than `--surface`.

7. **Recently landed: Beside on wide, or Stacked.** Focus id `pick-landed`. The two differ at 1280
   only. *Beside on wide* (pick): from a 1000 px box (a container query on `.svwrap`), the log
   takes a 380 px column beside Work in progress, and Open items takes the full width under both.
   Gain: the log is in view with the work at 1280. Loss: when the steps run long, the side column
   ends early and leaves space.

8. **Landed length: Ten, then the rest, or All fifty.** Focus id `pick-fold`. *Ten, then the
   rest* (pick): the 10 newest, then "Show the other 40". Gain: on a phone, Open items comes about
   1,500 px sooner. Loss: one press to see the rest.

9. **A landed row:** merge time (24-hour, CST, as `fmt`), number, title as a link, grouped by day
   under a day head (today's `.day h3`). "An older one drops off as a new one lands" says the log
   rolls. A row with no title reads "(ring) title not read". Rows with no merge time sit last, under
   "Merge time not read". With no live file the box says "Not read" and why, never "none landed".

10. **An open-items row:** mark, title, then id and update time on a second line. Step ids are
    slugs of up to 32 characters, so today's 44 px id column (`.rrow`) cannot hold them. The row's
    mark names the state (shape, colour, aria-label). The "Blocked" word tag and the stalled and
    paused icon tags go; the "Landed in #N" tag stays (data). Departs from: `stepRow` tags (they
    repeat the mark; ux-label-once). Pick: as drawn.

11. **Open items order: newest update first.** The phase list that set the order goes.
    Departs from: phase order (`phaseList`, `renderPhase`). Not blocking. Pick: newest update
    first; the step being worked on sits on page 1.

12. **A long note opens whole.** No `.clamp`, no "Show all" (today: 3 lines and "Show all" past 260
    characters, `stepRow`). The note keeps its line breaks (`white-space: pre-wrap`) at 72ch. A line
    over it says the size, "20 KB note". The open row's head is sticky under the header bar, so the
    note can be closed from anywhere in it. The Ask box keeps its 12em scroll: it is a command to
    copy, not a note. Pick: as drawn.

13. **Pager: 50 a page**, today's `pager` markup. 1,455 steps is 30 pages.

14. **Find box: Find box, or No find box.** Focus id `pick-find`. A text field that filters the
    loaded rows by id, title or note. Its line says what it covers: "in all 1,455 steps", or "in
    the 300 loaded steps" while loading. With no rows it is hidden (ux-unknown-is-not-empty). A
    filter that empties the list keeps the field and shows "No open item matches." with one Clear
    control (not drawn). New control; the plan has no test for it. Pick: Find box. Owner grant: yes
    (new behaviour). Not blocking.

15. **Loading.** The head count is the baked `ROADMAP_DATA.open`. While rows are fewer, one line
    under the head: "(ring) 1,155 steps not loaded yet. Triage writes them about 100 at a time. A
    reload shows the ones written since." The pager counts loaded rows. With 0 rows, the line is
    all the box shows, never "No open items". More rows than the baked count shows no line.
    The status counts line ("1,180 to do, ...") shows only when every row is loaded.

16. **Unknown reads as unknown.**
    - A status the build does not know reads "(ring) not known: "retired"" and counts as "1 status
      not known". Departs from: page.html :3536, which turns an unknown status into to do.
    - `folded` gets its own mark (a ring with an arrow out) and label. Today it reads to do.
    - `doing` reads in progress, as today (:3536).
    - No stalled read: Steps says "Steps not read: ... a step in progress cannot be told from a
      stalled one", with "What the build said". No stalled count shows.
    - Database read failed: "Not read: the page could not read its list of steps. The count above
      is from the last build." with Try again and "What the page said".
    - No roadmap: "Open items: unknown" (renamed from `noRoadmap`'s "Plan: unknown"), today's
      sentence, disclosure and "Copy the ask to start a roadmap". Steps reads unknown too.
    - No live file: no Steps part, since a stalled step is a doing step with no live lane or open pull request, and that needs the live file. The line reads "Threads and pull requests (ring) not read: the build had no live file"; the landed box reads not read.
      A paused step still shows Paused, because its paused status is in its own record, not the live file.

17. **Work in progress needs its titles in the block.** Today `stalledBand` reads each title, and
    each pause's why, who decides and when, from `steps`. Plan section 4 moves `steps` out of the
    block, and `B.stalled` (build.py `stalled`) holds stalled rows by id, and paused steps as ids
    only. The in-progress rows (a `doing` or `active` step a live thread names) have no list in the
    block at all. So the build bakes, for each row work in progress shows: `{id, title}`, with
    `paused: {why, decides, at}` on a paused row, and a list of the in-progress rows with their lane
    and pull request. That is a few KB. Gain: work in progress is whole on the first load, and
    never waits on the database seed (`#s=seed0` draws it whole). Loss: the block shape in plan
    section 4 changes (`skills/roadmap/build.py`, outside the design folder). Pick: bake them.
    Departs from: plan section 4, which keeps only `stalled`, `live` and `landed` for this list.

## Builder must-keeps

- The three lists in that order; Work in progress steps visible on load; threads and pull
  requests closed on load.
- Edge and mark, no tint, unless the owner picks Tint (item 6).
- Lane-gone waiting items stay (item 5).
- Notes whole: no clamp, no "Show all", line breaks kept, sticky open head (item 12).
- Unknown never reads as empty, zero or to do (items 9, 15, 16).
- No new colour token. The folded mark uses `--muted`.

## Critique (impeccable, on this mockup)

⚠️ DEGRADED: single-context (no agent tool in a designer). The snapshot step was skipped.
- Detector (`impeccable detect`): no finding. It reads the harness, not the drawn screen.
- Fixed: Work in progress ran about three screens on a phone before Recently landed. Threads and
  pull requests now fold, and stalled steps fold after 5 (items 2, 3).
- Fixed: the red mark wrapped alone onto a line at 800; it now stays with its count.
- Fixed: "Open items" showed twice with no roadmap; one heading now.
- `label_once.py` on the drawn screens (run on each frame's page, which keeps closed row bodies):
  "status" 51, "when" 50, "to do" 35, "blocked" 6, "note" 6, "folded" 4, "working" 4, "in progress"
  3, "why" 2, and one step id twice. Each is a field label or status value in a closed row body,
  the status counts line, or data (thread states, ids), as one-page-notes item 14 judged. The
  "Blocked" word tag on each row repeated the mark, so it went (item 10); the count above is the
  same with it gone because the checker reads the closed bodies too.
- Fixed: an unknown stamp in a list head ("rows not read") read muted, because `.asof` comes after
  `.unk`; `.bx-h .asof.unk` keeps `--due`.
- Fixed: a 52 px field-label column broke "Waits on" in two; it is 68 px.
- Open: the sticky open head uses `top: 44px`, the header's height. The page's header also adds
  `env(safe-area-inset-top)`; the builder uses the same sum.
- Open: in forced-colors mode the edges drop; the mark carries the state, as on every row today.
