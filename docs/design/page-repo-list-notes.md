# Waiting page: the repo list (design notes)

Mockup: `docs/design/page-repo-list.html`. Designer kind: informed (the brief named none). It runs `skills/waiting-page/page.html` at
eef528216c as the hosted page, with a server in memory, and changes only its header, the list and the not-hosted state.
Plan: `docs/plans/one-step-page-setup.md`, "Repo list", "Phone" and "Order of work" 5.

Deep links: `#s=closed|open|loading|failed|refused|unhosted|one|chosen`, `&w=phone|short|desktop`, `&t=light|dark`, `&lab=off`,
and `#s=closed&at=long` for a 40-letter name. Focus id: `#repo-list`, the first frame.
Sizes: 390x844, 844x390 and 1100x760, light and dark. The widths come from the brief, and the heights from `page-device-key-box.html`.

## Choices the plan does not state

Each is the drawn pick. None changes a ruling.

1. **The mark, the name and a fold sign are one button in the h1.** The sign is the page's own (`.rhead .chev`: right when shut, down when open).
   - Gain: a 44px tall target with nothing in the header moved. Loss: the header has one more sign.
2. **The list hangs under the name, over the page and the send bar.** It is 340px wide at most and leaves 64px or more free beside it.
   - Gain: always an outside to tap. Loss: on a phone, 18 rows scroll. The last row shows by half, so he sees that there is more.
3. **A clear layer takes the tap outside.** So a tap that lands on Send closes the list and sends nothing.
   - Loss: he taps twice to press something under it. With the key refused, the layer lets the tap through to Paste new key.
4. **Rows go by name, from A.** `GET /repos` gives no promised order. The tile is the repo's first letter in its own header colours (`derive`).
   - Gain: a row keeps its place. Loss: the last-used repo is not on top. A repo's icon is not shown, as the route does not give it.
5. **Each opening reads the list again, and nothing keeps it.** Gain: never an old list. Loss: "Loading your repos…" at each opening.
6. **A failed read says so, says that this repo still works, and has Try again.** A 401 says "the key was refused", and the bar has Paste new key.
7. **A repo that is not hosted keeps its questions, and every Send, Ask and Reply is gone.** The bar says "This repo takes no answers here yet."
   The page knows it from `takesSends` in `/state`, with no read of the list. The list does not name that repo.
   - Loss: he can still pick, and the pick waits on the device.
8. **One repo: the name still opens the list,** with its one row and "No other repo has a page yet." The count is not known before the read.
9. **A choice is a page load at `/?addr=`,** and each row is a link. `hostConfig`, `hostDb` and `readStatus` take the address once, at load.
   - Loss: he lands on Questions, also from the Status tab.
10. **Until the page mark is read, the header shows the name from the address.** Today it shows no name then (`setTitle`), and a button needs one.
11. **Rows are 36px high for a mouse on a wide screen, 44px elsewhere.** So all 18 show at 1100x760.

Keys: the list opens with focus on this repo's row. Up, Down, Home and End move, and Tab stays in the list and the name. Escape closes and
goes back to the name. While it is open, a letter picks no answer under it.
Spoken: button "claude-settings", "Shows your repos", expanded or not; dialog "Your repos"; this repo's link is the current page.

## What the builder needs

- Pick the last repo (`waiting.repo`) before the first read, so no `/state` read goes out for the wrong repo.
- `waiting.key` and `waiting.repo` are shared. Every other stored item gets the address on its key. The mockup does this in its storage stub.
- Hide each control that needs a send from one list (`SENDS` in `page.html`), not one by one. The mockup hides only Send, Ask and Reply, by a CSS rule (`.nosend`). A sweep case in the page suite goes red on a missed button or form field that its fixture draws. It does not cover `.overturn`, `.undo`, `[id^='undo-']` or `.readybox`.
- On the claude.ai page there is no `hostConfig`, so the header stays as it is today.

## Not checked

- A real phone, VoiceOver, axe, forced colours and 200% zoom.
- How long `GET /repos` takes. The plan names its cost as unmeasured.
- A switch while a Send is on its way.
