# Mutant rows for the cloud test as the load brake reads it (hooks/shared_names.py is_cloud, its one home, decision
# machine-load-brake). Each row fixes its answer: the brake then judges one surface as the other. Row shape:
# (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("cloud test: is_cloud is never true, so a cloud session reads the brake mode file and turbo lifts the cloud CPU row",
     'return (os.environ if env is None else env).get("CLAUDE_CODE_REMOTE") == "true"',
     'return False',
     "guard", "a turbo file in a cloud session, 3.5 per CPU, heavy lint: refused at the cloud row"),
    ("cloud test: is_cloud is always true, so a computer reads no brake mode and turbo's raised CPU limit is lost",
     'return (os.environ if env is None else env).get("CLAUDE_CODE_REMOTE") == "true"',
     'return True',
     "guard", "turbo, 4.5 per CPU, heavy lint: allowed (turbo Busy is 5.0)"),
]
