"""Linux storage readings for Drive Storage Plus. No paths are passed to a shell."""
from dataclasses import dataclass
import json
import os
import re
from pathlib import Path

GIGA = 10**9
MEGA = 10**6


def decode_path(field):
    return os.fsdecode(re.sub(rb'\\([0-7]{3})',
                              lambda m: bytes([int(m[1], 8)]), field))


def local_mounts(lines):
    # Use the mount root, mount point and device fields from procfs. Prefer
    # canonical mount roots over arbitrary bind mounts, and the system volume first.
    options = {}
    for line in lines:
        fields, sep, extra = line.partition(b" - ")
        info, backing = fields.split(), extra.split()
        if not sep or len(info) < 6 or len(backing) < 2:
            continue
        target = decode_path(info[4])
        source = backing[1]
        if target != "/":
            if not source.startswith(b"/dev/") or source.startswith((b"/dev/loop", b"/dev/sr")):
                continue
            if backing[0] in (b"squashfs", b"iso9660", b"tmpfs", b"devtmpfs"):
                continue
            if target.split("/")[1] in ("boot", "efi", "sys", "proc", "dev"):
                continue
        # Multiple Btrfs subvolumes usually share one capacity pool.
        priority = (target != "/", info[3] != b"/", target.count("/"), len(target), target)
        options.setdefault(source, []).append(priority)
    return sorted((sorted(paths), decode_path(source)) for source, paths in options.items())


def decimal(value, unit=GIGA):
    digits = 1 if value < unit * 100 else 0
    s = f"{value / unit:.{digits}f}"
    return s.removesuffix(".0")


def amount(value):
    if value == 0 or value >= GIGA:
        return decimal(value) + " GB"
    if value < MEGA:
        return "<1 MB"
    return decimal(value, MEGA) + " MB"


def plain(s):
    return " ".join("".join(c if c.isprintable() and c not in "<>" else " " for c in s).split())[:64]


@dataclass(frozen=True)
class Identity:
    label: str = ""
    device: str = ""
    kind: str = "Internal"


def read_text(path):
    try:
        return path.read_text(errors="replace").strip()
    except OSError:
        return ""


def volume_label(device, udev):
    # Read the filesystem label only. Never show hardware serial numbers.
    number = read_text(device / "dev")
    if not re.fullmatch(r"[0-9]+:[0-9]+", number):
        return ""
    fields = {}
    for line in read_text(udev / ("b" + number)).splitlines():
        if line.startswith(("E:ID_FS_LABEL_ENC=", "E:ID_FS_LABEL=")):
            key, _, value = line.partition("=")
            fields[key] = value
    encoded = fields.get("E:ID_FS_LABEL_ENC")
    if encoded:
        raw = re.sub(rb"\\x([0-9a-fA-F]{2})", lambda m: bytes([int(m[1], 16)]), encoded.encode())
        return plain(raw.decode(errors="replace"))
    return plain(fields.get("E:ID_FS_LABEL", ""))


def identify(source, sysfs=Path("/sys/class/block"), udev=Path("/run/udev/data")):
    if not source.startswith("/dev/"):
        return Identity()
    name = os.path.basename(os.path.realpath(source))
    if not name or name in (".", ".."):
        return Identity()
    block = sysfs / name
    if not block.is_dir() and source.startswith("/dev/mapper/"):
        # Some environments expose sysfs without the device nodes.
        block = next((d for d in sysfs.glob("dm-*") if read_text(d / "dm/name") == name), block)
        name = block.name
    if not block.is_dir():
        return Identity()
    label = volume_label(block, udev)
    # Look through device-mapper layers for an encrypted or logical volume.
    # Keep the mounted device as a discriminator for multiple logical volumes.
    pending, leaves, seen = [block], [], set()
    while pending and len(seen) < 64:
        node = pending.pop()
        if node.name in seen:
            continue
        seen.add(node.name)
        try:
            parents = list((node / "slaves").iterdir())
        except OSError:
            parents = []
        if not parents:
            leaves.append(Path(os.path.realpath(node)))
        pending.extend(parents)
    kind = "Internal"
    for leaf in leaves:
        disk = leaf.parent if (leaf / "partition").exists() else leaf
        if any(re.fullmatch(r"usb[0-9]+", component) for component in disk.parts):
            kind = "USB"
            break
        if read_text(disk / "removable") == "1" or disk.name.startswith("mmcblk"):
            kind = "Removable"
    if len(leaves) == 1 and read_text(block / "dm/uuid").startswith("CRYPT-"):
        name = leaves[0].name
    return Identity(label, plain(name), kind)


