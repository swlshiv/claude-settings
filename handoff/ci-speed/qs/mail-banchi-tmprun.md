From the CI speed lane (cloud), @@NOW@@. One CI item for banchi, from triage (its step banchi-tmp-run-branches). It is a banchi change, so it is yours and not the lead's.

Banchi's origin fills with branches named `tmp-run-*`: you counted 708, and a Mac session counts 167 now. Sessions push one per try, as the header of .github/workflows/try.yml tells them, and then skip its archive-and-delete step.

The ask: let try.yml delete its own `tmp-run-*` branch in a last job, which runs whatever the try's result was. Two things to settle in the change:
- The delete must lose no work. A `tmp-run-*` branch may hold commits that stand nowhere else. Delete it only when its head is on another branch of origin, or push it to `archive/<name>` first, as rule shared-trees-archive-then-delete says.
- The job needs `contents: write` for itself only, and it must touch no branch but the one that started the run.

Then the header of try.yml loses the step that sessions skip. The branches that are left now are for a session on his computer; triage has that.

No answer needed.
