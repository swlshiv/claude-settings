"""The one split of items over shards by their seconds: the draft run's selector (.github/scripts/touched-tests.py) and the shared
action actions/touched-tests use it."""


def balanced(seconds, count):
    """{item: seconds} -> the non-empty ones of `count` shards, each sorted: each item, the longest first, goes to the shard with
    the least so far."""
    shards = [[] for _ in range(count)]
    totals = [0] * count
    for item in sorted(seconds, key=lambda i: (-seconds[i], i)):
        lightest = totals.index(min(totals))
        shards[lightest].append(item)
        totals[lightest] += seconds[item]
    return [sorted(shard) for shard in shards if shard]
