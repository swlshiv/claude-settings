# section 43887
FAMILY = "common-dir-by-file"
# Bound at load: every section shares one globals dict, and a later section rebinds FAMILY, which the family check reads at run.
CDF_FAMILY = FAMILY
#
# The git common directory of a checkout, read by git_reads._read_common_dir (step warm-hook-process, route D1: the guard
# reads it from files and starts no git on a layout the files cover). A `.git` file names the git directory, and that
# directory's `commondir` file names the common one. The reader falls back to git on GIT_DIR, GIT_WORK_TREE or
# GIT_COMMON_DIR, a `.git` file with no `gitdir:` or a missing folder, a config that holds bare, worktree or
# worktreeConfig, and any read error.
#
# THE ANSWER IS GIT'S. A row asks git the two questions the reader asks: the toplevel, then --git-common-dir run from it.
# A row git gives no answer for fails its scope, so a pass never rests on a folder that is not the layout it names.
# Answers are compared normcased, so a case or slash difference is not a difference.
#
# A row counts the git reads the reader makes, by swapping the module's `_git` for a counting wrapper on a fresh load. A
# row the files cover makes none. A fallback row makes at least one. The rows build their own folders under this run's
# folder, read no lazy fixture, and are FIXTURELESS, so a GUARD_FAMILY run does not build the whole guard fixture set.
import contextlib
import stat

GIT_ENV_NAMES = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_CEILING_DIRECTORIES", "GIT_OBJECT_DIRECTORY")
# The git variables that move the git directory, the tree, the ceiling or the object store. Each row strips all of them,
# and sets only the one it names.
_CDF = {}  # the layouts this run builds, filled once by _cdf_build


@contextlib.contextmanager
def _cdf_env(**values):
    """The git environment with GIT_DIR, GIT_WORK_TREE and GIT_COMMON_DIR unset, then `values` set. Restored on exit, so a
    row never inherits a variable the harness set, and a GIT_DIR row never leaks into the next row."""
    saved = {name: os.environ.get(name) for name in GIT_ENV_NAMES}
    for name in GIT_ENV_NAMES:
        os.environ.pop(name, None)
    os.environ.update(values)
    try:
        yield
    finally:
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def _cdf_checkout(primary, folder, branch):
    """A linked worktree of `primary` at `folder`, on a new `branch`."""
    made = run_vcs(primary, "worktree", "add", "-q", folder, "-b", branch)
    if made.returncode != 0:
        sys.exit("fixture setup failed in build_fixtures: worktree add %r failed. stderr: %s"
                 % (folder, made.stderr.strip()))
    return folder


def _cdf_rewrite(path, text):
    """Replace the `.git` file of a checkout that git made. git writes that file in a mode this host's open cannot
    overwrite, so it is cleared first and written again."""
    if os.path.lexists(path):
        os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
        os.remove(path)
    write(path, text)


class _CdfRaised:
    """The reader's answer when `_read_common_dir` raised. It is no path: a row fails on it by name, and no run crashes."""

    def __init__(self, exc):
        self.text = "%s: %s" % (type(exc).__name__, exc)


def _cdf_show(value):
    """A reader or git answer for a message: a path, None, or the raise the reader made."""
    if isinstance(value, _CdfRaised):
        return "a raise (%s)" % value.text
    return repr(value)


def _cdf_remove(path):
    """Delete a file git wrote read-only (this host's open cannot remove it otherwise), as `_cdf_rewrite` does."""
    os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
    os.remove(path)


def _cdf_gitdir(where):
    """git's own absolute git directory of `where`, read before a row rewrites that checkout's `.git` file."""
    got = run_vcs(where, "rev-parse", "--absolute-git-dir")
    if got.returncode != 0 or not got.stdout.strip():
        sys.exit("fixture setup failed in build_fixtures: --absolute-git-dir failed in %r. stderr: %s"
                 % (where, got.stderr.strip()))
    return got.stdout.strip()


