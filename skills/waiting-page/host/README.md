# Waiting-page Worker: send, undo, read and chat routes

A Cloudflare Worker that takes an answer from the owner's phone and writes it as one mail file on the `mail` branch of
the mailbox repo. Design: decision `page-moves-off-claude-artifacts` (slice 1).

The live program is Worker version f7305fbc-480e-4a71-9789-ad1237690e9d, deployed by the owner 00:29 CST Dec 31, 2026, with the files of commit 65b4569739cfdd26d817197bc35e6fe356c178cd. It holds the live Status tab and attached files. The three `READ_` secrets are set. Main may hold newer code. Each later deploy needs the owner's grant.

## Files

- `message.mjs`: builds the message text. Held byte for byte to `hooks/mail.py` `build_message` by `message.test.mjs`.
- `core.mjs`: `route(request, env, deps)`. `POST /send` checks the device key, then writes the file. `GET /` serves the
  page (page rules below) and `GET /form` a bare send form. Web globals only, so plain node runs it in `core.test.mjs`. Its default export is the Worker entry.
- `POST /undo` (undo rules below).
- `POST`, `GET` and `DELETE /file?addr=` (file rules below).
- `GET /chat`, `GET /threads` and `POST /chat/send`: the chat view (chat view rules below). `chat.html` is its page.
- `GET /state?addr=`, `GET /status?addr=` and `GET /mail?addr=&id=` (read rules below).
- `GET /live?addr=[&list=&after=]`: the Status tab's live lists (live rules below).
- `GET /design?addr=&item=&design=&commit=` and `GET /frame` (design rules below).
- `GET /repos` (repo rules below).
- `wrangler.toml`: name, entry, compatibility date and the non-secret vars.

## Page rules

- `GET /` reads `skills/waiting-page/page.html` of `swlshiv/claude-settings` at branch `stable` from `raw.githubusercontent.com`, with no token and no api.github.com call. So a page edit needs no deploy, and the page needs no App config. The route takes no key, so this keeps a stranger's loads off the App installation's API quota. GitHub limits downloads with no token and Workers share addresses, so a page load can get a 502 from others' traffic; unmeasured. Cost: one Worker request and one subrequest per load. Measured 2026-12-30 CST on the live host: a `page.html` reply of 653,806 bytes took 8.9 to 16.2 ms of CPU, some over the free plan's 10 ms, none refused (Cloudflare `workersInvocationsAdaptive`). Cite: core.mjs `PAGE_URL` and `servePage`.
- The page can lag `stable`. The raw host sends `cache-control: max-age=300`, and the Worker's cache holds the reply by that header (`cf.cacheEverything`). The raw host has its own cache first, so the two can add up to about 10 minutes. Not measured on a deployed Worker. Cite: core.mjs `servePage`, the `cf` option of its fetch; no test covers it.
- It takes no key, and the HTML holds none.
- `?addr=` picks the address, else the first of `ALLOWED_ADDRS`. One not allowed (repo rules below) gets 400 before any read. A 404, 429, 5xx or other non-200, a thrown read, an empty body or a file with no script that runs gets a plain 502.
- The reply is a doctype, the viewport meta, the artifact host's base style, then the file, with the `hostConfig` block before its first script and a new nonce on each script tag that runs. Cite: core.mjs `addNonce`; core.test.mjs "GET / puts the CSP's nonce on the page's two real script tags, and on no script tag inside a string or comment".
- The policy starts at `default-src 'none'` and allows:

| Source | For |
| --- | --- |
| `script-src` the nonce | the page's own two scripts; no inline handler |
| `style-src 'unsafe-inline'` | the page's `<style>` and the style attributes it writes |
| `style-src https://fonts.googleapis.com` | the font stylesheet |
| `font-src https://fonts.gstatic.com` | the font files |
| `img-src data: blob:` | the repo's icon, and a picture of an ask |
| `media-src blob:` | a video of an ask |
| `connect-src 'self'` | `/state`, `/status`, `/live`, `/mail`, `/send`, `/undo`, `/file` |

- Objects, framing, `base-uri` and `form-action` are `'none'`. Cite, for the table and this line: core.mjs `servePage`; no test covers objects; core.test.mjs "GET / sends a policy that lets only nonce'd scripts run and keeps the key on this origin, with a new nonce each load".

