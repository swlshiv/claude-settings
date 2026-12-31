# The stamp's rename refusal does not say what to do when git does not pair

`actions/stamp/stamp.mjs` refuses a shortened numbered record when git does not pair the two files, which happens when many lines changed in the same pull request. The message says to restore the old name or claim a new number. The working fix is to shorten the name in one pull request with few edits, and edit in another.
