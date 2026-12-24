for p in ("merge/merge.py", "merge/test_merge.py"):
    for i, x in enumerate(open(p, encoding="utf-8").read().split("\n")):
        if x.startswith(("<<<<<<< ", ">>>>>>> ")) or x == "=======":
            print(p, i + 1, x[:60])
