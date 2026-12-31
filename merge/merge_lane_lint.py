"""The lane lint family of the merge tool (decision merge-split-by-family): `lane_lint`, the quick check a lane passes before its head goes on to merge, and the code only it calls.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _ll.name`.
Each name that merge.py binds is read here as `_m.<name>` when the code runs, never bound at the top: `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

def lane_head_and_base(root, target, base):
    """-> (head sha, base branch) of a --lane-lint ref target: the commit or ref `target`, linted against `base` (default main).
    The base is fetched, and the target too when this clone lacks it."""
    base = base or "main"
    c, out = _m.git(root, "fetch", "-q", "origin", f"+refs/heads/{base}:refs/remotes/origin/{base}")
    if c:
        raise _m.Stop(f"git fetch origin {base} failed: {out} {_m.LANE_LINT_CITE}")
    if not _m.re.fullmatch(r"[0-9a-fA-F]{7,64}", target):  # a bare branch name means the pushed branch, never a local one that may differ
        _m.git(root, "fetch", "-q", "origin", f"+refs/heads/{target}:refs/remotes/origin/{target}")  # a name that is no branch on origin fails here, and is judged below
        c, pushed = _m.git(root, "rev-parse", "--verify", "-q", f"refs/remotes/origin/{target}^{{commit}}")
        local = _m.git(root, "rev-parse", "--verify", "-q", f"refs/heads/{target}^{{commit}}")
        if not local[0] and c:
            raise _m.Stop(f"{target} exists only as a local branch, and only a pushed head can merge or join a batch. Push {target}, or pass its sha. {_m.LANE_LINT_CITE}")
        if not local[0] and local[1] != pushed:
            raise _m.Stop(f"local {target} is {local[1][:9]} but origin/{target} is {pushed[:9]}, so the lint cannot say which head would merge. "
                       f"Push {target}, or pass the sha to lint (or origin/{target}). {_m.LANE_LINT_CITE}")
        if not c:
            return pushed, base
    want = f"{target}^{{commit}}"
    c, head = _m.git(root, "rev-parse", "--verify", "-q", want)
    if c:
        _m.git(root, "fetch", "-q", "origin", "+refs/heads/*:refs/remotes/origin/*")
        c, head = _m.git(root, "rev-parse", "--verify", "-q", want)
    if c:
        raise _m.Stop(f"cannot find {target} as a commit or ref in this clone or on origin {_m.LANE_LINT_CITE}")
    return head, base

def no_github_env():
    """The environment of a lint run: this one without the GITHUB_ variables, as the merge's own lint run reads it."""
    return {k: v for k, v in _m.os.environ.items() if not k.startswith("GITHUB_")}

def refuse_unstacked_head(root, head, base):
    """A stacked PR (base other than main) whose head lacks its base's current head FAILs the lint before the long ci-job run. The caller
    has fetched origin/<base> (open_worktree). In a shallow clone that cut the answer, the check fetches the full history once and asks
    again. A read that still cannot say is a Stop, never a pass. A PR on main is not read here: lane_lint measures every head against its base's tip with merge_reason, a stacked PR's head too."""
    if base == "main":
        return
    c, tip = _m.git(root, "rev-parse", "--verify", "-q", f"refs/remotes/origin/{base}^{{commit}}")
    held = None if c else _m.head_holds(root, tip, head)
    if held is None:
        raise _m.Stop(f"the stack check of {head[:9]} against {base} is unknown: git could not say whether the head holds origin/{base}. Run again. {_m.LANE_LINT_CITE}")
    if not held:
        raise _m.Stop(f"the lint of {head[:9]} FAILs: the head lacks {base}'s current head {tip[:9]}. "
                   f"Merge {base} into the lane with an ordinary merge commit, push, and run `merge --lane-lint` again. {_m.LANE_LINT_CITE}")

def carried_count(raw):
    """How many of ci-job's stdout lines `raw` are a step whose saved pass carried (CARRIED_STATE)."""
    return sum(1 for l in raw if l.startswith(_m.CARRIED_STATE))

HEAD_COPY_JOB = _m.LINT_JOB + " (head copy of bin/ci-job)"  # the saved-PASS label of the head's own ci-job: the tool copy's saved PASS (LINT_JOB) never stands for it
CI_JOB_REL = "bin/ci-job"
LANE_MERGE_TOOL_FILES = (CI_JOB_REL, "merge/merge.py")  # the files that make a base the repo that carries the tool (LANE_MERGE_REPO); a ref or commit target reads no repo name

def ci_job_import_names(text, origin):
    """The top-level module names the bin/ci-job source `text` imports, read with ast. `origin` names the file in an error. Raises OSError when it cannot be parsed."""
    try:
        tree = _m.ast.parse(text)
    except (SyntaxError, ValueError) as e:
        raise OSError(f"{origin} cannot be parsed: {e}")
    names = set()
    for node in _m.ast.walk(tree):
        if isinstance(node, _m.ast.Import):
            names.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, _m.ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split(".")[0])
    return names

def ci_job_import_paths(root, base):
    """The paths of what bin/ci-job imports directly, read at run time with ast, so a new import needs no edit here: `<folder>/<module>.py` for a module and
    `<folder>/<package>/` for a package, in each folder of TOOL_TREE_FOLDERS. A name found in none (the standard library) adds nothing. Two lists join. The base's
    copy (`origin/<base>:bin/ci-job`, its modules found in `origin/<base>`) comes first: the lane under lint may edit the tool checkout's list, never the base's.
    The tool's own copy (its modules found in the tool's tree) joins it, because it is the copy the lint runs. The head's list needs no read: a head copy that
    differs from the base's already touches bin/ci-job. Raises OSError when either file cannot be read or parsed."""
    c, base_text = _m.git(root, "show", f"origin/{base}:{CI_JOB_REL}")
    if c:
        raise OSError(f"origin/{base}:{CI_JOB_REL} cannot be read: {base_text}")
    base_names = ci_job_import_names(base_text, f"origin/{base}:{CI_JOB_REL}")
    tool_path = _m.os.path.join(TOOL_ROOT, *CI_JOB_REL.split("/"))
    with open(tool_path, encoding="utf-8") as f:
        tool_names = ci_job_import_names(f.read(), tool_path)
    found = []
    for name in sorted(base_names):
        for folder in TOOL_TREE_FOLDERS:
            if _m.git(root, "cat-file", "-t", f"origin/{base}:{folder}/{name}.py") == (0, "blob"):
                found.append(f"{folder}/{name}.py")
            elif _m.git(root, "cat-file", "-t", f"origin/{base}:{folder}/{name}") == (0, "tree"):
                found.append(f"{folder}/{name}/")
    for name in sorted(tool_names):
        for folder in TOOL_TREE_FOLDERS:
            if _m.os.path.isfile(_m.os.path.join(TOOL_ROOT, folder, name + ".py")):
                found.append(f"{folder}/{name}.py")
            elif _m.os.path.isdir(_m.os.path.join(TOOL_ROOT, folder, name)):
                found.append(f"{folder}/{name}/")
    return found

def lane_changes_the_tool(root, base, head):
    """True when the lane-merge repo's lane changes bin/ci-job or a file the base's bin/ci-job imports directly (ci_job_import_paths): `origin/<base>...head` lists it. A base that
    lacks a file of LANE_MERGE_TOOL_FILES is not the repo that carries the tool, so the answer is False and no diff is read. A diff or an import list that cannot
    be read is an UnknownStop, never a guess."""
    for rel in LANE_MERGE_TOOL_FILES:
        if _m.git(root, "cat-file", "-e", f"origin/{base}:{rel}")[0]:
            return False
    try:
        watched = [CI_JOB_REL, *ci_job_import_paths(root, base)]
    except OSError as e:
        raise _m.UnknownStop(f"the lint of {head[:9]} against {base} is unknown, not a pass: the files bin/ci-job imports cannot be read: {e} {_m.LANE_LINT_CITE}")
    c, changed = _m.git(root, "diff", "--no-renames", "--name-only", f"origin/{base}...{head}")
    if c:
        raise _m.UnknownStop(f"the lint of {head[:9]} against {base} is unknown, not a pass: cannot list the files the head changes against {base}: {changed} {_m.LANE_LINT_CITE}")
    return any(f == w or (w.endswith("/") and f.startswith(w)) for f in changed.splitlines() for w in watched)

SAVED_PASS_FOLDER = "lane-lint-pass"  # under the clone's git dir: one small file for each job that passed
SAVED_PASS_MAX_BYTES = 65536  # time-pinned-ok: a byte cap on a saved record, no time; its notes hold one `not run:` line per unrun step
SAVED_PASS_KEEP = 3  # the most saved results kept after a save: the new one and the newest others; older ones are deleted
SAVED_PART_STALE_SECONDS = 3600  # a .part file this old is the leftover of a killed save; a younger one may be a live save's
TOOL_ROOT = _m.os.path.dirname(_m.os.path.dirname(_m.os.path.abspath(__file__)))  # the tool's own tree: this file, like merge/merge.py, sits two levels under it

