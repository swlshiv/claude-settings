# A prompt the mod queues to its own session may never start a turn

- **What.** Unknown whether a prompt the mod sends to its own session starts a turn in the app. On 2026-12-21 a queued `/intercom` prompt without `asUser` started a turn. The `/safe-stop` and Resume prompts, and any `asUser` prompt, are untested. The `/safe-stop` prompt, the Resume prompt and the `/intercom` prompt all depend on it.
- **Where.** `$.prompt.submit` in `mods/session-board/hooks/register.mjs`.
- **Decision.** `safe-stop-queues-one-prompt` (the safe-stop decision, which queues one prompt to the session).
- **Retire.** A desktop-app run shows that a queued prompt starts a turn. No case in `mods/session-board/session-board.test.mjs` proves it yet. The builder adds one before this debt closes.
