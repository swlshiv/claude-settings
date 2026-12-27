# Runs each line of the file $1 as its own check, four at a time, and prints the end of each result.
D=/tmp/claude-0/s/536499221305/scratchpad/qs/out
mkdir -p "$D"
export D
xargs -P 4 -d '\n' -I{} bash -c 'n=$(echo "{}" | tr -c "A-Za-z0-9" _ | cut -c1-60); ~/.claude/bin/verdict {} > "$D/$n" 2>&1; echo "== {}"; tail -40 "$D/$n" | cut -c1-330' < "$1"
