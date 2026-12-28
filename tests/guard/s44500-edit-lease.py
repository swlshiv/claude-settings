# section 44500
FAMILY = "edit-lease"
#
# The record of edited files on a step lease (hooks/guard_edit_lease.py) refuses nothing. Its cases that read a lease or a
# notice are in hooks/test_guard_edit_lease.py. This one is the NotebookEdit path, which names its file `notebook_path`: a
# crash on it fails the case through the guard log.
EDIT_LEASE_REPO = os.path.join(ROOT, "editlease-repo")
_EDIT_LEASE_GONE = os.path.join(ROOT, "editlease-gone", "swlshiv", "claude-settings.git")  # no such folder: every read fails


def _build_edit_lease_repo():
    _build_origins({EDIT_LEASE_REPO: _EDIT_LEASE_GONE}, {EDIT_LEASE_REPO: "lane/edit-lease"})


lazy_fixture([EDIT_LEASE_REPO], _build_edit_lease_repo)
add("edit-lease: a NotebookEdit in a checkout whose origin cannot be read is allowed", "allow", tool="NotebookEdit",
    cwd=EDIT_LEASE_REPO, notebook_path=os.path.join(EDIT_LEASE_REPO, "notes.ipynb"), new_source="x")
