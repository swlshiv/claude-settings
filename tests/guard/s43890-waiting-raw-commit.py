# section 43890
FAMILY = "waiting-raw-commit"
#
# Rule waiting-raw-commit. In a checkout that holds the record branch's waiting/ store, a hand-made change to that store is
# refused: a Write or Edit whose path is under waiting/, and a Bash git add, git rm, git commit -a or git mv that names a
# path under waiting/. The store's own writer (skills/waiting-page/export_page.py) makes its commits itself, so its run
# passes. So does any read of the store, any path outside it, a string or comment that holds a git line, and a checkout
# with no store.
#
# Why: the store is the waiting page's copy, and the store writer (skills/waiting-page/export_page.py) keeps it in step with
# the page. A hand-made change skips that writer. The first refusal row is the incident's shape: a hand-made `git rm` of one
# store item.
#
# THE FIXTURES. RAW_REPO is a checkout on the record branch (roadmap, the default record branch), with the store committed
# on it and in its working tree, and the layout extras file naming a waiting-page entry whose export is waiting. RAW_PLAIN is
# a checkout with no store, no extras file and no record branch. Both lie under ROOT, the run folder.

RAW_RULE = "waiting-raw-commit"
RAW_REPO = os.path.join(ROOT, "waiting-raw-store")    # a checkout on the record branch, holding the waiting/ store
RAW_PLAIN = os.path.join(ROOT, "waiting-raw-plain")   # a checkout with no waiting/ store
RAW_BRANCH = "roadmap"                                # the default record branch (lint/layout.json, record-branch)
RAW_URL = "https://claude.ai/artifact/rawguard"
RAW_EXTRAS = json.dumps({"kinds": {}, "artifacts": [{"id": "queue", "role": "waiting-page", "export": "waiting",
                                                      "links": [{"account": "current", "url": RAW_URL}]}]}) + "\n"
RAW_ITEM = "waiting/items/second-simulator-load-bar.json"   # the incident's item
RAW_SLOT = "waiting/items/owner-pick-slot.json"            # a second store item
RAW_VIEW = "waiting/view.json"                             # the store's generated view
RAW_DOC = "docs/plain.md"                                  # a file outside the store
# A refusal names no target (git-remedy-never-names-target): none of these fragments may appear in its reason.
RAW_LACKS = ("second-simulator-load-bar", "owner-pick-slot", "view.json")


def _raw_git(where, *args):
    """One git call in a fixture checkout. A failure stops the suite: a case would judge a fixture that is not built."""
    done = run_vcs(where, *args)
    if done.returncode != 0:
        sys.exit("fixture setup failed in build_fixtures: git %s in %s failed. stderr: %s"
                 % (" ".join(args), where, done.stderr.strip()))