def _cdf_build():
    """The layouts the rows read, built once under this run's folder. A layout whose setup git does not confirm stops the
    run, so a row never passes on a fixture that is not what its name says."""
    if _CDF:
        return _CDF
    base = os.path.join(ROOT, "cdf")
    primary = os.path.join(base, "primary")
    make_repo(primary, {"f.txt": "one\n", "sub/deeper/a.txt": "a\n"})  # the subfolder rows read sub/deeper
    layouts = {"primary": primary, "sub-primary": os.path.join(primary, "sub", "deeper")}
    layouts["linked"] = _cdf_checkout(primary, os.path.join(base, "linked"), "cdf-linked")
    relative = _cdf_checkout(primary, os.path.join(base, "relative"), "cdf-relative")
    rel_gitdir = os.path.relpath(_cdf_gitdir(relative), relative).replace("\\", "/")
    _cdf_rewrite(os.path.join(relative, ".git"), "gitdir: %s\n" % rel_gitdir)
    layouts["relative"] = relative
    if os.name == "nt":  # a drive-form gitdir is a Windows path; git writes `C:/` itself, so this row writes `C:\` and is not the linked row
        drive = _cdf_checkout(primary, os.path.join(base, "drive"), "cdf-drive")
        _cdf_rewrite(os.path.join(drive, ".git"), "gitdir: %s\n" % _cdf_gitdir(drive).replace("/", "\\"))
        layouts["drive"] = drive
    separate, separate_git = os.path.join(base, "separate"), os.path.join(base, "separate.git")
    made = run_vcs(base, "init", "-q", "--separate-git-dir", separate_git, separate)
    if made.returncode != 0 or os.path.exists(os.path.join(separate_git, "commondir")):
        sys.exit("fixture setup failed in build_fixtures: a separate git directory without commondir was not built. "
                 "stderr: %s" % made.stderr.strip())
    layouts["separate"] = separate
    bare = os.path.join(base, "bare.git")
    os.makedirs(bare, exist_ok=True)
    made = run_vcs(bare, "init", "-q", "--bare", ".")
    if made.returncode != 0:
        sys.exit("fixture setup failed in build_fixtures: git init --bare failed in %r. stderr: %s"
                 % (bare, made.stderr.strip()))
    layouts["bare"] = bare
    core_worktree = os.path.join(base, "core-worktree")
    make_repo(core_worktree, {"f.txt": "two\n"})
    made = run_vcs(core_worktree, "config", "core.worktree", core_worktree.replace("\\", "/"))
    if made.returncode != 0:
        sys.exit("fixture setup failed in build_fixtures: git config core.worktree failed. stderr: %s"
                 % made.stderr.strip())
    layouts["core-worktree"] = core_worktree
    broken = os.path.join(base, "broken")
    write(os.path.join(broken, ".git"), "gitdir: %s\n" % os.path.join(base, "no-such-folder").replace("\\", "/"))
    layouts["broken"] = broken
    norepo = os.path.join(base, "norepo")
    os.makedirs(norepo, exist_ok=True)
    layouts["norepo"] = norepo
    layouts["sub-linked"] = os.path.join(layouts["linked"], "sub", "deeper")
    stub_outer = os.path.join(base, "stub-outer")  # a `.git` folder that holds only a config: no HEAD, objects or refs
    make_repo(stub_outer, {"f.txt": "one\n"})
    stub = os.path.join(stub_outer, "inner")
    write(os.path.join(stub, "x.txt"), "x\n")
    write(os.path.join(stub, ".git", "config"), "[core]\n")
    layouts["stub"] = stub
    nested_outer = os.path.join(base, "bare-nested-outer")
    make_repo(nested_outer, {"f.txt": "one\n"})
    nested_bare = os.path.join(nested_outer, "side.git")
    os.makedirs(nested_bare, exist_ok=True)
    made = run_vcs(nested_bare, "init", "-q", "--bare", ".")
    if made.returncode != 0:
        sys.exit("fixture setup failed in build_fixtures: git init --bare failed in %r. stderr: %s"
                 % (nested_bare, made.stderr.strip()))
    layouts["bare-nested"] = nested_bare
    commondir_linked = _cdf_checkout(primary, os.path.join(base, "commondir-folder"), "cdf-commondir")
    nospace = _cdf_checkout(primary, os.path.join(base, "gitfile-nospace"), "cdf-nospace")
    _cdf_rewrite(os.path.join(nospace, ".git"), "gitdir:%s\n" % _cdf_gitdir(nospace))  # no space after the colon: git refuses it
    layouts["gitfile-nospace"] = nospace
    for name, prefix in (("bad-section", "[ ]\n"), ("bad-section-open", "[\n")):  # a malformed section header on line 1
        bad = os.path.join(base, name)
        make_repo(bad, {"f.txt": "bad\n"})
        config = os.path.join(_cdf_gitdir(bad), "config")
        with open(config, encoding="utf-8") as handle:
            text = handle.read()
        write(config, prefix + text)
        layouts[name] = bad
    fake_outer = os.path.join(base, "fake-git-outer")  # a `.git` folder with an empty HEAD, objects and refs, in a repo
    make_repo(fake_outer, {"f.txt": "one\n"})
    fake = os.path.join(fake_outer, "inner")
    write(os.path.join(fake, "x.txt"), "x\n")
    write(os.path.join(fake, ".git", "config"), "[core]\n\tbare = false\n")
    write(os.path.join(fake, ".git", "HEAD"), "")
    os.makedirs(os.path.join(fake, ".git", "objects"), exist_ok=True)
    os.makedirs(os.path.join(fake, ".git", "refs"), exist_ok=True)
    with _cdf_env():
        if _cdf_git_common(fake) != os.path.normcase(os.path.realpath(os.path.join(fake_outer, ".git"))):
            sys.exit("fixture setup failed in build_fixtures: git does not name the outer .git for %r" % fake)
    layouts["stub-head"] = fake
    gone_primary = os.path.join(base, "gone-primary")  # a linked worktree whose admin HEAD is removed once it is made
    make_repo(gone_primary, {"f.txt": "gone\n"})
    gone = _cdf_checkout(gone_primary, os.path.join(base, "gone-linked"), "cdf-gone")
    _cdf_remove(os.path.join(_cdf_gitdir(gone), "HEAD"))
    layouts["gone-linked"] = gone
    header_key = os.path.join(base, "header-key")  # core.bare on a [core] header line, which the reader reads no key from
    make_repo(header_key, {"f.txt": "key\n"})
    config = os.path.join(_cdf_gitdir(header_key), "config")
    with open(config, "a", encoding="utf-8") as handle:
        handle.write("[core] bare = true\n")
    layouts["header-key"] = header_key
    # Last: a commondir folder breaks every later `git worktree` of this primary, so no other worktree is added after it.
    commondir_file = os.path.join(_cdf_gitdir(commondir_linked), "commondir")
    os.remove(commondir_file)  # git writes it as a file; this row makes it a folder, which git cannot read
    os.makedirs(commondir_file)
    layouts["commondir-folder"] = commondir_linked
    _CDF.update(layouts)
    return _CDF


