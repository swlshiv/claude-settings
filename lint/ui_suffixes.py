"""The files ste_lint reads as screen text, and which of a repo's files are app screen files. This module imports
nothing at load, so a caller can read the lists without loading ste_lint.py.

Run as `ui_suffixes.py <root> <list>...`, it cuts each NUL-separated list of paths down to the Markdown and the app
screen files, in place. actions/ste-lint/run.sh runs it for the default changed scope."""

# The files ste_lint has a screen-text reader for.
UI_SUFFIXES = {".tsx", ".jsx", ".html", ".vue", ".astro", ".swift", ".strings", ".xcstrings"}
# Screen files include a kind with no reader, Svelte. compliance_probes and the merge tool's type labels read this one set.
SCREEN_SUFFIXES = set(UI_SUFFIXES) | {".svelte"}


def has_reader(path):
    """True for a file ste_lint reads as screen text: a UI_SUFFIXES kind, or an Info.plist, for its usage text."""
    name = path.replace("\\", "/").rsplit("/", 1)[-1]
    return name.endswith("Info.plist") or any(name.lower().endswith(suffix) for suffix in UI_SUFFIXES)


def no_reader(path):
    """True for a screen file that ste_lint has no reader for (Svelte)."""
    return not has_reader(path) and any(path.lower().endswith(suffix) for suffix in SCREEN_SUFFIXES)


# Plain script files: no screen file, but the text a text sink takes in one is screen text (ste_lint.SCRIPT_SINK).
SCRIPT_UI_SUFFIXES = (".js", ".mjs", ".cjs", ".ts")


def screen_files(root, files, excluded=True):
    """The app screen files among `files`, the tracked paths of `root`: a file with a reader or a screen suffix."""
    return [f for f in app_files(root, files, excluded)
            if has_reader(f) or any(f.lower().endswith(suffix) for suffix in SCREEN_SUFFIXES)]


def app_files(root, files, excluded=True):
    """The paths of `files` that are the app's own: outside `docs/`, dot-folders, tests and the paths
    `.ste-lint-exclude` names. An exclude file that cannot be read raises. `excluded` False keeps the excluded paths."""
    import os
    import sys
    here = os.path.dirname(os.path.realpath(__file__))
    for folder in (here, os.path.join(here, "..", "hooks")):
        if folder not in sys.path:
            sys.path.append(folder)
    from guard_paths import is_test_rel  # the one home of a test path
    from stale_cites import exclude_patterns  # the one home of reading .ste-lint-exclude
    excludes = exclude_patterns(root) if excluded else []
    return [f for f in files
            if not f.startswith("docs/")
            and not any(part.startswith(".") for part in f.split("/")[:-1])
            and not is_test_rel(f)
            and not any(rx.match(f) for rx in excludes)]


def main(argv):
    import os
    for name in argv[1:]:
        with open(name, "rb") as handle:
            paths = [os.fsdecode(p) for p in handle.read().split(b"\0") if p]
        shown = set(screen_files(argv[0], paths))
        with open(name, "wb") as handle:
            handle.write(b"".join(os.fsencode(p) + b"\0" for p in paths if p.endswith(".md") or p in shown))


if __name__ == "__main__":
    import os
    import sys
    sys.path.append(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "hooks"))
    from utf8_streams import force_utf8_streams  # the one home of the UTF-8 stream switch
    force_utf8_streams()
    main(sys.argv[1:])
