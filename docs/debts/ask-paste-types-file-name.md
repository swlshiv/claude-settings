# A paste of a copied file may type its name into the ask

- **What.** A paste with files and text keeps the text. On macOS a file copied in Finder normally carries its name as text, so the name lands in the box and is sent as the ask's words. Rests on known browser behavior, not measured here. Seen on screen before Send.
- **Where.** The paste handler of `mountAttach` in `skills/waiting-page/page.html`.
- **Decision.** none
- **Retire.** Text that is only the pasted files' names is not typed, shown by a case in `skills/waiting-page/tests/page.test.mjs`.
