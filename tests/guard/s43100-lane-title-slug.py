# section 43100
FAMILY = "rule9"  # the family of the lane start rules, with lane-effort-pin 

# ---- Lane title. A lane's title is a free label (owner, 19:00 CST Dec 13 2026: "Titles for sure makes no sense it's so
# undurable"; decision agent-model-cap, The lane title). No rule judges it. Every case builds its lane start from section
# 29666 (LANE_TOOL, LANE_REPO, lane_start_prompt, LANE_PROMPT, LANE_EFFORT_FIELD, LANE_SOURCE_URL) and changes only its title.
TITLE_START = dict(tool=LANE_TOOL, cwd=LANE_REPO, prompt=lane_start_prompt(LANE_PROMPT), effort=LANE_EFFORT_FIELD,
                   model="sonnet", source_url=LANE_SOURCE_URL, transcript=role_path("lane-start-listed"),
                   env_path=LANE_START_PATH)

add("lane title free: a lane start with a free title is allowed", "allow",
    title="Thermostat fan settings (Resideo)", **TITLE_START)
add("lane title free: a lane start with no title is allowed", "allow", **TITLE_START)
add("lane title free: a lane start with an empty title is allowed", "allow", title="", **TITLE_START)
add("lane title free: a lane start whose title opens with a status code is allowed", "allow",
    title="YOU - fan settings", **TITLE_START)
# The old form is still a label like any other. Green on the old code.
add("lane title free: a lane start titled in the old Lane form is allowed", "allow",
    title="Lane fanfix: do the task", **TITLE_START)
