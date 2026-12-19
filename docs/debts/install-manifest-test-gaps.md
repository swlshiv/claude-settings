# install.sh's manifest read has two test gaps

- **What.** No case makes `git ls-files` fail during an install, so the branch of `shipped` that treats a failed read as shipped (`SHIP_RC` not 0) never runs under test. No case ships a file name with a space or a non-ASCII character, so the `-z` read and the `tr '\0' '\n'` split are untested on odd names. Read: no git stub in `hooks/test_install_src.sh` fails `ls-files`, and the file holds no non-ASCII byte.
- **Where.** `install.sh`, `ship_load` and `shipped`; `hooks/test_install_src.sh`.
- **Decision.** `install-manifest-prunes`.
- **Retire.** One case feeds git a failed `ls-files` mid-install, and one ships a name with a space and a non-ASCII character.