_CDF_WTC = {}  # the worktree-config layouts, kept apart from _CDF: their repository sets a common key that the others must not see


def _cdf_wtc_build():
    """Two linked worktrees of a repository that sets extensions.worktreeConfig, each with its own config.worktree. The
    repository is its own, so no other row's common config changes. Built once."""
    if _CDF_WTC:
        return _CDF_WTC
    base = os.path.join(ROOT, "cdf-wtc")
    primary = os.path.join(base, "primary")
    make_repo(primary, {"f.txt": "three\n"})
    for key, value in (("core.repositoryformatversion", "1"), ("extensions.worktreeConfig", "true")):
        made = run_vcs(primary, "config", key, value)
        if made.returncode != 0:
            sys.exit("fixture setup failed in build_fixtures: git config %s failed. stderr: %s" % (key, made.stderr.strip()))
    if run_vcs(primary, "config", "--get", "extensions.worktreeConfig").stdout.strip() != "true":
        sys.exit("fixture setup failed in build_fixtures: extensions.worktreeConfig does not read back as true")
    linked = _cdf_checkout(primary, os.path.join(base, "linked"), "cdf-wtc-linked")
    write(os.path.join(_cdf_gitdir(linked), "config.worktree"), "[core]\n\tfilemode = true\n")
    _CDF_WTC["wtc-linked"] = linked
    core = _cdf_checkout(primary, os.path.join(base, "core"), "cdf-wtc-core")
    write(os.path.join(_cdf_gitdir(core), "config.worktree"), "[core]\n\tworktree = %s\n" % core.replace("\\", "/"))
    _CDF_WTC["wtc-core"] = core
    return _CDF_WTC