def build_raw_store():
    """A checkout on main with one README, then the record branch with the store committed on it and in the tree."""
    make_repo(RAW_REPO, {"README.md": "a checkout that holds the waiting store\n"})
    _raw_git(RAW_REPO, "checkout", "-q", "-b", RAW_BRANCH)
    write(os.path.join(RAW_REPO, ".claude", "layout-extras.json"), RAW_EXTRAS)
    write(os.path.join(RAW_REPO, RAW_ITEM), '{"id": "second-simulator-load-bar"}\n')
    write(os.path.join(RAW_REPO, RAW_SLOT), '{"id": "owner-pick-slot"}\n')
    write(os.path.join(RAW_REPO, RAW_VIEW), '{"items": []}\n')
    write(os.path.join(RAW_REPO, RAW_DOC), "a file outside the store\n")
    _raw_git(RAW_REPO, "add", "-A")
    _raw_git(RAW_REPO, *IDENT, "commit", "-q", "-m", "record branch: the waiting store")
    # Read back what each case judges (P7): the checkout is on the record branch, and the store is tracked and in the tree.
    head = run_vcs(RAW_REPO, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    tracked = run_vcs(RAW_REPO, "ls-files", "--", "waiting").stdout.split()
    if head != RAW_BRANCH or RAW_ITEM not in tracked or not os.path.isfile(os.path.join(RAW_REPO, RAW_ITEM)):
        sys.exit("fixture setup failed in build_fixtures: %s must be on %s with %s tracked and in the tree"
                 % (RAW_REPO, RAW_BRANCH, RAW_ITEM))


def build_raw_plain():
    """A checkout with one README and one file outside any store, and no waiting folder, no extras file, no record branch."""
    make_repo(RAW_PLAIN, {"README.md": "a checkout with no waiting store\n", RAW_DOC: "a file outside the store\n"})
    if os.path.lexists(os.path.join(RAW_PLAIN, "waiting")) or os.path.exists(os.path.join(RAW_PLAIN, ".claude", "layout-extras.json")):
        sys.exit("fixture setup failed in build_fixtures: %s must hold no waiting folder and no extras file" % RAW_PLAIN)


lazy_fixture([RAW_REPO], build_raw_store)
lazy_fixture([RAW_PLAIN], build_raw_plain)


def raw_refuse(name, command, cwd=RAW_REPO):
    """One Bash refusal under the rule, whose reason names no target."""
    sh("waiting-raw-commit: " + name, command, "deny", RAW_RULE, cwd=cwd, lacks=RAW_LACKS)


def raw_file_refuse(name, tool, file_path, **tool_input):
    """One Write or Edit refusal under the rule, whose reason names no target."""
    add("waiting-raw-commit: " + name, "deny", rule=RAW_RULE, tool=tool, cwd=RAW_REPO, file_path=file_path,
        lacks=RAW_LACKS, **tool_input)


def raw_allow(name, command, cwd=RAW_REPO):
    """One Bash control: an allow that must print nothing."""
    sh("waiting-raw-commit: " + name, command, "allow", cwd=cwd, silent=True)


def raw_file_allow(name, tool, file_path, cwd=RAW_REPO, **tool_input):
    """One Write or Edit control: an allow that must print nothing."""
    add("waiting-raw-commit: " + name, "allow", tool=tool, cwd=cwd, file_path=file_path, silent=True, **tool_input)


# REFUSED. The incident's shape comes first: a hand-made `git rm` of one store item in the record branch's checkout.
raw_refuse("git rm of a store item, the shape of commit 2c1a483799, is refused",
           "git rm waiting/items/second-simulator-load-bar.json")
raw_refuse("git add of a store item is refused", "git add waiting/items/owner-pick-slot.json")
raw_refuse("git add of the generated view is refused", "git add waiting/view.json")
raw_refuse("git mv inside the store is refused",
           "git mv waiting/items/owner-pick-slot.json waiting/items/moved-slot.json")
raw_refuse("git mv of a file from outside into the store is refused", "git mv docs/plain.md waiting/items/plain.json")
raw_refuse("git commit -a naming a store path is refused", 'git commit -a -m "Waiting copy: tidy" -- waiting/view.json')
raw_file_refuse("Write of a new store item is refused", "Write", os.path.join(RAW_REPO, "waiting", "items", "new-item.json"),
                content='{"id": "new-item"}\n')
raw_file_refuse("Edit of a tracked store item is refused", "Edit", os.path.join(RAW_REPO, RAW_ITEM),
                old_string='"second-simulator-load-bar"', new_string='"edited"')
raw_file_refuse("Edit of the generated view is refused", "Edit", os.path.join(RAW_REPO, RAW_VIEW),
                old_string="[]", new_string="[1]")

# ALLOWED. Any path outside the store, in the same checkout, and a commit that names no path.
raw_file_allow("Write of a file outside the store is allowed", "Write", os.path.join(RAW_REPO, RAW_DOC),
               content="edited\n")
raw_file_allow("Edit of a file outside the store is allowed", "Edit", os.path.join(RAW_REPO, RAW_DOC),
               old_string="outside", new_string="beside")
raw_file_allow("Write to a folder whose name starts with waiting is allowed", "Write",
               os.path.join(RAW_REPO, "waiting-notes", "x.md"), content="x\n")
raw_allow("git add of a path outside the store is allowed", "git add README.md")
raw_allow("git mv of a path outside the store is allowed", "git mv docs/plain.md docs/renamed.md")
raw_allow("git commit with no path is allowed", 'git commit -m "docs: plain"')

# ALLOWED. The store's own writer makes its commits itself, so the command that starts it passes.
raw_allow("the export script run with the store as its output is allowed",
          "python3 skills/waiting-page/export_page.py --fetched fetched --out waiting")
raw_allow("the export script run over every artifact is allowed", "python3 skills/waiting-page/export_page.py --all .")

# ALLOWED. Reads of the store.
raw_allow("cat of a store item is allowed", "cat waiting/items/second-simulator-load-bar.json")
raw_allow("ls of the store is allowed", "ls waiting/")
raw_allow("git show of a store path is allowed", "git show HEAD:waiting/view.json")
raw_allow("git diff of the store is allowed", "git diff -- waiting/")

# ALLOWED. A git line inside a string or a comment is no git command.
raw_allow("echo of a git rm line is allowed", 'echo "git rm waiting/items/second-simulator-load-bar.json"')
raw_allow("a comment holding a git add line is allowed", "# git add waiting/view.json")

# ALLOWED. A checkout with no store: the same calls pass, so the store is what the rule judges.
raw_file_allow("Write into a waiting path of a checkout with no store is allowed", "Write",
               os.path.join(RAW_PLAIN, "waiting", "items", "new-item.json"), cwd=RAW_PLAIN, content='{"id": "x"}\n')
raw_allow("git rm of a waiting path in a checkout with no store is allowed",
          "git rm waiting/items/second-simulator-load-bar.json", cwd=RAW_PLAIN)
