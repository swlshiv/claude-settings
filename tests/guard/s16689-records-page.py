# section 16689
FAMILY = "records-page"
#
# A commit of the tracked page docs/records.md is judged by no rule of its own: CI writes the page (decision
# records-index-at-merge), so a hand edit or a delete of it is allowed. The control commits a product file.
RECROOT = os.path.join(ROOT, "recpage")
REC_EDIT = os.path.join(RECROOT, "edit")
REC_DELETE = os.path.join(RECROOT, "delete")
REC_PRODUCT = os.path.join(RECROOT, "product")


def _build_records_page():
    for where in (REC_EDIT, REC_DELETE, REC_PRODUCT):
        # the generated header: a rule that judges the page reads only a page that opens with it
        make_repo(where, {"docs/records.md": "# Records index\nthe page on main\n", "src/app.py": "x = 1\n"})
        run_vcs(where, *IDENT, "checkout", "-q", "-b", "lane")
    write(os.path.join(REC_EDIT, "docs", "records.md"), "# Records index\nedited by the lane\n")
    run_vcs(REC_EDIT, "add", "docs/records.md")
    run_vcs(REC_DELETE, "rm", "-q", "docs/records.md")
    write(os.path.join(REC_PRODUCT, "src", "app.py"), "x = 2\n")
    run_vcs(REC_PRODUCT, "add", "src/app.py")
    for where, want in ((REC_EDIT, "M\tdocs/records.md"), (REC_DELETE, "D\tdocs/records.md"), (REC_PRODUCT, "M\tsrc/app.py")):
        staged = run_vcs(where, "diff", "--cached", "--name-status").stdout.strip()
        if staged != want:
            sys.exit("fixture setup failed in the records-page fixtures: %r stages %r, want %r" % (where, staged, want))


lazy_fixture([REC_EDIT, REC_DELETE, REC_PRODUCT], _build_records_page)
sh("records-page: a lane commit of a hand-edited page is allowed", VCS + " commit -m x", "allow", cwd=REC_EDIT)
sh("records-page: a lane commit that deletes the page with git rm is allowed", VCS + " commit -m x", "allow", cwd=REC_DELETE)
sh("records-page: a lane commit of a product file beside the page is allowed (control)", VCS + " commit -m x", "allow",
   cwd=REC_PRODUCT)