def _cdf_git_common(where):
    """git's common directory for `where`, read the way the reader reads it: the toplevel, then --git-common-dir run from
    that toplevel, realpath'd and normcased. None when git fails at either step."""
    top = run_vcs(where, "rev-parse", "--show-toplevel")
    if top.returncode != 0 or not top.stdout.strip():
        return None
    toplevel = top.stdout.strip()
    common = run_vcs(toplevel, "rev-parse", "--git-common-dir")
    if common.returncode != 0 or not common.stdout.strip():
        return None
    return os.path.normcase(os.path.realpath(os.path.join(toplevel, common.stdout.strip())))


def _cdf_read(where):
    """git_reads._read_common_dir(where), with each git read it makes counted. Returns (the answer, the argv of each read).
    A raise is not a path: it comes back as a _CdfRaised answer, so the row fails by name and the run goes on."""
    module = _load_git_reads()
    real = module._git
    argvs = []

    def counting(tree, *args, **kw):
        argvs.append(args)
        return real(tree, *args, **kw)

    module._git = counting
    try:
        return module._read_common_dir(where), argvs
    except Exception as exc:
        return _CdfRaised(exc), argvs


def _cdf_same(got, want):
    """True when the reader's answer `got` is git's answer `want`, both normcased. None is git's answer for no repo."""
    if isinstance(got, _CdfRaised):
        return False
    have = os.path.normcase(os.path.realpath(got)) if got else None
    return have == want


def _cdf_differential(row, where):
    """A row the files cover: the reader gives git's common directory, and makes no git read."""
    with _cdf_env():
        want = _cdf_git_common(where)
        if want is None:
            return False, "%s: scope: git names no common directory for %r, so the row proves nothing" % (row, where)
        got, argvs = _cdf_read(where)
    if not _cdf_same(got, want):
        return False, "%s: the reader gave %s, git gives %s" % (row, _cdf_show(got), _cdf_show(want))
    if argvs:
        return False, "%s: the reader ran %d git read(s), want 0: %s" % (row, len(argvs), "; ".join(map(str, argvs)))
    return True, "%s: the reader gives git's common directory and runs no git read" % row


