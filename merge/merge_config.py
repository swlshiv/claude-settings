"""The config family of the merge tool (decision merge-split-by-family): the repo's merge config, the check of a head's stamp and the workflow job caps.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _cf.name`.
Each name that merge.py binds is read here as `_m.<name>` and never imported. `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._cf.<name>; merge.py's own callers read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

MERGE_DEFAULTS = {"method": "merge", "deadlineMinutes": 45, "requiredChecks": "protection", "afterMerge": []}
# "readyDiffChecks" is the key `readyDiffSkip` replaced: accepted and ignored so a stamp that still holds it (main's, and every lane branched before) parses; a later PR drops it (docs/todo.md).
MERGE_FIELDS = set(MERGE_DEFAULTS) | {"deleteBranch", "ignoreChecks", "keepBranches", "lintJobs", "readyDiffSkip", "readyDiffChecks", "readyChecks", "lintSuites", "standingGrant"}

def workflow_dir(start):
    """The `.github/workflows` of the checkout that holds `start` (the working directory when None): the nearest one up the tree, so a run from a subfolder reads the repo root's.
    The search stops at the checkout's root (the first folder holding .git), so a nested checkout never reads its parent's caps."""
    d = _m.pathlib.Path(start or ".").resolve()
    for p in (d, *d.parents):
        if (q := p / ".github" / "workflows").is_dir():
            return q
        if (p / ".git").exists():
            return None
    return None

def workflow_name(filename, text):
    """-> (run name, jobs) of a workflow file: its top-level `name:` (else its path), and the set of its job ids and job names. A line scan like job_caps:
    a job is a two-space key under `jobs:`, its name a four-space `name:`. A scan that finds no job (a 4-space indent, a flow-style `jobs:`) gives an empty set."""
    name, in_jobs, jobs = None, False, set()
    for line in text.splitlines():
        if _m.re.match(r"[^\s#]", line):
            in_jobs = line.startswith("jobs:")
            if m := _m.re.match(r"name:\s*(.+?)\s*(?:#.*)?$", line):
                name = m.group(1).strip("'\"")
        elif in_jobs and (m := _m.re.match(r"^ {2}([\w-]+):\s*(?:#.*)?$", line)):
            jobs.add(m.group(1))
        elif in_jobs and (m := _m.re.match(r"^ {4}name:\s*(.+?)\s*(?:#.*)?$", line)):
            jobs.add(m.group(1).strip("'\""))
    return name or f".github/workflows/{filename}", jobs

def ignore_clashes(cwd, ignore):
    """-> {name: [workflow files]} for each name of `ignore` ({name: reason}) that more than one workflow file of the checkout takes as its run name (workflow_name).
    Every reader leaves a run out by its name, so a second workflow with an ignored name would have its failed runs read green. lint/check_stable_readers.py refuses a tree with one."""
    flow = _m.workflow_dir(cwd)
    claims = {}
    for p in sorted(flow.glob("*.y*ml")) if flow else ():
        run_name, _jobs = workflow_name(p.name, p.read_text(encoding="utf-8"))
        claims.setdefault(run_name, []).append(p.name)
    return {name: files for name, files in sorted(claims.items()) if name in ignore and len(files) > 1}

class JobCaps(dict):
    """{job id or job name: timeout-minutes}, read by `get`. A job named with an expression (a matrix job's `run (${{ matrix.os }})`) is keyed by that
    text, and its check runs are named by the expanded text (`run (windows-latest)`), so `get` also matches a name against each such key, the
    expression standing for any text. The matrix values are not in the file (`fromJSON` of a step's output), so a key cannot be expanded.
    Both readers of a cap, Host.buckets and clear_rule.job_buckets, look it up with `get`."""
    def get(self, name, default=None):
        if name in self:
            return self[name]
        hits = [cap for key, cap in self.items() if "${{" in key and (m := expression_name(key)) and m.fullmatch(name)]
        return max(hits) if hits else default

def expression_name(key):
    """-> the pattern a job name written with expressions matches once expanded, or None when it has no text beside the expressions (such a key would match every name)."""
    parts = _m.re.split(r"\$\{\{.*?\}\}", key)
    return _m.re.compile(".+".join(_m.re.escape(p) for p in parts)) if any(parts) else None

def job_caps(texts):
    """-> JobCaps ({job id or job name: timeout-minutes}) from workflow file texts. A line scan, since the repo has no YAML reader:
    only a job's own keys count, at four spaces under a two-space job id under `jobs:`. A step's cap, a comment, a block scalar
    and a quoted string are deeper or start with another character. A quoted number counts. An expression (`${{ ... }}`) in timeout-minutes is unknown: the job has no cap."""
    caps = JobCaps()
    for text in texts:
        in_jobs, job, jobs = False, None, []
        for line in text.splitlines():
            if _m.re.match(r"[^\s#]", line):
                in_jobs, job = line.startswith("jobs:"), None
            elif in_jobs and (m := _m.re.match(r"^ {2}([\w-]+):\s*(?:#.*)?$", line)):
                job = {"ids": [m.group(1)], "cap": None}
                jobs.append(job)
            elif job and (m := _m.re.match(r"^ {4}name:\s*(.+?)\s*$", line)):
                job["ids"].append(m.group(1).strip("'\""))
            elif job and (m := _m.re.match(r"^ {4}timeout-minutes:\s*['\"]?(\d+)['\"]?\s*(?:#.*)?$", line)):
                job["cap"] = int(m.group(1))
        for i, cap in ((i, j["cap"]) for j in jobs if j["cap"] for i in j["ids"]):
            caps[i] = max(cap, dict.get(caps, i, 0))  # one id in two files: the larger cap, so neither the floor nor the warning runs short; dict.get, since JobCaps.get also matches a pattern and would read another job's cap
    return caps

def base_workflows(root, ref):
    """The workflow files on `ref`, read with git (the base branch, never the local tree)."""
    c, listed = _m.git(root, "ls-tree", "-r", "--name-only", ref, "--", ".github/workflows")
    if c:
        raise _m.Stop(f"cannot read {ref} to look for .github/workflows: {listed}")
    return [f for f in listed.splitlines() if f.endswith((".yml", ".yaml"))]

def base_job_caps(root, ref):
    """job_caps of the workflow files on `ref`, read with git (the base branch, never the local tree)."""
    texts = []
    for f in base_workflows(root, ref):
        c, text = _m.git(root, "show", f"{ref}:{f}")
        if c:
            raise _m.Stop(f"cannot read {f} on {ref}: {text} {_m.WORKFLOW_READ_CITE}")
        texts.append(text)
    return _m.job_caps(texts)

GIT_FOLDERS = ("/usr/bin", "/usr/local/bin", "/opt/homebrew/bin", r"C:\Program Files\Git\cmd")  # where a git install puts it, for a PATH that lacks it

def stamp_git(root, *a):
    """One git call for the head-stamp read (head_none_stamp). The guard runs this read under the PATH the hook gets, and a CI toolcache or a hook PATH can hold no git, so
    a git missing from PATH is looked for in GIT_FOLDERS before the read gives up. -> (code, output), as `git` does; a git found nowhere raises OSError."""
    program = _m.resolve_program("git")
    if program == "git":  # resolve_program names the bare word when PATH holds no git
        program = next((f for d in GIT_FOLDERS if (f := _m.shutil.which("git", path=d))), "git")
    import git_reads  # hooks/git_reads.py, on sys.path from the top of merge.py
    return git_reads.retry_lock_loss(a, lambda: _m.sh([program, "-C", root, *a]), root)

def head_none_stamp(root, head, path, branch=None, base="main"):
    """-> the stamp object at commit `head` when that stamp sets merge.requiredChecks "none" and the PR changes requiredChecks against its merge-base with origin/`base` (the local `base` when that ref is missing), else None.
    A setup PR's own stamp is the source of requiredChecks that main reads (decision private-repos-no-ci), and a "none" the PR left as the base had it is not a
    change, so main's stamp decides. A stamp missing at the merge-base reads as the default, "protection". Any other head stamp, a missing file, a commit this checkout lacks (`branch`,
    when given, is fetched once for it), an unreadable file, and a merge-base or a base stamp that cannot be read read as None: the base's stamp decides then.
    Cost: one `git cat-file`, one `git show`, one or two `git merge-base`, one more `git show`, and one fetch when the head is not local (two on a ref-lock loss)."""
    if not head:
        return None
    try:
        if branch and stamp_git(root, "cat-file", "-e", f"{head}^{{commit}}")[0]:
            stamp_git(root, "fetch", "-q", "origin", f"+refs/heads/{branch}:refs/remotes/origin/{branch}")  # a failed fetch leaves the commit missing, which reads as no setup stamp
        c, text = stamp_git(root, "show", f"{head}:{path}")
        cfg = None if c else _m.json.loads(text)
        m = cfg.get("merge") if isinstance(cfg, dict) else None
        if not (isinstance(m, dict) and m.get("requiredChecks") == "none"):
            return None
        c, mb = stamp_git(root, "merge-base", head, f"origin/{base}")
        if c:  # a checkout with no origin/<base> ref (the guard's own may be one): the local branch of that name
            c, mb = stamp_git(root, "merge-base", head, base)
        if c:
            return None
        c, text = stamp_git(root, "show", f"{mb.strip()}:{path}")
        if c:  # no stamp at the merge-base: its requiredChecks is the default, so the PR changes it
            return cfg
        was = _m.json.loads(text)
        was_m = was.get("merge", {}) if isinstance(was, dict) else None
        if not isinstance(was_m, dict):
            return None
        return None if was_m.get("requiredChecks", "protection") == "none" else cfg
    except (OSError, ValueError):  # no git to run, or a stamp that is not JSON
        return None

def load_config(root, base, path, cite="", head=None, branch=None):
    """The repo's config, read from the base branch on origin: never the local checkout, never the PR tree.
    No file: all defaults. A file with fields left out: defaults for those fields. A broken file stops.
    `cite` ends each stop's text: the caller's own decision cite, which `main` leaves out.
    `head`: the PR's head sha, and `branch` its branch (to fetch the head from). When the stamp at that commit sets requiredChecks "none" and the PR changes that field against its merge-base
    (head_none_stamp), the head's stamp is read and checked in full, and gives requiredChecks and nothing else: every other field is the base's, so a setup PR that turns
    CI off merges under the setup it makes, and a PR never loosens its own gate (decision private-repos-no-ci)."""
    c, out = _m.git(root, "fetch", "-q", "origin", f"+refs/heads/{base}:refs/remotes/origin/{base}")
    if c:
        raise _m.Stop(f"git fetch origin {base} failed: {out}{_m.unjudged_config(head, base, path) if head else ''}{cite}")
    setup = head_none_stamp(root, head, path, branch, base)
    if setup is not None:
        parse_config(root, setup, head, f"the head {head[:9]}", path, cite + " " + _m.HEAD_STAMP_CITE, fill=False)  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
    cfg = base_config(root, base, path, cite)
    if setup is not None:
        cfg["merge"]["requiredChecks"] = "none"
    return cfg

def base_config(root, base, path, cite):
    """The stamp on origin/`base`, checked and filled with defaults (load_config's body when no head stamp counts)."""
    ref = f"origin/{base}"
    c, listed = _m.git(root, "ls-tree", "--name-only", ref, "--", path)
    if c:  # an unreadable base is not an absent file
        raise _m.Stop(f"cannot read {ref} to look for {path}: {listed}{cite}")
    if not listed:
        branch = _m.host_default_branch(root)
        _m.say(f"merge: {path} not found on {ref}. Using the defaults: merge method merge, 45 minute deadline, required checks from branch protection, default branch {branch}.")
        return {"defaultBranch": branch, "merge": dict(MERGE_DEFAULTS)}
    try:
        c, text = _m.git(root, "show", f"{ref}:{path}")
        if c:
            raise ValueError(text)
        cfg = _m.json.loads(text)
        if not isinstance(cfg, dict) or not isinstance(cfg.get("merge", {}), dict):
            raise ValueError("not an object")
    except ValueError as e:
        raise _m.Stop(f"cannot read the config {path} on {ref}: {e}{cite}")
    return parse_config(root, cfg, ref, ref, path, cite)

def parse_config(root, cfg, ref, where, path, cite, fill=True, caps=True):
    """Check the stamp object `cfg` and fill its defaults: the one home of that check, for the base's stamp and a setup head's. `ref` is the commit the workflow
    caps are read at; `where` names it in each stop. `fill=False` only checks, for a head stamp that gives requiredChecks and nothing else.
    `caps=False` skips the workflow-cap read (the deadline floor): bin/cheap-lints --diff checks the shape in a checkout that may hold no commit."""
    m = cfg.setdefault("merge", {})
    unknown = sorted(set(m) - MERGE_FIELDS)
    if unknown:
        raise _m.ConfigValueStop(f"{path} on {where} has an unknown field in the merge block: {', '.join(unknown)}{cite}", "newer")
    if not isinstance(m.get("ignoreChecks", []), list):
        raise _m.ConfigValueStop(f"{path} on {where}: merge.ignoreChecks must be a list, not {m['ignoreChecks']!r}.{cite}")
    dm = m.get("deadlineMinutes", MERGE_DEFAULTS["deadlineMinutes"])
    if not isinstance(dm, int) or isinstance(dm, bool) or not 1 <= dm <= 360:  # 360: GitHub's longest job run
        raise _m.ConfigValueStop(f"{path} on {where}: merge.deadlineMinutes must be a whole number from 1 to 360, not {dm!r}.{cite}")
    job_timeouts = base_job_caps(root, ref) if caps else {}
    floor = min(max(job_timeouts.values(), default=0) + 5, 360)  # clamped: 360 is the most a deadline may be
    if job_timeouts and dm < floor:  # the wait must outlast the slowest job's cap, or a job still within its cap reads as a deadline miss
        # Wait the floor, never stop: a stop here would block the very PR that raises the deadline.
        m["deadlineMinutes"] = floor
        _m.say(f"merge: the largest job timeout-minutes in .github/workflows is {max(job_timeouts.values())}, so the wait is {floor} minutes, not {dm}. "
            f"raise merge.deadlineMinutes in {path} to at least {floor}")
    ne = lambda v: isinstance(v, str) and v.strip()
    # A branch name as `git ls-remote` lists it: no ref path, no glob, and one that `git check-ref-format --branch` takes as is
    # (it turns @{-1} into another name). The regex holds what a git build may take, such as the backslash.
    plain_name = lambda v: (ne(v) and not _m.re.search(r"[\s*?\[:~^\\]|\.\.|^-", v) and not v.startswith(("refs/", "origin/"))
                            and _m.git(root, "check-ref-format", "--branch", v) == (0, v))
    rc, am = m.get("requiredChecks", "protection"), m.get("afterMerge", [])
    for ok, k in ((m.get("method", "merge") in ("merge", "squash", "rebase"), "method"),
                  (isinstance(m.get("deleteBranch", True), bool), "deleteBranch"),
                  (isinstance(m.get("standingGrant", True), bool), "standingGrant"),
                  (isinstance(am, list) and all(map(ne, am)), "afterMerge"),
                  ("readyChecks" not in m or isinstance(m["readyChecks"], list) and m["readyChecks"] and all(map(ne, m["readyChecks"])), "readyChecks"),
                  ("readyDiffSkip" not in m or isinstance(m["readyDiffSkip"], dict) and m["readyDiffSkip"] and all(map(ne, m["readyDiffSkip"].values()))
                   and all(c in (m["readyChecks"] if isinstance(m.get("readyChecks"), list) else []) for c in m["readyDiffSkip"]), "readyDiffSkip"),  # {row: reason}: the readyChecks rows `bin/cheap-lints --diff` leaves out, each as readyChecks declares it, with the reason it cannot run on a lane's tree
                  ("lintJobs" not in m or isinstance(m["lintJobs"], list) and _m.LINT_JOB in m["lintJobs"] and all(map(ne, m["lintJobs"])), "lintJobs"),  # job names of the lint family bin/ci-job plans under `ci-job <a listed name> --lint`; a list without LINT_JOB (the job lane lint runs) is refused, and so is an empty one
                  ("lintSuites" not in m or isinstance(m["lintSuites"], list) and all(map(ne, m["lintSuites"])), "lintSuites"),  # a list of step names, in readyChecks' form; empty is allowed: it lists nothing
                  (isinstance(m.get("keepBranches", []), list) and all(map(plain_name, m.get("keepBranches", []))), "keepBranches"),
                  (rc == "protection" or rc in _m.PINNED_STRINGS or isinstance(rc, list) and rc and all(map(ne, rc)), "requiredChecks")):
        if not ok:
            raise _m.ConfigValueStop(f"{path} on {where}: merge.{k} is not valid: {m[k]!r}.{cite}", {"requiredChecks": "newer", "method": "either"}.get(k, "wrong"))
    if "defaultBranch" in cfg and not ne(cfg["defaultBranch"]):
        raise _m.ConfigValueStop(f"{path} on {where}: defaultBranch must be a non-empty string, not {cfg['defaultBranch']!r}.{cite}")
    _m.ignore_checks(cfg)  # refuse a bad entry before the defaults notice, so the refusal is the only line
    if not fill:
        return cfg
    filled = [k for k in MERGE_DEFAULTS if k not in m]
    for k in filled:
        m[k] = MERGE_DEFAULTS[k]
    if not cfg.get("defaultBranch"):
        cfg["defaultBranch"] = _m.host_default_branch(root)
        filled.insert(0, "defaultBranch")
    if filled:
        _m.say(f"merge: {path} on {where} leaves out {', '.join(filled)}. Using the defaults for those.")
    return cfg

def head_config_refusal(root, head, base, path=_m.DEFAULT_CONFIG):
    """-> the one refusal line for a PR head whose `path` this running tool's parse_config refuses, else None. Only a PR whose diff against origin/`base` touches `path` is
    judged, so a head that inherits a stamp from an older main is left alone. A file the PR deletes reads as None: the base's stamp decides then (the same reading head_none_stamp takes).
    A read that could not run (the diff, the file, the workflow caps at the head) raises UnknownStop: the config is unknown, never clear (rule verification-report-unknown-reads).
    The remedy follows the cause (ConfigValueStop.cause): the stable clause only for a value a newer tool may take; a wrong type has none.
    The check protects only a run of the older tool (the launcher's `stable`); a run from the PR's own tree passes by construction.
    Cost: one `git diff --name-status`, and for a touched file one `git show` and one parse_config (the workflow-cap read at the head, git only)."""
    where = f"{path} on the head {head[:9]}"

    def unknown(why):
        return _m.UnknownStop(f"{where} could not be read ({' '.join(why.split())[:200]}), so what the merge tool at stable makes of it is unknown, not clear. "
                           f"Fetch origin/{base} and run again. Nothing was claimed or pushed. {_m.UNKNOWN_CITE}")

    def read(*args):  # a read that timed out is as unknown as one that failed
        try:
            return _m.git(root, *args)
        except _m.subprocess.TimeoutExpired as e:
            raise unknown(f"timed out after {e.timeout} s")

    c, changed = read("diff", "--name-status", "--no-renames", f"origin/{base}...{head}", "--", path)
    if c:
        raise unknown(changed)
    if not changed.strip() or changed.split()[0] == "D":
        return None
    c, text = read("show", f"{head}:{path}")
    if c:
        raise unknown(text)
    try:
        cfg = _m.json.loads(text)
    except ValueError as e:
        return f"{where} is not valid JSON ({e}). Every merge in the repo reads this file from the default branch, so fix it before the PR goes on."
    if not isinstance(cfg, dict):
        return f"{where} is not an object: the whole file must be one JSON object. Every merge in the repo reads this file from the default branch, so fix it before the PR goes on."
    if not isinstance(cfg.get("merge", {}), dict):
        return f"{where} is not an object in its merge block: merge must be a JSON object. Every merge in the repo reads this file from the default branch, so fix it before the PR goes on."
    try:
        with _m.contextlib.redirect_stdout(_m.io.StringIO()):  # parse_config says its defaults and floors; only its refusal is read here
            parse_config(root, cfg, head, f"the head {head[:9]}", path, " " + _m.HEAD_VALUE_CITE, fill=False)
    except _m.ConfigValueStop as e:
        reason = str(e).removesuffix(" " + _m.HEAD_VALUE_CITE)  # a newer tool may take the value, so those causes carry the second-pull-request cite instead
        cite = " " + _m.HEAD_CONFIG_CITE
        land = f"land the tool change first, wait until stable holds it, then change {path} in a second PR"
        if e.cause == "newer":
            return f"{reason}{cite} The merge tool at stable does not know this value or key yet, so every merge in the repo would be refused once this lands. {land[0].upper() + land[1:]}."
        if e.cause == "either":
            return (f"{reason}{cite} Either the merge tool at stable does not know this value yet, so every merge in the repo would be refused once this lands: then {land}. "
                    f"Or the value is a typo: then fix it in {path} and push.")
        return f"{e} No version of the merge tool takes this value, so fix it in {path} and push."
    except _m.Stop as e:  # not a verdict on the value: parse_config could not read the workflows at the head
        raise unknown(str(e))
    except _m.subprocess.TimeoutExpired as e:  # the same workflow read, timed out
        raise unknown(f"timed out after {e.timeout} s")
    return None
