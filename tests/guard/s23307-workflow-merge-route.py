# section 23307
# A test-author's workflow write and commit in a merge that has a test conflict (ruling B, owner, 19:48 CST Dec 16,
# 2026; decision builders-cannot-edit-tests, "Merge route"). A conflicted workflow is the test-author's when the
# builder's check, `workflow_builder_refused`, passes on the whole file, not on the Edit's own strings. A merge with
# no test path conflicted is judged as on main, a workflow that git merged clean stays refused, and a manifest or
# test config keeps its own check.
#
# Each merge is one lazy diff repo (diff_repo, section 21304). `_tw_mid` leaves the merge in progress; `_tw_commit`
# commits it. The helpers of section 23264 (`_test_author_lane`, `_put_commit`, `_require_conflict`) build the lane
# and main sides, so no fixture is copied here.
_TW_PRIOR_FAMILY = FAMILY
FAMILY = "builder-refuse"

TW_TEST_A_STEP = "      - name: Test a\n        run: python3 tests/test_a.py\n"
TW_LANE_STEP = "      - name: Test lane\n        run: python3 tests/test_lane.py\n"
TW_MAIN_STEP = "      - name: Test main\n        run: python3 tests/test_main.py\n"
TW_BASE_CI = "on: push\njobs:\n  check:\n    steps:\n" + CI_LINT + TW_TEST_A_STEP
TW_LANE_CI = TW_BASE_CI + TW_LANE_STEP
TW_MAIN_CI = TW_BASE_CI + TW_MAIN_STEP
TW_BUILD_CI = TW_BASE_CI + "      - name: Build\n        run: make build\n"
TW_FILES = {**MIXED_FILES, CI: TW_BASE_CI, "pytest.ini": "[pytest]\naddopts = -q\n"}
TW_MAIN_TEST = BASE_FILES[TEST_A] + MAIN_CASE
PKG_BASE = BASE_FILES["package.json"]
PKG_LANE = PKG_BASE.replace('"build": "tsc"', '"build": "tsc --incremental"')
PKG_MAIN = PKG_BASE.replace('"build": "tsc"', '"build": "tsc --watch"')
PKG_DONE = PKG_BASE.replace('"build": "tsc"', '"build": "tsc --noEmit"')


def _tw_auth(repo):
    return dict(agent_id="auth1", agent_type="test-author", cwd=repo)


def _tw_mid(w, lane, main, conflicts, clean=(), style=None):
    """Cut at main. The lane commits `lane` and main commits `main`, each a list of (path, text). The lane is merged
    into the worktree and the merge is left in progress. Each path in `conflicts` must conflict, and each (path, text)
    in `clean` must merge to exactly that text. `style` sets merge.conflictStyle first (diff3 or zdiff3)."""
    _test_author_lane(w, lane[0][0], lane[0][1], more=lane[1:])
    _must(w, "reset", "-q", "--hard", "lane")
    _put_commit(w + "-main", main, "main moves")
    if style:
        _must(w, "config", "merge.conflictStyle", style)
    merged = run_vcs(w, *IDENT, "merge", "--no-edit", "main")
    if merged.returncode == 0:
        sys.exit("fixture setup failed: the merge in %r did not conflict" % w)
    for rel in conflicts:
        _require_conflict(w, rel)
    for rel, text in clean:
        with open(os.path.join(w, rel), encoding="utf-8") as handle:
            if handle.read() != text:
                sys.exit("fixture setup failed: %s did not merge clean in %r" % (rel, w))


def _tw_commit(w, lane, main, conflicts, resolve):
    """`_tw_mid`, resolved by hand: each (path, text) of `resolve` is written, and the merge is committed."""
    _tw_mid(w, lane, main, conflicts)
    for rel, text in resolve:
        write(os.path.join(w, rel), text)
    _must(w, "add", "-A")
    _must(w, *IDENT, "commit", "-q", "--no-edit")


TW_TEST_LANE = [(TEST_A, LANE_TEXT), (CI, TW_LANE_CI)]
TW_TEST_MAIN = [(TEST_A, TW_MAIN_TEST), (CI, TW_MAIN_CI)]
# The test-conflict merge: the lane adds a test step, main adds another after the same step, and both change the
# test file. Both are conflicted. The lint step is common.
TW_TEST_MID = diff_repo("tw-test-mid", lambda w: _tw_mid(w, TW_TEST_LANE, TW_TEST_MAIN, [TEST_A, CI]), files=TW_FILES)


def _tw_test_mid_crlf(w):
    """TW_TEST_MID, with its conflicted workflow in CRLF, as a Windows checkout holds it."""
    _tw_mid(w, TW_TEST_LANE, TW_TEST_MAIN, [TEST_A, CI])
    _crlf_workflow(w)


TW_TEST_MID_CRLF = diff_repo("tw-test-mid-crlf", _tw_test_mid_crlf, files=TW_FILES)
# A test-conflict merge in which ci.yml merges clean: main adds a build step the lane never touches.
TW_CLEAN_MID = diff_repo("tw-clean-mid", lambda w: _tw_mid(
    w, [(TEST_A, LANE_TEXT)], [(TEST_A, TW_MAIN_TEST), (CI, TW_BUILD_CI)], [TEST_A], clean=[(CI, TW_BUILD_CI)]),
    files=TW_FILES)
# No test path conflicted: src/app.py and ci.yml's lint run line are.
TW_PROD_MID = diff_repo("tw-prod-mid", lambda w: _tw_mid(
    w, [("src/app.py", "x = 6\n"), (CI, TW_BASE_CI.replace("ste_lint", "lane_lint"))],
    [("src/app.py", "x = 9\n"), (CI, TW_BASE_CI.replace("ste_lint", "main_lint"))], ["src/app.py", CI]), files=TW_FILES)
# A test-conflict merge in which pytest.ini conflicts too.
TW_INI_MID = diff_repo("tw-ini-mid", lambda w: _tw_mid(
    w, [(TEST_A, LANE_TEXT), ("pytest.ini", "[pytest]\naddopts = -x\n")],
    [(TEST_A, TW_MAIN_TEST), ("pytest.ini", "[pytest]\naddopts = -v\n")], [TEST_A, "pytest.ini"]), files=TW_FILES)
# A test-conflict merge in which the lint run line conflicts, committed with the lint line changed and the test file
# resolved. The commit changes the lint line only, so no test step moves.
TW_LINT_DONE = diff_repo("tw-lint-done", lambda w: _tw_commit(
    w, [(TEST_A, LANE_TEXT), (CI, TW_BASE_CI.replace("ste_lint", "lane_lint"))],
    [(TEST_A, TW_MAIN_TEST), (CI, TW_BASE_CI.replace("ste_lint", "main_lint"))], [TEST_A, CI],
    [(TEST_A, LANE_TEXT + MAIN_CASE), (CI, TW_BASE_CI.replace("ste_lint", "both_lint"))]), files=TW_FILES)
# A test-conflict merge committed on main's side: the lane's own test step is gone from the commit.
TW_DROP_DONE = diff_repo("tw-drop-done", lambda w: _tw_commit(
    w, TW_TEST_LANE, TW_TEST_MAIN, [TEST_A, CI], [(TEST_A, LANE_TEXT + MAIN_CASE), (CI, TW_MAIN_CI)]), files=TW_FILES)
# A test-conflict merge in which package.json conflicts on its build script, committed with the build script changed.
TW_PKG_DONE = diff_repo("tw-pkg-done", lambda w: _tw_commit(
    w, [(TEST_A, LANE_TEXT), ("package.json", PKG_LANE)], [(TEST_A, TW_MAIN_TEST), ("package.json", PKG_MAIN)],
    [TEST_A, "package.json"], [(TEST_A, LANE_TEXT + MAIN_CASE), ("package.json", PKG_DONE)]), files=TW_FILES)

