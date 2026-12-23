# Mods make model calls with `$.model.complete`, with no CLI key

## The ruling

- No CLI API key for headless runs. Headless `claude -p` is retired for mods only. The script `hooks/decision_watch.py` keeps its `claude -p` path for a direct run and for `invoke_model` callers (stop-guardrail-became-a-command-hook).
- A mod calls `$.model.complete`. It uses the app's own connection, which is separate from the CLI login that expires between a Mac and a PC. It returns `{isAnswered, text, usage}`. Read `.text`.
- A mod's `$.model.complete` ran in the desktop app with no CLI login.
- A stored API token is the fallback, only if the mod route fails. It bills per token on top of the plan and adds a secret to protect.
- A model call spends usage, so cap it.

Unverified: whether the call works during a compaction.

Kind: process
Home: mods/plain-diff/hooks/register.mjs
