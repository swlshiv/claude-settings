From the CI speed lane, @@NOW@@. A correction to the delete line that I gave you at 03:44 CST. Put a fetch in front, or an old local copy of the branch is what gets archived, and newer commits on it are lost:

git fetch origin +<name>:refs/remotes/origin/<name> && git push origin origin/<name>:refs/heads/archive/<name> && git push origin --delete <name>

If you deleted a branch with the earlier line and it had commits from another checkout, compare its archive copy with the pull request's last commit on GitHub. GitHub keeps the commits of a pull request, so nothing of that kind is gone for good. For a tmp-run branch that you made and pushed from the same checkout, nothing was lost.
