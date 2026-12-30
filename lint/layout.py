"""The one layout: where each kind of file lives in every repo. Every shared tool asks this module.

lint/layout.json holds the kinds. A repo adds its own kinds in its extras file (the layout's
"extras" path, read from the repo root): {"kinds": {"<name>": {"path": "<folder>", ...}}}. An
extra kind may not replace a layout kind. The mark that the repo has rolled out to the layout is
its own key in that file, "rolled-out": true (ROLLED_OUT; decision one-layout-every-repo). An
extras file with no mark does not roll a repo out. Its keys that are not about folder placement
("waiting-page", "waiting-page-colour", "waiting-page-icon", "page-writer", "kind", "caution", "visibility",
"devices", "shared-resources", "roadmap", "record-branch", "artifacts") read whenever the file exists (`has_extras()`). The
"artifacts" key is the registry of the claude.ai artifacts the repo holds (`artifacts()`, decision waiting-data-in-repo).
The registry entry whose role is "waiting-page" holds the repo's waiting page: its links, one per account (`waiting_page(root, account)`, skill waiting-page).
A repo marked for the hosted page reads as its address there instead (`hosted_page()`).
With no account, `waiting_page` reads this session's own (`session_account()`: the UUID in CLAUDE_CODE_ACCOUNT_UUID, mapped to a label in account-labels.json under the config folder).
The old "waiting-page" key holds the URL of that page for a repo with no such entry, or an entry with no links;
"waiting-page-colour" (#rrggbb) and "waiting-page-icon" (an .svg or .png path in the repo) are its
branding (`waiting_page_colour()`, `waiting_page_icon()`, read by lint/repo_colour.py). "page-writer" is the session id
of the page's writer (`page_writer_key()`, read by the pick guard in lint/report_guard.py); "none" or "N/A" says the repo
has no page writer (`page_writer_is_none()`). The "record-branch" key
names the branch of the record in a fork worktree (`record_branch()`); with no key it is "roadmap".
`set_waiting_page()` writes one labelled link on the waiting-page entry, for triage, or the old key once when there is no entry; it never writes "rolled-out".

BANDAID, named: a repo that has not rolled out is read where the shared tools read it before the
layout, through the layout's "legacy" map, so no tool changes its verdict on a repo before then. A kind
that one repo holds somewhere of its own (q_max's specs/todo.md) sits in "legacy-repos" under the
repo's GitHub name, rolled out or not, and that repo's extras file may repeat it but not move it.
Cause: each repo moves its own files in its own roll-out (owner, Oct 17). The last roll-out deletes
"legacy", "legacy-repos", `legacy()`, `legacy_repos()`, `unmoved()`, `candidates()` and the branches in `path()`.

Safe to import: it reads files only when a function is called. It needs the standard library and
hooks/git_reads.py, which `repo_name` imports on first use, and hooks/mail.py for the hosted page.
"""
import contextlib
import importlib
import json
import ntpath
import os
import posixpath
import re
import subprocess
import sys
import urllib.parse
import uuid

LAYOUT_FILE = "lint/layout.json"  # relative to the claude-settings root; hooks/guard.py holds the same literal
LAYOUT_PATH = os.path.join(os.path.dirname(os.path.realpath(__file__)), os.path.basename(LAYOUT_FILE))


class LayoutError(Exception):
    """The layout file or a repo's extras file cannot be read or has the wrong shape."""


class BranchNameError(LayoutError):
    """The extras file reads, and its "record-branch" key is not a branch name."""


class UnreadMark(LayoutError):
    """read_mark could not read the page mark; the text says how."""


_LAYOUT_TEXT = None  # ((path, st_mtime_ns, st_size), text) of the last read of the layout file, or None


def _reset():
    """Forget the memos of the layout file's text and of the page marks, so the next read reads again."""
    global _LAYOUT_TEXT
    _LAYOUT_TEXT = None
    _MARKS.clear()


def _layout_key(path):
    """(path, st_mtime_ns, st_size) when `path` is the layout file and it stats, else None. A file changed at the same
    mtime and size is not seen; the extras files are never memoized, since set_waiting_page writes them."""
    if path != LAYOUT_PATH:
        return None
    try:
        seen = os.stat(path)
    except OSError:
        return None  # the open below names the failure, as it always has
    return (path, seen.st_mtime_ns, seen.st_size)


def _read(path, extras=False):
    """The file at `path` as a dict. The layout file's text is held by its stat key; the text is parsed again on each
    call, so no caller shares a dict with another."""
    global _LAYOUT_TEXT
    key, held = _layout_key(path), _LAYOUT_TEXT
    if key is not None and held is not None and held[0] == key:
        return _parse(held[1], path, extras)
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except OSError as err:
        raise LayoutError("cannot read %s: %s" % (path, err)) from err
    if key is not None:
        _LAYOUT_TEXT = (key, text)
    return _parse(text, path, extras)


def _parse(text, path, extras=False):
    """The extras or layout text as a dict. `path` names the source in an error. An extras file (`extras`) that holds
    the "protected-paths" key may hold no "kinds" object; its kinds then read as {}. Any other extras file with no
    "kinds" stays unreadable, as on main."""
    try:
        data = json.loads(text)
    except ValueError as err:
        raise LayoutError("cannot read %s: %s" % (path, err)) from err
    if extras and isinstance(data, dict) and "kinds" not in data and PROTECTED_PATHS in data:
        data = dict(data, kinds={})
    if not isinstance(data, dict) or not isinstance(data.get("kinds"), dict):
        raise LayoutError("%s: no \"kinds\" object" % path)
    for name, kind in data["kinds"].items():
        if not isinstance(kind, dict) or not isinstance(kind.get("path"), str) or not kind["path"].strip("/"):
            raise LayoutError("%s: kind %s has no path" % (path, name))
    return data


def layout():
    """The layout file, as read."""
    return _read(LAYOUT_PATH)


def _extras(root):
    return os.path.join(root, *layout().get("extras", "").split("/"))


DUO_FOLDED, DUO_UNFOLDED = "iphone-duo-folded", "iphone-duo-unfolded"  # the device ids of the two iPhone Duo poses
ROLLED_OUT = "rolled-out"  # the extras key that marks a repo as rolled out to the layout


def has_extras(root):
    """True when `root` holds its extras file. The keys that are not about folder placement read from it."""
    return bool(layout().get("extras")) and os.path.isfile(_extras(root))


def rolled_out(root):
    """True when `root` holds its extras file and the file's "rolled-out" key is true, so it keeps
    every kind at its layout path."""
    return has_extras(root) and _read(_extras(root), True).get(ROLLED_OUT) is True


def kinds(root=None):
    """{name: kind} from the layout, plus the kinds in the extras file of `root` when it has one."""
    found = {name: dict(kind) for name, kind in layout()["kinds"].items()}
    if root is not None and rolled_out(root):
        for name, kind in _read(_extras(root), True)["kinds"].items():
            if name in found and kind["path"].strip("/") in _kept(name):
                continue  # the extras file repeats a place legacy-repos keeps this kind
            if name in found:
                extras, held = _extras(root), found[name]["path"].strip("/")
                if kind["path"].strip("/") == held:
                    raise LayoutError("%s: the layout holds kind %s at %s now; delete it from %s" % (extras, name, held, extras))
                raise LayoutError("%s: kind %s is in the layout at %s; this file puts it at %s" % (extras, name, held, kind["path"].strip("/")))
            _safe(kind["path"], _extras(root))
            found[name] = dict(kind, set="extra")
    return found