## Repo rules

- One Worker serves every repo of the org `swlshiv`. `repo/swlshiv-<name>` is `swlshiv/<name>` at branch `roadmap`, with no list entry. A `STORE_REPOS` entry wins over that rule, and is the only way in for a repo outside the org. `ALLOWED_ADDRS` allows more addresses, and its first is the one the page opens with. Cite: core.mjs `ORG_ADDR`, `addrAllowed` and `storeTarget`.
- `ALLOWED_ADDRS` stays: `GET /` and `GET /form` with no `?addr=` take its first entry. Cite: core.mjs `firstAddr`.
- A repo has a page when `waiting/meta/page.json` on its record branch holds `hosted: true`. The mark means "this repo has switched to the hosted page".
- `GET /repos` takes a device key or a page read key and replies `{"v":1,"repos":[{addr,name,colour}]}`: each repo of the org with a page, `name` and `colour` from the mark's `identity.name` and `identity.brand`. A mark that is not JSON is not a page. A partial or failed read, or a mark file GitHub cuts short, gets 502, never a short list. A repo outside the org is not listed. It needs the read App, since the mail App would give a short list: with no `READ_` name set it gets 500 naming them. Cite: core.mjs `listRepos` and `repoEntry`; core.test.mjs "GET /repos with no read App gets 500 that names the READ_ settings, never a short list".
- Cost of one `GET /repos`: one GraphQL call for each 100 repos of the org, plus a token request while the token is cold.

## Send rules

- The `kind` field is `answer` (the default), `ask`, `read` or `undo`. Any other value gets 400 before any call to GitHub. The message's
  `re` is the request's `re`. Cite: core.mjs `SEND_KINDS` and `send`; core.test.mjs "a kind other than answer, ask, read or undo gets 400 and makes no upstream call: <kind>" and "the PUT carries the message text of <what> unchanged, as kind answer". Asks are one of the writes that go to the mailbox (decision
  `page-moves-off-claude-artifacts`, "Store"); slice 2 is granted by ruling `own-1097-a` (17:22 CST Dec 11, 2026).
- An address takes sends when `SEND_ONLY_ADDRS` allows it, and either its page mark holds `hosted: true` or `SEND_ONLY_ADDRS` names the address itself. `*` names no address. Cite: core.mjs `takesSends`.
- For an address it does not name, `POST /send` and `POST /undo` read the repo's `waiting/meta/page.json` through the Contents API before they write. No file, or no `hosted: true`, gets 403. Any other failed or unreadable read gets 502. Nothing is written in either case. Cite: core.mjs `refusesSends`.
- `GET /state` carries the same answer as `takesSends`, and leaves the field out when the mark cannot be read. It reads the mark file only for an allowed, unnamed address whose view does not carry `meta.page.hosted: true`. The page hides every control that sends only when the field is `false`. Cite: core.mjs `readRoute`; `noSends` in `skills/waiting-page/page.html`.
- Before that, it reads `GET /repos/{owner}/{repo}` of the address's store repo, and writes only when `full_name` is that repo exactly. A case variant, a renamed repo or a moved one gets 400 naming both. A repo the read cannot see gets 502. A 301 on this one read is fetched once by hand, on `https://api.github.com/` only. Cite: core.mjs `misnamed` and `readRepo`; core.test.mjs "a send to an address in another case than the repo's name gets 400 with the right name, and writes nothing".
- Cost: two GitHub reads for each send (one for a named address), plus a token request while the read App's token is cold.
- `SEND_ONLY_ADDRS` allows an address it lists, or every address when it is `*`; `POST /send` and `POST /undo` give any other 400. Unset or empty, they refuse every address. wrangler.toml sets it to `*`. Cite: core.mjs `writeAllowed`; core.test.mjs "POST /send with SEND_ONLY_ADDRS unset refuses every address and writes nothing" and "the committed wrangler.toml lets a repo marked hosted send and undo, and no other, so the deploy alone opens nothing".
- A comment and a park are sent as kind `answer` (ruling `own-1143-a-answers-comments-slice-two`). The Worker does not
  read the `body` of an `answer` or `ask`, so a comment keeps its `commentOnly` mark, which stops it reading as a pick. A comment must never read
  as a grant: `page_grant.py --mail` never counts `choice` `none`, which a comment with no pick holds, or a park, which holds no choice.
