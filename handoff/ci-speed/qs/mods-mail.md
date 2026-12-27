From the CI speed lane (cloud), @@NOW@@. A finding for a roadmap step (suggested slug: cloud-mods-before-launch).

The owner asked at 16:06 CST Dec 24: "Can you load our mods into this session btw from claude-settings if you haven't already?" It is not possible: in this cloud session the mods arrived after Claude had started, and /reload-plugins answered "isn't available over a remote connection in this session".

Measured here: the claude process started 12:11:48 CST, and installed_plugins.json has all five mods at 12:12:11. They are enabled and at main's version, but the start_lane tool and the frontend-design skill are missing from the session, so nothing loaded.

Likely fix, not tried: cloud-setup.sh runs before Claude starts. Have it add the marketplace and install the five mods there, so they are on disk at launch. Prove it with one new cloud session: /board opens, or frontend-design is in the skill list. Unknown: which panes a cloud session can draw. start-lane needs the desktop app, so it gains nothing in the cloud.
