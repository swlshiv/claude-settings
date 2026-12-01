"""The file suffixes ste_lint reads as front-end copy. This module imports nothing, so
a caller can read the list without loading ste_lint.py."""

UI_SUFFIXES = {".tsx", ".jsx", ".html", ".vue"}
# Screen files beyond the copy suffixes: SwiftUI, Astro and Svelte views. compliance_probes and the merge tool's type labels read this one set.
SCREEN_SUFFIXES = set(UI_SUFFIXES) | {".swift", ".astro", ".svelte"}