- `mail take` writes each body into the store. What each must hold is in decision `page-moves-off-claude-artifacts`,
  "Capture".
- A read mark is kind `read` (decision `page-moves-off-claude-artifacts`, "Mark read"). Its `body` is the JSON text of
  `{coll, id, dismissed, at}`: `coll` is `items` or `asks`, `id` is one file name (the id rule below), `dismissed` is an
  ISO time with a zone, or `null` to mark unread, and `at` is such a time. Anything else gets 400 before any call to
  GitHub.
- An undo mail is kind `undo`. Its `body` is the JSON text of `{coll, id, of, prior, at, act?}`, and decision
  `page-moves-off-claude-artifacts`, "Capture", says what each field holds. A send gets 400, before any call to
  GitHub, for a body that breaks a shape rule of `store_write.py` `undo_body`, an `id` that its `DOC_ID` does not match,
  or an `at`, `of` or `prior` time that is not an ISO time with a zone (`of` is not read for `unwithdraw`). Capture can
  still refuse a body the Worker took: for a time such as 30 February, which the Worker does not catch, or by the
  private-data scan, the address check or the lease check. Cite:
  core.mjs `isUndo`; core.test.mjs "an undo mail with <what> gets 400 and makes no upstream call".
- Kind `undo` and `POST /undo` differ. `POST /undo` deletes a mail that is still open. An undo mail changes the store
  when it is captured (`store_write.py` `undo_writes`).
- The id is one file name: `[A-Za-z0-9._-]` only, no `/`, and not `.` or `..`. Anything else gets 400.
- The `body` field is at most 64 KB (65536 bytes of UTF-8). A larger one gets 413 before any call to GitHub.
- The id is the retry key. When GitHub answers 422 (the file exists), the Worker reads the file back from the `mail`
  branch. The same text gets 200 `{id, already: true}`. Other text, a missing file or a failed read gets 502 naming the
  id and saying "not sent".
- A GitHub write that was lost in flight, or answered 502 or 504, gets 502 naming the id and saying the send may have
  gone through: send the same id again to find out.
- The bare form (`GET /form`) keeps one id per answer until a 200, so a retry of a failed send reuses its id. Cite: core.mjs `formPage`, the submit handler; core.test.mjs "a submit after a failed send (<failure>) carries the id of that send, not a new one".

## Undo rules

`POST /undo` takes `Authorization: Bearer <key>` and JSON `{addr, id}`. It deletes the open file `mail/<addr>/<id>.md` on the `mail` branch. A success gets 200 `{id}`.

- The device key, then the address and id, are checked before any call to GitHub. Cite: core.mjs `undo`; core.test.mjs "POST /undo with no key gets 401 and makes no upstream call" and "POST /undo of an id that climbs out of the address gets 400 and makes no upstream call".
- Any device key may undo any page mail, not only its own label's. Cite: core.test.mjs "POST /undo with one device's key deletes a mail the page wrote under another label".
- There is no server-side time window. No test covers this.
- The proof that the page wrote a mail is its first line, `from page/<label>`. Any other mail gets 403 and stays. Cite: core.mjs `FROM_PAGE`; core.test.mjs "POST /undo of a mail a session wrote gets 403, and the file stays".
- The DELETE carries the sha of the read before it. Cite: core.mjs `deleteOpenMail`; core.test.mjs "POST /undo reads the open file on branch mail, then deletes that path with the read's sha and the App token".
- A mail already taken (in `done/<addr>/`) gets 409 naming the id. Cite: core.mjs `deleteOpenMail`; core.test.mjs "POST /undo of a mail already taken gets 409 that names the id, and deletes nothing" and "POST /undo of a mail taken between the read and a DELETE answered 409 gets 409, with no second DELETE".
- A mail in neither `mail/` nor `done/` gets 404 "no open mail". Cite: core.mjs `deleteOpenMail`; core.test.mjs "POST /undo of a mail in neither mail/ nor done/ gets 404 that names the id" (it checks the status and the id, not the words "no open mail"). A failed `done/` read gets 502 and no DELETE. Cite: core.test.mjs "POST /undo whose done/ read is answered 500 gets 502 and deletes nothing". No test covers a `done/` read that throws.
- A 409 on the DELETE with the mail still open reads it again and deletes once more. A second 409 gets 503. Cite: core.mjs `deleteOpenMail`; core.test.mjs "a 409 on the DELETE with the mail still open is retried once, and the retry gives 200" and "a second 409 on the DELETE gets 503, with no third DELETE". A 404 on the DELETE takes the same path. Cite: core.test.mjs "POST /undo of a mail taken between the read and a DELETE answered 404 gets 409, with no second DELETE", which covers only the re-read that finds the mail in `done/`. No test covers a 404 on the DELETE with the mail still open.
- A DELETE that was lost in flight, or answered 502 or 504, gets 502 naming the id and saying the undo may have gone through. The same undo again gets 404 when it did. Cite: core.mjs `undo`; core.test.mjs "a DELETE that is answered 502 gets 502 that names the id and says the undo may have gone through".
- A failed file read gets 502 and no DELETE. Cite: core.mjs `deleteOpenMail`; core.test.mjs "POST /undo whose file read is answered 500 gets 502 and deletes nothing".

