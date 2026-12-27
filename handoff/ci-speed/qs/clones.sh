cd / || exit 1
find . -maxdepth 1 -name '*:*'
mkdir -p /home/user/swlshiv
c() { # url dir
  if git -C "$2" rev-parse HEAD >/dev/null 2>&1; then echo "have $2"; return; fi
  [ -e "$2" ] && { echo "occupied $2"; return; }
  GIT_LFS_SKIP_SMUDGE=1 git clone -q --depth 1 "$1" "$2" && echo "cloned $2 $(git -C "$2" rev-parse --short HEAD) $(du -sh "$2" | cut -f1)" || echo "FAILED $2"
}
c https://github.com/swlshiv/banchi /home/user/swlshiv/banchi
c https://github.com/swlshiv/mailaudit /home/user/swlshiv/mailaudit
c https://github.com/swlshiv/home /home/user/home
c https://github.com/swlshiv/ios-adblock /home/user/ios-adblock
c https://github.com/swlshiv/joyous /home/user/joyous
c https://github.com/swlshiv/degen /home/user/degen
c https://github.com/swlshiv/frag-head-beta /home/user/frag-head-beta
c https://github.com/compassdc/q_max /home/user/q_max
for d in /home/user/swlshiv/banchi /home/user/swlshiv/mailaudit /home/user/home /home/user/ios-adblock /home/user/joyous /home/user/degen /home/user/frag-head-beta /home/user/q_max; do
  echo "== $d: $(ls "$d/.github/workflows" 2>/dev/null | tr '\n' ' ')"
  grep -hoE 'runs-on: .*|container:.*|merge_group:?|xcodebuild|swift test|playwright|docker[ -][a-z]+|actions/cache|setup-node|setup-uv|screenshot|services:' -r "$d/.github/workflows" 2>/dev/null | sed 's/ *$//' | sort | uniq -c | sort -rn | head -14
  git -C "$d" ls-files | grep -iE '(^|/)(dockerfile|docker-compose|compose\.ya?ml|\.devcontainer|Package\.swift|project\.yml|package\.json|pyproject\.toml|playwright\.config)' | head -8
done