def _cdf_fallback(row, where, env=None, refusal=None, rc=None):
    """A row the files do not cover: the reader falls back to git, so at least one git read is counted, and the answer
    is git's answer, read under the same environment. When git gives no answer, `refusal` is the text git must print for
    `where` under that environment (`rev-parse --show-toplevel`), so a None here is a refusal and never a folder that is
    not a repository. `refusal` is one text, and then git must exit non-zero. A tuple of texts is one refusal that git
    words by platform: any one of them counts, and git must exit with `rc`. The reader's wrong answer or raise is named
    before its missing git read."""
    with _cdf_env(**(env or {})):
        want = _cdf_git_common(where)
        if want is None and refusal is not None:
            probe = run_vcs(where, "rev-parse", "--show-toplevel")
            texts = (refusal,) if isinstance(refusal, str) else tuple(refusal)
            exit_ok = probe.returncode != 0 if rc is None else probe.returncode == rc
            if not exit_ok or not any(text in probe.stderr for text in texts):
                return False, ("%s: scope: git does not refuse %r with %r (rc %d, stderr %r), so the row proves nothing"
                               % (row, where, refusal, probe.returncode, probe.stderr.strip()[:120]))
        got, argvs = _cdf_read(where)
    if not _cdf_same(got, want):
        return False, "%s: the reader gave %s, git gives %s" % (row, _cdf_show(got), _cdf_show(want))
    if not argvs:
        return False, "%s: the reader made no git read, want at least 1 (the fallback to git)" % row
    return True, "%s: the reader falls back to git, which is counted, and gives git's answer" % row


def _cdf_no_repo(row, where):
    """A folder with no repository: git gives no answer, and the reader gives None, as it does today."""
    with _cdf_env():
        want = _cdf_git_common(where)
        if want is not None:
            return False, "%s: scope: git finds a repository at %r, so the folder is not a no-repo case" % (row, where)
        got, _argvs = _cdf_read(where)
    if got is not None:
        return False, "%s: the reader gave %s, want None as git does" % (row, _cdf_show(got))
    return True, "%s: the reader gives None, as git does" % row


def cdf_primary_case():
    """The reader gives git's common directory for a primary checkout, with no git read."""
    return _cdf_differential("primary checkout", _cdf_build()["primary"])


def cdf_linked_case():
    """The reader gives git's common directory for a linked worktree, with no git read."""
    return _cdf_differential("linked worktree", _cdf_build()["linked"])


def cdf_relative_gitdir_case():
    """The reader gives git's common directory when the `.git` file names its gitdir by a relative path."""
    return _cdf_differential("relative gitdir", _cdf_build()["relative"])


def cdf_drive_gitdir_case():
    """The reader gives git's common directory when the `.git` file names its gitdir by a drive-form path."""
    if os.name != "nt":
        return SKIP, "a drive-form gitdir is a Windows path, and this host is not Windows"
    return _cdf_differential("drive-form gitdir", _cdf_build()["drive"])


def cdf_missing_commondir_case():
    """The reader gives git's common directory when the gitdir has no `commondir` file: git makes the gitdir its own."""
    return _cdf_differential("missing commondir", _cdf_build()["separate"])


def cdf_bare_case():
    """A bare repository is not a checkout: the reader falls back to git, which gives None, and the git read is counted."""
    return _cdf_fallback("bare repository", _cdf_build()["bare"])


def cdf_core_worktree_case():
    """A config that sets core.worktree falls back to git, which is counted, and the answer is git's."""
    return _cdf_fallback("core.worktree set", _cdf_build()["core-worktree"])


def cdf_git_dir_env_case():
    """A git location variable set falls back to git, which is counted, and the answer is git's, read under the same
    variable: GIT_DIR; GIT_CEILING_DIRECTORIES above a subfolder of the checkout, so git finds no repository; and
    GIT_OBJECT_DIRECTORY at a folder that is not there, so git refuses the repository."""
    build = _cdf_build()
    primary = build["primary"]
    ceiling = os.path.realpath(primary).replace("\\", "/")  # the slash form git reads a ceiling in
    missing = os.path.join(ROOT, "cdf", "no-such-objects").replace("\\", "/")
    rows = (
        ("GIT_DIR set", primary, {"GIT_DIR": os.path.join(primary, ".git")}, None),
        ("GIT_CEILING_DIRECTORIES set", build["sub-primary"], {"GIT_CEILING_DIRECTORIES": ceiling}, "not a git repository"),
        ("GIT_OBJECT_DIRECTORY set to a missing folder", primary, {"GIT_OBJECT_DIRECTORY": missing},
         "not a git repository"),
    )
    results = [_cdf_fallback(name, where, env=env, refusal=refusal) for name, where, env, refusal in rows]
    wrong = [note for ok, note in results if not ok]  # every variant is read, so each one that fails is named
    if wrong:
        return False, "; ".join(wrong)
    return True, "GIT_DIR, GIT_CEILING_DIRECTORIES and GIT_OBJECT_DIRECTORY each fall back to git, with git's answer"