TOOL_TREE_FOLDERS = ("lint", "actions", "hooks", "bin", "merge")  # the folders of the tool's tree that the checks job reads or runs; each is hashed whole, and tool_files adds the files LINT_HAND names outside them
TOOL_TREE_SKIP_DIRS = frozenset({"__pycache__", ".git"})  # bytecode and git state are not source: a run writes them with no edit
TOOL_KEY_ENV = ("TREE_CITES",)  # env the checks job reads that changes its verdict: actions/ste-lint/run.sh runs tree mode on TREE_CITES=true

def tool_lint_files():
    """The files bin/ste-changed names in LINT_HAND, as tree-relative paths, read from the tool's own tree by pin_files.hand_files (hooks/pin_files.py),
    which reads the script as source, since it runs its own start-up on import. No import is followed: tool_files hashes lint/ and hooks/ whole, so
    every module the linter imports is in the key already. A source that parses and assigns no LINT_HAND gives an empty list, and the key then holds
    the folders alone. A file that cannot be read or parsed, or a LINT_HAND that is assigned anything but a module-level literal tuple of strings,
    raises OSError (tool_key then reads None, and no result is read or saved)."""
    path = _m.os.path.join(TOOL_ROOT, "bin", "ste-changed")
    try:
        return list(_m.pin_files.hand_files(path))
    except (SyntaxError, ValueError) as e:
        raise OSError(f"LINT_HAND of {path} cannot be read: {e}")

def tool_files():
    """Every file the checks job runs from the tool's tree, as sorted paths: each file under the lint/, actions/, hooks/, bin/ and merge/ folders (whole
    folders, not a list of the files the job names today, so a file the job starts to read later is in the key with no edit here; bytecode and .git are
    left out), and each file bin/ste-changed's LINT_HAND names outside those folders (the skills/ file that stale_cites loads by path). A folder or file
    missing from the tree adds nothing: a copy of the tool may hold fewer of them."""
    found = []
    for folder in TOOL_TREE_FOLDERS:
        for top, dirs, names in _m.os.walk(_m.os.path.join(TOOL_ROOT, folder)):
            dirs[:] = [d for d in dirs if d not in TOOL_TREE_SKIP_DIRS]
            found.extend(_m.os.path.join(top, n) for n in names if not n.endswith(".pyc"))
    for rel in tool_lint_files():
        path = _m.os.path.join(TOOL_ROOT, *rel.split("/"))
        if rel.split("/")[0] not in TOOL_TREE_FOLDERS and _m.os.path.isfile(path):
            found.append(path)
    return sorted(set(found))

def tool_env():
    """The env values the key carries, as one string. TREE_CITES is read as run.sh reads it: only "true" is on."""
    return ";".join(f"{name}={'true' if _m.os.environ.get(name) == 'true' else 'false'}" for name in TOOL_KEY_ENV)

def tool_key():
    """A hash of the bytes of tool_files(), each named by its path in the tree, and of tool_env(); None when a file cannot be read."""
    digest = _m.hashlib.sha256()
    try:
        for path in tool_files():
            with open(path, "rb") as f:
                body = f.read()
            digest.update(_m.os.path.relpath(path, TOOL_ROOT).replace(_m.os.sep, "/").encode() + b"\0" + _m.hashlib.sha256(body).digest())
    except OSError:
        return None
    digest.update(b"env\0" + tool_env().encode())
    return digest.hexdigest()

def saved_pass_path(root, head, merged, base, job, pr_body, tool, read):
    """The file that holds the saved PASS of `job` at (head, merged tree, base name, base tip, pr_body, the tool's bytes, read), or None when the clone's git dir
    cannot be read. `merged` is [the merged tree, the base tip] (merge_reason's list). `read` is the commit ci-job reads as CI_JOB_HEAD_SHA, the head. The key is the head sha, `read`, the merged tree, the base name, the base tip
    the lint merged, the job name, a hash of the PR body that ci-job reads as PR_BODY (None, a ref or commit with no body, is told from an empty body) and
    `tool`, the tool_key the caller took once before the job (so a tool-tree edit during the run never saves under the new key), so a new head, base, body or an edit to a file the lint reads names another file. The base name is in the key since ci-job runs against
    origin/<base>; the tip, since a tip that moves with no change to the merged tree is a new base. The folder sits under the clone's git dir, which outlives a lint tree and holds no state of a lane's work."""
    c, out = _m.git(root, "rev-parse", "--git-common-dir")
    if c or not out.strip() or len(merged) < 2:
        return None
    gitdir = out.strip()
    gitdir = gitdir if _m.os.path.isabs(gitdir) else _m.os.path.join(root, gitdir)
    if tool is None:
        return None
    body = "none" if pr_body is None else "body:" + _m.hashlib.sha256(pr_body.encode()).hexdigest()
    key = _m.hashlib.sha256("\0".join([head, read, merged[0], merged[1], base, job, body, tool]).encode()).hexdigest()
    return _m.os.path.join(gitdir, SAVED_PASS_FOLDER, key + ".json")

def saved_pass_read(root, head, merged, base, job, pr_body, tool, read):
    """-> {"skipped": [...], "notes": [...], "carried": the count of CI steps whose pass carried} of the saved PASS at this key, or None: no file, or one that is empty, unreadable or not a PASS record (a miss)."""
    try:
        path = saved_pass_path(root, head, merged, base, job, pr_body, tool, read)
        if path is None:
            return None
        with open(path, "rb") as f:
            data = _m.json.loads(f.read(SAVED_PASS_MAX_BYTES + 1).decode("utf-8"))
        key = {"head": head, "read": read, "tree": merged[0], "tip": merged[1], "base": base, "job": job}
        if (not isinstance(data, dict) or data.get("verdict") != "pass" or any(data.get(k) != v for k, v in key.items())
                or not all(isinstance(data.get(k), list) and all(isinstance(x, str) for x in data[k]) for k in ("skipped", "notes"))):
            return None
        return {"skipped": data["skipped"], "notes": data["notes"], "carried": data["carried"] if isinstance(data.get("carried"), int) else 0}
    except (OSError, ValueError):  # a corrupt, empty or unreadable file is a miss; UnicodeDecodeError is a ValueError
        return None

def saved_pass_prune(folder, keep_path):
    """After a save: delete the .part files older than SAVED_PART_STALE_SECONDS, and all but SAVED_PASS_KEEP of the saved results: `keep_path` (the new
    one) and the newest others by mtime. An OSError leaves the file (a failed delete costs disk, never a wrong pass)."""
    try:
        names = _m.os.listdir(folder)
    except OSError:
        return
    now = _m.time.time()
    results = []
    for name in names:
        path = _m.os.path.join(folder, name)
        try:
            mtime = _m.os.path.getmtime(path)
            if name.endswith(".part"):
                if now - mtime > SAVED_PART_STALE_SECONDS:
                    _m.os.remove(path)
            elif name.endswith(".json") and path != keep_path:
                results.append((mtime, name, path))
        except OSError:
            pass
    results.sort(reverse=True)
    for _, _, path in results[max(SAVED_PASS_KEEP - 1, 0):]:
        try:
            _m.os.remove(path)
        except OSError:
            pass

def saved_pass_write(root, head, merged, base, job, skipped, notes, pr_body, tool, read, carried=0):
    """Save the PASS of `job` after a run that passed, and only then: a fail, a timeout, an unknown and a run with no verdict never reach this call.
    The file is written whole and moved into place, so a reader never sees half of it, and its .part file is removed on any exit, a SIGTERM's SystemExit
    included. A record over SAVED_PASS_MAX_BYTES, or any write error, saves nothing: the next lint runs the job, which costs time and never a wrong pass.
    A save then prunes the folder (saved_pass_prune)."""
    part = None
    try:
        path = saved_pass_path(root, head, merged, base, job, pr_body, tool, read)
        if path is None:
            return
        body = _m.json.dumps({"verdict": "pass", "head": head, "read": read, "tree": merged[0], "tip": merged[1], "base": base, "job": job,
                           "skipped": list(skipped), "notes": list(notes), "carried": carried}).encode("utf-8")
        if len(body) >= SAVED_PASS_MAX_BYTES:
            return
        _m.os.makedirs(_m.os.path.dirname(path), exist_ok=True)
        part = f"{path}.{_m.os.getpid()}.part"
        with open(part, "wb") as f:
            f.write(body)
        _m.os.replace(part, path)
        part = None
        saved_pass_prune(_m.os.path.dirname(path), path)
    except OSError:
        pass
    finally:
        if part is not None:
            try:
                _m.os.remove(part)
            except OSError:
                pass

MUTATE_JOB, MUTATE_STEP = "checks-mutate-guard", "Guard mutation test"  # the old one-job head: its job and step, whose run: line the lint reads. A sharded head names each step MUTATE_STEP + ", shard i/M", one job each
MUTATE_TEST_FILE = _m.re.compile(r"hooks/mutate_[^/]*\.(?:py|mjs)")