## File rules

A file of an ask. Cite: core.mjs `fileRoute`; the `file:` cases of core.test.mjs.

- `POST` and `DELETE /file` take the device key. `GET /file` takes a device key or a page read key. Then the address, then the id, are checked before any call to GitHub. An id is 40 lowercase hex.
- `POST /file?addr=` takes the body of GitHub's blob create, `{"content":<base64>,"encoding":"base64"}`, and passes it on unread. It needs a length (411), at most the base64 of `FILE_MAX` and a little (413), and an address that takes sends (403). It writes a blob, a tree with the one path `file`, a commit with no parent and the ref `refs/page-files/<commit>`, and replies `{"id":<commit>}`. A failed step gets 502 and no id.
- `GET /file?addr=&id=` streams `file` at that commit as `application/octet-stream` with `nosniff`. A mail commit has no such path.
- `DELETE /file?addr=&id=` removes that ref. It needs an address that takes sends, as an undo does. A ref already gone is a success.
- `GET /` puts `fileMax` in `hostConfig`. A page with none shows no attach control.

## Read rules

- A page read key (a key on `READ_KEY_HASHES`) opens `GET /state`, `/status`, `/live`, `/mail`, `/design`, `/repos` and `/file`, as a device key does, and no write route. An unset or empty list accepts no key. Cite: core.mjs `authorizeRead`; core.test.mjs "GET /state with the read key gets 200, as with a device key", "POST /send with the read key gets 401" and "file: DELETE with the read key is refused with no upstream call".
- All three routes check a device key or a page read key, then the address (repo rules above), before any read. Cite: core.mjs `readRoute`; core.test.mjs "GET /state with no key makes no upstream call or read" and "GET /state for an address outside ALLOWED_ADDRS makes no upstream call or read".
- `GET /status` passes on GitHub's body of the repo's `waiting/status.json` as a stream the Worker never reads: the roadmap data, and under `build` what the Status tab draws, with no thread list or session rows (`skills/roadmap/build.py` `status_build`). The page asks when the Status tab first opens, once, and again at the next opening after a failed read (`skills/waiting-page/page.html` `readStatus`). Its headers are `content-type: application/json`, `cache-control: no-store`, `x-content-type-options: nosniff`, and GitHub's `content-encoding` when GitHub sends one. It copies no other header of GitHub's. Reading the file in the Worker costs more than the CPU limit (decision `page-moves-off-claude-artifacts`). Do not set `encodeBody: "manual"` on this reply: in a local `workerd` run of 2026-12-17 it sent unpacked bytes labelled `gzip`. Measured 2026-12-30 CST on the live host: the 6,274,813-byte status file was passed on in 1.65 ms of CPU (Cloudflare `workersInvocationsAdaptive`); see docs/plans/switch-this-repo-page.md, "Live test". Cite: core.mjs `readRoute`; core.test.mjs "GET /status with a good key gets 200 with the status file's bytes verbatim", "GET /status keeps GitHub's content-encoding and its bytes, and sends no ETag" and "GET /status sends no header of GitHub's but content-encoding, and names its own JSON type".
- `GET /state` replies
  `{"v":1,"view":<waiting/view.json bytes>,"mail":[{id,text,author}],"takesSends":<boolean>}`. The view is spliced in as it stands; it is parsed only to look for the page mark. Cite: core.mjs `readStoreText` (returns the text, no parse) and `readRoute`; core.test.mjs "GET /state splices a view of CRLF and tabs byte for byte". No test covers a view that is not JSON.
