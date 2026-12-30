# Rebuilt 2026-12-24 so the saved copy loads the mods (claude-settings PR 5751).
f=$(mktemp)
if ! curl -fsS --max-time 20 https://raw.githubusercontent.com/swlshiv/claude-settings/stable/cloud-setup.sh -o "$f" \
   && ! curl -fsS --max-time 20 https://raw.githubusercontent.com/swlshiv/claude-settings/main/cloud-setup.sh -o "$f"; then
  : > "$f"
  for d in ${CLAUDE_SETTINGS_SEARCH_ROOTS:-/home/user /root}; do
    for c in "$d"/*/cloud-setup.sh; do
      case "$(git -C "${c%/*}" config --get remote.origin.url 2>/dev/null)" in
        *github.com[/:]swlshiv/claude-settings|*github.com[/:]swlshiv/claude-settings.git) cp "$c" "$f" && break 2 ;;
      esac
    done
  done
fi
if [ -s "$f" ]; then bash "$f" || true; else echo "claude-settings setup: no source: GitHub down, or the repo is private and not under the environment's Repositories"; fi
rm -f "$f"
exit 0
