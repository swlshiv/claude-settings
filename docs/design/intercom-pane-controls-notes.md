# /intercom pane controls: design notes

Mockup: `intercom-pane-controls.html`. One design, eleven states, three widths, light and dark. Every control in a frame works. Every session, id, time and message on it is a sample.

Grant: owner, 2026-12-22 15:16 CST, "approved" (decision `intercom`, "The ruling"): the pane picks who gets the draft and sends it, with two presses. It extends the built pane (`intercom-pane-notes.md`, Message first). Read at d484a47242d: `intercomPaneTree`, `intercomTargets` and `intercomCommand` in `mods/session-board/hooks/register.mjs`; `parseFilter`, `intercomMatch`, `skipClash` and `intercomState` in `hooks/lib.mjs`.

## Choices

1. **Send sits above the list.** Order: the prompt, the due time, state and activity, the count with Send, then the repos. Gain: 42 sessions never push Send off the pane. Loss: the repo picks sit under Send. Pick: yes.
2. **One row per repo, both header and picker.** The name and count open its sessions. Pick adds the repo to the filter. With no repo picked, every repo gets it, and a line says so. Gain: 42 sessions read as six rows, and the repo names show once. Loss: "every repo but the big one" takes one press per other repo. Pick: yes.
3. **Every repo starts closed.** Departs from: `intercomPaneTree`, which starts each group open and gives a single repo no toggle. Not blocking. Gain: the size of the draft never changes the height at open. Loss: one press to see ids in a small draft. Pick: yes, in the message card too.
4. **State: Any, Working, Waiting.** One press replaces the last. Any also keeps sessions whose state is unknown. Gain: one press per change. Loss: `working,waiting` together stays typed. Pick: yes.
5. **Activity: Any time, then a stepper in whole hours.** "Within 1h" is the lowest whole hour that holds a session. Plus and minus move to the next hour at which a session joins or leaves. Every number comes from the open sessions, so the pane brings no fixed window (decision `outsider-fixed-numbers`). Gain: no press is dead, unlike a step of 1. Loss: a window under an hour stays typed; a typed `active:30m` shows and steps in minutes. Pick: yes.
6. **Skip and Keep.** Each session's Button carries its id: "Skip a5a8". A skipped session stays in its place, reads "skipped", and its Button reads "Keep a5a8". Gain: the way back is where the press was. Loss: a long group is a long scroll. Pick: yes.
7. **Send, then Yes, send to N.** Send writes nothing. It shows the prompt, the due time, the repos with counts and the other picks, and hides every pick. Go back takes the left place, where Send was, so a double press never lands on Yes. Pick: yes.
8. **Yes sends to the list that Send showed.** A session that turned from waiting to working stays on it. If a session closed, or the stored draft is not the one shown, nothing is sent: the pane says so and asks again with the new count. Departs from: `intercomCommand`, whose confirm matches the filter again. Not blocking. Gain: N is always true, and a busy board cannot block the send. Loss: the typed confirm and the press can pick different sessions. Pick: yes. `Owner grant: yes`, because decision `intercom` freezes the list at confirm.
9. **After Yes: "Intercom saved for N sessions."** The pane moves to the message card. No text says sent to all or delivered (decision `intercom`, "States"). Pick: yes.
10. **A fresh message reads "not checked yet".** Today `intercomState` returns `not reached`, in warning, from the due time until each session's next beat (30 s, `HEARTBEAT_MS`). Every send of a message due now would open on "24 not reached". The new word holds for one beat from the later of the saved time and the due time, then `not reached` takes over. Departs from: `intercomState`. The typed list gets it too. Gain: a good send does not look like a failure. Loss: a sixth state. Pick: yes. `Owner grant: yes`, because decision `intercom` lists the states. The control "Hide Not reached at once" removes the other option.
11. **Nothing matches.** The picks stay, Send is absent, and Clear picks shows. Departs from: `intercomCommand`, which refuses and does not store a filter that matches nobody. The press stores it, so a pick on the way to another pick is not lost. Not blocking. Gain: no pick is refused for the order of the presses. Loss: a stored draft can match nobody. Pick: yes. `Owner grant: yes`, because decision `intercom` says such a filter is refused and not stored.
12. **Unattended.** Send is absent, and its place gives the reason and the way on. Yes checks again. `/intercom confirm` is not offered: it fails the same check. A cloud session and a failed read keep their built states. Pick: yes.
13. **Drop draft is one press, with Put it back.** Departs from: `/intercom cancel`, which has no way back. Not blocking. Gain: no second question, and the words are not lost. Loss: the copy is in memory, so it ends with the session. Pick: yes.
14. **The words, the time and `wind down` stay typed.** The host types on disk (written by 2.1.277; 2.1.353 not checked) give `Input` to the terminal, desktop and VS Code, and none to mobile. The pane shows `/intercom at 07:28 <text>` and says that the picks start over. Gain: one tree on every surface. Loss: a retype loses the picks. Pick: yes.
15. **A pick in force carries a check mark, not the filled Button.** Departs from: `brakePaneTree`'s mode switch, which fills it. Not blocking. Gain: Send and Yes are the only filled Buttons. Loss: two panes mark a choice in two ways. Pick: yes.

