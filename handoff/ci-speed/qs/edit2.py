def sub(p, o, n):
    s = open(p, encoding='utf-8').read()
    assert s.count(o) == 1, (p, o[:50], s.count(o))
    open(p, 'w', encoding='utf-8').write(s.replace(o, n))


w = '.github/workflows/checks.yml'
sub(w, "# The waiting page suite, split from checks-shoot after it ran 9.5 min there.", "# The page suite, split from checks-shoot after it ran 9.5 min there.")
sub(w, "# named fixtures built. It is opt-in, so no shard runs it.", "# named fixtures built. It is opt-in, so no GUARD_SHARD job runs it.")
print('edited')
