Three rows of the compliance check failed repos that do things right.

- **`ci runner`.** An `xcode-<N>` runner newer than the pinned Mac image now passes when the repo says once, in a workflow comment or a decision record, which SDK needs it. home, degen and mailaudit need the iOS 27.1 SDK and already say so. `macos-latest`, `xcode-latest` and an older image stay gaps. This corrects PR 5752 of the same day, which called every such runner a gap while skill `ios-apps` allowed it.
- **`excel`.** A web or iPhone repo that only holds a data workbook is n/a. A workbook that can hold macros, or a VBA file, still puts a repo in scope.
- **The old notes file** is an optional kind. The rule says that file takes deletes only, so a repo that emptied and deleted it must pass.

Tried on six child repos, before and after. The only changed lines: `ci runner` passes in home, degen and mailaudit; `excel` is n/a in q_max; `layout` is in shape in ios-adblock. banchi has no change.

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
