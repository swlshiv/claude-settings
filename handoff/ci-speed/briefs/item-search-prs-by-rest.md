# Lane `lane/item-search-prs-by-rest`: the prior-work search reads pull requests in the cloud too

Read common.md in this folder for the repo, the commit form and the report. Its child-repo part and its list of ids do not apply here. Base: origin/main.

**The gap (step:item-search-prs-by-rest on the roadmap branch; mail 76a155ee21fa of banchi's cloud session, 18:13 CST Dec 26, 2026).** `bin/item-search --prior-work <words>` reads pull requests with `gh pr list --search` (`_prior_pull_requests`, lint/search_claims.py). That is GraphQL, which a cloud session is refused ("GraphQL is not available from Claude Code sessions; use the REST API"). So each cloud run prints `sources searched: 10/11` and `unknown: pull requests`, a brief can never say `Prior work: none found` there, and a pull request with the same work stays unseen.

**The build.** Read them by REST: `gh api -X GET search/issues -f q='repo:<owner>/<name> is:pr <words>'`. It works here (measured: 63 hits for "early red queue", 18:18 CST Dec 26, 2026). Prefer REST as the only route, on a computer too, so that one route is tested everywhere and it spends none of the GraphQL budget. If something the printed line needs is lost, say so in the report and keep the old route as the fallback on a computer only.

**Must stay true:**
- The printed line keeps its form where its readers parse it: number, state (open, closed, merged: REST gives `pull_request.merged_at`), title. The head branch name is not in the search rows: find who reads it before you drop it, and never spend one call per row to get it.
- Every hit is in the total. The cap stays (`PR_LIMIT`): a search that reaches the cap, or that GitHub marks `incomplete_results`, is `unknown` with its reason, never `none`.
- The owner and name come from the repo's own remote, by a reader that exists already. Child repos and forks of the path form work too. No remote, or a remote that is not GitHub: `unknown` with the reason.
- A word that GitHub reads as a qualifier (`is:open`, a leading `-`, a quote) must not narrow the search silently.
- A failed read, a 403, a 422 and the search rate limit (30 a minute) read `unknown` with the reason.
- The guards that read this output (rule spawn-searches-existing-builds, and the reader of a `gh pr list` in the same file, near `rest[:2] == ["pr", "list"]`) accept the new source, and still accept what they accept today.
- Cost: still one gh call. Say it in the header of bin/item-search only if its count changes.

**Records:** decision search-claim-matches-search or spawn-searches-existing-builds, whichever says how pull requests are read; rewrite in place. Delete no step: the parent session closes step:item-search-prs-by-rest.