def cdf_broken_gitdir_case():
    """A `.git` file that names a folder which is not there falls back to git, which is counted and gives None."""
    return _cdf_fallback("a .git file naming a missing folder", _cdf_build()["broken"])


def cdf_no_repo_case():
    """No repository at all: the reader gives None, as git does. A control, so the fallback rows above read as a change."""
    return _cdf_no_repo("no repo at all", _cdf_build()["norepo"])


def cdf_wtc_plain_case():
    """A repository that sets extensions.worktreeConfig, and a linked worktree whose config.worktree sets neither core.bare
    nor core.worktree: the reader gives git's answer with no git read, the read an agent's call from that worktree makes."""
    return _cdf_differential("worktreeConfig set, linked worktree", _cdf_wtc_build()["wtc-linked"])


def cdf_wtc_core_case():
    """The same repository, with a linked worktree whose config.worktree sets core.worktree: the reader falls back to git,
    which is counted, and the answer is git's."""
    return _cdf_fallback("worktreeConfig set, config.worktree sets core.worktree", _cdf_wtc_build()["wtc-core"])


def _cdf_answer(row, where):
    """A row the reader may answer from the files or from git: its answer is git's common directory, and the git reads
    it makes are not counted, so a files answer and a fallback both pass."""
    with _cdf_env():
        want = _cdf_git_common(where)
        if want is None:
            return False, "%s: scope: git names no common directory for %r, so the row proves nothing" % (row, where)
        got, argvs = _cdf_read(where)
    if not _cdf_same(got, want):
        return False, "%s: the reader gave %s, git gives %s" % (row, _cdf_show(got), _cdf_show(want))
    return True, "%s: the reader gives git's common directory, with %d git read(s)" % (row, len(argvs))


def cdf_stub_git_dir_case():
    """A `.git` folder that is not a git directory, nested in an outer repository: the reader gives the outer repository's
    common directory, which is git's answer, and not the stub folder. Two stubs: one with a config only, and one with an
    empty HEAD, objects and refs, which the files must not take for a git directory."""
    notes = []
    for name in ("stub", "stub-head"):
        ok, note = _cdf_answer("a .git folder that is not a git dir, nested in an outer repo (%s)" % name, _cdf_build()[name])
        if not ok:
            return ok, note
        notes.append(note)
    return True, "; ".join(notes)


def cdf_bare_nested_case():
    """A bare repository inside an outer checkout: git's toplevel fails there, and its common directory is the bare
    repository itself. The reader gives that path or None, and never the outer checkout's .git."""
    where = _cdf_build()["bare-nested"]
    with _cdf_env():
        common = run_vcs(where, "rev-parse", "--git-common-dir")
        got, argvs = _cdf_read(where)
    if common.returncode != 0:
        return False, "scope: git names no common directory for the bare repository at %r" % where
    own = os.path.normcase(os.path.realpath(where))
    if got is None or _cdf_same(got, own):
        return True, "bare repository inside an outer checkout: the reader gives %r, with %d git read(s)" % (got, len(argvs))
    return False, ("bare repository inside an outer checkout: the reader gave %s, want the bare repository %r or None"
                   % (_cdf_show(got), own))


def cdf_sub_primary_case():
    """The reader gives git's common directory for a subfolder of a primary checkout, with no git read."""
    return _cdf_differential("primary checkout, a subfolder", _cdf_build()["sub-primary"])