- `mail` holds every `.md` file directly under `mail/<addr>/` on the `mail` branch (never `done/`), from one GraphQL call. Cite: core.mjs `readMail` (the `.md` filter, the `errors` check and the `isTruncated` check); core.test.mjs "GET /state's mail holds only files directly under the address folder, never done/" and "GET /state returns all ten open mail files, with no cap on their count". `author` is the author of the last commit that touched that folder, since GraphQL gives a file no commit of its own (core.mjs `readMail`; core.test.mjs "GET /state's reply parses as v 1, the view as its JSON value, and mail entries of id, text and author"). No cap on the list. A GitHub limit or a failed or partial read gets 502 naming `view` or `mail`, never a short list (core.test.mjs "GET /state answers 502 that names the mail when GitHub answers <code>, with no partial list"). No test covers a truncated blob or an `errors` array in the GraphQL reply.
- A store read that gets 404 asks `GET /repos/{owner}/{repo}` once, since GitHub answers 404 for a repo the token cannot see too. A repo it does not see, or a failed repo read, gets 502 "the repo cannot be read". A hit makes no such call. Cite: core.mjs `readRaw`; core.test.mjs "a missing status file whose repo read fails is 502, never none yet".
- For a repo it sees, a status file that answers 404 gets 200 `{"none":true}`: the repo has none yet. Cite: core.mjs `readStatusFile`.
- No GitHub file read follows a redirect (`redirect: "manual"`), so a renamed or moved repo gets 502. Cite: core.mjs `readRaw` and `readMailFile`.
- A read App set in part, or a PKCS#1 read key, gets 500 on `/status` and `/state` alike.
- `GET /mail?addr=<addr>&id=<id>` replies `{"state":"open"}` for a file in `mail/<addr>/`, `taken` for one in `done/<addr>/` and `gone` for neither. A failed read gets 502 "mail read failed", never `gone`. The hosted page asks it about a kept send that is off the open mail (`askGone` in `skills/waiting-page/page.html`). Cite: core.mjs `readMailState`; core.test.mjs "GET /mail of a mail <where> answers 200 state <state>" and "GET /mail whose <place> read <what> gets 502 that names the mail read, and no state".
- `/state` and `/mail` replies carry a quoted ETag and `Cache-Control: no-store`. `If-None-Match` on it gets 304 with no body. `/status` carries no ETag and never answers 304. The `/state` ETag hashes the view bytes, the mail tree's object id and `takesSends`. The `/mail` ETag hashes the reply body. Cite: core.mjs `bytesReply` and `readRoute`; core.test.mjs "GET /state with If-None-Match equal to its ETag gets 304 with an empty body" and "GET /state's ETag changes when the mail tree changes, with the view unchanged".
- `readView` in `deps` returns the view's text. `readStatus` returns a 200 `Response` whose body nothing has read, and `{"none":true}` as one for a repo with no status file. Both default to a read from the GitHub contents API, `?ref=<branch>`, with the read App's installation token, the raw media type and `cache: "no-store"` (core.mjs `readStoreFile`, `readStatusFile`, and the defaults in `route`). These store reads do not use the raw host: its CDN serves a branch name's old bytes. Cite: core.test.mjs "GET /state makes at most three subrequests: the token, the view and the mail" and "GET /status reads the status file once, for the address".
- `GET /state` finishes the mail read before it starts the view read. A capture writes the view and then takes the mail, so one that lands between the two reads leaves the answer in the reply. Cite: core.mjs `readRoute`; core.test.mjs "GET /state keeps an answer in the reply when a capture lands between its two reads".
- A public store repo needs no App install: an installation token read a public repo its App is not installed on (200, contents API and GraphQL, probe at 14:33 CST Dec 22, 2026). A private store repo without the install is not tested.
- Cloudflare's docs accept `cache: "no-store"` from compatibility date 2024-11-11 (flag `cache_option_enabled`), and wrangler.toml sets 2026-12-01. Not checked on the live Worker.