def mutate_report_counts(out):
    """-> (killed, survived, unknown, unread, tally, wrong) of a mutation test run's stdout, or None when it holds no report. Two forms: the per-file
    table of hooks/mutate_shared.format_report (columns file mutants killed crashed timeout survived rate silent; unknown is crashed + timeout: a
    timed-out mutant is no kill and no survivor, so it still fails the lint), and the tally line that run_mutants prints, which the job's own command
    ends with (`K of N mutations killed (S survived, W wrong cause, X skipped, U unknown, T timeout)`; `, U unknown` and `, T timeout` print only when
    not 0, and `tally` is True). A table with four count columns does not match, so it reads as no report and fails the lint: the run's own stdout is the only input,
    and a resumed leg reuses saved per-mutant verdicts, never a saved report. The tally's counts are read by their labels, not by the whole line, so this
    parser holds no copy of the format that hooks/mutate_shared.run_mutants prints (that module's edit is refused to a builder: a debt of one
    shared home). `wrong` is the tally's wrong-cause count, 0 for a table. `unread` counts the table's `UNKNOWN (reason)` rows: a file that read no mutant."""
    rows = _m.re.findall(r"^\S+[ \t]+(\d+)[ \t]+(\d+)[ \t]+(\d+)[ \t]+(\d+)[ \t]+(\d+)[ \t]+\d+%", out, _m.re.M)  # mutants killed crashed timeout survived
    unread = len(_m.re.findall(r"^\S+[ \t]+UNKNOWN \(", out, _m.re.M))
    if rows:
        return sum(int(r[1]) for r in rows), sum(int(r[4]) for r in rows), sum(int(r[2]) + int(r[3]) for r in rows), unread, False, 0
    line = _m.re.search(r"^(\d+) of \d+ mutations killed \((.*)\)\s*$", out, _m.re.M)
    if line:
        by_label = {label: int(n) for n, label in _m.re.findall(r"(\d+) (survived|wrong cause|skipped|unknown|timeout)", line.group(2))}
        return int(line.group(1)), by_label.get("survived", 0), by_label.get("unknown", 0) + by_label.get("timeout", 0), unread, True, by_label.get("wrong cause", 0)
    return (0, 0, 0, unread, False, 0) if unread else None

MUTATE_VERDICT_DIR_ENV = "MUTATE_VERDICT_DIR"  # the env name hooks/mutate_shared.py reads for the folder a leg saves its judged mutants in

def mutate_verdict_dir():
    """The one folder every mutation leg of every lint run saves its verdicts in. It sits in the temp folder, outside the lint tree that
    drop_worktree removes when the lint ends, and its path is the same on each call, so a rerun of a leg that was cut off reads what the
    first run saved. Each saved verdict carries its own key (guarded file, suite file, tool version), so a run on another head reuses only
    what still holds. The mutation tool prunes the old files."""
    who = str(_m.os.getuid()) if hasattr(_m.os, "getuid") else "user"  # one folder per user: another user's folder is unwritable here
    return _m.os.path.join(_m.tempfile.gettempdir(), f"merge-mutate-verdicts-{who}")

def mutate_run_check(wt):
    """Run the head's mutation test in the tree `wt`: each shard job of checks.yml one after another (step "Guard mutation test, shard i/M"), or the
    old one job (step "Guard mutation test") once when the head has no shard step. -> (summary, failures): one line of wall time and counts, and the
    reasons the lint fails (empty on a pass). A shard that fails or hangs ends the run, so no later shard starts, and its failures name its job.
    No run has a time limit: the hang stop alone ends one early (decision time-limits-end-hangs-only). The command and the MUTATE_SHARD env of
    each run come from the head's checks.yml, through the step parser: no copy of either. A workflow or step that cannot be read, and a shard
    that is absent, stop the lint before the first run."""
    _m.sys.path.insert(0, _m.os.path.join(_m.os.path.dirname(_m.os.path.abspath(__file__)), "..", "lint"))
    from workflow_steps import job_block, job_ids, run_body, step_blocks, step_env, step_key  # the one home of the step parser
    try:
        with open(_m.os.path.join(wt, ".github", "workflows", "checks.yml"), encoding="utf-8") as f:
            text = f.read()
    except (OSError, UnicodeError) as e:
        raise _m.Stop(f"the head's checks.yml cannot be read ({type(e).__name__}), so its mutation test run cannot start. {_m.LANE_LINT_REMEDY}")
    shard_step = _m.re.compile(rf"{_m.re.escape(MUTATE_STEP)}, shard (\d+)/(\d+)")
    shards, counts = {}, set()  # shard number -> (job, step), and the shard counts M that the step names carry
    for job in job_ids(text.split("\njobs:", 1)[-1]):
        for st in step_blocks(job_block(text, job)):
            m = shard_step.fullmatch(step_key(st, "name") or "")
            if m:
                if int(m.group(1)) in shards:
                    raise _m.Stop(f"the head's checks.yml has shard {m.group(1)}/{m.group(2)} of the mutation test in both job {shards[int(m.group(1))][0]} and job {job}, so its mutation test run cannot start. {_m.LANE_LINT_REMEDY}")
                shards[int(m.group(1))] = (job, st)
                counts.add(int(m.group(2)))
    sharded = bool(shards)
    if sharded:
        if len(counts) != 1:
            raise _m.Stop(f"the head's checks.yml names shard counts {sorted(counts)} for the mutation test, so its mutation test run cannot start. {_m.LANE_LINT_REMEDY}")
        total = next(iter(counts))
        absent = [f"{n}/{total}" for n in range(1, total + 1) if n not in shards]
        if absent or set(shards) - set(range(1, total + 1)):
            raise _m.Stop(f"the head's checks.yml has no job with the step for shard {', '.join(absent) or 'numbers in 1 to ' + str(total)} of the mutation test (shard N of {total} absent), so its mutation test run cannot start. {_m.LANE_LINT_REMEDY}")
        steps = [(shards[n][0], shards[n][1], f"{n}/{total}") for n in range(1, total + 1)]
    else:
        steps = [(MUTATE_JOB, next((st for st in step_blocks(job_block(text, MUTATE_JOB)) if step_key(st, "name") == MUTATE_STEP), None), None)]  # shard None: its progress lines label it 1/1
    plan = []  # every run is read before the first starts, so a job whose run cannot be read stops the lint with no run made
    for job, step, shard in steps:
        body = (run_body(step) or "").strip() if step else ""
        if not body or "\n" in body:
            raise _m.Stop(f"the head's checks.yml has no one-line run: for CI step {(step_key(step, 'name') if step else MUTATE_STEP)!r} of job {job}, so its mutation test run cannot start. {_m.LANE_LINT_REMEDY}")
        env = no_github_env()
        env[MUTATE_VERDICT_DIR_ENV] = mutate_verdict_dir()
        if shard:
            if step_env(step).get("MUTATE_SHARD") != shard:
                raise _m.Stop(f"the step for shard {shard} of job {job} in the head's checks.yml does not set MUTATE_SHARD to {shard}, so its mutation test run cannot start. {_m.LANE_LINT_REMEDY}")
            env["MUTATE_SHARD"] = shard
        plan.append((job, body, env, shard or "1/1"))

    def progress(line):  # a closed stdout raises ValueError and a broken pipe raises OSError; either must not end the shard, as a lost progress line never changes a verdict
        try:
            _m.say(line)
        except (OSError, ValueError):
            pass

    def run_one(body, job, env, label):
        start = _m.time.monotonic()
        start_error = ""
        tag = f"mutation test shard {label}"
        progress(f"{tag}: start, job {job}")
        stop, interval = _m.threading.Event(), _m.MUTATE_HEARTBEAT_SECONDS
        def heartbeat():  # the runner's stdout is captured, so these lines are the only sign a long shard is alive; no mutant id, as none is read here
            while not stop.wait(interval):
                progress(f"{tag}: running, {round(_m.time.monotonic() - start)} s")
        beat = _m.threading.Thread(target=heartbeat, name="mutate-heartbeat", daemon=True)
        try:
            beat.start()
            c, out = _m.sh(_m.shlex.split(body), cwd=wt, env=env, live_stderr=True, tree=True, hang=_m._nowindow.HANG_SECONDS_DEFAULT)
        except (OSError, ValueError) as e:  # the command could not start (no such program, not executable, a bad quote): a FAIL, never a traceback or a pass
            c, out, start_error = None, "", f"{type(e).__name__}: {e}"
        finally:  # every path ends the thread, so none outlives the call or prints after the end line
            stop.set()
            if beat.is_alive():  # a thread that never started cannot be joined
                beat.join()
        if start_error:
            progress(f"{tag}: did not start")
            return "mutation test run did not start", [f"the mutation test command could not start ({start_error}), so no mutation test run was made"]
        wall = round(_m.time.monotonic() - start)
        counts = mutate_report_counts(out)
        killed, survived, unknown, unread, tally, wrong = counts or (0, 0, 0, 0, False, 0)
        progress(f"{tag}: end, {wall} s, killed {killed}, survived {survived}, unknown {unknown}")
        if c == _m._nowindow.HANG_EXIT:
            # A shard the hang stop ended judged no mutant: it proves nothing either way. It still fails the lint, but as a hang, never as a failed mutant.
            tail = out.splitlines()[-TOUCHED_TAIL_LINES:]  # the cause of a hang is the last lines printed
            return (f"mutation test run {wall} s, hung", ["\n".join([f"the mutation test run hung: no new output and no CPU, or only repeated lines, for {_m._nowindow.HANG_SECONDS_DEFAULT} s, so the hang stop ended it "
                    f"(exit {c}) after {wall} s. The stop is no mutant verdict: the run was cut off" + ("; last stdout lines:" if tail else "; it printed no stdout"), *tail])])
        failures = []
        if counts is None:
            tail = out.splitlines()[-TOUCHED_TAIL_LINES:]  # the cause is the last stdout lines (mutate_guard prints `ERROR ...`); the whole stdout would bury it
            failures.append("\n".join([f"the mutation test run exited {c} and printed no report that can be read"
                                       + ("; last stdout lines:" if tail else "; it printed no stdout"), *tail]))
        # A table is judged on its counts at any exit code. A tally is the command's own verdict, so CI is red on its nonzero exit, and run_mutants exits 1 on any survivor, wrong cause, unknown or timeout.
        if tally and c:
            failures.append(f"the mutation test run exited {c} on a tally of killed {killed}, survived {survived}, wrong cause {wrong}, unknown {unknown}, and CI fails the job on that exit")
        if survived:
            failures.append(f"{survived} mutant{'s' if survived != 1 else ''} survived")
        if wrong:
            failures.append(f"wrong cause {wrong}: the tally counts a mutant whose red lines miss its required case, and CI fails the run on any")
        if unknown:
            failures.append(f"unknown {unknown}: {unknown} mutant{'s' if unknown != 1 else ''} could not be read (crashed or timed out), and CI fails the run on any")
        if unread:
            failures.append(f"{unread} file{'s' if unread != 1 else ''} read no mutant (UNKNOWN row)")
        if failures and tally:
            failures.append("the run's own tally: " + _m.re.search(r"^\d+ of \d+ mutations killed \(.*\)\s*$", out, _m.re.M).group(0).strip())
        return f"mutation test run {wall} s, killed {killed}, survived {survived}, unknown {unknown}, {'fail' if failures else 'pass'}", failures

    summaries = []
    for job, body, env, label in plan:
        summary, failures = run_one(body, job, env, label)
        if not sharded:
            return summary, failures
        summaries.append(f"{job}: {summary}")
        if failures:  # a failed or hung shard decides the lint: no later shard starts
            return "; ".join(summaries), [f"job {job}: {f}" for f in failures]
    return "; ".join(summaries), []

