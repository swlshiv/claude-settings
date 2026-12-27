"""Writes each guard plan and its refutation to briefs/guard-plan-<letter>.md."""
import json

S = "/tmp/claude-0/s/536499221305/scratchpad/briefs/"
OUT = "/tmp/claude-0/-home-user/29cebc79-fe29-5069-be46-6547e6361bc4/tasks/wmrr705g5.output"
for group in json.load(open(OUT))["result"]:
    for n, plan in enumerate(group["plan"]["items"]):
        ref = group["refuted"]["items"][n]
        letter = plan["item"].split(".")[0].split(" ")[0]
        text = ["# Plan " + plan["item"], "", "**The refuter's changes win over the plan where they differ.**", ""]
        for key in ("protects", "cause", "change"):
            text += ["## " + key, "", plan[key], ""]
        text += ["## red cases", ""] + ["- " + x for x in plan["red_cases"]]
        text += ["", "## bypass", "", plan["bypass"], "", "## files", ""] + ["- " + x for x in plan["files"]]
        text += ["", "# Refuter: " + ref["verdict"], ""] + ["- " + x for x in ref["points"]]
        text += ["", "## simpler route", "", ref["simpler"], ""]
        path = S + "guard-plan-%s.md" % letter
        open(path, "w").write("\n".join(text))
        print(path)