def cdf_sub_linked_case():
    """The reader gives git's common directory for a subfolder of a linked worktree, with no git read."""
    return _cdf_differential("linked worktree, a subfolder", _cdf_build()["sub-linked"])


def cdf_commondir_folder_case():
    """A linked worktree whose gitdir's `commondir` is a folder: git cannot read it and fails, so the reader falls back to
    git, which is counted, and gives git's answer, and not a path from the files."""
    return _cdf_fallback("linked worktree, commondir is a folder", _cdf_build()["commondir-folder"])


def cdf_gitfile_nospace_case():
    """A linked worktree whose `.git` file reads `gitdir:<path>` with no space after the colon: git refuses it, so the reader
    falls back to git, which is counted, and gives git's answer."""
    return _cdf_fallback("linked worktree, .git reads gitdir:<path> with no space", _cdf_build()["gitfile-nospace"])


def cdf_bad_section_case():
    """A .git/config whose line 1 is a malformed section header (`[ ]`, or `[`): git refuses the repository (exit 128,
    bad config line 1), and the reader must not raise. It falls back to git, which is counted, and gives git's answer."""
    build = _cdf_build()
    for name in ("bad-section", "bad-section-open"):
        ok, note = _cdf_fallback("a .git/config whose line 1 is a malformed section header (%s)" % name, build[name],
                                 refusal="bad config line")
        if not ok:
            return ok, note
    return True, "a malformed section header on line 1 of .git/config falls back to git, for both forms, with git's answer"


def cdf_gitdir_head_gone_case():
    """A linked worktree whose admin folder has no HEAD: git refuses the worktree (exit 128), and the reader must not answer
    the primary's common directory from the files. It falls back to git, which is counted, and gives git's answer (none).
    git words the refusal by platform: "not a git repository" on Windows, and "fatal: gitfile does not point to a valid
    repository" on ubuntu. Both exit 128. Only the ubuntu text cannot be reproduced on this host, so the row takes either."""
    return _cdf_fallback("a linked worktree whose admin HEAD is missing", _cdf_build()["gone-linked"],
                         refusal=("not a git repository", "does not point to a valid repository"), rc=128)


def cdf_header_key_case():
    """A config that sets core.bare on its [core] header line (`[core] bare = true`): git reads that key, so
    `rev-parse --show-toplevel` refuses the worktree (exit 128). The reader reads no key on a header line, so it must
    fall back to git."""
    where = _cdf_build()["header-key"]
    with _cdf_env():
        bare = run_vcs(where, "config", "--get", "core.bare")
    if bare.stdout.strip() != "true":
        return False, "scope: git reads core.bare as %r in %r, not true, so the row proves nothing" % (bare.stdout.strip(), where)
    return _cdf_fallback("a config key on the [core] header line", where, refusal="must be run in a work tree")


def cdf_family_fixtureless_case():
    """Every log check and case of this family is fixtureless, so a family run builds no fixture folder. A selected log check
    that is not in FIXTURELESS_CHECKS makes the runner build every lazy fixture (materialize_all): 765 folders and over
    12 minutes on this host, for the one SKIP row that the sections loader had tagged with this family."""
    rows = [label for label, _check in LOG_CHECKS if LOG_FAMILY.get(label) == CDF_FAMILY]
    if not rows:
        return False, "scope: no log check is in the %s family, so the row proves nothing" % CDF_FAMILY
    lazy = [label for label, check in LOG_CHECKS if LOG_FAMILY.get(label) == CDF_FAMILY and check not in FIXTURELESS_CHECKS]
    if lazy:
        return False, ("a family run builds every fixture: %r is a row of the %s family and is not fixtureless "
                       "(%d such row(s))" % (lazy[0], CDF_FAMILY, len(lazy)))
    lazy_cases = [case["name"] for case in CASES if case["family"] == CDF_FAMILY]
    if lazy_cases:
        return False, "a family run builds fixtures: case %r is in the %s family" % (lazy_cases[0], CDF_FAMILY)
    return True, "all %d log checks of the %s family are fixtureless, and it has no case" % (len(rows), CDF_FAMILY)