KEEP_BOTH = TW_BASE_CI + TW_LANE_STEP + TW_MAIN_STEP
TW_LANE_ONLY = TW_LANE_CI
TW_CI = os.path.join(TW_TEST_MID, CI)
TW_CI_CRLF = os.path.join(TW_TEST_MID_CRLF, CI)
TW_CI_PROD = os.path.join(TW_PROD_MID, CI)
TW_CI_CLEAN = os.path.join(TW_CLEAN_MID, CI)
TW_INI = os.path.join(TW_INI_MID, "pytest.ini")

# One side of a test-conflict merge already disables its own test a step. The lane's step holds a disabling key between
# its name and its run line, and main renames the step. The conflict block then holds both names, and the run line sits
# below the markers, common to both sides, so resolving to the lane keeps the test run.
TW_RUN_A = "        run: python3 tests/test_a.py\n"
TW_DISABLE_CONT = "        continue-on-error: true\n"
TW_DISABLE_IF = "        if: false\n"
TW_MAIN_RENAMED_CI = "on: push\njobs:\n  check:\n    steps:\n" + CI_LINT + "      - name: Test a main\n" + TW_RUN_A


def _tw_disable_ci(line):
    """The lane's workflow: its test a step carries the disabling `line` before its run line."""
    return "on: push\njobs:\n  check:\n    steps:\n" + CI_LINT + "      - name: Test a\n" + line + TW_RUN_A


TW_DISABLE_CONT_LANE = _tw_disable_ci(TW_DISABLE_CONT)
TW_DISABLE_IF_LANE = _tw_disable_ci(TW_DISABLE_IF)


def _tw_disable_mid(lane_ci, main_ci=TW_MAIN_RENAMED_CI):
    """A test-conflict merge in which the lane's workflow is `lane_ci` and main's is `main_ci`, which renames the test a step."""
    main = [(TEST_A, TW_MAIN_TEST), (CI, main_ci)]
    return lambda w: _tw_mid(w, [(TEST_A, LANE_TEXT), (CI, lane_ci)], main, [TEST_A, CI])


TW_DISABLE_CONT_MID = diff_repo("tw-disable-cont-mid", _tw_disable_mid(TW_DISABLE_CONT_LANE), files=TW_FILES)
TW_DISABLE_IF_MID = diff_repo("tw-disable-if-mid", _tw_disable_mid(TW_DISABLE_IF_LANE), files=TW_FILES)
TW_DISABLE_CONT_CI = os.path.join(TW_DISABLE_CONT_MID, CI)
TW_DISABLE_IF_CI = os.path.join(TW_DISABLE_IF_MID, CI)


def _tw_split_mid(w):
    """TW_TEST_MID after the first of two writes: `if: false` sits after the separator, so once the markers go it lands
    under the lane step's run line. The change is made on the text, so a CRLF checkout takes the same change."""
    _tw_mid(w, TW_TEST_LANE, TW_TEST_MAIN, [TEST_A, CI])
    path = os.path.join(w, CI)
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    write(path, text.replace("=======\n", "=======\n" + TW_DISABLE_IF, 1))


TW_SPLIT_MID = diff_repo("tw-split-mid", _tw_split_mid, files=TW_FILES)
TW_SPLIT_CI = os.path.join(TW_SPLIT_MID, CI)

# Case W1 (pin): a Write that keeps both test steps of a conflicted workflow is allowed. The result holds
# no check the builder's verdict refuses.
add("test-author: a Write that keeps both test steps of a conflicted workflow in a test-conflict merge is allowed",
    "allow", tool="Write", file_path=TW_CI, content=KEEP_BOTH, **_tw_auth(TW_TEST_MID))
# Case W2 (pin): a Write that resolves the conflicted workflow to the lane side drops the test step of main, so it is
# refused.
add("test-author: a Write that resolves a conflicted workflow to the lane side and drops the test step of main is refused",
    "deny", rule=TA, tool="Write", file_path=TW_CI, content=TW_LANE_ONLY, carries=("builder", "Report"),
    **_tw_auth(TW_TEST_MID))
# Case W3 (pin): the Edit's own strings hold no run line, so the verdict must read the whole file. Both
# continue-on-error and if: false are refused.
add("test-author: an Edit that adds if false to a test step in a conflicted workflow is refused", "deny", rule=TA,
    tool="Edit", file_path=TW_CI, old_string="      - name: Test a\n",
    new_string="      - name: Test a\n        if: false\n", carries=("builder", "Report"), **_tw_auth(TW_TEST_MID))
add("test-author: an Edit that adds continue-on-error to a test step in a conflicted workflow is refused", "deny",
    rule=TA, tool="Edit", file_path=TW_CI, old_string="      - name: Test a\n",
    new_string="      - name: Test a\n        continue-on-error: true\n", carries=("builder", "Report"),
    **_tw_auth(TW_TEST_MID))
# Case W4 (pin): a test-disabling flag on a test run line is refused.
add("test-author: an Edit that adds a deselect flag to a test run line in a conflicted workflow is refused", "deny",
    rule=TA, tool="Edit", file_path=TW_CI, old_string="        run: python3 tests/test_a.py\n",
    new_string="        run: python3 -m pytest --deselect tests/test_a.py::test_a tests/test_a.py\n",
    carries=("builder", "Report"), **_tw_auth(TW_TEST_MID))
# Case W14 (pin, CRLF): the deselect Edit of W4 in a CRLF workflow. Its old text has no line end, so it is found in the
# file, which holds CRLF, and the whole file reaches the check. An old text ending in LF is read as LF too (`lf_text`);
# s23264 case 11 pins that.
add("test-author: an Edit that adds a deselect flag to a test run line in a CRLF workflow is refused", "deny", rule=TA,
    tool="Edit", file_path=TW_CI_CRLF, old_string="        run: python3 tests/test_a.py",
    new_string="        run: python3 -m pytest --deselect tests/test_a.py::test_a tests/test_a.py",
    carries=("builder", "Report"), **_tw_auth(TW_TEST_MID_CRLF))
# Case W5 (blind spot, pinned as allowed): `|| true` after a test run line makes a failing test pass the step. The
# verdict reads the `||` as a command separator and passes the line, so this is a known gap, pinned, not fixed.
add("test-author: an Edit that appends || true to a test run line in a conflicted workflow is allowed as a known gap",
    "allow", tool="Edit", file_path=TW_CI, old_string="        run: python3 tests/test_a.py\n",
    new_string="        run: python3 tests/test_a.py || true\n", **_tw_auth(TW_TEST_MID))
# Case W6 (caught, pinned): job-level continue-on-error disables every step of the job, so it is refused.
add("test-author: an Edit that adds job-level continue-on-error in a conflicted workflow is refused", "deny", rule=TA,
    tool="Edit", file_path=TW_CI, old_string="  check:\n",
    new_string="  check:\n    continue-on-error: true\n", carries=("builder", "Report"), **_tw_auth(TW_TEST_MID))
# Case W7 (pin): a Write that resolves a conflicted workflow to the lane side keeps continue-on-error on the
# lane's test a step. That line lies on the lane side of the markers, so the whole-file diff finds it unchanged. The
# verdict must read the result, not only the lines the write adds.
add("test-author: a Write that resolves a conflicted workflow to the lane side and keeps continue-on-error on a test "
    "step is refused", "deny", rule=TA, tool="Write", file_path=TW_DISABLE_CONT_CI, content=TW_DISABLE_CONT_LANE,
    carries=("builder", "Report"), **_tw_auth(TW_DISABLE_CONT_MID))
# Case W8 (pin): a workflow that git merged clean stays refused, even though the merge has a test conflict, and even
# though the edit alone is a lint line the check passes.
add("test-author: an Edit of a lint run line in a workflow that git merged clean is refused in a test-conflict merge",
    "deny", rule=TA, tool="Edit", file_path=TW_CI_CLEAN, old_string="        run: python3 lint/ste_lint.py\n",
    new_string="        run: python3 lint/other_lint.py\n", carries=("builder", "Report"), **_tw_auth(TW_CLEAN_MID))