TOUCHED_SELECTOR = ".github/scripts/touched-tests.py"  # the lint worktree's own selector, so the head's tests are chosen by the head's rules
TOUCHED_RUNNERS = {".py": _m.sys.executable, ".sh": "bash", ".mjs": "node", ".js": "node"}  # bash, not sh: the suites use bashisms
TOUCHED_TAIL_LINES = 15  # last output lines a failing test shows; the whole log would bury the assertion
SHARED_TOUCHED = ("actions", "touched-tests", "touched_tests.py")  # under TOOL_ROOT: the selector of a repo that has no TOUCHED_SELECTOR
PROFILE_ACTION = _m.re.compile(r"(?:\S*/)?actions/(?:touched-tests|mutation-report)(?:@\S*)?")  # each action whose `profile:` input is a REPLAY_PROFILES name
UNRUN_SHOWN = 12  # the `not run:` lines, and the unpicked test lines, a lint prints before it counts the rest
FIX_TAIL = " to merge.lintJobs"  # the end of bin/ci-job's `not run:` line that names its fix: it prints first and takes no place of the cap
OTHER_WORKFLOW_TAIL = "; --lint reads none of its steps"  # the end of bin/ci-job's line for another workflow: right after the fix lines, outside the cap too
NOT_PICKED = "not picked "  # the start of the skip line for an edited test that the profile does not run

def capped(lines, counted):
    """`lines` with each one `counted` holds moved last and cut to UNRUN_SHOWN, then the count of the rest."""
    held = [n for n in lines if counted(n)]
    more = [f"and {len(held) - UNRUN_SHOWN} more"] if len(held) > UNRUN_SHOWN else []  # cut-ok: the line counts what the cut leaves out, in the words the lane was asked for; hooks/cut_list.py would change them (debt cut-lists-lack-totals)
    return [*(n for n in lines if not counted(n)), *held[:UNRUN_SHOWN], *more]

def pass_notes(notes):
    """`notes` as a PASS prints them: each other line, each `not run:` line that names a fix, then one for another workflow, then the capped `not run:` lines."""
    fix = lambda n: n.startswith(_m.UNRUN_PREFIX) and n.endswith((FIX_TAIL, OTHER_WORKFLOW_TAIL))
    ordered = [*(n for n in notes if not n.startswith(_m.UNRUN_PREFIX)), *sorted(filter(fix, notes), key=lambda n: n.endswith(OTHER_WORKFLOW_TAIL)), *(n for n in notes if n.startswith(_m.UNRUN_PREFIX) and not fix(n))]
    return capped(ordered, lambda n: n.startswith(_m.UNRUN_PREFIX) and not fix(n))

def touched_profile(wt):
    """-> (the REPLAY_PROFILES name the workflows of `wt` give a PROFILE_ACTION step, None), or (None, why there is no one name). Every workflow is read."""
    from workflow_steps import drop_comment, job_block, job_ids, step_blocks, step_key, step_with  # lint/ is on sys.path from the top of merge.py
    folder, names = _m.os.path.join(wt, ".github", "workflows"), set()
    try:
        for file in sorted(_m.os.listdir(folder) if _m.os.path.isdir(folder) else []):
            if not file.endswith((".yml", ".yaml")):
                continue
            with open(_m.os.path.join(folder, file), encoding="utf-8") as f:
                text = f.read()
            for job in job_ids(text.split("\njobs:", 1)[-1]):
                for st in step_blocks(job_block(text, job)):
                    if PROFILE_ACTION.fullmatch(drop_comment(step_key(st, "uses") or "").strip().strip("'\"")):
                        names.add(drop_comment(step_with(st).get("profile", "")).strip().strip("'\""))
    except (OSError, UnicodeError) as e:
        return None, f"a workflow cannot be read ({type(e).__name__}: {e})"
    names.discard("")
    if len(names) != 1:
        return None, f"the workflows name {'no' if not names else 'more than one'} REPLAY_PROFILES name on a touched-tests or mutation-report step{': ' + ', '.join(sorted(names)) if names else ''}"
    return names.pop(), None

def installed_by_lint(wt, part):
    """True when the folder `part` would link its install to is already a real folder of `wt`: the lint's own install step (npm ci) made it from the same
    lockfile, and a link cannot go over it."""
    name = part.get("link", "node_modules")
    if not part.get("install") or not name:
        return False
    folder = _m.os.path.join(wt, _m.os.path.dirname(part.get("lockfile", "package-lock.json")), name)
    return _m.os.path.isdir(folder) and not _m.os.path.islink(folder)

