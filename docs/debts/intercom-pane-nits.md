# intercom pane nits

**What.** Left open at the last review round of the /intercom pane. The repo header Button has no `label`, so a screen reader hears the arrow and name, not Hide or Show. The build has no divider lines and no Due or Filter label column. A message that reads like a typed override or names a model may be read by each receiving session's prompt hooks as the owner's words (unmeasured). A filtered draft with no other session open still draws the State and Active rows and offers "Change a pick", though no pick can help. With several sessions open the count line reads "1 of 4 open sessions get it". The mockup still shows the old line for picks that match nobody, where the pane says "Nothing has gone out." A second State or Clear picks press from a pane not yet redrawn says the draft changed, though the first press saved it. No test holds the "Nothing was dropped." or "The draft is gone." lines.

**Where.** `intercomPaneTree` and the press functions in `mods/session-board/hooks/register.mjs`; the mockup `docs/design/intercom-pane-controls.html`.

**Decision.** none

**Retire.** Each gap under What is fixed or dropped.

Seen: 2026-12-22 x2
