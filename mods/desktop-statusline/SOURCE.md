# Source

- Repo: https://github.com/centminmod/claude-plugins
- Path: plugins/desktop-statusline
- Commit: 5239dd5c241ca5537f4737c25321399734d0c0bc
- Licence: MIT (LICENSE is the plugin-folder file)
- Vendored on 2026-10-12.

Copied from the commit above; markdown docs and unused screenshots omitted.

Local changes (owner ruling 2026-10-14: token-weather is the one context bar):

- hooks/register.tsx: removed the Context meter and its `used`, `contextRoomPx`, `contextBar` values. Also removed the unread `contextPercent`, `contextTokens` and `contextWindow` snapshot fields (and their types) and the `breakdown: 'summary'` option on `session.usage()`. The rest of the status line stays.

- hooks/register.tsx: the band reads git on session start, on attach, at each turn end, and when its last try is 5 minutes old. The 60 s timer refreshes the rest of the band (usage limits, idle time, countdowns) and reads git only when due. A failed read is never stored: the band keeps the last good values. After a first failure the next tick reads again; after a second, reads wait 5 minutes. Outside a turn, the band can trail the repository by up to about 6 minutes. That is an accepted cost of the 5-minute idle back-off (owner ruling 2026-10-21).

- hooks/register.tsx: removed the usage-limit pop-up at 80% and 95% (`warn`, `WARN_AT` and the `warned` state) (owner ruling 2026-12-23 00:03 CST: "remove it"). The band's limit meters stay.
