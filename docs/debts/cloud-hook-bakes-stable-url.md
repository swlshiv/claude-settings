# Cloud refresh hook bakes the stable URL

- **What.** The cloud SessionStart refresh hook fetches `${RAW}/install.sh`, the URL built when the install ran. Since commit ffd923adc6 (PR 4971) the hook reads `CLAUDE_SETTINGS_REF` at run time (install.sh:1677), so a later `CLAUDE_SETTINGS_REF=main` changes the URL it fetches. When that fetch fails, the hook prints one WARN line and runs nothing (install.sh:1677). The case that proves the WARN is `caseK21` in `hooks/test_install_src.sh`. The README says the SessionStart hook reads that variable (README.md:124).
- **Where.** `install.sh`: the `HOOK_CMD` line in the cloud block (install.sh:1677), built from `RAW` (install.sh:40; `fall_back_to_main` resets it at install.sh:505). README, the cloud recovery paragraph (README.md:122-130).
- **Decision.** none
- **Retire.** Close it when a deleted `stable` makes the hook print one WARN line, or when the hook reads `CLAUDE_SETTINGS_REF` at run time. `hooks/test_cloud_setup.sh` must hold a case for the first form, with a deleted `stable`, that passes.