def run_shared_touched(wt, paths):
    """run_touched_tests for a repo with no TOUCHED_SELECTOR: the edited tests among `paths`, picked, installed and run as actions/touched-tests does it,
    by the repo's own profile. -> (run count, fail texts, unknown lines, one skip line per test path among `paths` that the profile does not pick)."""
    none = f"the lint worktree has no {TOUCHED_SELECTOR}, and "
    name, why = touched_profile(wt)
    if why:
        return 0, [], [none + why], []
    ran, fails, unknowns, unpicked = 0, [], [], []  # the last `except` returns them, so a later break loses no failed test
    try:
        spec = _m.importlib.util.spec_from_file_location("shared_touched_tests", _m.os.path.join(TOOL_ROOT, *SHARED_TOUCHED))
        shared = _m.importlib.util.module_from_spec(spec)
        spec.loader.exec_module(shared)
        profile = shared.mutate_guard.REPLAY_PROFILES.get(name)
        if profile is None:
            return 0, [], [none + f"the profile {name!r} that a workflow names is no REPLAY_PROFILES entry"], []
        parts, picked = shared.picked_suites(wt, profile, {p: "M" for p in paths})
        parts = [dict(part, install=None) if installed_by_lint(wt, part) else part for part in parts]
        import guard_paths  # hooks/guard_paths.py, the one reader of what a test path is
        suites = {suite for _index, suite in picked}
        unpicked = [f"{NOT_PICKED}{p}: the profile {name!r} does not run it" for p in sorted(paths) if p not in suites and guard_paths.is_test_rel(p)]
        if not picked:
            return ran, fails, unknowns, unpicked
        with shared.installed(wt, parts, shared.real_folders()) as (folders, failed):
            if failed:
                return 0, [], [f"the install failed, so no test ran: {failed}"], unpicked
            for index, suite in picked:
                started = _m.time.monotonic()
                try:
                    code, out, stopped = shared.execute(wt, parts[index], suite, folders[index])
                except OSError as e:
                    unknowns.append(f"{suite}: it could not be started: {e}")
                    continue
                if stopped:
                    took = f"{_m.time.monotonic() - started:.1f}s"  # the line below is a stop line, so no flag lifts it
                    unknowns.append("\n".join([_m._nowindow.hang_line(suite, _m._nowindow.HANG_EXIT, _m._nowindow.hang_seconds_default(), took, "none"),
                                               *filter(_m._nowindow.is_stop_line, out.splitlines())]))
                elif code:
                    fails.append("\n".join([f"FAIL {suite} (exit {code}); last output:", *out.splitlines()[-TOUCHED_TAIL_LINES:]]))
                else:
                    ran += 1
        return ran, fails, unknowns, unpicked
    except Exception as e:  # a tool tree with no shared selector, or a profile read that failed: unknown, never a pass or a traceback
        return ran, fails, [*unknowns, none + f"the shared selector failed: {type(e).__name__}: {e}"], unpicked

def run_touched_tests(wt, base, head):
    """Run the test files the diff base...head touches, inside the lint worktree `wt`, once the lint has passed. A test the selector keeps out (HEAVY, NEEDS_SETUP) or a .ps1 with no pwsh on the PATH is
    skipped with its reason, never run and never a pass. Each test runs through the tool's own bin/verdict with the hang stop's default (a test with no output and no CPU
    for that long is stopped: an unknown line holding verdict's HANG line, which no reason lifts); merge sets no time limit of its own, so a long test that keeps working is never cut.
    A tree with no TOUCHED_SELECTOR (a child repo) runs run_shared_touched instead.
    A path the head's diff touches that the merge with the base dropped (the base deleted or renamed it) gets a skip line, so no pass reads as covering it.
    -> (run count, skip lines, fail texts, unknown lines). An unreadable diff, an unloadable selector, a hang and a disk stop are unknowns, not passes."""
    skips = []
    c, diff = _m.git(wt, "diff", "--name-only", "--no-renames", "-z", f"origin/{base}...{head}")  # -z: git quotes a non-ASCII or spaced name otherwise
    if c:
        return 0, [], [], [f"the diff origin/{base}...{head[:9]} could not be read: {diff}"]
    c, listed = _m.git(wt, "ls-files", "-z")
    if c:
        return 0, [], [], [f"git ls-files failed in the lint worktree: {listed}"]
    tracked = set(listed.split("\0")) - {""}
    gone = sorted(p for p in diff.split("\0") if p and p not in tracked)
    if gone:  # the merge dropped it (main deleted or renamed it), so no test of it runs; a path the lane itself deleted is not in the head's tree either
        c, held = _m.git(wt, "ls-tree", "-r", "--name-only", "-z", head, "--", *gone)
        if c:
            return 0, [], [], [f"the head's tree could not be listed to find the paths the merge dropped: {held}"]
        skips.extend(f"skip {p}: the head changes it, but the merge with {base} no longer has it" for p in held.split("\0") if p)
    if not _m.os.path.isfile(_m.os.path.join(wt, *TOUCHED_SELECTOR.split("/"))):
        ran, fails, unknowns, unpicked = run_shared_touched(wt, [p for p in diff.split("\0") if p in tracked])
        return ran, skips + unpicked, fails, unknowns
    try:  # the filename has a hyphen, so no import statement names it
        spec = _m.importlib.util.spec_from_file_location("lint_tree_touched_tests", _m.os.path.join(wt, *TOUCHED_SELECTOR.split("/")))
        selector = _m.importlib.util.module_from_spec(spec)
        spec.loader.exec_module(selector)
        candidates, heavy, needs_setup, reason = selector.candidates, selector.HEAVY, selector.NEEDS_SETUP, selector.reason
    except (Exception, SystemExit) as e:  # the lane's own file: any failure to load it says nothing about the tests
        return 0, [], [], [f"the lint worktree's {TOUCHED_SELECTOR} could not be loaded: {type(e).__name__}: {e}"]
    try:
        # a path the diff deleted or renamed away is not in the tree, so it is no test to run; the selector's own main() drops it the same way
        # The selector reads each test's imports to find the tests that import a changed module, so it reads them in the lint tree, not
        # in this process's folder. A selector from before that read has no `root` and gets the old call.
        where = {"root": wt} if "root" in _m.inspect.signature(candidates).parameters else {}
        tests = sorted(set().union(*(candidates(p, tracked, **where) for p in diff.split("\0") if p and p in tracked)))
    except Exception as e:  # the lane's selector code: a bug in it must not read as a pass or a traceback
        return 0, [], [], [f"the selector's candidates() raised {type(e).__name__}: {e}"]
    env = {k: v for k, v in _m.os.environ.items() if not k.startswith("GITHUB_") and k != "VERDICT_LOG"}  # no VERDICT_LOG: a test's verdict writes its own log, never into the log of a verdict that runs this merge
    ran, fails, unknowns = 0, [], []
    for t in tests:
        try:
            why = reason(t, heavy) or reason(t, needs_setup)
        except Exception as e:  # same: the lane's own selector code
            unknowns.append(f"{t}: the selector's reason() raised {type(e).__name__}: {e}")
            continue
        ps1 = t.endswith(".ps1")
        if not why and ps1 and not _m.shutil.which("pwsh"):
            why = "no pwsh on this runner"
        if why:
            skips.append(f"skip {t}: {why}")
            continue
        cmd = ["pwsh", "-NoProfile", "-File", t] if ps1 else [TOUCHED_RUNNERS.get(_m.os.path.splitext(t)[1]), t]
        if cmd[0] is None:
            unknowns.append(f"{t}: no interpreter is known for this file type")
            continue
        test_env = dict(env, VERDICT_HANG_SECONDS=str(_m._nowindow.HANG_SECONDS_DEFAULT))
        try:
            c, out = _m.sh([_m.sys.executable, _m.VERDICT, *cmd], cwd=wt, env=test_env, tree=True)
        except OSError as e:  # the interpreter is gone or not executable: the test never ran, so it says nothing
            unknowns.append(f"{t}: {cmd[0]} could not be started: {e}")
            continue
        stop = _m._nowindow.stop_line(c, (l.strip() for l in out.splitlines()))
        if stop:  # verdict's one HANG or DISK line: the test was stopped, which says nothing about its assertions
            unknowns.append(f"{t}: {stop}")
            continue
        if c:
            fails.append("\n".join([f"FAIL {t} (exit {c}); last output:", *out.splitlines()[-TOUCHED_TAIL_LINES:]]))
        else:
            ran += 1
    return ran, skips, fails, unknowns

LINT_TREE_FILES = ("lint/check_python_floor.py", ".github/workflows/checks.yml")  # files the lint reads from its own tree: the floor check and the workflow that names the steps

def refuse_incomplete_tree(wt, head, base, tree=None):
    """UNKNOWN, before any ci-job step runs, when the lint worktree `wt` lacks a file of LINT_TREE_FILES that `tree` (a commit; default `head`) holds: a worktree
    cut incomplete (the incident's lacked both), not a head that never had the file. Without it the floor step only crashes on the file and its
    FAIL blames the lane for a worktree defect. Names each missing file; --lint-unknown-ok never lifts it (UnknownStop, not Liftable).
    A tree git cannot list is the same unknown. Messages name the `head`, never the tree. lane_lint asks twice: at the head before the merge commit is checked
    out, since a checkout restores a file the worktree lost, and at the merge commit after, whose files are what the lint reads (a file main deleted is not held there)."""
    c, listed = _m.git(wt, "ls-tree", "-r", "--name-only", "-z", tree or head, "--", *LINT_TREE_FILES)
    if c:
        raise _m.UnknownStop(f"the lint of {head[:9]} against {base} is unknown, not a pass: the head's tree could not be listed, so the lint worktree was not checked: {listed} {_m.LANE_LINT_CITE}")
    held = [p for p in listed.split("\0") if p]
    missing = [rel for rel in held if not _m.os.path.isfile(_m.os.path.join(wt, *rel.split("/")))]
    if missing:
        raise _m.UnknownStop("\n".join([f"the lint of {head[:9]} against {base} is unknown, not a pass: the lint worktree lacks {', '.join(missing)}, so no step ran.",
                                     "Run again. If it keeps happening, the lint worktree made for this head is incomplete. --lint-unknown-ok does not lift this. " + _m.LANE_LINT_REMEDY]))