# LOG_CHECKS_EXTRA was joined in section 40805, so a row registers into LOG_CHECKS with its family, as the later sections
# do. Each row is FIXTURELESS: it builds its own folders and reads no lazy fixture.
CDF_LOG_CHECKS = (
    ("common-dir-by-file: primary checkout, the reader gives git's common directory with no git read", cdf_primary_case),
    ("common-dir-by-file: linked worktree, the reader gives git's common directory with no git read", cdf_linked_case),
    ("common-dir-by-file: relative gitdir, the reader gives git's common directory with no git read",
     cdf_relative_gitdir_case),
    ("common-dir-by-file: drive-form gitdir, the reader gives git's common directory with no git read",
     cdf_drive_gitdir_case),
    ("common-dir-by-file: missing commondir, the reader gives git's common directory with no git read",
     cdf_missing_commondir_case),
    ("common-dir-by-file: bare repo falls back to git, the git read is counted and the answer is git's", cdf_bare_case),
    ("common-dir-by-file: core.worktree set falls back to git, the git read is counted and the answer is git's",
     cdf_core_worktree_case),
    ("common-dir-by-file: a git location variable set (GIT_DIR, GIT_CEILING_DIRECTORIES, GIT_OBJECT_DIRECTORY) falls back to "
     "git, the git read is counted and the answer is git's", cdf_git_dir_env_case),
    ("common-dir-by-file: a .git file naming a missing folder falls back to git, the git read is counted",
     cdf_broken_gitdir_case),
    ("common-dir-by-file: no repo at all, the reader gives None as git does", cdf_no_repo_case),
    ("common-dir-by-file: worktreeConfig set, a linked worktree whose config.worktree sets no core.bare or core.worktree, "
     "the reader gives git's answer with no git read", cdf_wtc_plain_case),
    ("common-dir-by-file: worktreeConfig set, a linked worktree whose config.worktree sets core.worktree falls back to git, "
     "the git read is counted and the answer is git's", cdf_wtc_core_case),
    ("common-dir-by-file: a .git folder that is not a git dir, nested in an outer repo, the reader gives git's common directory",
     cdf_stub_git_dir_case),
    ("common-dir-by-file: bare repo inside an outer checkout, the reader gives the bare repo or None, never the outer .git",
     cdf_bare_nested_case),
    ("common-dir-by-file: primary checkout subfolder, the reader gives git's common directory with no git read",
     cdf_sub_primary_case),
    ("common-dir-by-file: linked worktree subfolder, the reader gives git's common directory with no git read",
     cdf_sub_linked_case),
    ("common-dir-by-file: linked worktree whose commondir is a folder falls back to git, the git read is counted",
     cdf_commondir_folder_case),
    ("common-dir-by-file: linked worktree whose .git reads gitdir: with no space falls back to git, the git read is counted",
     cdf_gitfile_nospace_case),
    ("common-dir-by-file: a .git/config line 1 that is a malformed section header falls back to git, which refuses it, "
     "and the reader does not raise", cdf_bad_section_case),
    ("common-dir-by-file: a linked worktree whose admin HEAD is missing falls back to git, which refuses it, "
     "and the answer is git's", cdf_gitdir_head_gone_case),
    ("common-dir-by-file: a config key on the [core] header line falls back to git, which refuses it, "
     "and the answer is git's", cdf_header_key_case),
    ("common-dir-by-file: every row of this family is fixtureless, so a family run builds no fixture folder",
     cdf_family_fixtureless_case),
)
LOG_CHECKS = LOG_CHECKS + CDF_LOG_CHECKS
for _cdf_label, _cdf_check in CDF_LOG_CHECKS:
    LOG_FAMILY[_cdf_label] = CDF_FAMILY
    FIXTURELESS_CHECKS.add(_cdf_check)
