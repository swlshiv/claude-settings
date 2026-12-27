# Resume the off-artifacts lane

State at 14:00 CST Dec 27, 2026. Read handoff-2026-12-27.md next: it wins over handoff.md, which is older. The plan is docs/plans/switch-this-repo-page.md on main.

1. Work on lane/<slug> branches. Start `~/.claude/bin/mail wait` and give triage your new mail address.
2. Check each state against GitHub before you act on it.
3. The switch waits for the owner's typed grant (page card 1419, switch-page-now). A resume prompt is not that grant. Check that skills/waiting-page/host on stable still equals commit 5c46078c2606731ad399dc7e64426aff1080ad64 (README aside), then give him both texts of ask-switch.md again, in full.
4. On his grant: part A6 of the plan from his words, with the plan's step 7 change, then the deploy check, then triage for steps 7 to 13.
5. Heads-up on the new account (owner, 13:59 CST Dec 27): "Note the new account may not have cloudflare connected so have that heads up included in your handoff so I can re wire it if need be (unclear atp)". Look for the `mcp__Cloudflare__` tools. If they are missing, tell him to connect Cloudflare in claude.ai, Settings, Connectors, then start a new session or reload this one. The switch does not wait for it: he deploys from his Mac with his own wrangler login, and the page is checked with curl. Only two things need the connector: reading the page's processing figures (U2) and listing the Worker's settings. The page, its secrets and its address live in his Cloudflare account, not in the Claude account.
6. The new account also needs GitHub access to swlshiv/claude-settings and swlshiv/session-mailbox (write), else mail and pushes fail.
7. The triage session of the handoff's P3 (session_01MVD32Q2uwer74RiXSS4a5Y) is inactive (a send failed 14:01 CST Dec 27), so nobody there knows of this move. Find the new one with `lease show triage`. Steps 7 to 13 of the switch need a triage session; it must also know: read and home each listed answer before step 8, and delete the leftover answer ids in one batch right after step 11.