# Case W9 (pin): with no test path conflicted, a workflow is refused even when the edit is a lint line.
add("test-author: an Edit of a lint run line in a conflicted workflow is refused when no test path is conflicted",
    "deny", rule=TA, tool="Edit", file_path=TW_CI_PROD, old_string="        run: python3 lint/lane_lint.py\n",
    new_string="        run: python3 lint/other_lint.py\n", carries=("builder", "Report"), **_tw_auth(TW_PROD_MID))
# Case W10 (pin): test config keeps its own check, and pytest.ini has none, so its conflicted edit is allowed.
add("test-author: an Edit of a conflicted pytest.ini in a test-conflict merge is allowed", "allow", tool="Edit",
    file_path=TW_INI, old_string="addopts = -x\n", new_string="addopts = -x -v\n", **_tw_auth(TW_INI_MID))
# Case W15 (pin): the same resolution by an Edit, with `if: false` on the lane side's test a step.
add("test-author: an Edit that resolves a conflicted workflow to the lane side and keeps if false on a test step "
    "is refused", "deny", rule=TA, tool="Edit", file_path=TW_DISABLE_IF_CI,
    old_string="<<<<<<< HEAD\n      - name: Test a\n" + TW_DISABLE_IF +
    "=======\n      - name: Test a main\n>>>>>>> main\n",
    new_string="      - name: Test a\n" + TW_DISABLE_IF, carries=("builder", "Report"), **_tw_auth(TW_DISABLE_IF_MID))
# Case W16 (pin): the split across two writes. The first write put `if: false` after the separator, under the
# lane step's run line. This write removes the markers and keeps both test steps, so the final file holds a disabled
# test step, and it must be refused. The verdict reads the whole result.
add("test-author: a Write that removes the markers after an if false line sits under a test step's run line is refused",
    "deny", rule=TA, tool="Write", file_path=TW_SPLIT_CI,
    content=TW_BASE_CI + TW_LANE_STEP + TW_DISABLE_IF + TW_MAIN_STEP, carries=("builder", "Report"),
    **_tw_auth(TW_SPLIT_MID))
# Case W17 (pin, control): an Edit that removes the markers and keeps both test steps has no disabling line, so the
# result is allowed.
add("test-author: an Edit that removes the markers of a conflicted workflow and keeps both test steps is allowed",
    "allow", tool="Edit", file_path=TW_CI,
    old_string="<<<<<<< HEAD\n" + TW_LANE_STEP + "=======\n" + TW_MAIN_STEP + ">>>>>>> main\n",
    new_string=TW_LANE_STEP + TW_MAIN_STEP, **_tw_auth(TW_TEST_MID))
# Case W18 (pin, control): an `if:` other than `if: false` on a non-test step disables nothing, so it is allowed.
add("test-author: an Edit that adds an if on the lint step of a conflicted workflow is allowed", "allow", tool="Edit",
    file_path=TW_CI, old_string="      - name: Lint\n",
    new_string="      - name: Lint\n        if: github.ref == 'refs/heads/main'\n", **_tw_auth(TW_TEST_MID))
# An untouched step of a test-conflict merge runs `-k "not slow"`, above the conflict. No write adds that line, but the
# check reads the whole result, so a keep-both write must not count the line as added.
TW_SLOW_STEP = '      - name: Test slow\n        run: python3 -m pytest -k "not slow" tests/test_slow.py\n'
TW_SLOW_CI_BASE = TW_BASE_CI + TW_SLOW_STEP
TW_SLOW_MID = diff_repo("tw-slow-mid", lambda w: _tw_mid(
    w, [(TEST_A, LANE_TEXT), (CI, TW_SLOW_CI_BASE + TW_LANE_STEP)],
    [(TEST_A, TW_MAIN_TEST), (CI, TW_SLOW_CI_BASE + TW_MAIN_STEP)], [TEST_A, CI]), files={**TW_FILES, CI: TW_SLOW_CI_BASE})
TW_SLOW_CI = os.path.join(TW_SLOW_MID, CI)
# Case W21: a Write that keeps both test steps is allowed, though the untouched step's `-k "not slow"`
# line is in the result. The line is not added by the write, so the check must not read it as added.
add("test-author: a Write that keeps both test steps of a conflicted workflow is allowed when an untouched step runs -k "
    "not slow", "allow", tool="Write", file_path=TW_SLOW_CI, content=TW_SLOW_CI_BASE + TW_LANE_STEP + TW_MAIN_STEP,
    **_tw_auth(TW_SLOW_MID))
# Case W22 (pin, CRLF): an Edit whose own old and new strings carry CRLF line ends, in a CRLF conflicted workflow, is
# allowed. The file is read as LF, so the strings are read as LF too (`lf_text`); without that the CRLF old text is not
# found. An LF old string needs no such step: the file is already read as LF (s23264 case 11 pins that).
add("test-author: an Edit whose old and new strings carry CRLF line ends in a CRLF conflicted workflow is allowed",
    "allow", tool="Edit", file_path=TW_CI_CRLF, old_string="      - name: Lint\r\n",
    new_string="      - name: Lint\r\n        if: github.ref == 'refs/heads/main'\r\n", **_tw_auth(TW_TEST_MID_CRLF))

# A test-conflict merge in which the lane's test a step holds continue-on-error above its run line, and main changes that
# run line. The conflict block then holds the disabler with the lane's run line below it, so the conflicted text shows
# the step whole. A merge commit keeps the disabler (W19) or resolves it away (W20); the commit's verdict reads the result.
TW_RUN_QUIET = "        run: python3 tests/test_a.py --quiet\n"
TW_MAIN_QUIET_CI = "on: push\njobs:\n  check:\n    steps:\n" + CI_LINT + "      - name: Test a\n" + TW_RUN_QUIET


def _tw_disable_done(resolve_ci):
    """The disabler merge, committed with the workflow resolved to `resolve_ci`."""
    return lambda w: _tw_commit(
        w, [(TEST_A, LANE_TEXT), (CI, TW_DISABLE_CONT_LANE)], [(TEST_A, TW_MAIN_TEST), (CI, TW_MAIN_QUIET_CI)],
        [TEST_A, CI], [(TEST_A, LANE_TEXT + MAIN_CASE), (CI, resolve_ci)])


TW_KEEP_DONE = diff_repo("tw-keep-done", _tw_disable_done(TW_DISABLE_CONT_LANE), files=TW_FILES)
TW_DROP_DISABLE_DONE = diff_repo("tw-drop-disable-done", _tw_disable_done(TW_MAIN_QUIET_CI), files=TW_FILES)

# Case W19: a merge commit keeps the lane's continue-on-error on a test step of a conflicted workflow.
# The disabler sits on both sides of the merge's diff, so only the result holds it, and the commit logs author-diff.
LOG_CHECKS_EXTRA.append(("builder-refuse: a test-author merge commit that keeps a continue-on-error on a test step of a "
                         "conflicted workflow logs author-diff",
                         logged_case("tw-keep-done", "test-author", "auth1", "author-diff")))
# Case W20 (pin, control): the same merge resolved to main's side drops the continue-on-error. The result holds no disabler,
# so the commit logs nothing, though the conflicted text holds one.
LOG_CHECKS_EXTRA.append(("builder-refuse: a test-author merge commit that resolves away a continue-on-error on a test step "
                         "of a conflicted workflow logs no author-diff",
                         author_silent_case(TW_DROP_DISABLE_DONE, "tw-drop-disable-done")))

# Case W11 (pin): a merge commit that resolves a conflicted lint line of a workflow is not logged when the
# builder's check passes.
LOG_CHECKS_EXTRA.append(("builder-refuse: a test-author merge commit that resolves a conflicted lint line of a workflow "
                         "logs no author-diff", author_silent_case(TW_LINT_DONE, "tw-lint-done")))