def drive_name(mount, identity):
    if mount == "/":
        return "System"
    if identity.label:
        return plain(identity.label)
    if mount == "/home":
        return "Home"
    guess = plain(os.path.basename(mount))
    # Unlabeled drives often mount under a filesystem UUID.
    if (not guess or guess == identity.device or re.fullmatch(r"[a-fA-F0-9-]{8,}", guess)):
        return {"USB": "USB Drive", "Removable": "Removable"}.get(identity.kind, "Internal")
    return guess


@dataclass(frozen=True)
class Volume:
    mount: str
    capacity: int
    occupied: int
    available: int
    identity: Identity = Identity()

    def as_item(self):
        pct = self.occupied * 100 / self.capacity
        whole = int(pct + 0.5)
        percent = ("<1%" if self.occupied and whole == 0 else
                   ">99%" if whole == 100 and self.available else f"{whole}%")
        label = drive_name(self.mount, self.identity)
        device = self.identity.device
        kind = self.identity.kind
        free = amount(self.available)
        line = f"{percent}  {free} Free"
        # A plain-text meter also works in a stock Files window.
        cells = round(14 * self.occupied / self.capacity)
        if self.occupied and cells == 0:
            cells = 1
        if self.available and cells == 14:
            cells = 13
        bar = "█" * cells + "░" * (14 - cells)
        used = amount(self.occupied)
        if self.capacity >= GIGA:
            used = used.removesuffix(" GB")
        description = f"{used} of {amount(self.capacity)} used"
        if self.mount != "/":
            hint = f"{kind} · {device}" if device else kind
            description = f"{label} ({hint})\n{description}"
        # Precision finer than one hundredth of a percent causes sidebar resets
        # on routine writes, even when every displayed number is unchanged.
        meter = max(0.01, pct) if self.occupied else 0.0
        return {
            "id": self.mount, "icon": "drive",
            "name": bar + "\n" + line, "subtitle": description,
            "details": [["Usage", f"{meter:.2f}"], ["Available", free], ["Drive", label],
                        ["Device", device or "–"], ["Type", kind]],
            # Keep the root volume as the identity and the source of the readings.
            "open": {"path": str(Path.home()) if self.mount == "/" else self.mount},
        }


def volumes(lines, inspect=os.statvfs, lookup=identify):
    seen = set()
    for choices, source in local_mounts(lines):
        for *_, mount in choices:
            try:
                fs = inspect(mount)
            except OSError:
                continue
            if fs.f_blocks <= 0 or not fs.f_frsize:
                continue
            identity = lookup(source)
            # Ignore repeated subvolume mounts but keep two cloned USB sticks distinct.
            key = (fs.f_fsid, identity.device)
            if fs.f_fsid and key in seen:
                break
            seen.add(key)
            total = fs.f_blocks * fs.f_frsize
            used = max(0, min(total, total - fs.f_bfree * fs.f_frsize))
            free = max(0, min(total - used, fs.f_bavail * fs.f_frsize))
            yield Volume(mount, total, used, free, identity)
            break


def main():
    with open("/proc/self/mountinfo", "rb") as mounts:
        disks = sorted(volumes(mounts), key=lambda v: (
            v.mount != "/", v.identity.kind != "Internal", v.identity.device, v.mount))
        rows = [v.as_item() for v in disks]
    print(json.dumps({"items": rows[:64]}))


if __name__ == "__main__":
    main()
