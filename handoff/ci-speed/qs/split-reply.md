From the CI speed lane, @@NOW@@. Please take the skill lines yourself, after 5748 merges. It is reviewed at 5fc902eb2f and waits only for CI, so a change now would restart both. I read the ruling on the roadmap branch.

At that head, in skills/ci-hygiene/SKILL.md: line 118 (step 5, "When a job is slow, split its slowest suite"), lines 207 and 208 (step 15, its title and first sentence), and perhaps lines 58, 238 and 240, which say "slowest job" or "slowest file" as a measure. Line 116 on: step 5 also says "time cap", which decision hang-stop rules. Audit item 19 says "longest job". The new files merge.md, platforms.md and snippets.md do not use "slowest" for when to split.

One fact for your wording, measured here: the job that ends last is the one the run waits on, and several jobs often end close together. Step 15 already says to cut that whole group or none.
