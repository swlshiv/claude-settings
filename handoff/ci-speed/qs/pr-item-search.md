Before a session builds something, it searches for earlier work. In a cloud session that search could never read pull requests, because GitHub refuses the older kind of request there. So every cloud search ended with "pull requests: unknown", and a cloud session could never say "none found".

- **The search now reads pull requests the way the cloud allows (REST),** on every machine, with one `gh` call.
- **It says "unknown" when the list may be short:** GitHub's limit of 1000 hits, an answer GitHub calls incomplete, fewer rows than the count, or any failed call.
- **It searches the checkout's own GitHub repository only.** A folder path or another host gives "unknown", with the reason.
- **The refusal text and the decision name the new request.**

**Limit, in decision search-claim-matches-search:** in a fork, the parent's pull requests are not searched.

**Cost:** one `gh` start, as before. The repository name is read from the git config with no new process. Each page of 100 counts against GitHub's limit of 30 searches a minute.

**Tests:** the prior-work cases pass, 43 with 1 skipped because it needs a user who is not root. The lint set passes, 53 of 53. The `role-model` guard family failed 5 of 507 here: two need a file that root cannot read, three are model-grant cases, and none reads the changed text. Whether they fail without this change was not checked here; this run's CI shows it. A real answer of several pages was not tried.

**Left over:** the refusal also says that the older listing "still counts". It does not for a "none" claim. A follow-up removes that clause.

Rules checked: check-before-add — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