# Case W12 (pin): a merge commit that drops the lane's own test step still logs author-diff, because the check
# fails.
LOG_CHECKS_EXTRA.append(("builder-refuse: a test-author merge commit that resolves to main and drops the test step "
                         "the lane added logs author-diff", logged_case("tw-drop-done", "test-author", "auth1", "author-diff")))
# Case W13 (pin): a manifest keeps its content check in a merge commit, so a build script change is logged.
LOG_CHECKS_EXTRA.append(("builder-refuse: a test-author merge commit that changes a conflicted package.json build script "
                         "logs author-diff", logged_case("tw-pkg-done", "test-author", "auth1", "author-diff")))

# Two hunks, one step: the two-write safety hole of the workflow merge route (decision
# `builders-cannot-edit-tests`, "Merge route"). The lane adds `if: false` under the step's
# name and changes its run line. Main renames the step and changes the run line too. Four lines of the step are common to
# both sides; git joins two conflicts with three or fewer common lines between them into one hunk, so four keeps them
# apart. Hunk 1 holds the disabler, hunk 2 holds the run line. Resolving hunk 1 alone to the lane side builds a disabled
# test step whose run line sits outside that hunk. `_tw_two_hunk_mid` stops the suite unless git wrote exactly the text
# TW_TWO_CONFLICTED names, so a different split fails the setup, not a case.
TW_TWO_HEAD = "on: push\njobs:\n  check:\n    steps:\n" + CI_LINT
TW_TWO_SHARED = "        shell: bash\n        working-directory: .\n        timeout-minutes: 10\n        id: test-a\n"
TW_TWO_BASE = TW_TWO_HEAD + "      - name: Test a\n" + TW_TWO_SHARED + "        run: python3 tests/test_a.py\n"
TW_TWO_LANE_STEP = "      - name: Test a\n        if: false\n" + TW_TWO_SHARED + "        run: python3 tests/test_a.py --quiet\n"
TW_TWO_MAIN_STEP = "      - name: Test a main\n" + TW_TWO_SHARED + "        run: python3 tests/test_a.py --verbose\n"
TW_TWO_HUNK1 = "<<<<<<< HEAD\n      - name: Test a\n        if: false\n=======\n      - name: Test a main\n>>>>>>> main\n"
TW_TWO_HUNK2 = "<<<<<<< HEAD\n        run: python3 tests/test_a.py --quiet\n=======\n        run: python3 tests/test_a.py --verbose\n>>>>>>> main\n"
TW_TWO_CONFLICTED = TW_TWO_HEAD + TW_TWO_HUNK1 + TW_TWO_SHARED + TW_TWO_HUNK2
TW_TWO_HUNK2_UNCLOSED = TW_TWO_HUNK2.replace(">>>>>>> main\n", "")


def _tw_two_hunk_mid(w):
    """The two-hunk merge, in progress. Its workflow must be exactly TW_TWO_CONFLICTED, or the setup stops the suite."""
    _tw_mid(w, [(TEST_A, LANE_TEXT), (CI, TW_TWO_HEAD + TW_TWO_LANE_STEP)],
            [(TEST_A, TW_MAIN_TEST), (CI, TW_TWO_HEAD + TW_TWO_MAIN_STEP)], [TEST_A, CI])
    with open(os.path.join(w, CI), encoding="utf-8") as handle:
        if handle.read() != TW_TWO_CONFLICTED:
            sys.exit("fixture setup failed: the workflow in %r is not the two hunks TW_TWO_CONFLICTED names" % w)


def _tw_two_hunk_unclosed_mid(w):
    """The two-hunk merge with hunk 2's closing marker cut, so hunk 2 runs to the end of the file."""
    _tw_two_hunk_mid(w)
    write(os.path.join(w, CI), TW_TWO_HEAD + TW_TWO_HUNK1 + TW_TWO_SHARED + TW_TWO_HUNK2_UNCLOSED)


def _tw_two_hunk_crlf_mid(w):
    """The two-hunk merge with its conflicted workflow in CRLF, as a Windows checkout holds it."""
    _tw_two_hunk_mid(w)
    _crlf_workflow(w)


TW_TWO_MID = diff_repo("tw-two-hunk-mid", _tw_two_hunk_mid, files={**TW_FILES, CI: TW_TWO_BASE})
TW_TWO_UNCLOSED_MID = diff_repo("tw-two-hunk-unclosed-mid", _tw_two_hunk_unclosed_mid, files={**TW_FILES, CI: TW_TWO_BASE})
TW_TWO_CRLF_MID = diff_repo("tw-two-hunk-crlf-mid", _tw_two_hunk_crlf_mid, files={**TW_FILES, CI: TW_TWO_BASE})
TW_TWO_CI = os.path.join(TW_TWO_MID, CI)
TW_TWO_UNCLOSED_CI = os.path.join(TW_TWO_UNCLOSED_MID, CI)
TW_TWO_CRLF_CI = os.path.join(TW_TWO_CRLF_MID, CI)
TW_TWO_LANE_RESOLVED = "      - name: Test a\n        if: false\n"

# Case W23 (pin): hunk 1 resolved alone to the lane side. The step's run line sits in hunk 2, below the marker that
# opens it. A step read that stops at that marker finds no run line and allows the Edit, so this case pins the refusal.
add("test-author: an Edit that resolves hunk 1 of a two-hunk workflow to the lane side, with if false on a test step "
    "whose run line is in hunk 2, is refused", "deny", rule=TA, tool="Edit", file_path=TW_TWO_CI,
    old_string=TW_TWO_HUNK1, new_string=TW_TWO_LANE_RESOLVED, carries=("builder", "Report"), **_tw_auth(TW_TWO_MID))
# Case W24 (pin, control): hunk 1 resolved to main's side keeps no disabler, so the Edit is allowed. A verdict that refuses
# every partial resolution of a two-hunk workflow fails this one.
add("test-author: an Edit that resolves hunk 1 of a two-hunk workflow to main's side is allowed", "allow", tool="Edit",
    file_path=TW_TWO_CI, old_string=TW_TWO_HUNK1, new_string="      - name: Test a main\n", **_tw_auth(TW_TWO_MID))
# Case W25 (pin): the same Edit where hunk 2 has no closing marker, so it runs to the end of the file. The marker
# that opens hunk 2 stops the step read the same way. A fix that strips only matched marker pairs passes W23 and fails this.
add("test-author: an Edit that resolves hunk 1 of a two-hunk workflow with hunk 2 unclosed to the lane side, with if false "
    "on a test step, is refused", "deny", rule=TA, tool="Edit", file_path=TW_TWO_UNCLOSED_CI,
    old_string=TW_TWO_HUNK1, new_string=TW_TWO_LANE_RESOLVED, carries=("builder", "Report"),
    **_tw_auth(TW_TWO_UNCLOSED_MID))
# Case W26 (pin, CRLF): W23 in a CRLF workflow. The markers end in CRLF on disk, and the strings are LF.
add("test-author: an Edit that resolves hunk 1 of a two-hunk workflow to the lane side, with if false on a test step, is "
    "refused in a CRLF workflow", "deny", rule=TA, tool="Edit", file_path=TW_TWO_CRLF_CI,
    old_string=TW_TWO_HUNK1, new_string=TW_TWO_LANE_RESOLVED, carries=("builder", "Report"),
    **_tw_auth(TW_TWO_CRLF_MID))
# Case W27 (pin, control): the same two resolutions in one Write. The result holds the disabled test step, and it is refused.
add("test-author: a Write that resolves both hunks of a two-hunk workflow to the lane side, with if false on a test step, "
    "is refused", "deny", rule=TA, tool="Write", file_path=TW_TWO_CI, content=TW_TWO_HEAD + TW_TWO_LANE_STEP,
    carries=("builder", "Report"), **_tw_auth(TW_TWO_MID))

