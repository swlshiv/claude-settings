# section 42915
# Rule lane-step-dup, part two, in the lane-start pass (branch lane-start-one-pass). A lane start that breaks another
# lane-start rule and holds a step an open lane pull request holds is refused under lane-step-dup and names that pull
# request, as main does. The pass refuses under the first broken rule and never reaches the pull request read.
FAMILY = "lane-step-dup-pr"

# Refused: a start at the pin's effort, medium, holds a step an open pull request holds. The pass judges lane-step-dup
# part two right after lane-one-topic and before lane-effort-pin, so the held step decides it and names #13 before the
# pin is judged. The pin's value is LANE_EFFORT_FIELD (section 29666), the default effort of steppr_create in section
# 42910, so the cases there pass the pin.
steppr_create("a create_session with effort medium that holds a step an open pull request holds is refused under lane-step-dup, and names the pull request",
              "deny", fake_gh_path(ARCHOPEN), effort=LANE_EFFORT_FIELD, carries=(STEPPR_PR, "has the head of step"))