## Live rules

`GET /live?addr=<addr>[&list=pulls|landed|leases|sessions&after=<cursor>]` reads what the Status tab lays over the status file.

- A device key or a page read key, then the address, is checked before any read, as on the other read routes. `after` with no `list`, another `list`, or a cursor that is no base64 text gets 400 with no GitHub call. Cite: core.mjs `readRoute` and `liveRoute`; core.test.mjs "GET /live with an unknown list gets 400 and makes no GitHub call".
- With no `list`, or `list=pulls`, `landed` or `leases`, one GraphQL query with the read App's token, for the address's store repo: `pulls` (open), `landed` (the 100 merged pulls updated last, with `defaultBranchRef`), `leases` (refs under `refs/heads/lease/` with their commit message) and `stepsTree` (the tree of `roadmap/data/steps` on `roadmap`). `list` and `after` move that one list's cursor. Cite: core.mjs `LIVE_QUERY`.
- GitHub's body goes on unread, as `GET /status` sends it. The page reads its `errors` itself. Any answer but 200 gets 502. Cite: core.mjs `passOn`; core.test.mjs "GET /live answers 502 with no token in the text when GitHub's answer is not 200".
- The page asks at each opening of the Status tab, and follows `pulls` and `leases` past one page (`skills/waiting-page/page.html` `readLive`).
- `list=sessions` sends one other query with the read App's token, for `MAILBOX_REPO`: `sessions`, the first 100 refs under `refs/heads/state/` with each tip's commit message. `after` moves its cursor (decision `session-state-ref`). The read App needs read access to the mailbox repo. Cite: core.mjs `SESSIONS_QUERY`; core.test.mjs "GET /live?list=sessions reads the mailbox's state refs with the read App's token, and passes GitHub's answer on unread".
- The page asks `list=sessions` (`page.html` `liveSessions`). It does not read this shape yet (docs/plans/status-tab-live.md, part 3 step 6).
- The read App needs read access to pull requests on each repo.
- Cost of one opening: one Worker request and one GraphQL call for each page read, plus a token request while the token is cold.

## Design rules

`GET /design?addr=<addr>&item=<item id>&design=<design id>&commit=<40 hex>` replies one mockup of one item. Design: decision `page-moves-off-claude-artifacts`, "Designs".

- A device key or a page read key, then the address, is checked before any read, as on the other read routes. Cite: core.mjs `readRoute`; core.test.mjs "GET /design with no key makes no upstream call or read".
- Both ids match `DOC_ID`. The design is the entry of the `designs` list of the view's `items[<item id>]` whose `slug` is the design id. The request holds no path. Cite: core.mjs `findDesign`.
- The entry's `file` is a relative path that ends in `.html`, each segment of `[A-Za-z0-9._-]` and not `.` or `..`. Its `commit` is 40 lowercase hex. Anything else gets 404 with a reason, and no file is read. Cite: core.mjs `isMockupPath`; core.test.mjs "GET /design on <entry> gets 404 and reads no file".
- The file is read at `commit`, from the address's store repo (repo rules above), through the Contents API with the raw media type. At most 3 subrequests: the token, the view and the file. A file that answers 404 makes a fourth, the repo read of `readRaw`. Cite: core.mjs `designRoute` and `readRaw`; core.test.mjs "GET /design makes three subrequests: the token, the view and the file".
- A 200 is `text/plain; charset=utf-8` with `nosniff` and `Cache-Control: private, no-cache`, so a mockup never opens as a page on this origin. The ETag hashes the commit and file. A match gets 304 after the view read, with no file read. Cite: core.mjs `designRoute` and `bytesReply`.
- A failed or unreadable view or file read, a file missing at its commit included, gets 502. Cite: core.test.mjs "GET /design on <failure> gets 502 with a reason".
- A `commit` that the view's entry does not have gets 404 with `"moved": true` and no file read: the view lags the page. The page treats every reply but 200 as a failed read and asks again after its next good `/state` read. Cite: core.mjs `designRoute`; core.test.mjs "GET /design with a commit that the entry does not have gets a 404 of its own and reads no file, with a matching ETag too".
- `GET /frame` is the window "Open full size" opens: one fixed page, no key, no data, no upstream call, on this origin. It takes the mockup's HTML by `postMessage` from its opener only, on this origin only, once, drops the opener and shows the mockup in a sandboxed frame from a `data:` URL. Never `srcdoc` or `blob:` there: either would get the origin that holds the device key. Cite: core.mjs `FRAME_PAGE` and `framePage`; core.test.mjs "GET /frame with no key is one fixed page that may frame only a data: document and connect nowhere".
- Chromium takes no URL over 2 MB, so a mockup over about 1.5 MB stays blank full size (1.4 MB shows, 1.6 MB does not; 2026-12-24). The largest mockup then in `docs/design/` was 561 KB. Cite: measured by hand for pull request #5665; no test pins it. The largest file is `docs/design/page-device-key.html`.

