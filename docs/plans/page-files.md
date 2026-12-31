# Plan: the hosted page takes attached files

Status: not built. Step: `page-moves-off-artifacts`. Base: origin/main 064ccdc0d9.

Refuter: refuter, 2026-12-30, revise (run ab1e38ef5ce937889). It read the plan agent's draft, not this text; its changes are in this text.

Owner, page item 1465, option a, 2026-12-30 17:31 CST: yes, the hosted page takes attached files too.

## What the claude.ai page does today

Only an ask takes files: the Ask box, and an ask in the list that is open for edit (`mountAttach` in `skills/waiting-page/page.html`). A reply and a card comment take none, and that stays.

## Choice

The phone encodes the file. The Worker passes the body on unread to GitHub as a git blob in the private `swlshiv/session-mailbox`. Each file gets its own ref, `refs/page-files/<commit>`, outside the `mail` branch. No payment, no new key, and no act of the owner beyond the deploy that `docs/plans/status-tab-live.md` part 1 needs.

Why not the others: the Worker cannot encode 5 MB inside 10 ms (196 to 253 ms in node, 2026-12-30). R2 and KV need a new store and a new way for a session to read. The Contents API writes one shared branch, so two uploads at once can clash, an unread body cannot be sent again, and a delete keeps the bytes. Shrinking a picture first changes what he sent; keep it for when the growth is measured.

## Acts

**1. Worker** (`skills/waiting-page/host/core.mjs`, `core.test.mjs`, `host/README.md`)

- `POST /file?addr=`: device key, `writeAllowed`, length, `refusesSends`, then the body unread to the blob route, then a tree with one path `file`, a commit with no parent, and the ref. The commit message holds a random id, so that equal files get two ids. The reply's `id` is the commit.
- `GET /file?addr=&id=`: a 40-hex id; streams path `file` at that commit; `application/octet-stream`, `nosniff`. A mail commit has no path `file`, so it cannot read mail.
- `DELETE /file?addr=&id=`: that ref only.
- `servePage`: `blob:` in `img-src` and `media-src`, and `fileMax` in `hostConfig`.
- Red: no key, a bad address, id or length get a 4xx with no upstream call; too large gets 413; an unmarked repo gets 403; the blob call gets the same unread stream; a failure at any step gives 502 and no id; DELETE names only `refs/page-files/`; the same file sent twice gets two ids.

**2. Page** (`page.html`, `tests/page.test.mjs`)

- The hosted page gets the `upload` and `delete` calls that `startUpload` and `deleteAsset` use, only when `fileMax` is there. So page and Worker can ship in either order.
- A picture is fetched with the key and kept as one object URL per id. A draft picture after a reload gets the same fetch, and its own fallback to the named link (`loadFiles`, `fileItem`).
- A PDF, video or text file: open the window in the press, then fill it, as `/frame` does. SVG and unknown types download, since a script there would run beside the device key.
- An old claude.ai file id shows its name with no link.
- Red: the present `files:` cases run on the hosted page too; the last assert of `page.test.mjs` "files: the attach control is in the Ask sheet alone, with none on a reply, none when assets is null and none on the hosted page" is re-pointed under item 1465 a; no `fileMax` means no paperclip; a reply still has none; an SVG never opens on this origin.

**3. Session side.** No new command. `SKILL.md` and `reference/routing-and-sessions.md` say how to read a 40-hex id: `git fetch "$MAILBOX_REPO" refs/page-files/<id>`, then `git show FETCH_HEAD:file > <scratch file>`. One case proves that `store_write.capture` keeps an ask's `files`.

**4. Records.** The page-move decision: item 1465, and the leaked-key risk, since the key then adds, deletes and reads every file on an ask in the view.

## Order

The tests start now. The build follows the code of `status-tab-live` part 1, because both edit the same files. Part 1's deploy is done (00:29 CST Dec 31, 2026), so this build needs a deploy of its own. Test on degen first: one real screenshot, read by a session, and the CPU figure for that minute.

## Known limits

- A file whose upload he abandons by closing the page stays in the mailbox repo. No sweep.
- 32 MB a file, as today, unless GitHub refuses that size. Then `fileMax` drops to the largest size that passes.
- If a PDF or video will not open under the page's policy, it downloads. That is a departure, and it goes to the owner if the test shows it.

## Weakest premises

1. GitHub takes a streamed 43 MB blob create. Unread.
2. The mail App may create refs under `refs/page-files/`. Only the first live upload proves it.
3. The pass-through stays under 10 ms on the live Worker. `/status` did, at 6.27 MB down (1.65 ms, 2026-12-30).
