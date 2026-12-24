"""The files ste_lint reads as screen text, and which of a repo's files are app screen files. This module imports
nothing at load, so a caller can read the lists without loading ste_lint.py."""

# The files ste_lint has a screen-text reader for.
UI_SUFFIXES = {".tsx", ".jsx", ".html", ".vue", ".astro", ".swift", ".strings", ".xcstrings"}
# Screen files include a kind with no reader, Svelte. compliance_probes and the merge tool's type labels read this one set.
SCREEN_SUFFIXES = set(UI_SUFFIXES) | {".svelte"}


def screen_files(root, files):
    """The app screen files among `files`, the tracked paths of `root`: a screen suffix, outside `docs/`, dot-folders,
    tests and the paths `.ste-lint-exclude` names. An exclude file that cannot be read raises."""
    import os
    import sys
    here = os.path.dirname(os.path.realpath(__file__))
    for folder in (here, os.path.join(here, "..", "hooks")):
        if folder not in sys.path:
            sys.path.append(folder)
    from guard_paths import is_test_rel  # the one home of a test path
    from stale_cites import exclude_patterns  # the one home of reading .ste-lint-exclude
    excludes = exclude_patterns(root)
    return [f for f in files
            if os.path.splitext(f)[1].lower() in SCREEN_SUFFIXES
            and not f.startswith("docs/")
            and not any(part.startswith(".") for part in f.split("/")[:-1])
            and not is_test_rel(f)
            and not any(rx.match(f) for rx in excludes)]
