# The Busy disk line never fires first on a drive under 50 GB

**What.** Once PR 4827 (disk stop) merges, on a drive under 50 GB the Full disk line (15% of the drive or 5 GB, the smaller) sits above the Busy disk line (10% or 15 GB, the smaller). So the disk Busy refusal never fires first there. The Full line is stricter, not a hole: it refuses and stops at a higher free space than the Busy line would, so no run the Busy line would stop gets through. The record does not state this order.

**Where.** `hooks/guard_load_brake.py`, once PR 4827 merges: the Busy disk floor (`LOAD_BUSY_DISK_SHARE`, `LOAD_BUSY_DISK_GB`) and the Full disk floor (`_full_disk_line`, read by `load_full`).

**Decision.** `machine-load-brake` (the machine load brake). It states both floors. It does not state their order under 50 GB.

**Retire.** Decision `machine-load-brake` states the order on a drive under 50 GB, with the owner's grant on whether the Busy floor should move. Then a case in `lint/test_verdict.py` (class `DiskStopTest`, from PR 4827) holds the order on a 40 GB drive: free space that falls to 4.5 GB, between the Busy floor (4.0 GB) and the Full floor (5.0 GB), stops the child.

Seen: 2026-12-16 x2
