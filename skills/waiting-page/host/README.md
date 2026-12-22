# Waiting-page Worker, slice 1

A Cloudflare Worker that takes an answer from the owner's phone and writes it as one mail file on the `mail` branch of
the mailbox repo. Design: decision `page-moves-off-claude-artifacts` (slice 1).

Not deployed; the deploy needs the owner's grant. Nothing here has run under wrangler.

## Files

- `message.mjs`: builds the message text. Held byte for byte to `hooks/mail.py` `build_message` by `message.test.mjs`.
- `core.mjs`: `route(request, env, deps)`. `POST /send` checks the device key, then writes the file. `GET /` serves a
  bare send form. Web globals only, so plain node runs it in `core.test.mjs`. Its default export is the Worker entry.
- `wrangler.toml`: name, entry, compatibility date and the non-secret vars.

## Send rules

- The `kind` field is `answer` (the default), `ask` or `read`. Any other value gets 400 before any call to GitHub. The message's
  `re` is the request's `re`. Asks are one of the writes that go to the mailbox (decision
  `page-moves-off-claude-artifacts`, "Store"); slice 2 is granted by ruling `own-1097-a` (17:22 CST Dec 11, 2026).
- A comment and a park are sent as kind `answer` (ruling `own-1143-a-answers-comments-slice-two`). The Worker does not
  read the `body` of an `answer` or `ask`, so a comment keeps its `commentOnly` mark, which stops it reading as a pick. A comment must never read
  as a grant; the mail mode of `page_grant.py`, not built yet, has to hold that.
- A read mark is kind `read` (decision `page-moves-off-claude-artifacts`, "Mark read"). Its `body` is the JSON text of
  `{coll, id, dismissed, at}`: `coll` is `items` or `asks`, `id` is one file name (the id rule below), `dismissed` is an
  ISO time with a zone, or `null` to mark unread, and `at` is such a time. Anything else gets 400 before any call to
  GitHub.
- The id is one file name: `[A-Za-z0-9._-]` only, no `/`, and not `.` or `..`. Anything else gets 400.
- The `body` field is at most 64 KB (65536 bytes of UTF-8). A larger one gets 413 before any call to GitHub.
- The id is the retry key. When GitHub answers 422 (the file exists), the Worker reads the file back from the `mail`
  branch. The same text gets 200 `{id, already: true}`. Other text, a missing file or a failed read gets 502 naming the
  id and saying "not sent".
- A GitHub write that was lost in flight, or answered 502 or 504, gets 502 naming the id and saying the send may have
  gone through: send the same id again to find out.
- The bare form keeps one id per answer until a 200, so a retry of a failed send reuses its id.

## Environment names

| Name | Kind | Holds |
| --- | --- | --- |
| `MAILBOX_REPO` | var | `owner/repo` of the mailbox |
| `ALLOWED_ADDRS` | var | comma-joined page addresses a send may target |
| `APP_ID`, `INSTALLATION_ID` | var, set by the owner | the GitHub App and its install on the mailbox repo |
| `APP_PRIVATE_KEY` | secret | the App's PKCS#8 PEM key (`BEGIN PRIVATE KEY`) |
| `DEVICE_KEY_HASHES` | secret | comma-joined `label:sha256hex`; the phone sends the key as `Authorization: Bearer <key>` |

A PKCS#1 key (`BEGIN RSA PRIVATE KEY`) is refused with a 500. Convert it first:
`openssl pkcs8 -topk8 -nocrypt -in <downloaded.pem> -out <pkcs8.pem>`.

## Test

    node --test skills/waiting-page/host/message.test.mjs skills/waiting-page/host/core.test.mjs