def legacy(name):
    """Where the shared tools read kind `name` before the layout, else its layout path."""
    found = layout()["kinds"][name]["path"].strip("/")
    return layout().get("legacy", {}).get(found, found)


# An origin repo_name may read: github.com in https, ssh and scp form, a port after the host allowed, or the
# /git/<owner>/<name> path of a cloud session's git proxy on a loopback host (no other host, no folder path).
# The path is exactly owner/name, `.git` and trailing
# slashes optional; git_reads.origin_slug reads the owner/name.
GITHUB = re.compile(
    r"(?:^|[/@])github\.com(?::\d+)?[:/]+[^/\s]+/[^/\s]+?(?:\.git)?/*$|://(?:[^/@\s]*@)?(?:127\.0\.0\.1|localhost)(?::\d+)?/git/[^/\s]+/[^/\s]+?(?:\.git)?/*$")


def _hooks_module(name):
    """The module `name` of hooks/, imported on first use so this module stays safe to import."""
    hooks = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "hooks")
    if hooks not in sys.path:
        sys.path.append(hooks)
    return importlib.import_module(name)


def _git_reads():
    """hooks/git_reads.py (_hooks_module)."""
    return _hooks_module("git_reads")


def _origin_slug(url):
    """git_reads.origin_slug, the one origin parser."""
    return _git_reads().origin_slug(url)


def _outside_hook():
    """The bound of a session's own `layout.py` run, which is no hook: a read stops on a hang at the default. With no
    hooks/ to read through, nothing to bound: the read itself answers."""
    try:
        reads = _git_reads()
        return reads.reads_bounded(hang=reads._nowindow.hang_seconds_default())
    except (ImportError, AttributeError):  # AttributeError: no _nowindow, so git_reads holds plain subprocess
        return contextlib.nullcontext()


def _nowindow_run(*args, **kwargs):
    """hooks/_nowindow.run, the one route that starts a process with no console window; imported on first use."""
    hooks = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "hooks")
    if hooks not in sys.path:
        sys.path.append(hooks)
    from _nowindow import run
    return run(*args, hang=_git_reads().silence_window(), **kwargs)


def _common_dir(root):
    """The git folder that holds the config of the checkout at `root`, a linked worktree too, or None."""
    found = os.path.join(root, ".git")
    if os.path.isfile(found):
        with open(found, encoding="utf-8", errors="replace") as handle:
            line = handle.read().strip()
        if not line.startswith("gitdir:"):
            return None
        found = os.path.join(root, line[len("gitdir:"):].strip())
        try:
            with open(os.path.join(found, "commondir"), encoding="utf-8", errors="replace") as handle:
                found = os.path.join(found, handle.read().strip())
        except OSError:
            pass  # a git dir with no commondir file is its own common dir
    return found if os.path.isdir(found) else None


def repo_name(root):
    """`owner/name` of the GitHub origin of the checkout at `root`, lowercased, from git's config file
    with no process started. None when it has no git folder, no origin or an origin off GitHub."""
    try:
        folder = _common_dir(root)
        if folder is None:
            return None
        with open(os.path.join(folder, "config"), encoding="utf-8", errors="replace") as handle:
            text = handle.read()
    except (OSError, ValueError):  # ValueError: a path with a NUL byte
        return None
    section = None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("["):
            section = line
        elif section == '[remote "origin"]' and re.match(r"url\s*=", line):
            url = line.split("=", 1)[1].strip()
            slug = _origin_slug(url) if GITHUB.search(url) else None
            return slug.lower() if slug else None
    return None


def legacy_repos():
    """{owner/name: {kind: path}} from the layout's "legacy-repos", keys lowercased. LayoutError when an
    entry names a kind the layout has not, or a path outside the repo."""
    found, names = layout().get("legacy-repos", {}), layout()["kinds"]
    if not isinstance(found, dict) or not all(isinstance(entry, dict) for entry in found.values()):
        raise LayoutError("%s: legacy-repos is not {repo: {kind: path}}" % LAYOUT_FILE)
    for repo, entry in found.items():
        for name, where in entry.items():
            if name not in names:
                raise LayoutError("%s: legacy-repos %s names kind %s, which the layout has not" % (LAYOUT_FILE, repo, name))
            if not isinstance(where, str) or not where.strip("/"):
                raise LayoutError("%s: legacy-repos %s kind %s has no path" % (LAYOUT_FILE, repo, name))
            _safe(where, "%s: legacy-repos %s" % (LAYOUT_FILE, repo))
    return {repo.lower(): entry for repo, entry in found.items()}


def _kept(name):
    """Every path legacy-repos keeps kind `name` at, in any repo."""
    return {entry[name].strip("/") for entry in legacy_repos().values() if name in entry}


def unmoved(root):
    """{kind: path} for each kind the repo at `root` still holds where legacy-repos says: by its
    origin's name, else by its extras file repeating one of those paths (an origin may be unreadable)."""
    name = repo_name(root)
    found = {kind: where.strip("/") for kind, where in (legacy_repos().get(name, {}) if name else {}).items()}
    if rolled_out(root):
        for kind, entry in _read(_extras(root), True)["kinds"].items():
            if kind not in found and isinstance(entry, dict) and entry["path"].strip("/") in _kept(kind):
                found[kind] = entry["path"].strip("/")
    return found


def path(root, name):
    """The path of kind `name` in `root`, relative to it, with `/` separators: the repo's legacy-repos
    path when it has one, else the layout path in a rolled-out repo, else the legacy path."""
    kept = unmoved(root).get(name)
    if kept:
        return kept
    if rolled_out(root):
        return kinds(root)[name]["path"].strip("/")
    return legacy(name)


def candidates(root, name):
    """`path(root, name)`, then the layout path when it differs: for a reader that takes the first
    one that exists, as STE lint's gloss collapse does."""
    first, then = path(root, name), layout()["kinds"][name]["path"].strip("/")
    return (first,) if first == then else (first, then)


def _safe(found, where):
    """`found` when it is a relative path inside the repo, else LayoutError."""
    parts = found.replace("\\", "/").split("/")
    if os.path.isabs(found) or found.startswith(("/", "\\")) or ".." in parts or ":" in parts[0]:
        raise LayoutError("%s: path %r is not inside the repo" % (where, found))
    return found


WAITING_PAGE = "waiting-page"  # the extras key that holds the repo's waiting page URL
ARTIFACT_LINK = ("https://claude.ai/artifact/", "https://claude.ai/code/artifact/")
# What a write accepts. A read keeps the looser ARTIFACT_LINK prefix: other repos hold keys written before this.
# An account id is no label: the tracked extras file never holds one. `is_account_uuid` refuses a label that uuid.UUID
# parses (braces, urn: and uuid: prefixes, hyphens anywhere, a 0x prefix, a sign, spaces), and a label that still holds
# 32 hex digits in a row once its hyphens are dropped (a UUID inside a longer label). A UUID split by any other
# separator inside a longer label passes.
HEX_RUN = re.compile(r"[0-9a-f]{32}", re.IGNORECASE)
ARTIFACT_URL = re.compile(r"https://claude\.ai/(?:code/)?artifact/[A-Za-z0-9_-]+")