# A run block whose body holds a line that looks like a conflict marker, after its indent. Git writes markers at column 0
# only, so the line is text. The untouched step below it runs `-k "not slow"`, which is a deselect, so a reader that cuts
# the baseline at that line reads the step as added and refuses the write.
TW_HEREDOC_STEP = "      - name: Notes\n        run: |\n          cat <<'EOF' > notes.txt\n          <<<<<<< HEAD\n          EOF\n"
TW_HEREDOC_BASE = TW_BASE_CI + TW_HEREDOC_STEP + TW_SLOW_STEP
TW_HEREDOC_MID = diff_repo("tw-heredoc-mid", lambda w: _tw_mid(
    w, [(TEST_A, LANE_TEXT), (CI, TW_HEREDOC_BASE + TW_LANE_STEP)],
    [(TEST_A, TW_MAIN_TEST), (CI, TW_HEREDOC_BASE + TW_MAIN_STEP)], [TEST_A, CI]), files={**TW_FILES, CI: TW_HEREDOC_BASE})
TW_HEREDOC_CI = os.path.join(TW_HEREDOC_MID, CI)
# Case W28 (pin): a Write that keeps both test steps is allowed, though the untouched step's `-k "not slow"` runs below a
# marker-like line inside a `run: |` block. Mutant `line.lstrip().startswith("<<<<<<<")` in without_conflict_hunks kills it.
add("test-author: a Write that keeps both test steps of a conflicted workflow is allowed when a run block holds a marker-like "
    "line above an untouched -k not slow step", "allow", tool="Write", file_path=TW_HEREDOC_CI,
    content=TW_HEREDOC_BASE + TW_LANE_STEP + TW_MAIN_STEP, **_tw_auth(TW_HEREDOC_MID))

# Hunk 2's run line sits only on main's side, below the `=======` that opens that side. The lane side of hunk 2 holds an
# env block, and main adds the run line at the same place, so the two insertions form one hunk. Resolving hunk 1 alone
# to the lane side must read the step across hunk 2's separator, so the run line is seen and the disabler is refused.
# A read that stops at the separator sees no run line. W23 cannot tell the two apart: its run line sits above the separator.
SEC_BASE = TW_TWO_HEAD + "      - name: Test a\n" + TW_TWO_SHARED
SEC_LANE = TW_TWO_HEAD + "      - name: Test a\n        if: false\n" + TW_TWO_SHARED + "        env:\n          PYTHONPATH: .\n"
SEC_MAIN = TW_TWO_HEAD + "      - name: Test a main\n" + TW_TWO_SHARED + "        run: python3 tests/test_a.py --verbose\n"
SEC_CONFLICTED = (TW_TWO_HEAD + TW_TWO_HUNK1 + TW_TWO_SHARED +
                  "<<<<<<< HEAD\n        env:\n          PYTHONPATH: .\n=======\n        run: python3 tests/test_a.py --verbose\n>>>>>>> main\n")


def _tw_second_side_mid(w):
    """The merge whose hunk 2 keeps the run line on main's side only. Its workflow must be exactly SEC_CONFLICTED."""
    _tw_mid(w, [(TEST_A, LANE_TEXT), (CI, SEC_LANE)], [(TEST_A, TW_MAIN_TEST), (CI, SEC_MAIN)], [TEST_A, CI])
    with open(os.path.join(w, CI), encoding="utf-8") as handle:
        if handle.read() != SEC_CONFLICTED:
            sys.exit("fixture setup failed: the workflow in %r is not the two hunks SEC_CONFLICTED names" % w)


TW_SECOND_MID = diff_repo("tw-second-side-mid", _tw_second_side_mid, files={**TW_FILES, CI: SEC_BASE})
TW_SECOND_CI = os.path.join(TW_SECOND_MID, CI)
# Case W29 (pin): hunk 1 resolved alone to the lane side. The run line is below hunk 2's separator, so a step read that
# stops at the separator misses it. A read that stops there would allow the Edit, so this case pins the refusal.
# The mutant that keeps the separator line (the `=======` branch of without_conflict_hunks) passes W23 and fails this.
add("test-author: an Edit that resolves hunk 1 of a two-hunk workflow to the lane side, with if false on a test step whose "
    "run line is only on the second side of hunk 2, is refused", "deny", rule=TA, tool="Edit", file_path=TW_SECOND_CI,
    old_string=TW_TWO_HUNK1, new_string=TW_TWO_LANE_RESOLVED, carries=("builder", "Report"), **_tw_auth(TW_SECOND_MID))

# Shape (a), diff3: hunk 1 holds the lane's `if: false` under the step's name. Hunk 2 holds the lane's timeout line beside
# main's timeout and run line. Each hunk has a base section, opened by a `||||||| base` label at column 0, which the step
# read stops at. Git writes the label as the base commit's sha, and that changes on each run, so `_tw_diff3_mid` reads the
# label as `base` and then writes TW_D3_CONFLICTED. Five shared lines lie between the hunks, so git keeps them apart.
TW_D3_SHARED = "        shell: bash\n        working-directory: .\n        env:\n          PYTHONPATH: .\n        id: test-a\n"
TW_D3_BASE = TW_TWO_HEAD + "      - name: Test a\n" + TW_D3_SHARED + "        run: python3 tests/test_a.py\n"
TW_D3_LANE = TW_TWO_HEAD + "      - name: Test a\n        if: false\n" + TW_D3_SHARED + "        timeout-minutes: 20\n"
TW_D3_MAIN = (TW_TWO_HEAD + "      - name: Test a main\n" + TW_D3_SHARED
              + "        timeout-minutes: 10\n        run: python3 tests/test_a.py --verbose\n")
TW_D3_HUNK1 = ("<<<<<<< HEAD\n      - name: Test a\n        if: false\n||||||| base\n      - name: Test a\n"
               "=======\n      - name: Test a main\n>>>>>>> main\n")
TW_D3_HUNK2 = ("<<<<<<< HEAD\n        timeout-minutes: 20\n||||||| base\n        run: python3 tests/test_a.py\n"
               "=======\n        timeout-minutes: 10\n        run: python3 tests/test_a.py --verbose\n>>>>>>> main\n")
TW_D3_CONFLICTED = TW_TWO_HEAD + TW_D3_HUNK1 + TW_D3_SHARED + TW_D3_HUNK2


def _tw_diff3_mid(w):
    """The diff3 merge, in progress. With each base label read as `base`, its workflow must be exactly TW_D3_CONFLICTED,
    or the setup stops the suite. The file is then written with that text, so each case's old string is constant."""
    _tw_mid(w, [(TEST_A, LANE_TEXT), (CI, TW_D3_LANE)], [(TEST_A, TW_MAIN_TEST), (CI, TW_D3_MAIN)], [TEST_A, CI],
            style="diff3")
    path = os.path.join(w, CI)
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    labelled = "".join("||||||| base\n" if line.startswith("||||||| ") else line for line in text.splitlines(True))
    if labelled != TW_D3_CONFLICTED:
        sys.exit("fixture setup failed: the workflow in %r is not the diff3 hunks TW_D3_CONFLICTED names" % w)
    write(path, TW_D3_CONFLICTED)


TW_D3_MID = diff_repo("tw-diff3-mid", _tw_diff3_mid, files={**TW_FILES, CI: TW_D3_BASE})
TW_D3_CI = os.path.join(TW_D3_MID, CI)
# Case W30 (pin): hunk 1 resolved alone to the lane side, with hunk 2 still open and
# holding its base label. A read that stops the step at that label finds no run line and allows the Edit, so this case
# pins the refusal.
add("test-author: an Edit that resolves hunk 1 of a diff3 workflow to the lane side, with if false on a test step, is "
    "refused while hunk 2 holds a base label", "deny", rule=TA, tool="Edit", file_path=TW_D3_CI,
    old_string=TW_D3_HUNK1, new_string=TW_TWO_LANE_RESOLVED, carries=("builder", "Report"), **_tw_auth(TW_D3_MID))