## Chat view rules

The chat view shows the git mailbox as threads by address, and sends a message to a session. It reads all mail. A send is a message, never a grant. Design: decision `page-moves-off-claude-artifacts`, "Chat view".

- It has two keys of its own: one reads and one sends. `GET /threads` takes a key listed in `CHAT_KEY_HASHES`, `POST /chat/send` takes a key listed in `CHAT_SEND_KEY_HASHES`, and no other route takes either. An unset list gets 401. Cite: core.mjs `threadsRoute` and `chatSend`; core.test.mjs "GET /threads with the page key gets 401 and makes no upstream call", "POST /chat/send with the chat read key gets 401 and makes no upstream call" and "the send key sends on /chat/send and gets 401 on GET /threads, with no upstream call".
- One hash in both lists defeats the split: that one key then reads and sends. The Worker does not check this, and no test covers it.
- `GET /chat` serves `chat.html` from `stable` as `GET /` serves the page: no key, no data, a nonce on each script that runs.
- `GET /threads[?before=<commit>]` reads one page of up to 100 commits of the `mail` branch and lists the sends in it, newest first, open (`mail/`) and taken (`done/`). `older` names the commit for the next page, or is `null`. Cite: core.mjs `readThreads`.
- A message's time is the commit date of its `mail <id>` or `page send <id>` commit. A file with no such commit is not listed.
- At most 4 subrequests: the token, the history, the file list and the file texts. A failed or partial read gets 502, never a short list.
- `POST /chat/send` takes JSON `{to, id, body, kind, re}` and writes `mail/<to>/<id>.md`. A success gets 200 `{id}`, or `{id, already: true}`.
- `to` is a session address: `cloud/<id>`, `pc/<host>/<owner>-<repo>` or `pc/<host>/<owner>-<repo>/<session id>`. A `repo/` address is page mail and is refused. Cite: core.mjs `isSessionAddr`; core.test.mjs "POST /chat/send with a repo address, which is page mail gets 400 \"address not allowed\" and makes no upstream call".
- `kind` is `request` (the default) or `reply`. `re` is `null` or one file name. `body` is not blank, and at most 64 KB (413). Each bad field gets 400 before any call to GitHub. Cite: core.mjs `CHAT_SEND_KINDS` and `chatSend`; core.test.mjs "POST /chat/send with <what> gets <status> \"<error>\" and makes no upstream call".
- The sender is `chat/<label>` of the send key, so capture, `POST /undo` and `page_grant.py` never read it as page mail. A session answers with `mail send --to chat/<label>`, which shows as a thread. Cite: core.mjs `chatSend`; core.test.mjs "POST /chat/send to <what> writes one request from chat/<label> on branch mail".
- Before its write it reads `done/<to>/<id>.md`, so a retry after a `mail take` does not deliver twice. The sent text with a `Taken-by:` line gets `already: true`. Other text gets 502 "the id is taken". Any other status but 404, or a thrown read, gets 502 "may have gone through", and nothing is written. Cite: core.mjs `takenReply`; core.test.mjs "POST /chat/send of a message already taken answers already:true and writes nothing".
- The write and its replies are those of `POST /send` (send rules above). Cite: core.mjs `writeMail`.
- The page keeps the send key apart from the chat key, and asks for it at the first send. It keeps each unsent message with its id in the browser's storage until a 200, so a retry reuses the id. Changed text gets a new id, and so does an id the Worker says is taken. "Forget both keys" deletes the keys and the unsent messages. Cite: chat.html `keep`, `post` and `forget`; no test covers the page's script.

