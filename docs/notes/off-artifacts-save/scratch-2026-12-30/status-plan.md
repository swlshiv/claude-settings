**Plan: make the Status file small enough now, with no deploy. Stream it later, with the next deploy he approves.**

Read at origin/main d7a6631741 and origin/roadmap 0aa952527b. Nothing was changed. My scratch measurements are in `/tmp/claude-0/s/829467147927/scratchpad/affb52887b29e2912`.

## Verdict
- **Do the no-deploy fix first (option 1).** It is enough to make the tab work. `page.html` is served from `stable`, so a page edit goes live with no deploy (`host/core.mjs:44-46`).
- **Option 2 is not needed for the switch.** It is the lasting fix, because it lets the cut text come back. Add it to the next deploy he approves.
- **Size target: `waiting/status.json` at most 750,000 bytes.** That models at about 6 ms against the 10 ms limit. The rest is headroom for the App token signing, which I did not measure.
- **Reader's cost:** about 1,500 older steps show the first 300 characters of a long text, plus a link to the full step. No step, title, state or date is lost.

## Premises
| Premise | Verdict | Evidence |
|---|---|---|
| The file is 6.27 MB, with 3,539 steps and 2,323 open | holds | git blob is 6,274,813 bytes; `steps` 5.94 MB |
| The Worker decodes, hashes and encodes the whole text | holds | `core.mjs:554` `readRaw` (`res.text()`), `:755` `sha256hex(status)`, `:79`, `:672` |
| It costs 49 ms | holds, but is low | I got 54 ms. GitHub's reply is probably gzipped too; with the unzip I got about 70 ms. Both are local node, not a Worker |
| It will fail on the live host | likely, unproven | The free limit is 10 ms, and Cloudflare allows infrequent overruns. A 36.0 ms request was not refused (decision `page-moves-off-claude-artifacts`, line 30) |
| The account is on the free plan | unknown | Not in any record I read |
| The tab needs the whole file | **fails** | See "What the page draws" |
| A decision on the file's size exists | none found | U2 in the same decision (line 234) leaves the CPU of one `/status` open. `docs/plans/switch-this-repo-page.md:179` names the risk |
| Another existing route can carry parts | no clean one | See below |
| The claude.ai page reads the same file | **fails, which helps** | It reads the block from `render_block` (`skills/roadmap/build.py:1317`). Only `status_json` (`:1371`) writes this file, so trimming there cannot touch claude.ai |

**What the page draws** (`page.html:6992`, `:7317` `stepRow`, `:7342` `matching`):
- `draw` reads `D.steps` only, never `topics` or `meta`.
- It lists open steps only. The 1,216 closed ones are dropped.
- Per step it uses `status, title, why, note, ask, blockedBy, paused, updatedAt, order`.

**Routes I ruled out:**
- `/design` needs a design entry with a fixed commit on a real item (`core.mjs:686` on). That means a fake item on his page.
- `/state` is polled every 30 seconds, so the load would repeat.
- The page may only connect to its own origin (`core.mjs:1093`).

## Sizes measured
Local node, unzip included, median. Numbers move by about 1 ms between runs, and p90 is noisy.

| File | Bytes | CPU |
|---|---|---|
| Today | 6,274,813 | 70 ms |
| Open steps, drawn fields, plain ASCII | 3,116,713 | 26 ms |
| Same, gzip + base64, **nothing drawn is lost** | 1,293,007 | 11 ms |
| Same, long texts cut at 400 characters | 722,626 | 6 ms |
| Same, long texts cut at 300 characters | 637,174 | 5.5 ms |

- Trimming fields alone does not reach the limit. The text must be packed.
- The packed, lossless file sits on the limit, so it is not a sure pass. That is why some text is cut.
- ASCII matters: 44 characters outside Latin-1 make the engine hold the whole text at double width.

## Acts, in order

**1. Red cases first** (test-author; practices P2 red first, P3 a true red, P8 real-size fixtures, P12 remold before add).
- `skills/roadmap/test_build.py`, class `StatusJsonBuild`. A store whose status file is over the limit must give:
  - a file of at most `STATUS_MAX_BYTES`, in ASCII;
  - every open step present, with title, state and date;
  - no closed step;
  - doing, active, blocked and paused steps with full text;
  - each cut step marked;
  - the same bytes from two runs, apart from `builtAt`;
  - a `--block` output that still holds everything.
- `skills/waiting-page/tests/page.test.mjs`, beside the hosted Status cases (near 19859-19947):
  - a packed file draws the same rows as the plain one;
  - a cut step shows its link;
  - a broken packed file says "Status not read".
- Green controls: a small file stays plain. The existing equality tests (`test_build.py:5723`, `:5861`) must pass unedited.