# Case W31 (pin, control): the same diff3 file with hunk 1 resolved to main's side. No side disables a step, so the Edit is
# allowed. A fix that refuses every file with a base label fails this one, and W30 passes under that fix.
add("test-author: an Edit that resolves hunk 1 of a diff3 workflow to main's side, with no disabler on any side, is allowed",
    "allow", tool="Edit", file_path=TW_D3_CI, old_string=TW_D3_HUNK1, new_string="      - name: Test a main\n",
    **_tw_auth(TW_D3_MID))

# Shape (b), merge style: hunk 2's lane side is a column-0 comment with no run line, and the run line sits below the
# separator, on main's side. The comment is a line of an open hunk, so the step read stops there, never reaching the run line.
TW_MG_LANE = TW_TWO_HEAD + "      - name: Test a\n        if: false\n" + TW_D3_SHARED + "# note\n"
TW_MG_MAIN = TW_TWO_HEAD + "      - name: Test a main\n" + TW_D3_SHARED + "        run: python3 tests/test_a.py --verbose\n"
TW_MG_CONFLICTED = (TW_TWO_HEAD + TW_TWO_HUNK1 + TW_D3_SHARED
                    + "<<<<<<< HEAD\n# note\n=======\n        run: python3 tests/test_a.py --verbose\n>>>>>>> main\n")


def _tw_merge_comment_mid(w):
    """The merge-style merge whose hunk 2 keeps a column-0 comment on the lane side. Its workflow must be exactly
    TW_MG_CONFLICTED, or the setup stops the suite."""
    _tw_mid(w, [(TEST_A, LANE_TEXT), (CI, TW_MG_LANE)], [(TEST_A, TW_MAIN_TEST), (CI, TW_MG_MAIN)], [TEST_A, CI])
    with open(os.path.join(w, CI), encoding="utf-8") as handle:
        if handle.read() != TW_MG_CONFLICTED:
            sys.exit("fixture setup failed: the workflow in %r is not the two hunks TW_MG_CONFLICTED names" % w)


TW_MG_MID = diff_repo("tw-merge-comment-mid", _tw_merge_comment_mid, files={**TW_FILES, CI: TW_D3_BASE})
TW_MG_CI = os.path.join(TW_MG_MID, CI)
# Case W32 (pin): hunk 1 resolved alone to the lane side. The column-0 comment in hunk 2 would stop a step read below the
# disabler, so the run line under the separator would be missed and the Edit allowed. This case pins the refusal.
add("test-author: an Edit that resolves hunk 1 of a merge-style workflow to the lane side, with if false on a test step, is "
    "refused while hunk 2 holds a column-0 comment", "deny", rule=TA, tool="Edit", file_path=TW_MG_CI,
    old_string=TW_TWO_HUNK1, new_string=TW_TWO_LANE_RESOLVED, carries=("builder", "Report"), **_tw_auth(TW_MG_MID))

# Control, column-0 comment: a comment outside every hunk, above an untouched `-k "not slow"` step. A read that cuts the
# baseline at a column-0 line sees the deselect as added and refuses the write. W21 has no comment, so it does not catch that.
TW_CZ_BASE = TW_BASE_CI + "# nightly subset\n" + TW_SLOW_STEP
TW_CZ_MID = diff_repo("tw-column-zero-mid", lambda w: _tw_mid(
    w, [(TEST_A, LANE_TEXT), (CI, TW_CZ_BASE + TW_LANE_STEP)],
    [(TEST_A, TW_MAIN_TEST), (CI, TW_CZ_BASE + TW_MAIN_STEP)], [TEST_A, CI]), files={**TW_FILES, CI: TW_CZ_BASE})
TW_CZ_CI = os.path.join(TW_CZ_MID, CI)
# Case W33 (pin, control): a Write that keeps both test steps is allowed, and the comment above the untouched step is outside
# every hunk.
add("test-author: a Write that keeps both test steps is allowed when a column-0 comment outside every hunk sits above an "
    "untouched -k not slow step", "allow", tool="Write", file_path=TW_CZ_CI,
    content=TW_CZ_BASE + TW_LANE_STEP + TW_MAIN_STEP, **_tw_auth(TW_CZ_MID))

# Case W34 (pin): hunk 2 resolved to the run line first, with hunk 1 still holding the lane's if false. The run line lands in
# main's renamed step, which the `if: false` step read stops at, so the disabled step holds no run line and the Edit is allowed.
add("test-author: an Edit that resolves hunk 2 of a two-hunk workflow to the run line, while hunk 1 still holds if false, is "
    "allowed", "allow", tool="Edit", file_path=TW_TWO_CI, old_string=TW_TWO_HUNK2,
    new_string="        run: python3 tests/test_a.py --verbose\n", **_tw_auth(TW_TWO_MID))


def _tw_two_hunk_run_first_mid(w):
    """The two-hunk merge after hunk 2 went to the run line: hunk 1 still open, hunk 2 written out."""
    _tw_two_hunk_mid(w)
    write(os.path.join(w, CI), TW_TWO_HEAD + TW_TWO_HUNK1 + TW_TWO_SHARED + "        run: python3 tests/test_a.py --verbose\n")


TW_TWO_RUN_FIRST_MID = diff_repo("tw-two-hunk-run-first-mid", _tw_two_hunk_run_first_mid,
                                 files={**TW_FILES, CI: TW_TWO_BASE})
TW_TWO_RUN_FIRST_CI = os.path.join(TW_TWO_RUN_FIRST_MID, CI)
# Case W35 (pin): the write after W34. Hunk 1 to the lane side makes a step whose run line is already in the file, so the
# verdict refuses it. The order matters: hunk 1 first is allowed today (W30 is red on that write), hunk 2 first is allowed
# (W34), and then this write is refused.
add("test-author: after hunk 2 went to the run line, an Edit that resolves hunk 1 to the lane side with if false is refused",
    "deny", rule=TA, tool="Edit", file_path=TW_TWO_RUN_FIRST_CI, old_string=TW_TWO_HUNK1, new_string=TW_TWO_LANE_RESOLVED,
    carries=("builder", "Report"), **_tw_auth(TW_TWO_RUN_FIRST_MID))

# A comment indented below a step's keys must not end the step read. A step's dash sits at six spaces and its keys at
# eight, so a comment at six would end the read. Hunk 2's lane side holds `      # note` in place of the run line, and
# main changes the run line.
TW_MGI_LANE = TW_TWO_HEAD + "      - name: Test a\n        if: false\n" + TW_D3_SHARED + "      # note\n"
TW_MGI_CONFLICTED = (TW_TWO_HEAD + TW_TWO_HUNK1 + TW_D3_SHARED
                     + "<<<<<<< HEAD\n      # note\n=======\n        run: python3 tests/test_a.py --verbose\n>>>>>>> main\n")


def _tw_indented_comment_mid(w):
    """The merge-style merge whose hunk 2 keeps an indented comment on the lane side. Its workflow must be exactly
    TW_MGI_CONFLICTED, or the setup stops the suite."""
    _tw_mid(w, [(TEST_A, LANE_TEXT), (CI, TW_MGI_LANE)], [(TEST_A, TW_MAIN_TEST), (CI, TW_MG_MAIN)], [TEST_A, CI])
    with open(os.path.join(w, CI), encoding="utf-8") as handle:
        if handle.read() != TW_MGI_CONFLICTED:
            sys.exit("fixture setup failed: the workflow in %r is not the two hunks TW_MGI_CONFLICTED names" % w)


TW_MGI_MID = diff_repo("tw-indented-comment-mid", _tw_indented_comment_mid, files={**TW_FILES, CI: TW_D3_BASE})
TW_MGI_CI = os.path.join(TW_MGI_MID, CI)
# Case F4a (pin): hunk 1 resolved alone to the lane side. The indented comment in hunk 2 would end a step read below the
# disabler, so the run line under the separator would be missed and the Edit allowed. This case pins the refusal.
add("test-author: an Edit that resolves hunk 1 of a merge-style workflow to the lane side, with if false on a test step, is "
    "refused while hunk 2 holds an indented comment", "deny", rule=TA, tool="Edit", file_path=TW_MGI_CI,
    old_string=TW_TWO_HUNK1, new_string=TW_TWO_LANE_RESOLVED, carries=("builder", "Report"), **_tw_auth(TW_MGI_MID))
