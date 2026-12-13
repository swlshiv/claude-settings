# Browser action prompts come from the app

## The ruling

Owner, 2026-10-11: claude-settings cannot disable the built-in browser pane's approval prompts on outside sites. No session tries again.

- `settings.json` already allows every built-in browser tool (`mcp__Claude_Browser`).
- The prompts come from the desktop app's own safety check, not from `settings.json`. An extra allow rule changes nothing.
- Unmeasured: which sites and actions trigger the check. The app does not publish it.

## The file-open card

The app's card that asks before it opens a local file cannot be disabled from `settings.json` either, and it has no timeout. A designer agent that opened its mockup by a `file:` address waited 12 hours on it (2026-11-21). A guard stops agents from raising the card: rule `agent-browser-file-open` refuses an agent's call to a built-in browser tool that opens a `file:` URL, and its remedy is `shoot --file <path>`, which renders the page headless and writes a PNG. The main session passes, because a person sees its card. This leaves the ruling above whole: no session tries to disable the app's prompts.

Kind: process
Home: settings.json