**2. `skills/roadmap/build.py`**
- Add `STATUS_MAX_BYTES = 750_000` and a helper that `status_json` calls.
- At or under the limit, write today's file unchanged. Degen and other small repos see no difference.
- Over the limit:
  1. Keep open steps and drawn fields only. Take the closed statuses from build.py's own constant if it has one, else from `CLOSED` at `page.html:6955`, with a test that keeps the two equal.
  2. Cut `why`, `note` and `ask` to 300 characters, oldest update first, until the file fits. Never cut a doing, active, blocked or paused step.
  3. Write `{"packed": <base64 of gzip, mtime 0>, "stepsUrl": …, "build": …}`. `build` stays outside the pack, because `store_write.py` `unbuilt` ignores `builtAt` there.
- If it still does not fit, exit non-zero and write nothing, so the last good file stays.

**3. `skills/waiting-page/page.html`**
- `readStatus` (`:7439`): when `packed` is present, unpack it with `DecompressionStream("gzip")` before the `isDoc(got.steps)` check.
- `stepRow` (`:7317`): a cut step says its text is cut and links to its step file on GitHub.
- `renderList`: when any step is cut, say that Find searches only the text kept.

**4. Records, same PR**
- `docs/decisions/page-moves-off-claude-artifacts.md`: the "Status tab" bullet (line 44, "the same data `ROADMAP_DATA` holds"), the Status cost line (217) and U2 (234).
- `docs/plans/switch-this-repo-page.md`: the Worker CPU risk (179) and weak premise 2 (197). Move the "opens the Status tab" check from step 13 to before his yes.
- `skills/roadmap/SKILL.md:36` and `skills/waiting-page/host/README.md:104`: the file's new shape.
- Use plain words for the file. The glossary has no term for it.

**5. Merge.** Use the merge tool on a green run (practice M3). Wait until `stable` holds it, plus the page's cache time.

**6. Triage rebuilds the Status file and exports it.** Before the switch this goes through `export_page.py`, because `store_write.py` refuses this record branch until `hosted` is set (switch plan, step 7).
- Check: the blob on origin/roadmap is at most 750,000 bytes and holds every open step.

**7. Prove it live, before he says yes.** Someone with the device key opens the Status tab once; that is probably only him. Then read `cpuTimeP99` and the request status for that minute.
- Pass: the lists draw, there is no `exceededCpu`, and CPU is under 10 ms.
- Until this passes, say "expected to work", not "works".

## Option 2, for a later deploy
- **Change:** about 25 lines in `core.mjs`. `/status` returns GitHub's `res.body` untouched, passes `If-None-Match` to GitHub, and passes GitHub's etag back. The 404 "none yet" reply and the 502 errors stay.
- **Trap:** it must send `Accept-Encoding: br, gzip` and keep `Content-Encoding` on the reply. Otherwise the Worker may unzip the body, about 19 ms here for today's file. Cloudflare's fetch docs describe this pass-through (from a search summary; I did not open the page).
- **Surely under the limit?** Very likely, since no script touches the bytes. Not proven: I found no source that gives its CPU cost. Measure it after the deploy.
- **Tests that move:** the ETag case (`core.test.mjs`, "gives a quoted ETag"), because GitHub's may be weak (`W/"…"`), and the `readStatus` stand-in, which returns text today (also `page.test.mjs:18718`).
- **After it:** raise `STATUS_MAX_BYTES` so no text is cut. The phone would then download about 1 MB zipped.

## Risks
- My CPU figures come from node on this machine. Act 7 is the real check.
- A tab already open with the old page code says "Status not read" on a packed file until it is reloaded.
- `DecompressionStream` needs a recent browser (Safari 16.4 or later, from memory). His phone's version is unknown.
- A packed file does not compress against its last version in git, so each Status commit adds about 0.5 MB. There have been 2 such commits so far.
- As open steps grow, more text is cut. Closing old `todo` steps is the real cure.

## Input needed
- None before the build.
- **Departs from:** the claude.ai tab shows every step's full text. The hosted tab would cut long texts on older steps until option 2 is deployed. Not blocking.
- Option 2 needs his typed word for a deploy.

# Refuter: this route is taken (stream in the Worker, no packed file)

**Verdict: revise.** Swap the order: stream in the Worker now (option 2) and drop the packed, cut file (option 1).

Extra part in my brief: the launcher's note that option 2 keeps all text, needs one pasted command, and that he must say yes to the switch anyway. I did not count it as evidence. I read origin/main d7a6631741 and origin/roadmap 0a6ce695bb. I did not re-run the plan's CPU figures.

## Verdict per option
| Option | Verdict |
|---|---|
| 1. Packed, cut file | **drop** |
| 2. Stream in the Worker | **revise**: do it first, and make it smaller than the plan's version |
| 3. Split file, rest on demand | **drop** |

