# /brake pane: design notes

Mockups: `brake-pane-bar-top.html` (direction A, Bar on top) and `brake-pane-strip.html` (direction B, Status strip). Each page draws nine states at three widths, light and dark. Owner's ask, 2026-12-18 20:25 CST, after the text `/brake`: "Can this not be more, idk like ui'y? like a visual ?", then "go for it".

Drawn from `mods/session-board/hooks/lib.mjs` (`BRAKE_LEVELS`, `brakeReadout`, `parseLines`, `cpuLines`, `BRAKE_MODES`, `shortTime`), `hooks/limits.json` and `hooks/guard_load_brake.py`, read at c356a8fd01 (main on 2026-12-18). Every figure on the pages is a sample.

## Pick

Direction A, Bar on top. The owner asked for a visual, and the bar is the visual: one glance gives the level, the colour and the lines. B hides that glance behind a press. B's strip is still worth building later as the pane's `widget` placement (the small form of a minimized pane on the desktop app), from the same state.

## Choices

1. **Direction A, Bar on top.** The pane opens on the usage bar, then the five line ticks, then the status summary, then the load brake. Gain: the level is the first thing seen. Loss: the pane is long at 92% and over, because each crossed line shows its effect. Pick: yes.
2. **Direction B, Status strip.** One band row above the prompt: a short bar, the level and the top line in force, and an Open brake button. The press opens the same body as A. Gain: the status shows in every session with no command. Loss: a second surface to keep true, and the visual is small. Pick: no, keep it for the widget placement.
3. **The bar is a row of six zone Boxes.** Each zone runs from one line to the next, with a whole-percent width (82, 3, 3, 4, 4, 4). A zone fills up to the level. The row's gap between zones is the tick. Gain: the platform draws it on every surface, the terminal included. Loss: a tick is a gap, not a mark, and at 340 px the four top zones are 10 to 14 px wide. Pick: yes.
4. **The line ticks are five Buttons under the bar, in order, not placed under their tick.** A dot on each shows crossed (filled, in the level's colour) or not (ring). Gain: no two labels collide when lines sit 1% apart, and each Button keeps the 24 px mouse floor and the 44 px phone floor. Loss: the eye links a Button to its zone by order, not by place. Pick: yes.
5. **The fill alone shows the level.** No marker is drawn. The figure sits on the window's heading line ("Seven-day window: 40% used"), and each line Button carries "%". The empty track of each zone is `subtle` on the terminal and `promptBorder` on the other surfaces, so it stands apart from the fill (on the terminal `promptBorder` sits near the fill colours). Gain: one bar, with no glyph to line up. Loss: the level's exact place is read from the figure, not from the bar. Pick: yes (owner, 23:45 CST Dec 19 2026, "approved"; the track keys are the build's pick).
6. **Colour is the status.** Under the lowest line the fill is `success`. From the lowest line to under the save line it is `warning`. At the save line and over it is `error`. Gain: three colours map to three acts: go on, land the work, stop. Loss: the wind-down at 88% shares `warning` with the 82% line, so colour alone does not tell them apart; the summary does. Pick: yes. The ThemeKey names are the build's colours; the hex values on the page are stand-ins.
7. **Status summary and ux-all-is-well.** The summary is one block under the ticks. It names only what is not normal: each crossed line, the next line, and a CPU, memory or disk reading at or over its Busy or Full line. With none, it shows "All is well." and no other item. The bar's colour is a picture, not a status item. The five ticks, the mode switch and the gauges are controls and readings, not status items. The brake mode is a setting the owner chose, so turbo or light shows on its switch, not in the summary. Gain: at a glance, one line says nothing needs the owner. Loss: a turbo mode left on does not show in the summary. Pick: yes. `Owner grant: yes`, because it reads the rule for this pane.
8. **No reading yet is not All is well.** The bar is all empty track (choice 5). It says "No reading yet" and the code's sentence "With no reading, the brake refuses no call." The summary shows nothing for usage (ux-unknown-is-not-empty). Gain: an unknown never reads as safe. Loss: none seen. Pick: yes.
9. **Two windows, two bars.** Each window has its own bar, its own reset and its own figure. The lines are the same on both. The window with the higher level says "(this one sets the level)". The summary reads the higher level. Gain: the owner sees which window drives the brake. Loss: the pane grows by one bar. Pick: yes.
10. **Crossed lines, highest first.** The top line shows all its effects. Each line under it shows its first effect, on one row. With two or more crossed lines: "A line keeps every line under it in force." Gain: the brief's "every line under it" is said once. Loss: the second effect of a lower line (the wind-down's /safe-stop prompt, the save line's exception) shows only when that line is the top line. Pick: yes.
11. **Edit path, draft then Save lines.** A press on a tick opens the line editor under the ticks: the line's word, a minus and plus stepper, its effects, then Save lines and Cancel. Reset to defaults shows only when the saved lines are not the defaults (choice 14). The bar redraws with the draft lines. Gain: one deliberate save for a change that reaches every session on the machine. Loss: two presses more than a direct save. Pick: yes. The mockup's control "Hide Each press saves" removes the other option.
12. **Edit path, each press saves.** Each stepper press saves at once, and the answer shows beside the stepper. Gain: fewer presses. Loss: a walk from 88 to 91 saves three times, and each save reaches every session. Pick: no.
13. **A bad order is refused at the stepper, never saved.** The refused state draws a minus press that would put the wind-down line at 85: "Not moved. This line must stay above 85, the sessions line." A plus press that would reach the line above answers the same way: "Not moved. This line must stay below 92, the save line." The lowest line stops at 1 and the highest at 100 (`parseLines`). The draft keeps its last good value. Gain: the draft can never hold a bad order, so Save lines has no refusal of its own. Loss: none seen. Pick: yes.
14. **Reset to defaults.** It shows only when the saved lines are not the defaults, in the editor and outside it (state "Saved lines, disk busy"). The build draws it as its own row under the editor box, or under the ticks when the editor is closed. A control that changes nothing is absent (ux-control-earns-place), and the platform's Button has no disabled state. Gain: the button is there whenever a press can change something. Loss: it is not always visible, which the brief asked for. Pick: yes. `Owner grant: yes`, because the brief asked for it to be visible.
15. **The load brake: a three-way mode switch and three gauges.** The switch is three Buttons, the mode in force pressed. Each gauge is the same zone bar, its ticks at Busy and Full. CPU: Busy and Full move with the mode (normal 4 and 8, light 2.67 and 5.33, turbo 5 and 10 load per CPU; rows `load-per-cpu-darwin`, `load-per-cpu-full-darwin` and the two factor rows). Memory: 80% and 90% in every mode. Disk: busy under the smaller of 10% and 15 GB free, full under the smaller of 15% and 5 GB free (`guard_load_brake.py`), in every mode. Gain: the gauge and the usage bar read the same way. Loss: the disk's lines sit at 98% and 99% on a large disk, so its two ticks almost touch. Pick: yes.
16. **The heading keeps the read-out's marker.** "Lines (default)" or "Lines (saved with /brake)", as `brakeReadout` prints. Pick: yes.
17. **Dates keep the code's format.** "Resets Dec 23, 13:00 CST" is `shortTime`'s output. Departs from: the brief's "Resets Dec 23 at 13:00 CST". The code format wins as the default (building-port-keeps-behaviour). Not blocking.
18. **A window that has reset is not drawn.** Departs from: `brakeReadout`, which prints "That window has reset, so it sets no level." A build draws that window's bar as empty track (choice 5), with that sentence under it, as for no reading. Not blocking.

## Sizes

The device list for this repo is unknown, and no record names a dock width. The pages draw at stand-in widths: desktop dock wide 520 px, desktop dock narrow 340 px, phone 390 px. On the platform the pane reads `e.props.bodyColumns` in cells, not px. A build sizes its tree to those columns. `Owner grant: yes` for the real dock widths, if he wants them pinned.

## What the build must do differently from the mockup

- **No drag.** The platform has no drag handle. A line moves with the minus and plus Buttons in the editor, one percent per press. A tick Button only opens the editor.
- **Spacing is in cells or step names** (`xs`, `sm`, ...), not px. The bar's height is about 0.3 of a row. On the terminal a gap of one cell is wide, so the zone gaps read as broad ticks there.
- **Colours are ThemeKey names** (`success`, `warning`, `error`, `subtle`, `promptBorder`, `suggestion`), never the page's hex values.
- **The engine draws the pane's title row and close mark**, not the mod. The page draws them only for context.
- **A Button has no disabled state.** A control that cannot act is absent, or its press answers beside it with the reason.
- **The load gauges need a live reading.** Today the mod reads only the mode file and `limits.json`, and starts no process (`loadText`). The CPU load, memory and disk figures need a new source that is inside a process already running and costs less than it watches (rule `outcomes-mechanize-rules`). With no reading, each gauge says "No reading yet", as the usage bar does.
- **Reset to defaults has no command today.** The build adds one, or the press saves `/brake usage 82 85 88 92 96` through the same path.
- **A mode press writes `state/brake-mode.json`** only when `isUserOrigin` passes and the session is attended, as `/brake load` does now. Whether a pane Button press passes that check is unmeasured. A press that writes nothing answers beside the switch with the reason, for example "Not switched: this session is not attended. Type brake turbo." A cloud session always reads normal, so there the switch is absent and one sentence says why.
- **The three-way switch sets no length.** `brake turbo 8h` stays a typed form. The switch shows the end time of a mode set with a length.
- **The saved lines are machine-wide.** The editor says so: "New lines reach every session on this machine at its next reading."
- **The draft must survive a pane close and a return** (ux-keep-what-was-made): keep it in the mod's memory until Save lines, Cancel or session end.
- **The pane's buttons work at 92% and 96%.** The usage brake refuses tool calls, not pane presses. At the save line or the hardstop, the owner can still move a line. That is the accepted gap in decision `usage-brake`, "Saved lines".

## Platform facts read for this design

Read from the plugin-authoring skill's `reference.md` (section "Drawing: ui.render") and `types/claude-code.d.ts`. The named `SKILL.md` was not on disk.

- Box, Text and Button exist on every surface. A Box takes a width as a number or a percent string, `backgroundColor`, `gap` and padding. It takes no absolute position in a pane.
- `Progress` exists on every surface, but it has one fill and no ticks, so it cannot show the five lines.
- `Svg` exists on the desktop and mobile surfaces, not on the terminal. The design uses no Svg, so one tree serves every surface.
- `Input` exists, but a mobile app draws it only if it names it in `draws`. Steppers avoid that.

## Critique (impeccable)

DEGRADED: single-context (no tool to start an agent). The design review ran first, then the detector. The detector (`impeccable detect`) found nothing on either page. The browser overlay did not run: the built-in browser may not open a `file:` page, so the renders came from `shoot`.

Design review, short form:

- Specificity: the pane is built from the brake's own data and the platform's own parts. An unrelated product could not use it unchanged.
- Lowest heuristics: flexibility and efficiency (2 of 4: one percent per press, no typed value); recognition over recall (3 of 4: a tick Button links to its zone by order only).
- Top issues, all addressed below or in the choices: ticks far from the bar; a long summary at 92% and over; disk missing from the summary; the strip page opening on the full pane.

Fixed:

- The ticks sat under the summary, far from the bar they mark. They now sit right under the bar (ux-control-beside-area).
- At 92% and over the summary ran long. A lower line now shows one effect on one row.
- The summary read only CPU and memory, so a full disk would show "All is well." It now reads the disk too.
- The strip page opened on the strip and the full pane. It now opens on the strip alone.

Open:

- At 340 px the four top zones are 10 to 14 px wide. A zoomed scale for the top of the bar (for example 0 to 80 in a third of the width) would widen them, but a non-linear bar misreads at a glance. Not drawn.
- The second effect of a lower line hides until that line is the top line (choice 10).

## Label check

`label_once.py` on each page that `shoot` wrote: 9 states, 3 widths, 2 themes for A; the same with the strip closed for B; B open in two states at the narrow dock and the phone. 116 pages, no hits.