def mergeable_into_branch(info):
    """True when lane_lint may push a merge commit to the pull request's branch: the pull request is open and its head lives in its base's repository. A fork's
    branch is not ours to push to. A repository that GitHub no longer names (None) and an info with no repository field are never assumed to be ours."""
    head_repo = info.get("head_repo")
    return info["state"] == "OPEN" and head_repo is not None and head_repo == info.get("base_repo")

def refuse_cloud_lint(root, target, host, base, busy=""):
    """Stop a cloud session's lane lint, or with `busy` (the brake's reading) a busy computer's, where CI can prove the head: the CI run is the verdict there (ruling own-cloud-lint-goes-to-ci). CI can prove it
    under merge.requiredChecks "first-proof", under a list that holds ROLLUP_JOB, and under "protection" when a workflow of this checkout defines that job.
    Every other value returns, and the lint runs: it is the only proof there. A config or workflow read that fails is an UnknownStop, never a lint or a pass."""
    info = None
    if target.isdigit():
        n = int(target)
        info = host.pr(n)
        base = info["base"]
        info = _m.fetch_pr_head(root, info, base, host, n)
        head = info["head"]
    else:
        head, base = lane_head_and_base(root, target, base)
    unknown = f"unknown: whether CI can prove {head[:9]} could not be read"
    no_lint = "No lint was run, and this is no pass. --lint-unknown-ok does not lift this."
    try:
        with _m.contextlib.redirect_stdout(_m.io.StringIO()):  # load_config says its defaults; only requiredChecks is read here
            required = _m.load_config(root, base, _m.DEFAULT_CONFIG, " " + _m.LANE_LINT_CITE, head=head,
                                      branch=info["branch"] if info else None)["merge"].get("requiredChecks", "protection")
    except _m.Stop as e:
        raise _m.UnknownStop(f"{unknown} ({' '.join(str(e).split())}). {no_lint} {_m.CLOUD_LINT_CITE}")
    if required == "protection":
        import ci_wake  # hooks/ci_wake.py, the one reader of which jobs a checkout's workflows define; on sys.path from the top of merge.py
        proves = ci_wake.job_defined(root, _m.ROLLUP_JOB)
        if proves is None:
            raise _m.UnknownStop(f"{unknown}: a file in .github/workflows cannot be read. {no_lint} {_m.CLOUD_LINT_CITE}")
    else:
        proves = required == _m.FIRST_PROOF or isinstance(required, list) and _m.ROLLUP_JOB in required
    if not proves:
        return
    who = f"{busy}, so no lane lint runs here" if busy else "a cloud session runs no lane lint"
    said = f"{who}: the CI run of {head[:9]} is its verdict. Nothing was run or posted."
    if busy:
        import guard_load_brake
        if guard_load_brake._owner_lift():  # asked only where the refusal would fire, so a grant is not spent elsewhere
            return True
        said = f"{said} {guard_load_brake.override_offer()}"
        guard_load_brake._wait_row(said)  # the row the owner's `override load-brake` binds to
    if info is None:
        raise _m.Stop(f"{said} To get that run, open a draft pull request for {target} and read its CI run. {_m.CLOUD_LINT_CITE}")
    raise _m.Stop(f"{said} Read the draft run of #{n} (on a ready pull request, its latest run). When it is green, get the review, then run `merge {n} --ready` "
                  f"and mark the pull request ready. Where the draft run holds no {_m.ROLLUP_JOB} job (no merge queue), the ready run is the proof. "
                  f"A pull request that conflicts with its base starts no run: merge {base} into the lane first. {_m.CLOUD_LINT_CITE}")

def run_lint_ready_checks(wt, root, n, info, base, lint_raw, body):
    """Under requiredChecks "none", run the base's merge.readyChecks on pull request `n` in the lint tree `wt`, because its PASS is the only gate (decision private-repos-no-ci).
    A row that the lint run `lint_raw` printed a PASS line for does not run again. -> True when every row passed or was skipped by scope, False when the repo owes none,
    None when it owes them and the pull request is a draft: no row runs here, and the ready step runs them (add_ready_line).
    A FAIL or an unknown is a Stop that ends with LANE_LINT_REMEDY, and no flag lifts it. It never prints a ready pass line (part="checks").
    Cost: one config read; where the repo owes the rows, one run_ready_checks."""
    head = info["head"]
    with _m.contextlib.redirect_stdout(_m.io.StringIO()):  # load_config says its defaults
        cfg = _m.load_config(root, base, _m.DEFAULT_CONFIG, " " + _m.LANE_LINT_CITE, head=head, branch=info.get("branch"))["merge"]
    checks = cfg.get("readyChecks")
    if cfg.get("requiredChecks") != "none" or not checks:
        return False
    if info.get("draft"):
        return None
    passed = {}
    for job, group in _m.ready_job_groups(checks).items():
        if job != _m.LINT_JOB:  # a step name in another job is another step
            continue
        for (declared, _), (verdict, _, _) in zip(group, _m.step_verdicts(lint_raw, [bare for _, bare in group], "pass")):
            if verdict == "pass":
                passed[declared] = ("pass", "")
    try:
        _m.run_ready_checks(wt, n, base, checks, covered=passed, body=body, part="checks", named=head, caller=root, source="passed in the lint step run")
    except _m.Stop as e:
        message = "\n".join([*[l for l in str(e).splitlines() if "stays a draft" not in l], _m.LANE_LINT_REMEDY])
        if isinstance(e, _m.LintFail):
            raise _m.LintFail(message, e.lines, e.log)
        raise _m.Stop(message)
    return True

