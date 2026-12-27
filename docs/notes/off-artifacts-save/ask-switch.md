# The one ask, once #5903 is on stable (check: git ls-remote origin stable holds it)

## What he types (one message)

I grant three acts. 1: in settings.json, reword the Relayed Grant entry so an answer of mine that came as page mail also counts, checked with `python3 ~/.claude/skills/waiting-page/page_grant.py --root <repo> --item <id> --pick <key> --as-lane <slug> --mail` printing its counted line; all else in the entry stays. 2: the second deploy of the waiting page, which I paste myself. 3: the switch of claude-settings' waiting page to the new page.

## What he pastes (Mac), SHA = the stable commit

cd "$(mktemp -d)" && curl -fsS --fail-early --remote-name-all "https://raw.githubusercontent.com/swlshiv/claude-settings/5c46078c2606731ad399dc7e64426aff1080ad64/skills/waiting-page/host/{core.mjs,message.mjs,wrangler.toml}" && npx --yes wrangler@4.177.0 deploy

## Say with it

- Send or drop any unsent words on the old page first.
- The switch goes one way (my pick, told 09:51 CST Dec 25): the emergency way back exists as steps, not as a tool.
- Between the paste and the switch the icon may show an error: it remembers the test address. After the switch: open it, tap the repo name, pick claude-settings once, send one real answer, open the Status tab.
- Old page answers are emptied later, not at the switch (my pick).
- Same turn: send the question to triage with send_message.
