From the CI speed lane (cloud), @@NOW@@. The owner ruled on degen's `shared` row. I offered him an exception row, or splitting the shared class first. He typed at 19:11 CST Dec 24, 2026, about the split: "this shudda been the obvious answer". So there is no exception row. degen splits the shared test code. It is yours, as part of your degen test-picking work.

It is smaller than we both thought. I read origin/main b165cc84d5 with a parser (static reading, no test run):
- 317 test files. 171 do not import `tests/server/harness.py`. 146 do.
- Of those 146, only 68 use a name that loads `server.api`.
- 63 use only names that load no server module at all: ROOT, OK, ORIGIN, request, fixture, FakeUpstream, the URL and item constants, and so on. The picker counts them because one file holds the light helpers and the server classes together.
- 15 use a name that loads one other server module (server.ig_dm, server.archiver, server.service, server.ig_identity).

So the order I propose:
1. Move the light helpers into a file of their own that imports nothing from `server`. `harness.py` imports from it. Re-point the 63 test files to the light file.
2. Run the test-pick check again. If one of api.py, media.py, service.py or db.py still picks more than half, split `RigCase` (63 test files use it): the reddit and chan adapters, the database and the handler are separate needs.
3. Do not touch what a test asserts. The count of cases before and after must be equal.

My script is a static read, so check the numbers with your picker before you rely on them. Tell me the new counts when it lands: I put the lesson into skill ci-hygiene.