## Environment names

| Name | Kind | Holds |
| --- | --- | --- |
| `MAILBOX_REPO` | var | `owner/repo` of the mailbox |
| `ALLOWED_ADDRS` | var (wrangler.toml) | comma-joined addresses allowed beside the org's repos; the first is the page's default |
| `SEND_ONLY_ADDRS` | var (wrangler.toml) | comma-joined, the addresses `POST /send` and `POST /undo` may write for, with or without the page mark; `*` alone is every marked address; unset or empty is none |
| `STORE_REPOS` | var (wrangler.toml) | comma-joined `addr=owner/repo@branch`: the store repo and branch of an address outside the org, or one that reads another repo's store. Once the read App is set, a private repo outside the account cannot be read |
| `APP_ID`, `INSTALLATION_ID` | var (wrangler.toml) | the GitHub App that reads and writes mail, and its install on the mailbox repo |
| `APP_PRIVATE_KEY` | secret | that App's PKCS#8 PEM key (`BEGIN PRIVATE KEY`) |
| `READ_APP_ID`, `READ_INSTALLATION_ID` | secret | the read-only App for the view, status, live, session state, design, page mark and repo list reads, and its install on the org |
| `READ_APP_PRIVATE_KEY` | secret | that App's PKCS#8 PEM key. With none of the three `READ_` names set, those reads use the mail App, and `GET /repos` gets 500; set in part, they get 500 |
| `CHAT_KEY_HASHES` | secret | comma-joined `label:sha256hex` for the chat view's reads only; unset refuses every read |
| `CHAT_SEND_KEY_HASHES` | secret | comma-joined `label:sha256hex` for the chat view's sends only; unset refuses every send. A hash also in `CHAT_KEY_HASHES` defeats the split |
| `DEVICE_KEY_HASHES` | secret | comma-joined `label:sha256hex`; the phone sends the key as `Authorization: Bearer <key>` |
| `READ_KEY_HASHES` | secret | comma-joined `label:sha256hex` of page read keys, which read and never write; unset or empty accepts none. A key also in `DEVICE_KEY_HASHES` writes |

A PKCS#1 key (`BEGIN RSA PRIVATE KEY`), the form GitHub downloads, is refused with a 500. Convert each App's key before you put it, the read App's too:
`openssl pkcs8 -topk8 -nocrypt -in <downloaded.pem> -out <pkcs8.pem>`, then `wrangler secret put READ_APP_PRIVATE_KEY < <pkcs8.pem>`. Cite: core.test.mjs "a PKCS#1 key gets 500 that names the openssl pkcs8 conversion".

The names in the table are the ones core.mjs reads (`env.<NAME>`). `DEVICE_KEY_HASHES`, `READ_KEY_HASHES`, `CHAT_KEY_HASHES`, `CHAT_SEND_KEY_HASHES`, `APP_PRIVATE_KEY`, `READ_APP_ID`, `READ_INSTALLATION_ID` and `READ_APP_PRIVATE_KEY` are set with `wrangler secret put` (wrangler.toml, the comment above `[vars]`).

## Page read key setup

The owner runs this in his own terminal, never in a session: a key that a session shows stays in its transcript. It makes a random key, sets its hash as the whole `READ_KEY_HASHES` list, and prints the key once. Paste the key into the secret form, and nowhere else. The key reads once the deployed program reads this list; each deploy needs its own grant.

```sh
key=$(openssl rand -hex 32)
printf 'cloud:%s' "$(printf '%s' "$key" | shasum -a 256 | cut -d' ' -f1)" \
  | npx wrangler secret put READ_KEY_HASHES --name waiting-page \
  && printf 'Key, shown once: %s\n' "$key"
unset key
```

## Test

    compile-queue run -- node --test skills/waiting-page/host/message.test.mjs skills/waiting-page/host/core.test.mjs