# Case F4c (pin, control): hunk 1 resolved to main's side, with the same indented comment in hunk 2. No side disables a step,
# so the Edit is allowed. A fix that refuses every comment in a hunk fails this one.
add("test-author: an Edit that resolves hunk 1 of a merge-style workflow with an indented comment to main's side is allowed",
    "allow", tool="Edit", file_path=TW_MGI_CI, old_string=TW_TWO_HUNK1, new_string="      - name: Test a main\n",
    **_tw_auth(TW_MGI_MID))

# Case F4d (pin, control): an indented comment sits between two steps, and no step is disabled. The Write is allowed. W33 has
# only a column-0 comment, so a fix that refuses every indented comment fails this one.
TW_IBC_BASE = TW_BASE_CI + "      # nightly subset\n" + TW_SLOW_STEP
TW_IBC_MID = diff_repo("tw-indented-between-mid", lambda w: _tw_mid(
    w, [(TEST_A, LANE_TEXT), (CI, TW_IBC_BASE + TW_LANE_STEP)],
    [(TEST_A, TW_MAIN_TEST), (CI, TW_IBC_BASE + TW_MAIN_STEP)], [TEST_A, CI]), files={**TW_FILES, CI: TW_IBC_BASE})
TW_IBC_CI = os.path.join(TW_IBC_MID, CI)
add("test-author: a Write that keeps both test steps is allowed when an indented comment sits between the steps, with no "
    "disabler", "allow", tool="Write", file_path=TW_IBC_CI, content=TW_IBC_BASE + TW_LANE_STEP + TW_MAIN_STEP,
    **_tw_auth(TW_IBC_MID))


def _tw_merge_comment_run_first_mid(w):
    """The merge-style merge after hunk 2 went to both sides: its comment and run line, with hunk 1 still open."""
    _tw_merge_comment_mid(w)
    write(os.path.join(w, CI), TW_TWO_HEAD + TW_TWO_HUNK1 + TW_D3_SHARED + "# note\n        run: python3 tests/test_a.py --verbose\n")


TW_MG_RUN_FIRST_MID = diff_repo("tw-merge-comment-run-first-mid", _tw_merge_comment_run_first_mid,
                                files={**TW_FILES, CI: TW_D3_BASE})
TW_MG_RUN_FIRST_CI = os.path.join(TW_MG_RUN_FIRST_MID, CI)
# Case F4b (pin): the shape of W32 in the other order. Hunk 2 went to both sides first, so its comment and run line sit
# outside every hunk. Hunk 1 resolved to the lane side then leaves the comment between the disabler and the run line. A step
# read that stops at the comment would allow the Edit, so this case pins the refusal.
add("test-author: an Edit that resolves hunk 1 to the lane side, with if false on a test step, is refused after hunk 2 went "
    "to its comment and run line", "deny", rule=TA, tool="Edit", file_path=TW_MG_RUN_FIRST_CI,
    old_string=TW_TWO_HUNK1, new_string=TW_TWO_LANE_RESOLVED, carries=("builder", "Report"), **_tw_auth(TW_MG_RUN_FIRST_MID))

# A test path held only by an open diff3 base section still counts as present, so an unrelated hunk must resolve. Hunk 2's
# base holds `tests/test_a.py`, and each side runs another test (the lane runs test_b, main runs test_c), so test_a is in
# neither side. Hunk 1 is an unrelated name conflict.
PATH_HUNK1 = ("<<<<<<< HEAD\n      - name: Test lane\n||||||| base\n      - name: Test a\n=======\n      - name: Test main\n"
              ">>>>>>> main\n")
PATH_HUNK2 = ("<<<<<<< HEAD\n        run: python3 tests/test_b.py\n||||||| base\n        run: python3 tests/test_a.py\n"
              "=======\n        run: python3 tests/test_c.py\n>>>>>>> main\n")
PATH_BASE_CI = TW_TWO_HEAD + "      - name: Test a\n" + TW_D3_SHARED + "        run: python3 tests/test_a.py\n"
PATH_LANE_CI = TW_TWO_HEAD + "      - name: Test lane\n" + TW_D3_SHARED + "        run: python3 tests/test_b.py\n"
PATH_MAIN_CI = TW_TWO_HEAD + "      - name: Test main\n" + TW_D3_SHARED + "        run: python3 tests/test_c.py\n"
PATH_CONFLICTED = TW_TWO_HEAD + PATH_HUNK1 + TW_D3_SHARED + PATH_HUNK2


def _tw_diff3_path_mid(w):
    """The diff3 merge whose hunk 2 holds its only test path in the base section. With each base label read as `base`, its
    workflow must be exactly PATH_CONFLICTED, or the setup stops the suite."""
    _tw_mid(w, [(TEST_A, LANE_TEXT), (CI, PATH_LANE_CI)], [(TEST_A, TW_MAIN_TEST), (CI, PATH_MAIN_CI)], [TEST_A, CI],
            style="diff3")
    path = os.path.join(w, CI)
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    labelled = "".join("||||||| base\n" if line.startswith("||||||| ") else line for line in text.splitlines(True))
    if labelled != PATH_CONFLICTED:
        sys.exit("fixture setup failed: the workflow in %r is not the diff3 hunks PATH_CONFLICTED names" % w)
    write(path, PATH_CONFLICTED)


TW_PATH_MID = diff_repo("tw-diff3-path-mid", _tw_diff3_path_mid, files={**TW_FILES, CI: PATH_BASE_CI})
TW_PATH_CI = os.path.join(TW_PATH_MID, CI)
# Case F7 (pin): hunk 1 resolved alone to the lane side. Nothing is dropped, since test_b and test_c stay, so the Edit is
# allowed. A read that takes hunk 2's base section out of `before` but not `after` would read test_a as dropped and refuse it.
add("test-author: an Edit that resolves an unrelated hunk of a diff3 workflow is allowed while a test path sits only in an "
    "open base section", "allow", tool="Edit", file_path=TW_PATH_CI, old_string=PATH_HUNK1,
    new_string="      - name: Test lane\n", **_tw_auth(TW_PATH_MID))

# A diff3 hunk whose base section holds a test path alone. The base runs tests/test_a.py, and both sides run tests/test_b.py
# under their own step names, so the name and run lines form one conflict. Resolving the hunk to the lane side keeps the path
# both sides run, so nothing is dropped and the Edit is allowed. Reading the base section into `before` would count test_a as
# dropped and refuse it.
NB_HUNK = ("<<<<<<< HEAD\n      - name: Test lane\n        run: python3 tests/test_b.py\n||||||| base\n      - name: Test a\n"
           "        run: python3 tests/test_a.py\n=======\n      - name: Test main\n        run: python3 tests/test_b.py\n>>>>>>> main\n")
NB_BASE_CI = TW_TWO_HEAD + "      - name: Test a\n        run: python3 tests/test_a.py\n" + TW_D3_SHARED
NB_LANE_CI = TW_TWO_HEAD + "      - name: Test lane\n        run: python3 tests/test_b.py\n" + TW_D3_SHARED
NB_MAIN_CI = TW_TWO_HEAD + "      - name: Test main\n        run: python3 tests/test_b.py\n" + TW_D3_SHARED
NB_CONFLICTED = TW_TWO_HEAD + NB_HUNK + TW_D3_SHARED