## What fails in option 1
1. **The size target does not follow from its reason.** The plan models 6 ms at 750,000 bytes and leaves about 4 ms for work it did not measure.
   - The live record shows up to 7.5 ms on one request in the 20 minutes of degen's test (`docs/decisions/page-moves-off-claude-artifacts.md:196`, `docs/plans/degen-page-switch.md:57`). Degen's status file is only 0.12 MB, about 0.7 ms in node.
   - That figure names no route, so it may be a send. It still shows that fixed work can use most of the 10 ms. So 6 ms plus fixed work may pass 10 ms, and option 1 could cut his text and still fail.
2. **It misses what he asked for.** On card 1434 (19:02 CST Dec 27, same decision, line 197) he asked for the Status tab live and "locked in sync with the main page". Option 1 cuts text on about 1,500 steps, and cuts more as steps grow. The plan calls this "Not blocking". It is the main cost.
3. **It saves him one paste only.** The plan's act 7 still needs him, probably, to open the tab before his yes.
4. **It is much more to build, for a stopgap.** It adds a second file format, a cut rule, a copied `CLOSED` list with an equality test, page unpacking, a "text is cut" notice and about 0.5 MB of git growth per commit. The plan itself expects to undo the cut after option 2.

## Option 2: holds, with changes
- **Cause confirmed.** `core.mjs:554` `readRaw` ends in `res.text()`. `core.mjs:755` hashes the whole text. `bytesReply` then encodes it again.
- **Pass-through confirmed.** I opened Cloudflare's fetch docs, which the plan had not. If the body is not read and `Content-Encoding` is kept, it passes "without being decompressed and then recompressed again". The docs also say compression is requested automatically. An explicit `Accept-Encoding` is harmless.
- **Still unproven:** the live CPU of a streamed reply. The docs do not say what streaming costs. No code of ours would touch the bytes, so "very likely" is fair and "surely" is not.
- **Drop the ETag work.** The plan passes `If-None-Match` and GitHub's etag through. The page never sends `If-None-Match` on `/status` (`page.html:7444`); only `/state` does (`page.html:6631`). So send no ETag on `/status`. That also removes the weak-etag problem.
- **Tests that move:** the ETag cases loop over `READ_ROUTES` (`core.test.mjs:1317`), so point that loop at `/state` only. The `readStatus` stand-ins that return text need a body instead. `readText` refuses anything that is not a string, so `/status` must stop using it.
- **Keep:** key and address checks first, 404 as `{"none":true}`, the 502 and 500 replies, `redirect: "manual"`, our own `content-type`, `nosniff` and `no-store`. Copy only `Content-Encoding` from GitHub's reply.
- **Deploy risk is low.** `core.mjs` last changed on main on Dec 25, and the program deployed at 16:12 CST Dec 27 equals main's host code (`docs/plans/switch-this-repo-page.md:24`). A redeploy carries only this change.

## Option 3: why not
- **No deploy:** no clean route. `readStoreFile` serves only `waiting/<kind>.json` for fixed kinds. `/design` needs a real item entry and an `.html` path. `connect-src 'self'` (`core.mjs:1093`) blocks a direct read from GitHub.
- **With a deploy:** it needs a new route, a writer change and a page change. Find also searches every open step's note (`page.html:7342`, `matching`), so it would need all parts anyway. Streaming gives the same result with one file changed.

## Missing from the plan
- **The free test comes last.** The file is already on origin/roadmap and the page already reads it, so opening the tab today tests the real failure with nothing built. Cloudflare allows infrequent overruns, a 36.0 ms request was not refused (decision, line 30), and the page reads `/status` once per load. It may work now. One success would not prove it stays working.
- **Two stale lines.** `docs/plans/switch-this-repo-page.md:189` and `:197` say the view is 1.2 MB. `waiting/view.json` is now 120,291 bytes, so the 30-second `/state` poll is not a second case of this problem. Fix them in the same PR.

## Route I would take
1. Red test: a `/status` body that fails the test if the Worker reads it, plus the kept 404, 502 and header cases.
2. Change `/status` in `core.mjs` to stream, with no ETag. Update `host/README.md:104` and `:112-114`, the decision's Status cost line (217) and U2 (234), and the two stale lines above.
3. Merge on green.
4. Send him one card: the paste, then open claude-settings' Status tab once. The deploy needs his typed word (decision, line 29). The card can say that opening the tab first is a free check.
5. Read Cloudflare's CPU figure for that minute. Pass: the lists draw and no request is refused. Until then say "expected to work".
6. If a streamed reply is still refused, return to a smaller file, with a target set from that live figure.

**Unknown:** whether the account is on the free plan. If it is paid, the 10 ms limit does not apply and nothing is urgent. Check that first if a session can read it.