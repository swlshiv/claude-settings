"""Moves the two hunks of lane/start-attaches-mailbox that touch lines of pull requests 5852 and 5860."""
p = "docs/decisions/session-messages.md"
s = open(p, encoding="utf-8").read()
lines = s.split("\n")
at = [i for i, x in enumerate(lines) if x.startswith("A cloud session reaches only the repositories attached to it.")]
assert len(at) == 1
para = lines.pop(at[0]).replace("the start line above,", "the start line (above),")
what = [i for i, x in enumerate(lines) if x.startswith("What it is. `mail wait")]
assert len(what) == 1 and lines[what[0] - 1] == ""
lines[what[0]:what[0]] = ["How the mailbox gets attached. " + para, ""]
open(p, "w", encoding="utf-8").write("\n".join(lines))

p = "hooks/guard_inject.py"
s = open(p, encoding="utf-8").read()
new = "lane_lease_lead, lane_mail_line, lane_source_repo, lane_switch_line, step_lease_name)\n"
old = "lane_lease_lead, lane_source_repo, lane_switch_line, step_lease_name)\n"
assert s.count(new) == 1
s = s.replace(new, old + "from shared_names import lane_mail_line\n")
open(p, "w", encoding="utf-8").write(s)
