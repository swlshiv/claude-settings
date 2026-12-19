# Installer comments cite the old linked-tree decision

- **What.** install.sh and hooks/test_install_src.sh cite merge-reinstalls-from-main for the rule that a linked worktree is allowed only at <clone>-live, detached at main. That rule now lives in install-refuses-linked-tree. The off-main line comment in hooks/test_install_src.sh is the same case.
- **Where.** install.sh; hooks/test_install_src.sh.
- **Decision.** `install-refuses-linked-tree`, the installer refuses a linked worktree, except the live pin.
- **Retire.** Re-point the comments that state these rules.