def is_account_uuid(label):
    """True when `label` is one uuid.UUID parses, or holds 32 hex digits in a row once its hyphens are dropped.
    The parse sees the label in lower case, so a `URN:UUID:` prefix counts too, which uuid.UUID alone misses."""
    try:
        uuid.UUID(label.lower())
        return True
    except ValueError:
        return bool(HEX_RUN.search(label.replace("-", "")))


def _artifact_link(found, where):
    """`found` when it is a claude.ai artifact link, else LayoutError."""
    if not isinstance(found, str) or not found.startswith(ARTIFACT_LINK):
        raise LayoutError("%s: %s is not a claude.ai artifact link" % (where, WAITING_PAGE))
    return found


# A page's UUID, as a db tool's `slug` holds it. A link holds the same 128 bits in base58 (the Bitcoin alphabet).
PAGE_UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
BASE58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
BASE58_WIDTH = 22  # a link's id is padded to this width with BASE58[0], its zero


def _base58_id(uuid_text):
    """The link form of the page UUID `uuid_text`."""
    number, digits = int(uuid_text.replace("-", ""), 16), ""
    while number:
        number, rest = divmod(number, len(BASE58))
        digits = BASE58[rest] + digits
    return digits.rjust(BASE58_WIDTH, BASE58[0])


def artifact_id(url):
    """The artifact id of a claude.ai artifact link: its last path segment, with a trailing slash, a query
    and a fragment ignored. A UUID segment is given in its base58 link form, so both forms of one page are one id.
    "" when `url` is no string or names no id, as a bare `.../artifact/` does. The one
    home of "same artifact", so the /artifact/ and /code/artifact/ forms of one page compare equal."""
    if not isinstance(url, str):
        return ""
    found = _bare_link(url).rsplit("/", 1)[-1]
    if PAGE_UUID.fullmatch(found):
        return _base58_id(found)
    return "" if found == "artifact" else found


def _bare_link(url):
    """`url` with its fragment, its query and a trailing slash removed."""
    return url.split("#", 1)[0].split("?", 1)[0].rstrip("/")


def page_accounts(root):
    """{artifact id: [account labels]} of each link of the waiting page of `root`, {} when it has no page. One read of
    the registry, for a caller that compares several ids. LayoutError as for _page_links."""
    found = {}
    for link in _page_links(root):
        found.setdefault(artifact_id(link["url"]), []).append(link["account"])
    return found


def is_waiting_page_url(root, url, any_form=False):
    """True when `url` names the waiting page of `root`, false for a repo with no page. Two forms name it: a claude.ai
    artifact link (ARTIFACT_URL, after _bare_link) with the page's artifact id, in any account's link, and the hosted
    address (_names_hosted_page). Any other URL is false, even with the page's id as its last segment. `any_form` drops
    the claude.ai link-shape test and compares the id alone, so a bare id or an http link names the page too: a guard
    that refuses an act on the page needs it, since a form it misses passes the act."""
    if not isinstance(url, str):
        return False
    if _names_hosted_page(root, url):
        return True
    if not (any_form or ARTIFACT_URL.fullmatch(_bare_link(url))):
        return False
    wanted = artifact_id(url)
    return bool(wanted) and any(artifact_id(link["url"]) == wanted for link in _page_links(root))


def _names_hosted_page(root, url):
    """True when `url` is at the hosted origin, with path "/" and the one `addr` of `root`'s hosted page
    (hosted_page). Other query fields and the fragment are ignored. A repo with no hosted page matches no URL. The URL is
    tested first, so only one at the hosted origin reads the repo."""
    try:
        parts = urllib.parse.urlsplit(url)
        addr = urllib.parse.parse_qs(parts.query).get("addr")
    except ValueError:
        return False
    if not addr or parts.path != "/" or not is_hosted_address(url):
        return False
    page = hosted_page(root)
    return page is not None and addr == urllib.parse.parse_qs(urllib.parse.urlsplit(page).query)["addr"]


HOSTED_ORIGIN = "hosted-origin"  # the layout key: the one origin, as https://<host>, that serves the hosted page
# A named copy of `const ORG` in skills/waiting-page/host/core.mjs, whose ORG_ADDR serves no other account; Python
# cannot import the Worker.
HOSTED_OWNER = "swlshiv"
PAGE_MARK = "waiting/meta/page.json"  # on the record branch; `"hosted": true` says the repo has switched to the hosted page
_MARKS = {}  # root -> hosted_page's mark is true, so a process that asks twice starts git once
ORIGIN = re.compile(r"https://[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+")


def _hosted_origin():
    """The layout's hosted origin when it has the form https://<host> (a lower-case host with a dot, nothing else),
    else None."""
    origin = layout().get(HOSTED_ORIGIN)
    return origin if isinstance(origin, str) and ORIGIN.fullmatch(origin) else None


def is_hosted_address(url):
    """True when `url` is at the hosted origin. A string test: it says nothing about which repo's page it is."""
    origin = _hosted_origin()
    return bool(origin) and isinstance(url, str) and url.startswith(origin + "/")


def hosted_page(root):
    """The hosted address of `root`'s page, <origin>/?addr=repo/<owner>-<repo>, else None. It needs an origin of the
    HOSTED_OWNER account, the default record branch (the Worker reads no other) and the mark read as exactly true. An
    unread mark is never a hosted address. The mark is read once per root per process."""
    origin = _hosted_origin()
    try:
        parts = _hooks_module("mail").repo_parts(root)
        if not origin or not parts or parts[0].lower() != HOSTED_OWNER or record_branch(root) != DEFAULT_RECORD_BRANCH:
            return None
    except (OSError, ValueError, ImportError, LayoutError):
        return None
    if root not in _MARKS:
        _MARKS[root] = page_mark(root) is True
    if not _MARKS[root]:
        return None
    return "%s/?addr=repo/%s-%s" % (origin, HOSTED_OWNER, parts[1])


def page_mark(root):
    """read_mark, with a read that failed as None. Not cached, so a caller that just fetched reads what it fetched."""
    try:
        return read_mark(root)
    except UnreadMark:
        return None


