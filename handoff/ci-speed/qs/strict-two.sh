# Fresh read-only copies of banchi and q_max at their origin/main, then each probe group with the lint of claude-settings main.
set -u
S=/tmp/claude-0/s/536499221305/scratchpad
CS=/home/user/claude-settings/.claude/worktrees/main-now
OUT=$S/qs/strict-two
mkdir -p "$OUT" "$S/strict"
one() {
  src=$1; name=$2; url=$3
  git -C "$src" fetch origin main > "$OUT/$name-fetch.txt" 2>&1
  sha=$(git -C "$src" rev-parse refs/remotes/origin/main)
  dst=$S/strict/$name
  if [ ! -d "$dst/.git" ]; then git clone --quiet --no-checkout "$src" "$dst"; fi
  git -C "$dst" fetch --quiet "$src" "+refs/remotes/origin/main:refs/remotes/origin/main"
  git -C "$dst" remote set-url origin "$url"
  git -C "$dst" switch --quiet --detach "$sha"
  git -C "$dst" symbolic-ref refs/remotes/origin/HEAD refs/remotes/origin/main
  echo "$name at $sha"
  for g in lag layout design lanecap playwright ios excel words supersede slugs restates aligned hooks facts hookpaths ci; do
    PYTHONDONTWRITEBYTECODE=1 timeout 300 python3 "$CS/lint/compliance_probes.py" "$g" "$dst" > "$OUT/$name-$g.txt" 2>&1
    echo "  $name $g exit $?"
  done
}
one /home/user/swlshiv/banchi banchi https://github.com/swlshiv/banchi &
one /home/user/q_max q_max https://github.com/compassdc/q_max &
wait
git -C "$CS" log -1 --format='claude-settings %h %ci'