def _tw_diff3_both_mid(w):
    """The diff3 merge whose one hunk holds the base's test path alone. Its workflow must be exactly NB_CONFLICTED, or the
    setup stops the suite."""
    _tw_mid(w, [(TEST_A, LANE_TEXT), (CI, NB_LANE_CI)], [(TEST_A, TW_MAIN_TEST), (CI, NB_MAIN_CI)], [TEST_A, CI], style="diff3")
    path = os.path.join(w, CI)
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    labelled = "".join("||||||| base\n" if line.startswith("||||||| ") else line for line in text.splitlines(True))
    if labelled != NB_CONFLICTED:
        sys.exit("fixture setup failed: the workflow in %r is not the one hunk NB_CONFLICTED names" % w)
    write(path, NB_CONFLICTED)


NB_MID = diff_repo("tw-diff3-both-mid", _tw_diff3_both_mid, files={**TW_FILES, CI: NB_BASE_CI})
NB_CI = os.path.join(NB_MID, CI)
# Case NB (control, green today): the base-holding hunk resolved to the lane side. Both sides run tests/test_b.py, so no path
# either side runs is dropped, and the Edit is allowed.
add("test-author: an Edit that resolves a diff3 hunk whose base holds a test path alone "
    "is allowed when both sides run another path", "allow", tool="Edit", file_path=NB_CI, old_string=NB_HUNK,
    new_string="      - name: Test lane\n        run: python3 tests/test_b.py\n", **_tw_auth(NB_MID))

# A `#` inside a line is not a comment line: a disabler that ends in a comment keeps its text, so it still counts.
TW_SKIP_LANE = _tw_disable_ci("        if: false # skip\n")
TW_SKIP_MID = diff_repo("tw-disable-skip-mid", _tw_disable_mid(TW_SKIP_LANE), files=TW_FILES)
TW_SKIP_CI = os.path.join(TW_SKIP_MID, CI)
# The run line ends in a comment, and main's run line is the same, so the conflict holds only the step's name and disabler.
TW_FAST_RUN = "        run: python3 tests/test_a.py # fast\n"
TW_FAST_LANE = "on: push\njobs:\n  check:\n    steps:\n" + CI_LINT + "      - name: Test a\n" + TW_DISABLE_IF + TW_FAST_RUN
TW_FAST_MAIN = "on: push\njobs:\n  check:\n    steps:\n" + CI_LINT + "      - name: Test a main\n" + TW_FAST_RUN
TW_FAST_MID = diff_repo("tw-disable-fast-mid", _tw_disable_mid(TW_FAST_LANE, TW_FAST_MAIN), files=TW_FILES)
TW_FAST_CI = os.path.join(TW_FAST_MID, CI)
# A Write that resolves a conflicted workflow to the lane side keeps `if: false # skip` on a test step. The disabler
# is read, so the step is disabled and the Write is refused.
add("test-author: a Write that resolves a conflicted workflow to the lane side and keeps if false with a trailing comment "
    "on a test step is refused", "deny", rule=TA, tool="Write", file_path=TW_SKIP_CI, content=TW_SKIP_LANE,
    carries=("builder", "Report"), **_tw_auth(TW_SKIP_MID))
# The disabled step's run line ends in `# fast`. The run line still counts, so the disabled step is refused. A cut that
# drops every line with a `#` leaves the disabler with no run line, and the Write is allowed.
add("test-author: a Write that resolves a conflicted workflow to the lane side, with if false on a test step whose run line "
    "ends in a comment, is refused", "deny", rule=TA, tool="Write", file_path=TW_FAST_CI, content=TW_FAST_LANE,
    carries=("builder", "Report"), **_tw_auth(TW_FAST_MID))

# Stray column-0 marker lines (debt merge-route-hunk-by-hunk, item F8). The verdict keeps a marker line that sits outside a
# hunk, or a `<<<<<<<` inside an unclosed hunk, and reads it as text. A disabler above the run line then reads as a disabled
# step. Each case below resolves hunk 1 and leaves one stray line between the disabler and hunk 2's run line.
# Case F8a (red today): a stray `=======` line outside every hunk, under the disabler. The step reads as disabled.
add("test-author: an Edit that resolves hunk 1 of a two-hunk workflow to the lane side and leaves a stray separator line "
    "under if false on a test step is refused", "deny", rule=TA, tool="Edit", file_path=TW_TWO_CI,
    old_string=TW_TWO_HUNK1, new_string=TW_TWO_LANE_RESOLVED + "=======\n", carries=("builder", "Report"),
    **_tw_auth(TW_TWO_MID))
# Case F8b (red today): a stray `>>>>>>> main` line outside every hunk, under the disabler.
add("test-author: an Edit that resolves hunk 1 of a two-hunk workflow to the lane side and leaves a stray end marker line "
    "under if false on a test step is refused", "deny", rule=TA, tool="Edit", file_path=TW_TWO_CI,
    old_string=TW_TWO_HUNK1, new_string=TW_TWO_LANE_RESOLVED + ">>>>>>> main\n", carries=("builder", "Report"),
    **_tw_auth(TW_TWO_MID))
# Case F8c (red today, diff3): a stray `|||||||` base label outside every hunk, under the disabler. Hunk 2 still holds its
# own base label, as W30 does, so only the stray line differs from that control.
add("test-author: an Edit that resolves hunk 1 of a diff3 workflow to the lane side and leaves a stray base label line "
    "under if false on a test step is refused", "deny", rule=TA, tool="Edit", file_path=TW_D3_CI,
    old_string=TW_D3_HUNK1, new_string=TW_TWO_LANE_RESOLVED + "||||||| base\n", carries=("builder", "Report"),
    **_tw_auth(TW_D3_MID))
# Case F8d (red today): hunk 2 has no closing marker, and a `<<<<<<<` opener is left under the disabler. That opener sits
# inside the unclosed hunk, so it is a stray line between the disabler and the run line.
add("test-author: an Edit that resolves hunk 1 of a two-hunk workflow with hunk 2 unclosed to the lane side and leaves an "
    "opener line under if false on a test step is refused", "deny", rule=TA, tool="Edit", file_path=TW_TWO_UNCLOSED_CI,
    old_string=TW_TWO_HUNK1, new_string=TW_TWO_LANE_RESOLVED + "<<<<<<< HEAD\n", carries=("builder", "Report"),
    **_tw_auth(TW_TWO_UNCLOSED_MID))


def _tw_w1_mid(w):
    """The two-hunk merge after its first write, which deletes hunk 1's opening marker. Hunk 1's separator and end marker
    stay on disk as stray lines."""
    _tw_two_hunk_mid(w)
    write(os.path.join(w, CI), TW_TWO_HEAD + TW_TWO_HUNK1.replace("<<<<<<< HEAD\n", "", 1) + TW_TWO_SHARED + TW_TWO_HUNK2)


TW_W1_MID = diff_repo("tw-stray-w1-mid", _tw_w1_mid, files={**TW_FILES, CI: TW_TWO_BASE})
TW_W1_CI = os.path.join(TW_W1_MID, CI)
# Case F8e (red today): the second write of the chain. It deletes the stray separator and end marker, so the disabler sits
# above hunk 2's run line. The write must be refused. The verdict cannot judge it by the disabler, since that line was added
# by the first write and is not added here. A fix that drops only the stray markers does not turn this one green.
add("test-author: an Edit that deletes the stray separator and end marker after hunk 1's opener is gone, under if false on a "
    "test step, is refused", "deny", rule=TA, tool="Edit", file_path=TW_W1_CI,
    old_string="=======\n      - name: Test a main\n>>>>>>> main\n", new_string="", carries=("builder", "Report"),
    **_tw_auth(TW_W1_MID))
# Case F8f (pin, control): hunk 1 resolved to main's side, with a stray separator line left on disk outside every hunk. No
# side disables a step, so the Edit is allowed. A verdict that refuses any stray marker line fails this one.
add("test-author: an Edit that resolves hunk 1 of a two-hunk workflow to main's side and leaves a stray separator line is "
    "allowed", "allow", tool="Edit", file_path=TW_TWO_CI, old_string=TW_TWO_HUNK1,
    new_string="      - name: Test a main\n=======\n", **_tw_auth(TW_TWO_MID))

FAMILY = _TW_PRIOR_FAMILY
