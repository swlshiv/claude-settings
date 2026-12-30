for p in 6049 6060 6064 6066 6048; do gh api repos/swlshiv/claude-settings/pulls/$p --jq '"\(.number) draft=\(.draft) \(.state) merged=\(.merged) \(.mergeable_state) \(.head.sha[0:10])"'; done
gh api repos/swlshiv/banchi/pulls/1451 --jq '"banchi \(.number) draft=\(.draft) \(.state) merged=\(.merged) \(.mergeable_state) \(.head.sha[0:10])"'
gh api 'repos/swlshiv/claude-settings/actions/runs?event=merge_group&per_page=8' --jq '.workflow_runs[]|"\(.id) \(.status) \(.conclusion) \(.created_at) \(.head_branch)"' | cut -c1-110