def read_mark(root):
    """The `hosted` value of PAGE_MARK on origin's default record branch, as last fetched: True, False, or None for no
    such boolean or no such file. A git read that fails and a file that is not JSON raise UnreadMark. Cost: one
    `git show`, stopped only on a hang (which writes its own temp files); no fetch, no other file written."""
    try:
        done = _nowindow_run(["git", "-C", root, "show", "refs/remotes/origin/%s:%s" % (DEFAULT_RECORD_BRANCH, PAGE_MARK)],
                             capture_output=True, stdin=subprocess.DEVNULL,
                             env=dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never", LC_ALL="C"))
        said = done.stderr.decode("utf-8", errors="replace")
        if done.returncode != 0:
            if "does not exist in" in said or "exists on disk, but not in" in said:  # git's words for no such file (LC_ALL=C)
                return None
            raise UnreadMark("could not be read: %s" % _hooks_module("mail").reason(said))
    except (OSError, subprocess.SubprocessError, ImportError) as err:
        raise UnreadMark("could not be read: %s" % type(err).__name__)
    try:
        found = json.loads(done.stdout.decode("utf-8"))
    except ValueError:
        raise UnreadMark("%s is not JSON" % PAGE_MARK)
    value = found.get("hosted") if isinstance(found, dict) else None
    return value if isinstance(value, bool) else None


def names_a_registered_artifact(root, artifact):
    """True when `artifact`, an artifact id or a link, is the id of any link in `root`'s registry or of its page.
    A registry that cannot be read names none."""
    wanted = artifact_id(artifact) or artifact
    try:
        links = [link["url"] for entry in artifacts(root) for link in entry["links"]] + [l["url"] for l in _page_links(root)]
    except LayoutError:
        return False
    return wanted in {artifact_id(url) for url in links}


ARTIFACTS = "artifacts"  # the extras key: the registry, a list of {id, role, links, collections, export}
WAITING_ROLE = "waiting-page"  # the role of the registry entry that is the repo's waiting page
ARTIFACT_ID = re.compile(r"[A-Za-z0-9_-]{1,32}")  # a slug of 32 characters or fewer, as a record slug is (git-slug-then-claim-number)
ROLE = re.compile(r"[a-z0-9][a-z0-9-]*")
COLLECTION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
RECEIPTS = "receipts"  # a waiting collection: the export drops a receipt only with an item whose data says closed, whatever an entry lists
WAITING_COLLECTIONS = ("items", "answers", "groups", "asks", "meta", RECEIPTS)  # what the waiting page's database holds


def artifacts(root):
    """[{id, role, links, collections, export}] from the "artifacts" key of `root`'s extras file, in order; []
    for a repo with no extras file or no key. `export` is required: the entry's git path, or false. `collections` is
    filled in for the waiting-page role, as the six waiting collections; any other role needs its own `collections`. A page-only entry (any other role, `"collections": []`) exports its page
    and files and no database; an empty list is refused on the waiting-page role, and a missing key on any other. An entry with `"export": false` (never the waiting-page role) is held and never exported: it needs
    no collections and reads with `export` False and `collections` []. LayoutError, naming the entry by its id, for an email, or a label `is_account_uuid` refuses, as an account label, a
    repeated id, an id over 32 characters, a link url that is no artifact link, an entry-level `url` or `account`, a second waiting-page role or an unsafe path."""
    return _registry(root, _repo_keys(root).get(ARTIFACTS), _extras(root))


def _links(found, where):
    """The checked `links` of one entry: a list of {account, url}, one per account label, in order. `where` names
    the entry. LayoutError for a value that is no list, a link that is no object with just those two keys, a url that
    is no claude.ai artifact link with an id, an account that is no plain label (never an email, nor a label `is_account_uuid` refuses) or two links for one
    account. The remedy names `links`."""
    if not isinstance(found, list):
        raise LayoutError("%s: links is not a list of {account, url}, one per account" % where)
    seen, out = set(), []
    for number, link in enumerate(found, 1):
        at = "%s link %d" % (where, number)
        if not isinstance(link, dict) or set(link) != {"account", "url"}:
            raise LayoutError("%s: not an object with account and url, in links" % at)
        account, url = link["account"], link["url"]
        if (not isinstance(account, str) or not account.strip() or account != account.strip() or "@" in account
                or is_account_uuid(account)):
            raise LayoutError("%s: account is not a plain label, and never an email or an account UUID, in links" % at)
        if not isinstance(url, str) or not ARTIFACT_URL.fullmatch(url):
            raise LayoutError("%s: url is not a claude.ai artifact link with an id, in links" % at)
        if account in seen:
            raise LayoutError("%s: two links for account %s, in links" % (at, account))
        seen.add(account)
        out.append({"account": account, "url": url})
    return out


def _registry(root, found, where):
    """artifacts(root) for the "artifacts" value `found`, read from `where` (a path, or a ref and path in an error)."""
    if found is None:
        return []
    if not isinstance(found, list):
        raise LayoutError("%s: %s is not a list" % (where, ARTIFACTS))
    seen, out = set(), []
    for number, item in enumerate(found, 1):
        label = "%s entry %d (%s)" % (ARTIFACTS, number, item.get("id") if isinstance(item, dict) else item)
        if not isinstance(item, dict):
            raise LayoutError("%s: %s is not an object" % (where, label))
        entry_id = item.get("id")
        if not isinstance(entry_id, str) or not ARTIFACT_ID.fullmatch(entry_id):
            raise LayoutError("%s: %s id is not 1 to 32 characters of A-Z a-z 0-9 _ -" % (where, label))
        if entry_id in seen:
            raise LayoutError("%s: %s id %s appears twice" % (where, label, entry_id))
        seen.add(entry_id)
        stale = [key for key in ("url", "account") if key in item]
        if stale:
            raise LayoutError("%s: %s (id %s) still has %s; move %s into links, a list of {account, url}"
                              % (where, label, entry_id, " and ".join(stale), "it" if len(stale) == 1 else "them"))
        role = item.get("role")
        if not isinstance(role, str) or not ROLE.fullmatch(role):
            raise LayoutError("%s: %s (id %s) role is not a lowercase slug" % (where, label, entry_id))
        links = _links(item.get("links"), "%s: %s (id %s)" % (where, label, entry_id))
        no_export = item.get("export") is False  # the repo holds the page and never exports it: no collections, no path
        if no_export and role == WAITING_ROLE:  # the waiting page is the one entry a session must always export
            raise LayoutError("%s: %s (id %s) is the waiting page and cannot be held with export false" % (where, label, entry_id))
        if "export" not in item:
            raise LayoutError("%s: %s (id %s) has no export: give its git path, or false to hold it" % (where, label, entry_id))
        if "collections" in item:
            names = item["collections"]
            if not isinstance(names, list) or (not names and role == WAITING_ROLE) or len(set(names)) != len(names) \
                    or not all(isinstance(n, str) and COLLECTION.fullmatch(n) for n in names):
                raise LayoutError("%s: %s (id %s) collections is not a list of distinct collection names" % (where, label, entry_id))
        elif no_export:
            names = []
        elif role == WAITING_ROLE:
            names = list(WAITING_COLLECTIONS)
        else:
            raise LayoutError("%s: %s (id %s) has no collections to export" % (where, label, entry_id))
        if role == WAITING_ROLE and RECEIPTS not in names:  # an entry listing the old five still exports receipts
            names = list(names) + [RECEIPTS]
        if no_export:
            target = False
        else:
            target = item["export"]
            if not isinstance(target, str) or not target.strip("/") or target != target.strip():
                raise LayoutError("%s: %s (id %s) export is not a path" % (where, label, entry_id))
            target = _safe(target, "%s: %s (id %s) export" % (where, label, entry_id)).strip("/")
        entry = dict(item, links=links, collections=list(names), export=target)
        out.append(entry)
    if sum(1 for e in out if e["role"] == WAITING_ROLE) > 1:
        raise LayoutError("%s: %s holds more than one entry with the role %s" % (where, ARTIFACTS, WAITING_ROLE))
    return out


def _default_branch_extras(root):
    """The extras file of `root` as read from the repo's default branch, (dict, "<ref>:<path>"), else None. For a
    checkout that holds no extras file of its own, such as a worktree on the record branch. It reads origin/HEAD's
    branch, else origin/main, from the ref alone: no checkout moves and no fetch runs. None for no extras path, no
    such ref, a git error or a hang, and for a file that does not parse. Its `git show` stops on a hang
    (hooks/git_reads.py `silence_window`: the hook's window unless the caller set one).
    Cost: at most two `git show` processes per call (the second only when origin/HEAD does not resolve), and
    only when the checkout holds no extras file. The hang stop writes temp files per `git show`."""
    where = layout().get("extras")
    if not where:
        return None
    for ref in ("origin/HEAD", "origin/main"):
        try:
            done = _nowindow_run(["git", "-C", root, "show", "%s:%s" % (ref, where)], capture_output=True,
                                 stdin=subprocess.DEVNULL)
            if done.returncode == 0:
                return _parse(done.stdout.decode("utf-8"), "%s:%s" % (ref, where)), "%s:%s" % (ref, where)
        except (OSError, ValueError, subprocess.SubprocessError, LayoutError, ImportError):
            continue
    return None


PROTECTED_PATHS = "protected-paths"  # the extras key: a list of {path, why}, the paths a session may not write


def protected_paths(root):
    """[{path, why}] from the "protected-paths" key of `root`'s extras file, in order; [] for a repo with no
    extras file or no key. `path` is a repo-relative POSIX prefix: a trailing slash names a folder, any other path
    one file. `why` is the one line the guard quotes when it refuses a write (decision protected-path).
    LayoutError, naming the key and the entry, for a list that is no list, an entry that is no object, a path
    that is no non-empty string or lies outside the repo, or a missing or empty why."""
    found = _repo_keys(root).get(PROTECTED_PATHS)
    if found is None:
        return []
    where = _extras(root)
    if not isinstance(found, list):
        raise LayoutError("%s: %s is not a list" % (where, PROTECTED_PATHS))
    out = []
    for number, item in enumerate(found, 1):
        shown = item.get("path") if isinstance(item, dict) else item
        label = "%s: %s entry %d (%s)" % (where, PROTECTED_PATHS, number, shown)
        if not isinstance(item, dict):
            raise LayoutError("%s is not an object with a path and a why" % label)
        entry_path, why = item.get("path"), item.get("why")
        if not isinstance(entry_path, str) or not entry_path.strip("/\\"):
            raise LayoutError("%s has no path" % label)
        if not isinstance(why, str) or not why.strip():
            raise LayoutError("%s has no why: say in one line why a session may not write it" % label)
        out.append({"path": _safe(entry_path, label), "why": why})
    return out


def _page_in(root, keys, where):
    """The waiting page links held by the extras dict `keys` (read from `where`), [{account, url}]: the links of the
    registry entry whose role is "waiting-page"; with none, the old "waiting-page" key as one link with account ""; else []."""
    for entry in _registry(root, keys.get(ARTIFACTS), where):
        if entry["role"] == WAITING_ROLE and entry["links"]:
            return entry["links"]
    found = keys.get(WAITING_PAGE)
    return [] if found is None else [{"account": "", "url": _artifact_link(found, where)}]


def page_links_in(root, text, where):
    """The waiting page links the extras file text `text`, read from `where`, names (_page_in), for a caller that read
    the file itself and must tell a file it cannot read from one with no page. LayoutError for a text that is no extras
    file."""
    return _page_in(root, _parse(text, where, True), where)


def _from_page_extras(root, read, none):
    """`read(root, keys, where)` over the extras that hold `root`'s waiting page, else `none`. A checkout with no extras
    file reads the default branch's (_default_branch_extras); its own file always wins. A ref's file that `read` refuses
    is `none`."""
    if has_extras(root):
        return read(root, _read(_extras(root), True), _extras(root))
    held = _default_branch_extras(root)
    if held is None:
        return none
    try:
        return read(root, *held)
    except LayoutError:
        return none


def _page_links(root):
    """The waiting page links of `root`, [] when it has no page (_from_page_extras)."""
    return _from_page_extras(root, _page_in, [])


ACCOUNT_ENV = "CLAUDE_CODE_ACCOUNT_UUID"  # the environment value that names the session's account
ACCOUNT_LABELS = "account-labels.json"  # {account UUID: label}, in the config folder, never in a checkout
_PROBE_URL = "https://claude.ai/artifact/x"  # a valid link, so _links checks only the label


def _account_labels_path():
    """The account label map's path: under CLAUDE_CONFIG_DIR, else ~/.claude."""
    return os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude"), ACCOUNT_LABELS)


def _account_labels():
    """The account label map as a dict: {} when there is no file. ValueError when the file is no JSON object."""
    try:
        with open(_account_labels_path(), encoding="utf-8") as handle:
            found = json.load(handle)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as err:  # ValueError covers bad JSON and bad UTF-8
        raise ValueError(str(err))
    if not isinstance(found, dict):
        raise ValueError("%s is not a JSON object" % ACCOUNT_LABELS)
    return found


def session_account():
    """The account label of this session, from its UUID in CLAUDE_CODE_ACCOUNT_UUID looked up in account-labels.json;
    None when there is no UUID, no map, a map that cannot be read, no entry for the UUID, or a label that is no plain
    label (the rule _links holds). Never reads ~/.claude.json."""
    uuid = os.environ.get(ACCOUNT_ENV)
    if not uuid:
        return None
    try:
        label = _account_labels().get(uuid)
        _links([{"account": label, "url": _PROBE_URL}], ACCOUNT_LABELS)
    except (ValueError, LayoutError):
        return None
    return label


def set_account_label(label):
    """Record this session's account: its UUID maps to `label` in account-labels.json, other entries kept. LayoutError
    when the session has no UUID, `label` is no plain label (never an email, nor a label `is_account_uuid` refuses), or the map cannot be read (it is not
    overwritten). OSError when it cannot be written."""
    uuid = os.environ.get(ACCOUNT_ENV)
    if not uuid:
        raise LayoutError("%s is not set, so this session's account is unknown" % ACCOUNT_ENV)
    _links([{"account": label, "url": _PROBE_URL}], "account-label")
    try:
        labels = _account_labels()
    except ValueError as err:
        raise LayoutError("%s: %s; fix or remove it first" % (_account_labels_path(), err))
    labels[uuid] = label
    target = _account_labels_path()
    os.makedirs(os.path.dirname(target), exist_ok=True)
    scratch = "%s.%d.tmp" % (target, os.getpid())
    with open(scratch, "w", encoding="utf-8") as handle:
        json.dump(labels, handle, indent=2)
        handle.write("\n")
    os.replace(scratch, target)


def link_for_account(links, account):
    """The url of the link in `links` ([{account, url}]) whose account label equals `account` exactly, else None.
    The one home of "the link of this account": waiting_page, set_waiting_page and export_page's --account filter
    call it. It never falls back to another link: what a missing link means is the caller's choice."""
    return next((link["url"] for link in links if link["account"] == account), None)


def waiting_page(root, account=None, hosted=True):
    """The URL of the waiting page of `root` (skill waiting-page): its hosted address when it has one (hosted_page),
    else the link of `account` in the registry entry whose role is "waiting-page", else its first link. An entry with no links falls through to the old "waiting-page" key. With no
    `account` it is the link of this session's account (session_account()), else the first link. Read from the extras file,
    mark or not; see _page_links for a checkout with none.
    "unknown" when the repo has no page: a repo with no page is not an error. `hosted=False` leaves the hosted address
    out and reads no page mark, for a caller that asks hosted_page only once it has something to say."""
    address = hosted_page(root) if hosted else None
    if address:
        return address
    links = _page_links(root)
    if not links:
        return "unknown"
    if account is None:
        account = session_account()
    found = link_for_account(links, account)
    return links[0]["url"] if found is None else found


def set_waiting_page(root, url, account):
    """Write the waiting page URL into `root`'s extras file, creating the file when missing. A registry entry with the
    role "waiting-page" gets the link of `account` set: replaced when that account has one, in place, else added first. A read with no account returns this session's account link when the session map names one (session_account()), else the first link, which is the account added last.
    True when that changed the file, False when the account's link already names the same artifact. With no such entry, the
    old "waiting-page" key is written once: True when it wrote; False when the key is already set (a null value is unset),
    with the file left byte-identical. LayoutError when `url` is not an artifact link with an id, or `account` is no plain label
    (never an email, nor a label `is_account_uuid` refuses). No other key is written, "rolled-out" least of all."""
    _artifact_link(url, _extras(root))
    if not ARTIFACT_URL.fullmatch(url):
        raise LayoutError("%s: %s %r is not a claude.ai artifact link with an id" % (_extras(root), WAITING_PAGE, url))
    _links([{"account": account, "url": url}], "%s: set-waiting-page" % _extras(root))
    if has_extras(root):
        data = _read(_extras(root), True)
        found = artifacts(root)
        held = next((e for e in found if e["role"] == WAITING_ROLE), None)
        if held is not None:
            links = data[ARTIFACTS][[e["id"] for e in found].index(held["id"])]["links"]
            same = next((link for link in links if link_for_account([link], account) is not None), None)
            if same is None:
                links.insert(0, {"account": account, "url": url})
            elif artifact_id(same["url"]) == artifact_id(url):
                return False
            else:
                same["url"] = url
        elif data.get(WAITING_PAGE) is not None:
            return False
        else:
            data[WAITING_PAGE] = url
    else:
        data = {"kinds": {}, WAITING_PAGE: url}
    os.makedirs(os.path.dirname(_extras(root)), exist_ok=True)
    with open(_extras(root), "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
        handle.write("\n")
    return True


RECORD_BRANCH = "record-branch"  # the extras key: the branch that holds this worktree's record
DEFAULT_RECORD_BRANCH = "roadmap"


def record_branch(root):
    """The record branch of `root` from its extras file: the "record-branch" key, else "roadmap". A fork
    worktree sets its own. LayoutError when the key is not a plain git branch name."""
    keys = _repo_keys(root)
    if RECORD_BRANCH not in keys:
        return DEFAULT_RECORD_BRANCH
    found = keys[RECORD_BRANCH]
    if (not isinstance(found, str) or not re.fullmatch(r"[A-Za-z0-9._][A-Za-z0-9._/-]*", found)
            or ".." in found or "//" in found or found.endswith(("/", ".lock"))):
        raise BranchNameError("%s: %s %r is not a branch name" % (_extras(root), RECORD_BRANCH, found))
    return found


WAITING_PAGE_COLOUR = "waiting-page-colour"  # the extras key: the page's colour, #rrggbb
WAITING_PAGE_ICON = "waiting-page-icon"  # the extras key: the page's icon file, a path inside the repo
PAGE_WRITER_KEY = "page-writer"  # the extras key: the session id of the page's writer
PARENT_TARGETS = frozenset({"@parent", "parent"})  # send targets that name the parent, never a session id


PAGE_WRITER_NONE = frozenset({"none", "n/a"})  # the key values, compared lowercased, that say the repo has no page writer


def page_writer_is_none(root):
    """True when the extras file of `root` sets the "page-writer" key to an explicit not-applicable value
    (PAGE_WRITER_NONE, any case): the repo has no page writer. False for a missing or null key, which means the
    writer is unknown, and for any other value."""
    found = _repo_keys(root).get(PAGE_WRITER_KEY)
    return isinstance(found, str) and found.lower() in PAGE_WRITER_NONE


def page_writer_key(root):
    """The session id of the waiting page's writer from the extras file of `root`; None when the key is missing,
    null, not a string, blank, padded with whitespace, a parent alias (PARENT_TARGETS) or a not-applicable value
    (`page_writer_is_none` tells that from a missing key). A session id is a claim, not checked past that."""
    found = _repo_keys(root).get(PAGE_WRITER_KEY)
    if (not isinstance(found, str) or not found or found != found.strip() or found in PARENT_TARGETS
            or found.lower() in PAGE_WRITER_NONE or found.lower() == "null"):
        return None
    return found


def waiting_page_colour(root):
    """The waiting page colour of `root` from its extras file, lowercased; None when unset. LayoutError
    when it is not #rrggbb, so a caller never guesses one."""
    found = _repo_keys(root).get(WAITING_PAGE_COLOUR)
    if found is None:
        return None
    if not isinstance(found, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", found):
        raise LayoutError("%s: %s %r is not #rrggbb" % (_extras(root), WAITING_PAGE_COLOUR, found))
    return found.lower()


def waiting_page_icon(root):
    """The path, relative to `root`, of its waiting page icon from its extras file; None when unset.
    LayoutError when it is not a path inside the repo. The file itself is the caller's to read."""
    found = _repo_keys(root).get(WAITING_PAGE_ICON)
    if found is None:
        return None
    where = "%s: %s" % (_extras(root), WAITING_PAGE_ICON)
    if not isinstance(found, str) or not found.strip("/ ") or found != found.strip():
        raise LayoutError("%s %r is not a path" % (where, found))
    return _safe(found, where)


def live_pages(roots):
    """[(owner, url)] for every root in `roots` that has a waiting page, in order: the one list of
    live waiting pages (skill waiting-page). A repo with several links gives one pair per link, in the entry's
    order and consecutive, so the caller can judge the repo from the links it could read. The owner is the repo's
    folder name. A root with no page is left out, because it has none; a bad link is a LayoutError."""
    found = []
    for root in roots:
        root = os.path.abspath(root)
        found.extend((os.path.basename(root), link["url"]) for link in _page_links(root))
    return found


def _repo_keys(root):
    """The extras file of `root` as a dict, or {} when the repo has none."""
    return _read(_extras(root), True) if has_extras(root) else {}


def _named(root, key, table):
    """The value of extras key `key` when it names an entry of layout table `table`, None when unset.
    LayoutError when it names no entry."""
    found = _repo_keys(root).get(key)
    if found is None:
        return None
    if not isinstance(found, str) or found not in layout().get(table, {}):
        raise LayoutError("%s: %s %r is not one of %s" % (_extras(root), key, found, ", ".join(layout().get(table, {}))))
    return found


def devices(root):
    """[{id, name, size}] for the repo at `root`, first device first: the repo's own "devices" list, else
    the default order of its "kind". None (printed as `unknown`) when the repo names neither. A size is
    None until a written source gives it (lint/layout.json, "devices"): no size is ever guessed."""
    keys, table = _repo_keys(root), layout().get("devices", {})
    listed = keys.get("devices")
    kind = _named(root, "kind", "app-kinds")
    if listed is None:
        if kind is None:
            return None
        listed = layout()["app-kinds"][kind]["devices"]
    if not isinstance(listed, list) or not listed or any(item not in table for item in listed):
        raise LayoutError("%s: devices is not a list of %s" % (_extras(root), ", ".join(table)))
    return [dict(table[item], id=item) for item in listed]


PRIVACY_SLOT = "{privacy-stance}"  # an act that is this slot reads as the "privacy-stance" line, so each level holds no copy


def privacy_stance():
    """The owner's stance on what is private, one line: the "privacy-stance" key of lint/layout.json, its one home (decision
    public-paths-no-scrub). Each caution level prints it, and hooks/privacy_stance.py judges by it."""
    line = layout().get("privacy-stance")
    if not isinstance(line, str) or not line.strip():
        raise LayoutError("%s: no privacy-stance line" % LAYOUT_FILE)
    return line


def caution(root):
    """{level, facts, acts} for the repo at `root`: its "caution" key, else the level its "visibility"
    key maps to. A missing, non-string, "default" or unmapped visibility resolves to the layout's default,
    "unknown", never to "public". The visibility source is a key in the extras file, so it reads offline."""
    level = _named(root, "caution", "cautions")
    if level is None:
        by, seen = layout().get("visibility-caution", {}), _repo_keys(root).get("visibility")
        level = by.get(seen, by["default"]) if isinstance(seen, str) and seen != "default" else by["default"]
        if level not in layout().get("cautions", {}):
            raise LayoutError("%s: visibility-caution maps to no caution level" % LAYOUT_FILE)
    found = layout()["cautions"][level]
    acts = [privacy_stance() if act == PRIVACY_SLOT else act for act in found["acts"]]
    return {"level": level, "facts": list(found["facts"]), "acts": acts}


def describe_devices(root):
    """The text `layout.py devices` prints: one device per line, the first one drawn first."""
    found = devices(root)
    if found is None:
        return "unknown"
    return "\n".join("%s: %s; size %s" % (d["id"], d["name"], _size(d.get("size"))) for d in found)


def _size(size):
    if size is None:
        return "not written"
    return "%s (%s)" % (size.get("text", ""), size["source"])


UNKNOWN_CAUTION_LINE = "caution: unknown, the level could not be read"  # hooks/session_start.sh prints the same line when the read fails


def describe_caution(root, printed="", share=1, prefix=""):
    """The text `layout.py caution` prints, and session start prints: the level, its facts, its acts.
    The facts and acts are lists in lint/layout.json, and each edit there can add lines, with no limit on their count. Plain stdout has one cap for the whole start (the stdout row of hooks/limits.json), so
    hook_text.fit cuts the facts and acts to the room PRINTED leaves, one SHARE of it: the level line stays, then the first
    lines, then a last line naming lint/layout.json. PREFIX opens each line but the last, as session start's "repo ", and
    counts against the room. Without hook_text the text prints whole."""
    found = caution(root)
    first = UNKNOWN_CAUTION_LINE if found["level"] == "unknown" else "caution: " + found["level"]
    items = ["fact: " + f for f in found["facts"]] + ["act: " + a for a in found["acts"]]
    try:
        hooks = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "hooks")
        if hooks not in sys.path:
            sys.path.append(hooks)
        import hook_text
        # print() ends the text with a newline, which counts as printed too.
        return hook_text.fit(prefix + first, [prefix + item for item in items], "",
                             "%s, cautions, %s" % (LAYOUT_FILE, found["level"]), "stdout",
                             printed=printed + "\n", share=share)
    except Exception:  # a cut that cannot run must not hide the caution
        return "\n".join([prefix + first] + [prefix + item for item in items])


SHARED_RESOURCES = "shared-resources"  # the extras key: [{name, owner, preflight, holds}]


def shared_resources(root):
    """[{name, owner, preflight, holds}] from the "shared-resources" key of `root`'s extras file, [] when
    it has none. owner is `<gh-owner>/<repo>`; preflight and holds are paths inside the owner repo. When
    `root` is the owner, its preflight file must exist. LayoutError names the extras file and the entry."""
    where = layout().get("extras", "")  # from the root: an error is quoted where a machine's own paths must not go
    try:
        found = _repo_keys(root).get(SHARED_RESOURCES)
    except LayoutError as err:
        raise LayoutError(str(err).replace(_extras(root), where)) from err
    if found is None:
        return []
    if not isinstance(found, list):
        raise LayoutError("%s: %s is not a list" % (where, SHARED_RESOURCES))
    names = set()
    for number, item in enumerate(found, 1):
        label = "%s entry %d (%s)" % (SHARED_RESOURCES, number, item.get("name") if isinstance(item, dict) else item)
        if not isinstance(item, dict):
            raise LayoutError("%s: %s is not an object" % (where, label))
        for field in ("name", "owner", "preflight") + (("holds",) if "holds" in item else ()):
            if not isinstance(item.get(field), str) or not item[field].strip("/ "):
                raise LayoutError("%s: %s has no %s" % (where, label, field))
        if item["name"] in names:
            raise LayoutError("%s: %s name appears twice" % (where, label))
        names.add(item["name"])
        if not re.fullmatch(r"[^/\s]+/[^/\s]+", item["owner"]) or item["owner"].endswith(".git"):
            raise LayoutError("%s: %s owner %r is not <owner>/<repo>" % (where, label, item["owner"]))
        for field in ("preflight", "holds"):
            if field in item:
                if item[field] != item[field].strip():
                    raise LayoutError("%s: %s %s has whitespace around it" % (where, label, field))
                _safe(item[field], "%s: %s %s" % (where, label, field))
        if repo_name(root) == item["owner"].lower() and not os.path.isfile(os.path.join(root, *item["preflight"].split("/"))):
            raise LayoutError("%s: %s preflight %s is missing in the owner repo" % (where, label, item["preflight"]))
    return found


# ---------------------------------------------------------------------------- mockup homes
#
# Decision mockup-home. A mockup that a waiting item or a roadmap step names is a repo path under the design folder,
# and version control holds it. This is the one home of the path (rule building-allow-list-is-the-constant): the guard
# (hooks/question_form.py) and the roadmap build (skills/roadmap/build.py) import it and keep no copy. That origin holds
# the file is the build's check (build.py mockup_on_origin); the guard judges shape only.
URL_FORM = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*://")
WIN_DRIVE = re.compile(r"^[A-Za-z]:")


def _owner_home(home):
    """`home` as text, else this machine's home read now (HOME), else None when it cannot be told."""
    found = str(home) if home is not None else os.path.expanduser("~")
    return None if found in ("", "~") else found


def mockup_homes(root):
    """The folders a mockup may sit in, as a tuple of paths: the repo's design folder inside the checkout. Reads no
    file and starts no process."""
    return (os.path.join(root, *path(root, "design").split("/")),)


def mockup_home_words(root):
    """The mockup home as a sentence shows it, with no absolute path."""
    return "%s/<file>, committed to git" % path(root, "design")


def _flavour(*texts):
    """ntpath when any text is a Windows form (a drive letter or a backslash), else posixpath."""
    return ntpath if any(t and (WIN_DRIVE.match(t) or "\\" in t) for t in texts) else posixpath


def _parts(mod, text):
    """The parts of `text` with `.` and `..` folded out, in `mod`'s form. A `..` that escapes the start stays."""
    return tuple(part for part in re.split(r"[\\/]+", mod.normpath(text)) if part and part != ".")


def _is_absolute(mod, text):
    return bool(WIN_DRIVE.match(text)) or text.startswith(("/", "\\")) or mod.isabs(text)


def _below(parts, home, fold):
    """The parts of `parts` below `home` (both tuples of parts), or None when `parts` is not strictly below it."""
    head = parts[:len(home)]
    same = [p.casefold() for p in head] == [p.casefold() for p in home] if fold else head == home
    return parts[len(home):] if same and len(parts) > len(home) else None


def mockup_file(root, file, home=None):
    """(path, why) for a mockup `file`. path is the file as this machine reads it (`~` expanded, a relative file
    joined to `root`, `.` and `..` folded) when it sits under the design folder. Else path is None and why is
    "empty" (no file), "url", "folder" (the text ends in a slash) or "outside". A Windows form reads in any case, with
    either slash. Starts no process."""
    if not isinstance(file, str) or not file.strip():
        return None, "empty"
    file = file.strip()
    if URL_FORM.match(file):
        return None, "url"
    if file.endswith(("/", "\\")):
        return None, "folder"
    design = mockup_homes(root)[0]
    owner = _owner_home(home)
    mod = _flavour(file, owner)
    if file == "~" or file.startswith(("~/", "~\\")):
        if owner is None:
            return None, "outside"
        file = mod.join(owner, file[2:])
    elif not _is_absolute(mod, file):
        file = mod.join(root, file)
    if _below(_parts(mod, file), _parts(mod, design), mod is ntpath) is not None:
        return mod.normpath(file), None
    return None, "outside"


def mockup_home_problem(root, file, home=None):
    """None when `file` sits in the design folder of the repo at `root`, else one sentence that says why not and
    names the folder. The guard prints it, so it holds no absolute path."""
    found, why = mockup_file(root, file, home)
    if found:
        return None
    cause = {"empty": "has no file", "url": "is a link, and a link does not stay with the repo",
             "folder": "is a folder, and a folder holds no mockup"}.get(
        why, "is outside the design folder")
    return "the design's `file` %s. Keep the mockup in %s, and put its path in `file`." % (cause, mockup_home_words(root))


def folders(root, flag):
    """The paths in `root` of each kind whose `flag` (record, listed, capability) is true, in layout order."""
    return tuple(path(root, name) for name, kind in kinds(root).items() if kind.get(flag))


def note_dir(root):
    """The note folder of `root` with its trailing slash. Raises LayoutError when the layout cannot be read."""
    return path(root, "notes") + "/"


def fill_note_paths(root, text):
    """`text` with {folder} (the note folder, with its slash) and {old} (the old notes file) filled from `root`'s layout.
    The one filler for the agent-facing note rules (lint/check_record_slugs.py AGENT_FORM_RULES)."""
    return text.replace("{folder}", note_dir(root)).replace("{old}", path(root, "debt-notes"))


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    import sys
    # python3 lint/layout.py path <root> <kind>: one path, for a shell step.
    # python3 lint/layout.py waiting-page <root>: the page URL, or "unknown".
    # Pages of several repos: live_pages(roots), read by skills/waiting-page/stale_pages.py.
    # python3 lint/layout.py devices <root>: the repo's devices, first drawn first, or "unknown".
    # python3 lint/layout.py caution <root>: the repo's caution level with its facts and acts.
    # python3 lint/layout.py shared-resources <root>: the repo's shared machines as JSON, [] when none.
    # python3 lint/layout.py artifacts <root>: the repo's artifact registry as JSON, [] when none.
    # python3 lint/layout.py record-branch <root>: the record branch's name, with no newline, since a shell step reads it
    # as a ref name and a Windows newline would stay on it. Exit 1, nothing on stdout, when record_branch() cannot tell.
    # python3 lint/layout.py set-waiting-page <root> <url> [<label>]: set the link of that account label (with no
    # label, this session's: session_account()) on the waiting page entry in the extras file of <root>, or write the
    # old key once when there is no entry. Exit 0 wrote it; 1 already set (prints the URL); 2 bad URL, bad or
    # unresolved account label, or unreadable or unwritable file.
    # python3 lint/layout.py account-label <label>: record this session's account UUID as <label> in
    # account-labels.json under the config folder. Exit 0 wrote it; 2 no UUID, bad label, or unreadable or unwritable map.
    ROOT_VERBS = (WAITING_PAGE, "devices", "caution", SHARED_RESOURCES, ARTIFACTS)
    ROOT_VERBS += (RECORD_BRANCH,)
    if len(sys.argv) == 3 and sys.argv[1] == "account-label":
        try:
            set_account_label(sys.argv[2])
            sys.exit(0)
        except (LayoutError, OSError) as err:
            print("layout: %s" % err, file=sys.stderr)
            sys.exit(2)
    if len(sys.argv) in (4, 5) and sys.argv[1] == "set-waiting-page":
        try:
            here = os.path.abspath(sys.argv[2])
            account = sys.argv[4] if len(sys.argv) == 5 else session_account()
            if account is None:
                raise LayoutError("no account label given, and this session's account has no label (run `account-label <label>`)")
            if set_waiting_page(here, sys.argv[3], account):
                sys.exit(0)
            with _outside_hook():
                print(waiting_page(here, account))
            sys.exit(1)
        except (LayoutError, OSError) as err:
            print("layout: %s" % err, file=sys.stderr)
            sys.exit(2)
    seen, share, prefix = "", 1, ""
    if len(sys.argv) == 5 and sys.argv[1] == "caution":
        # `layout.py caution <root> <share> <prefix>`: stdin holds the text session start printed already (hook_text.fit printed=, share=).
        try:
            seen, share, prefix = sys.stdin.buffer.read().decode("utf-8", "replace"), int(sys.argv[3]), sys.argv[4]
        except ValueError:
            sys.exit("usage: layout.py caution <root> <share> <prefix>")
        sys.argv = sys.argv[:3]
    if not (len(sys.argv) == 4 and sys.argv[1] == "path" or len(sys.argv) == 3 and sys.argv[1] in ROOT_VERBS):
        sys.exit("usage: layout.py path <root> <kind> | layout.py waiting-page|devices|caution|shared-resources|artifacts|record-branch <root> | layout.py set-waiting-page <root> <url> [<label>] | layout.py account-label <label>")
    try:
        here = os.path.abspath(sys.argv[2])
        if sys.argv[1] == WAITING_PAGE:
            with _outside_hook():
                print(waiting_page(here))
        elif sys.argv[1] == "devices":
            print(describe_devices(here))
        elif sys.argv[1] == "caution":
            print(describe_caution(here, seen, share, prefix))
        elif sys.argv[1] == SHARED_RESOURCES:
            print(json.dumps(shared_resources(here)))
        elif sys.argv[1] == ARTIFACTS:
            print(json.dumps(artifacts(here)))
        elif sys.argv[1] == RECORD_BRANCH:
            sys.stdout.write(record_branch(here))
        else:
            print(path(here, sys.argv[3]))
    except (LayoutError, KeyError) as err:
        sys.exit("layout: %s" % err)
