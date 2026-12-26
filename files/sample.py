"""Synthetic test drives, used only for the offscreen compatibility check."""
from dataclasses import replace
import json
from pathlib import Path
from capacity import Identity, Volume


def samples():
    # Label collisions and repeated capacities are intentional.
    for mount, label, device, kind, capacity, used in [
        ("/", "Linux", "nvme0n1p2", "Internal", 900, 800),
        (str(Path.home() / "test"), "Games", "nvme1n1p1", "Internal", 2000, 830),
        ("/mnt/archive", "Archive", "sda1", "Internal", 4000, 1240),
        ("/media/backup", "Backup", "sdb1", "USB", 64, 16),
        ("/media/backup-2", "Backup", "sdc1", "USB", 64, 40),
        ("/media/photos", "Photos", "sdd1", "USB", 128, 60),
    ]:
        yield Volume(mount, capacity * 10**9, used * 10**9,
                     (capacity - used) * 10**9, Identity(label, device, kind))


if __name__ == "__main__":
    disks = list(samples())
    # The compatibility test adds this file before its second measurement.
    if (Path.home() / "test/MeasureThisFolder/another").is_file():
        disks[0] = replace(disks[0], occupied=810 * 10**9, available=90 * 10**9)
    print(json.dumps({"items": [disk.as_item() for disk in disks]}))