## The filter cap

`FILTER_MAX` in `lib.mjs` is 200 characters, and one skip takes 10. In one picked repo, press 19 on Skip is refused (state "Filter full"). To keep 5 of 35 sessions takes 30 skips, so single skips cannot do it. The cap has no row in `hooks/limits.json` and no owner cite. The mockup draws the refusal beside the press. When the filter is full, a state or activity press can be refused too, so the text first says to keep a session or clear the picks. `Owner grant: yes` to raise or drop the cap. Pick: drop it for the pane and the typed filter.

## What the build must do

- A press reads the stored draft, changes its filter, and writes it back. With a filter the draft is version 2, with none version 1. Never write a filter over `FILTER_MAX`: `readIntercomDraft` cuts it with no word.
- `intercomTargets` returns only the sessions that match. The picks need every open session.
- A session whose four digits another shares gets no Skip (`skipClash` refuses the whole filter). A repo name with a comma or a space gets no Pick: the filter word cannot hold it.
- A typed filter can hold what the picks cannot make: a repo with no open session (show its row, picked, so it can be removed), two `active:` words (show them, with Any time to clear), a skip with no session (`matchCounts` has the row).
- **A draft due now needs a new due time at Yes.** `parseIntercom` sets it when the draft is typed. Picking takes longer than one beat, so `intercomLate` would call each such send late. Yes sets the due time to the moment of the press.
- A draft due now reads "Each session gets this prompt:", has no "Sessions open at the due time" line, and its typed line has no time. The mockup draws a draft due later.
- Redraw a draft on the 30 s beat already running. Today a pane with only a draft does not redraw (note `intercom-pane-nits`), and the count now sits beside Send.
- Any filter changes who gets a later message. "Sessions open at the due time will get it too." becomes "Sessions that open later do not get it.", and back when the picks clear.
- The typed line keeps the draft's `when()` words and its `wind down`.
- Yes deletes the draft before it writes the message, and keeps the read-back and its error rows, as the typed confirm does. A second Yes finds no draft and does nothing.
- The confirm step, the open groups and the dropped copy live in memory, as `brakeDraft` does. A typed `/intercom` command, or a closed pane, ends the confirm step.
- With other messages saved, the built item picker stays on top.
- Host parts only: Box, Text, Button. The label column is 20% wide and its controls 80%. A session row is fixed cells plus one flexible branch cell that wraps under them. Unmeasured: the wrap and the check mark's width on a terminal.
- The decision's "The rule" and "The pane" sections and `mods/session-board/README.md` still say that no press writes. The build changes them.

## Critique (impeccable)

DEGRADED: single-context (no tool to start an agent). The design review ran first, then the detector, which found nothing. The browser overlay did not run: a `file:` page may not open in the built-in browser. Renders came from `shoot`: each state, three widths, both themes. The built card's From and Saved rows are one line under the saved line here. A click run at 340 and 390 px, dark, covered pick, step, skip, Send, Go back, Yes, Drop and Put it back. Score 30 of 40. Lowest: recognition (the 4-digit ids), and efficiency (no way to skip many at once).

Fixed:

- Five filled Buttons competed with Send. Only Send and Yes are filled now.
- The typed line repeated the whole filter, five rows when full. It is one line now.
- On a narrow pane, a session's two rows ran into the next session's. Each session now reads as one block.
- "Nobody is at this session" reads as false to the person who reads it. It now says the session runs unattended.
- The confirm step named each repo twice.
- The full-filter refusal named a way out that can be refused too.

Open:

- A group of 35 is a long scroll, with Hide at its top only.
- Every Pick Button has the same name for a screen reader. The host's Button takes no other label.

`label_once.py`: each hit is data (`working`, `waiting`) or the page's own frame.

## Sizes

The repo has no device list. The page draws the widths of the first pane: dock 520 px, dock 340 px, phone 390 px.
