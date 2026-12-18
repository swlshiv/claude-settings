# A parked line carries its own id

## The ruling

A parked line is a `meta/page.parked` entry the owner can Unpark or Drop. The page acts on it only with an id that no other line has (`skills/waiting-page/page.html`, `parkItems`).

- Guard rule `parked-line-id` (`hooks/question_form.py`, `park_id_hit`, called by `page_item_hit`) refuses a `set` or `update` of `meta/page` on this repo's waiting page, batch writes and `file_path` data included. It refuses when `parked` is not a list, a line is not an object, a line has no string id, or an id repeats. A null `parked`, and an update that deletes the list, pass.
- Not judged: the slug form of an id, a `str_replace`, and a line already stored.
- Cost: no new process and no file. It runs inside the guard process that the `ArtifactData` call already starts.

Incident:

- 2026-11-03 19:26 CST, owner page comment: "fix this id issue it happens often in general on my repos artifacts". Two parked lines with no id made the page disable Unpark and Drop on them. Nothing refused the write.

Kind: process
Home: rule:building-one-home-per-capability