def lane_lint(root, target, host, base="", unknown_ok="", with_prs=(), touched_tests=False):
    """The lint a lane passes before its head goes on to merge (decision lanes-run-no-full-ci-job): `ci-job checks --lint --base origin/<base>`
    in a temporary detached worktree, removed on every exit. Takes no lock. Pushes nothing. -> 0 on a pass, else raises Stop.
    A repo whose .github/stamp.json lists merge.lintJobs has that one command lint every job of the list, not LINT_JOB alone (bin/ci-job reads the list, and the config check requires LINT_JOB in it).
    A target of digits is a PR number: its head and base come from the PR, and a stacked PR (base other than main) whose head lacks its base's head stops first.
    Then every head, a ref or commit too, is merged into origin/<base> with merge_reason: a conflict is a FAIL that names the base, and an unknown is a Stop.
    Once those pass, the merged tree is made a commit (`git commit-tree`, first parent the base tip, second the head) and the lint worktree checks it out, so every step
    and the touched tests read the files of the merge, not the head's older copy, and a diff of the base against HEAD or the work tree shows only the lane's own changes.
    The first parent is the base tip that merge_reason merged, never a later read of origin/<base>. A commit-tree or checkout that fails is an UnknownStop, which no flag lifts.
    A PASS pushes no merge of the base into the branch (owner, 23:31 CST Nov 28, 2026: a lane's lint no longer pushes main in): the branch stays at the head the lint read,
    ci-job gets that head as CI_JOB_HEAD_SHA, and the PASS line and the comment name it. A FAIL, an unknown (lifted or not) and a conflict stop as before; a conflict is never resolved here.
    Then cross_measure checks a PR's head against the lane's other open PRs and `with_prs`: an unknown there is a Stop too.
    A FAIL above (the base conflict, a clash that counts) or an unknown stops before the ci-job run, as one refusal that lists every FAIL block; the ci-job never runs beside it.
    Any other target is a commit or ref. ci-job's stderr (a `start: <step>` line per step, verdict's heartbeat) passes live to this process's stderr; only its stdout is read.
    A FAIL above, and exit 1 of ci-job (a FAIL), refuse always. Exit 2 (an unknown) refuses unless `unknown_ok` is a non-blank reason; it is then logged, with no PASS line.
    A lint that ran no lint CI step is ci-job's exit 2, so it refuses as an unknown. The PASS line names the CI steps ci-job skipped, as a count and their names.
    Under it: each `not run:` line of ci-job (at most UNRUN_SHOWN, then `and N more`) and each `::warning` line of a shared action; a saved PASS keeps them.
    A PASS on a pull request number posts the lane-lint comment (lint_body) naming the head it read, which `--reviewed` and the join require; a failed post
    prints a reason line and still exits 0. A FAIL, an unknown and a ref or commit target post nothing.
    A lane of the repo that carries the tool (a base that holds bin/ci-job and merge/merge.py) that changes bin/ci-job, or a file it imports directly
    (ci_job_import_paths), also runs the head's own bin/ci-job after the tool's copy passes, and passes only when both pass. The head copy's saved PASS
    keys under HEAD_COPY_JOB. A lane that deletes bin/ci-job runs the tool's copy alone and says so.
    A head whose diff touches a mutation test file runs the mutation test.
    On a pull request under requiredChecks "none", a lint pass of a pull request that is no draft then runs the base's merge.readyChecks in the same tree (run_lint_ready_checks), and the PASS comment says they ran. A draft runs none here and the PASS line says they are owed.
    `touched_tests` (--touched-tests): after a lint pass only, run_touched_tests runs the tests the head's diff touches in the same tree. A failing test refuses always;
    an unknown (timeout, unloadable selector, unreadable diff) refuses unless `unknown_ok` gives a reason. The PASS line then also names the run and skipped counts.
    A hand-in of a pull request that is not an integration PR is refused while its body names an open replaced pull request (open_named); no override lifts it.
    On a batch integration PR, a PASS (after its lint comment) reopens each closed lane the block has dropped when the tool closed it, and posts a pointer after the reopen (reopen_dropped);
    the PASS closes no lane and posts no pointer on one, because the merge of the integration PR closes each open lane its freeze block names, as replaced, after posting a pointer comment on it (close_members_after_merge).
    A job that passes is saved (saved_pass_write) under the clone's git dir, keyed by the head sha, the commit ci-job reads (the head), the merged tree, the base name and tip, the job name, a hash of the PR body and a hash of the tool's folders, the files LINT_HAND names outside them, and the env they read (tool_files, tool_env), taken once before the job. A rerun at
    the same key skips the job and prints "PASS (cached)"; it still posts the lane-lint comment. A fail, a timeout, an unknown and a lifted unknown are never saved,
    and a corrupt, empty or unreadable file is a miss. The mutation test run (mutate_run_check) does not go through this path and is not saved.
    A cloud session, and a busy computer (CPU over the brake's limit or memory holding; caller `lane-lint`), stops before the CPU wait where CI can prove the head (refuse_cloud_lint).
    Before any tree is made, refuse_full_disk refuses a drive under the guard's full disk floor, in a cloud session and a local one. Then the lint waits while the CPU is over the brake's limit and reads the disk floor again (guard_load_brake.wait_for_cpu, caller `lint`; owner, 19:01 CST Dec 6 2026, picked "Lint and ready checks wait on CPU"), with no time cap."""
    _m.refuse_full_disk(root)
    import guard_core, guard_load_brake  # here, not at the top: they load part of the guard set, as mutate_load_per_cpu does
    host = host or _m.Host(cwd=root)
    lifted = False
    if guard_core.is_cloud():
        refuse_cloud_lint(root, target, host, base)
    else:
        busy = guard_load_brake.busy_reading("lane-lint")
        if busy:
            lifted = refuse_cloud_lint(root, target, host, base, busy=busy)
    if not lifted:
        guard_load_brake.wait_for_cpu("lint")  # the brake's one CPU wait, after the disk floor and before any tree
    _m.refuse_full_disk(root)  # the wait has no time cap, so a drive may have filled meanwhile
    _m.combine_hint(root, host)
    if target.isdigit():
        n = int(target)
        info = host.pr(n)
        base = info["base"]
        info = _m.fetch_pr_head(root, info, base, host, n)  # a lane lints right after its push, when GitHub may still show the old head
        head = info["head"]
        if not _m.is_integration_pr(info):  # an integration PR's lanes stay open until it merges
            still_open = _m.open_named(host, info, n)
            if still_open:
                raise _m.Stop(f"the body of #{n} names {', '.join(f'#{m}' for m in still_open)} as replaced, and it is open. "
                           f"Close it as replaced by #{n} (a pointer comment; its branch stays), then run `merge --lane-lint {n}` again. {_m.REPLACED_CITE}")
        tmp, wt = _m.add_lane_lint_worktree(root, head)
    else:
        head, base = lane_head_and_base(root, target, base)
        tmp, wt = _m.add_lane_lint_worktree(root, head)
    touched = None
    try:  # a SIGTERM reaches here as a SystemExit (release_on_signals in main), so this `finally` removes the tree
        pin_notes, fails, reports, stop = [], [], [], ""
        refuse_incomplete_tree(wt, head, base)
        if target.isdigit():
            refuse_unstacked_head(root, head, base)
        fetched = {}
        # merge_reason's n is the PR number, used only to fetch a head the clone lacks. A ref or commit target has no PR and its head is
        # already in the clone (lane_head_and_base read it), so that fetch never runs for 0; the lines name the head by its short sha, as the PR's do.
        merged = []
        why = _m.merge_reason(root, int(target) if target.isdigit() else 0, base, head, fetched, merged)
        if why is not None and _m.is_unknown_reason(why):
            raise _m.Stop("\n".join([f"the lint of {head[:9]} against {base} is unknown, not a pass: {why}", "Run again. " + _m.LANE_LINT_REMEDY]))
        if why is not None:
            fails.append(f"its head conflicts with {base}: {why}. Merge {base} into the lane with an ordinary merge commit, push, and run `merge --lane-lint` again.")
        if target.isdigit():
            cross_fails, reports, stop = _m.cross_measure(root, head, int(target), info["body"], host, with_prs, base, fetched, why is None, _m.is_integration_pr(info))
            fails += cross_fails
            refused = _m.head_config_refusal(root, head, base)
            if refused:
                fails.append(refused)
            draft, draft_lines = _m.draft_run_verdict(root, host, info, base, head)
            if draft == "fail":
                fails.append(f"its draft run of lane-touched-tests failed on {head[:9]}: " + "; ".join(draft_lines))
            elif draft != "pass" and not (fails or stop):
                if not unknown_ok.strip():
                    raise _m.Liftable("\n".join([f"the draft run of lane-touched-tests on {head[:9]} is {'not finished' if draft == 'wait' else 'unknown'}, not a pass:", *draft_lines,
                                              'Wait for it, or run again with --lint-unknown-ok "<reason>". ' + _m.LANE_LINT_REMEDY]))
                _m.say(f"merge: draft run of {head[:9]} is {draft}, not a pass. --lint-unknown-ok, reason: {unknown_ok.strip()}", *draft_lines)
        if fails or stop:  # as on main, a counted FAIL or an unknown ends the run before the ci-job
            raise _m.Stop("\n".join([*([f"the lint of {head[:9]} against {base} FAILs:", *fails] if fails else []), stop if stop else _m.LANE_LINT_REMEDY]))
        # main_in_skip names the first gate that kept main out of the branch, for the PASS line; nothing is pushed in any case.
        main_in_skip = ""
        lacks_tip = target.isdigit() and _m.ancestor(wt, merged[1], head) is False
        if lacks_tip:
            if not mergeable_into_branch(info):
                main_in_skip = "closed or fork PR"
            elif _m.is_integration_pr(info):
                main_in_skip = "integration PR"
            elif _m.head_claim(wt, head):
                main_in_skip = "Record-claim head"
            else:
                held = _m.ancestor(root, head, "HEAD")
                if held is not True:
                    main_in_skip = "checkout does not hold the head" if held is False else "checkout ancestry cannot be read"
                else:
                    try:  # a failed read leaves the text off; it never aborts a lint that passed
                        default = _m.default_branch(root)
                    except _m.Stop:
                        default = None
                    if default is None:
                        main_in_skip = "default branch cannot be read"
                    elif base != default:
                        main_in_skip = "base is not the default branch"
        # The lint tree is a merge commit of the base (first parent) and the head (second), so every file is the merged copy and HEAD is clean: a step
        # that diffs the base against HEAD or the work tree reads only the lane's own changes, and the history steps see the lane's commits under one merge commit.
        c, made = _m.sh(["git", "-C", wt, "-c", "user.name=merge-lane-lint", "-c", "user.email=merge-lane-lint@invalid", "commit-tree", merged[0],
                      "-p", merged[1], "-p", head, "-m", f"lane-lint merge of {head[:9]} into {base}"],
                     env=_m.merge_dates(wt, head, merged[1]))
        merge_commit = made.strip()
        c2, out = (c, made) if c else _m.git(wt, "checkout", "-q", "--detach", merge_commit)
        if c2:
            raise _m.UnknownStop(f"the lint of {head[:9]} against {base} is unknown, not a pass: the merge of the head with {base} could not be made the lint worktree's HEAD: {out} {_m.LANE_LINT_CITE}")
        refuse_incomplete_tree(wt, head, base, merge_commit)
        body_for_job = (info.get("body") or "") if target.isdigit() else None  # a ref or commit has no PR body
        tool = tool_key()  # taken once, before the job: the read and the write use this key, so a tool-tree edit during the run saves under no new key
        read_sha = head  # the commit ci-job reads below: a saved PASS of another commit is no proof of it
        saved = saved_pass_read(root, head, merged, base, _m.LINT_JOB, body_for_job, tool, read_sha)
        lint_raw = []  # the lint run's stdout; empty when a saved PASS answered it
        carried = 0  # the CI steps whose saved pass of an earlier head carried to this one, over every ci-job run of this lint
        if saved is not None:
            state, lines, log, liftable = "pass", saved["skipped"], [], False
            pin_notes.extend(saved["notes"])
            carried += saved["carried"]
            _m.say(f"PASS (cached): ci-job {_m.LINT_JOB} passed at head {head[:9]} on base {merged[1][:9]} with this merge tool; the job is not run again.")
        else:
            raw = lint_raw
            state, lines, log, liftable = _m.ci_job_run(wt, _m.LINT_JOB, "--lint", "--base", f"origin/{base}", notes=pin_notes, head_sha=read_sha,
                                                     pr_body=body_for_job, raw=raw)
            run_carried = carried_count(raw)
            carried += run_carried
            if state == "pass":
                saved_pass_write(root, head, merged, base, _m.LINT_JOB, lines, pin_notes, body_for_job, tool, read_sha, run_carried)
        if state == "pass" and lane_changes_the_tool(root, base, head):  # the lane's own bin/ci-job lints it too; the lint passes only when both copies pass
            head_copy = _m.os.path.join(wt, *CI_JOB_REL.split("/"))
            if not _m.os.path.isfile(head_copy):
                c, status = _m.git(root, "diff", "-M", "--name-status", f"origin/{base}...{head}")
                moved = not c and any(l.startswith("R") and l.split("\t")[1:2] == [CI_JOB_REL] for l in status.splitlines())  # a rename is not a delete
                _m.say(f"merge: the lane {'renames' if moved else 'deletes'} {CI_JOB_REL}, so it has no copy of its own to run: only the tool's copy linted {head[:9]}.")
            else:
                head_notes = []
                saved = saved_pass_read(root, head, merged, base, HEAD_COPY_JOB, body_for_job, tool, head)
                if saved is not None:
                    h_state, h_lines, h_log, h_liftable = "pass", saved["skipped"], [], False
                    head_notes.extend(saved["notes"])
                    carried += saved["carried"]
                    _m.say(f"PASS (cached): the head's own {CI_JOB_REL} passed at head {head[:9]} on base {merged[1][:9]} with this merge tool; it is not run again.")
                else:
                    h_raw = []
                    h_state, h_lines, h_log, h_liftable = _m.ci_job_run(wt, _m.LINT_JOB, "--lint", "--base", f"origin/{base}", notes=head_notes, head_sha=head,
                                                                      pr_body=body_for_job, script=head_copy, raw=h_raw)
                    h_carried = carried_count(h_raw)
                    carried += h_carried
                    if h_state == "pass":
                        saved_pass_write(root, head, merged, base, HEAD_COPY_JOB, h_lines, head_notes, body_for_job, tool, head, h_carried)
                if h_state == "pass":
                    lines = lines + [l for l in h_lines if l not in lines]
                    pin_notes.extend(n for n in head_notes if n not in pin_notes)
                else:
                    state, liftable, log = h_state, h_liftable, h_log
                    lines = [f"(the head's own {CI_JOB_REL} ran too, because this lane changes the tool)", *h_lines]
        if state == "pass" and touched_tests:
            touched = run_touched_tests(wt, base, head)
        ready = False  # the ready checks ran and passed: the PASS comment says so
        owed = False  # the repo owes the ready checks and the pull request is a draft, whose ready step runs them
        tests_passed = touched is None or not (touched[2] or touched[3])
        if state == "pass" and tests_passed and target.isdigit():
            ran = run_lint_ready_checks(wt, root, int(target), info, base, lint_raw, body_for_job)
            ready, owed = bool(ran), ran is None
        mutate, mutate_fails = "", []
        if state == "pass" or (liftable and unknown_ok.strip()):  # a lint that fails or stays unknown stops without the run's minutes
            c, changed = _m.git(root, "diff", "--no-renames", "--name-only", f"origin/{base}...{head}")  # no renames: a moved file lists its old path too, as CI's scope reads it
            if c:  # no merge base to list from (the clash check above reads an unrelated history as unknown, so this is a rare read failure): unknown, never a guess
                raise _m.Stop(f"cannot list the files the head changes against {base}: {changed} {_m.LANE_LINT_REMEDY}")
            if any(MUTATE_TEST_FILE.fullmatch(f) for f in changed.splitlines()):
                mutate, mutate_fails = mutate_run_check(wt)
    finally:
        _m.drop_worktree(root, tmp, wt)
    short = head[:9]
    if mutate_fails:
        raise _m.Stop("\n".join([f"the lint of {short} against {base} FAILs: the diff touches a mutation test file, and its {mutate}:", *mutate_fails, _m.LANE_LINT_REMEDY]))
    report_lines = ["merge: clashes with other PRs that this lint does not count (report only):", *reports] if reports else []
    if touched is not None:
        ran, skips, fails, unknowns = touched
        if skips:
            _m.say(*capped(skips, lambda n: n.startswith(NOT_PICKED)))
        if fails:
            raise _m.Stop("\n".join([f"the touched tests of {short} against {base} FAIL:", *fails, *unknowns, _m.LANE_LINT_REMEDY]))
        if unknowns:
            if any(map(_m._nowindow.is_stop_line, unknowns)):  # a hang or disk stop says nothing about the test, and no flag lifts it
                raise _m.Stop("\n".join([f"the touched tests of {short} against {base} are unknown, not a pass:", *unknowns,
                                      "A touched test was stopped (HANG: it hung; DISK: free space fell under the floor, so free space first), and no --lint-unknown-ok reason lifts a hang or a disk stop. Run `merge --lane-lint` again with --touched-tests. " + _m.LANE_LINT_REMEDY]))
            if unknown_ok.strip():
                _m.say(f"merge: touched tests of {short} against {base} are unknown, not a pass. --lint-unknown-ok, reason: {unknown_ok.strip()}", *unknowns)
                return 0
            raise _m.Liftable("\n".join([f"the touched tests of {short} against {base} are unknown, not a pass:", *unknowns,
                                      'Run it where the test can finish, or run again with --lint-unknown-ok "<reason>". ' + _m.LANE_LINT_REMEDY]))
    if state == "pass":
        named = f" ({len(lines)} CI step{'s' if len(lines) != 1 else ''} skipped: {', '.join(lines)})" if lines else ""
        counts = f"; touched tests: {touched[0]} run, {len(touched[1])} skipped" if touched is not None else ""
        counts += f"; {carried} CI step{'s' if carried != 1 else ''} carried from a saved PASS of an earlier head" if carried else ""
        counts += f"; read on the merged tree {merged[0][:9]} of the head and {base}'s tip, which is not pushed" if lacks_tip else ""
        counts += f"; main-in not pushed ({main_in_skip}): the head lacks {base}'s tip" if main_in_skip else ""
        tail = "This head may merge, or join a batch." if target.isdigit() else "No comment is posted for a ref or commit, so this does not satisfy the join."
        if owed:
            tail = f"The ready checks are owed at `merge {target} --ready`: #{target} is a draft, so this lint ran none, and this head may not merge alone until then."
        _m.say(f"PASS: lint of {short} against {base} passes{named}{counts}{'; ' + mutate if mutate else ''}. {tail}", *pass_notes(pin_notes), *report_lines)
        if target.isdigit():  # a ref or commit has no pull request to carry the comment
            n = int(target)
            unposted = _m.post_lint(host, n, _m.lint_body(n, head, ready=ready), f"The join and `merge --reviewed` read no PASS for {short} until it is.", f"merge --lane-lint {n}")
            if unposted:  # the lint stands; only the proof on the PR is missing
                _m.say(*unposted)
            if _m.is_integration_pr(info):  # after the proof, so a refused reopen still leaves the PASS on the pull request. The lanes close after the PR merges (close_members_after_merge), never here
                _m.reopen_dropped(host, n, info)
        return 0
    if state == "fail":
        raise _m.LintFail("\n".join([f"the lint of {short} against {base} FAILs:", *lines, *log, _m.LANE_LINT_REMEDY]), lines, log)
    if liftable and unknown_ok.strip():
        _m.say(f"merge: lint of {short} against {base} is unknown, not a pass. --lint-unknown-ok, reason: {unknown_ok.strip()}", *lines, *log, *report_lines, *([mutate] if mutate else []))
        if touched_tests:  # the tests run only after a lint pass, so a lifted unknown must not read as if they had
            _m.say(f"merge: the touched tests of {short} did not run, because the lint is unknown.")
        return 0
    head_line = f"the lint of {short} against {base} is unknown, not a pass:"
    if not liftable:  # a timeout or an odd exit says nothing about any step, and a hang stopped one, so no flag lifts it
        stopped = any(map(_m._nowindow.is_stop_line, lines))
        rerun = ["A step was stopped (HANG: it hung; DISK: free space fell under the floor, so free space first), and no --lint-unknown-ok reason lifts a hang or a disk stop. Run `merge --lane-lint` again: the saved passes keep the other steps."] if stopped else []
        raise _m.Stop("\n".join([head_line, *lines, *rerun, _m.LANE_LINT_REMEDY]))
    raise _m.Liftable("\n".join([head_line, *lines, *log,
                              'Run it where the missing tool is present, or run again with --lint-unknown-ok "<reason>". ' + _m.LANE_LINT_REMEDY]))
