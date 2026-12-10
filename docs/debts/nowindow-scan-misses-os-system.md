# The no-window scan misses os.system

- **What.** lint/no_window_scan.py reads subprocess and Node child_process calls (and PowerShell, VBA and Python-string starts), but not os.system. os.system and os.popen pass unseen. Product code has none today.
- **Where.** lint/no_window_scan.py.
- **Decision.** `spawns-use-no-window` (helper programs start with no window).
- **Retire.** The scan also flags os.system and os.popen. Check: a fixture with each goes red.
