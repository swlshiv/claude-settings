# section 43895
# The ruling home rule, handoff-ruling-home (decision premise-format, owner page item 1160 pick A, 18:55 CST Dec 11, 2026;
# slice S3 of decision shared-savings-every-surface). A write to a session handoff that adds or changes a `[ruling]`
# premise whose Source holds no token that resolves to a record a branch holds is refused. The remedy names no Source.
# The repo fixture (no origin, so the legacy layout: decisions/ at its root) holds the decisions `real-ruling` and `lease`, and one code file, hooks/real.py (no record). A cwd that is no git work tree allows.
FAMILY = "handoff-ruling-home"
HRH_RULE = "handoff-ruling-home"
HRH_REPO = os.path.join(ROOT, "hrh-repo")


def _build_hrh_repo():
    make_repo(HRH_REPO, {"decisions/real-ruling.md": "# real\n", "decisions/lease.md": "# lease\n",
                         "hooks/real.py": "x = 1\n"})


lazy_fixture([HRH_REPO], _build_hrh_repo)


def hrh_handoff(source):
    return hs_text(premises=["- P1 [ruling] The owner ruled it. Source: %s. Checked never." % source])


for hrh_label, hrh_source, hrh_allowed in (
        ("a decision slug the repo holds", "owner, 2026-12-11, decision `real-ruling`", True),
        ("a record path the repo holds", "owner, 2026-12-11, decisions/real-ruling.md", True),
        ("a one-word decision slug the repo holds", "owner, 2026-12-11, decision `lease`", True),
        ("NO HOME YET with its branch", "owner, 2026-12-11, NO HOME YET, branch claude/x-1", True),
        ("only the owner and a date", "owner, 2026-12-11", False),
        ("a decision slug no branch holds", "owner, 2026-12-11, decision `no-such-ruling`", False),
        ("a path no branch holds", "owner, 2026-12-11, hooks/missing.py", False),
        ("a code file the repo holds", "owner, 2026-12-11, hooks/real.py", False),
        ("NO HOME YET with no branch", "owner, 2026-12-11, NO HOME YET", False),
        ("NO HOME YET with a branch of TBD", "owner, 2026-12-11, NO HOME YET, branch TBD", False)):
    if hrh_allowed:
        add("handoff-ruling-home: a [ruling] premise whose Source names %s passes, silently" % hrh_label,
            "allow", tool="Write", cwd=HRH_REPO, session=HS_SID, config=HS_CFG, silent=True,
            file_path=HS_HANDOFF, content=hrh_handoff(hrh_source))
    else:
        add("handoff-ruling-home: a [ruling] premise whose Source names %s is refused" % hrh_label,
            "deny", HRH_RULE, tool="Write", cwd=HRH_REPO, session=HS_SID, config=HS_CFG,
            file_path=HS_HANDOFF, content=hrh_handoff(hrh_source), lacks="2026-12-11")
add("handoff-ruling-home: a [read] premise with a Source that holds no record passes, silently",
    "allow", tool="Write", cwd=HRH_REPO, session=HS_SID, config=HS_CFG, silent=True, file_path=HS_HANDOFF,
    content=hs_text(premises=["- P1 [read] A fact. Source: owner, 2026-12-11. Checked never."]))
add("handoff-ruling-home: in a cwd that is no git work tree the check cannot read, so it allows",
    "allow", tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, silent=True,
    file_path=HS_HANDOFF, content=hrh_handoff("owner, 2026-12-11"))

# An unchanged ruling passes. A Write is compared with the handoff on disk, an Edit with its own before text.
HRH_CFG = os.path.join(ROOT, "hrh-cfg")
HRH_SID = "6b1d4e92-0000-4000-8000-00000000a7c3"
HRH_HANDOFF = hs_handoff(HRH_CFG, HRH_SID)
HRH_ON_DISK = hrh_handoff("owner, 2026-12-11")   # a ruling with no record, already on disk


def _build_hrh_disk():
    hs_install(HRH_CFG, hs_prompt_text())
    write(HRH_HANDOFF, HRH_ON_DISK)


lazy_fixture([HRH_CFG], _build_hrh_disk)
add("handoff-ruling-home: a Write that leaves the ruling the disk already holds passes, silently",
    "allow", tool="Write", cwd=HRH_REPO, session=HRH_SID, config=HRH_CFG, silent=True,
    file_path=HRH_HANDOFF, content=HRH_ON_DISK.replace("Ship the handoff", "Ship the whole handoff"))
add("handoff-ruling-home: an Edit that leaves the ruling alone passes, silently",
    "allow", tool="Edit", cwd=HRH_REPO, session=HRH_SID, config=HRH_CFG, silent=True,
    file_path=HRH_HANDOFF, old_string="Nothing in flight.\n", new_string="Nothing in flight; one note.\n")
add("handoff-ruling-home: an Edit that rewrites the ruling's Source to another bare one is refused",
    "deny", HRH_RULE, tool="Edit", cwd=HRH_REPO, session=HRH_SID, config=HRH_CFG,
    file_path=HRH_HANDOFF, old_string="Source: owner, 2026-12-11.", new_string="Source: owner, 2026-12-12.")

# A rolled-out repo keeps its records under docs/. A session standing in a subfolder is judged against the checkout
# root, so the same Source passes from there.
HRH_ROLLED = os.path.join(ROOT, "hrh-rolled")


def _build_hrh_rolled():
    make_repo(HRH_ROLLED, {".claude/layout-extras.json": '{"rolled-out": true, "kinds": {}}\n',
                           "docs/decisions/rolled-ruling.md": "# rolled\n", "hooks/real.py": "x = 1\n"})


lazy_fixture([HRH_ROLLED], _build_hrh_rolled)
for hrh_where, hrh_cwd in (("the root", HRH_ROLLED), ("a subfolder", os.path.join(HRH_ROLLED, "hooks"))):
    for hrh_label, hrh_source in (("a decision slug", "owner, 2026-12-11, decision `rolled-ruling`"),
                                  ("a record path", "owner, 2026-12-11, docs/decisions/rolled-ruling.md")):
        add("handoff-ruling-home: from %s of a rolled-out repo, %s passes, silently" % (hrh_where, hrh_label),
            "allow", tool="Write", cwd=hrh_cwd, session=HS_SID, config=HS_CFG, silent=True,
            file_path=HS_HANDOFF, content=hrh_handoff(hrh_source))
