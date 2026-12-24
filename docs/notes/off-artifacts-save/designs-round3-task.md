# Task: the last round of the hosted Designs tab

Repo swlshiv/claude-settings, branch lane/hosted-designs-tab, head 96fe084151888431d9342dde31be3362afdbfa65 (`git show` works on it). The owner's waiting page moves from a claude.ai artifact to a self-hosted page served by a Cloudflare Worker (skills/waiting-page/host/core.mjs; the page is skills/waiting-page/page.html, hosted paths only when `hostConfig()` returns a value). Page item 1325: the mockups (Designs) must work on the hosted page before the switch. Nothing is deployed. Rule building-port-keeps-behaviour: a port keeps the existing app's behaviour.

Two review rounds failed. Their reports: /tmp/claude-0/s/189281609060/scratchpad/designs-round2.md. Round 3 is the last round this change gets.

Record: docs/decisions/page-moves-off-claude-artifacts.md, the Designs bullets, on commit 865958665b291d2a2d4e186fe9ad7ab6b157f27a. A design entry names `file` and `commit`; `GET /design` returns one mockup; a mockup's script never reaches the device key.

The cause I see: the hosted page draws a card first and puts its pictures in later. On claude.ai the pictures arrive with the page, so nothing moves.

My lean, to test and not to assume:

- A. One read, one draw. A good `/state` read is handed to the page only once every mockup its open items name (at the named commit) is read, or has failed, or a bounded wait is over. Until then the page keeps what it shows: the loading state at first, the earlier state later. A mockup already held at that file and commit is not read again. The late-arrival code goes (`keepStill`, `readLine`, the in-place redraw, the arrival badge, the reading note in a card), and with it F8, F12 and three of the four Important screen findings.
- B. A design the Worker does not know yet (F9) is retried on the next poll, never marked missing for good.
- C. Full size: inside the sandboxed `/frame` page each inner srcdoc frame gets its own opaque origin, so 41 of 62 mockups lose size or working buttons. Either a second hostname that holds no key and answers only the frame page, with no sandbox, or a simpler way that keeps the key safe.
