#!/usr/bin/env python3
"""Per-user installer, recovery and removal for Drive Storage Plus."""
import argparse
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
HOME = Path.home()
NAME = "drive-storage-plus"
DATA = Path(os.getenv("XDG_DATA_HOME") or HOME / ".local/share")
APP = HOME / ".local/share" / NAME
STATE = HOME / ".local/state" / NAME
RECEIPT = STATE / "installed.json"
SOURCE = STATE / "source"
PLUGIN = DATA / "folio/plugins" / NAME
KEYS = HOME / ".config/hypr/bindings.lua"
HOOK = HOME / ".config/omarchy/hooks/post-update.d" / (NAME + ".hook")
SYSTEM = Path("/usr/share/applications/folio.desktop")
STOCK = Path("/usr/share/omarchy/config/hypr/bindings.lua")
TOOLS = ("bash", "g++", "pkg-config", "flock", "python3", "du", "nice",
         "sha256sum", "timeout", "update-desktop-database", "desktop-file-validate",
         "omarchy", "/usr/bin/folio", "/usr/lib/qt6/moc", "/usr/lib/qt6/rcc")
PROGRAMS = {"rebuild", "build-id", "ensure", "launch", NAME + ".hook"}
ADDON = ("FolderMenus.qml DriveRow.qml StorageMeter.qml build-id ensure foldermeter.h hover.cpp "
         "hover.qrc launch metadata.json rebuild verify.cpp verify.json").split()
FILES = ["install.py", "VERSION", "README.md", "LICENSE", NAME + ".hook",
         "files/folio.json", "files/capacity.py", "files/sample.py"]
FILES += ["addon/" + n for n in ADDON]
BLOCK = b"""
-- BEGIN drive-storage-plus
do
  local files = o.shell_quote(os.getenv("HOME") .. "/.local/share/drive-storage-plus/addon/launch")
  o.rebind("SUPER + SHIFT + F", "File manager", { launch = files })
  o.rebind("SUPER + ALT + SHIFT + F", "File manager (cwd)", { launch = files .. ' "$(omarchy-cmd-terminal-cwd)"' })
end
-- END drive-storage-plus
"""


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def run(*args, **kw):
    return subprocess.run(args, check=True, **kw)


def read(path):
    require(not path.is_symlink(), f"Refusing to replace a link at {path}")
    return path.read_bytes() if path.exists() else None


def write(path, contents, mode=0o600):
    """Replace one regular file atomically in its own directory."""
    require(not path.is_symlink(), f"Refusing to write through a link at {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(contents)
    tmp = Path(temp.name)
    try:
        tmp.chmod(mode)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def mode(path):
    return 0o755 if path.name in PROGRAMS else 0o644


def copy_sources(src, dst, missing_only=False):
    for name in FILES:
        target = dst / name
        if not missing_only or read(target) is None:
            write(target, (src / name).read_bytes(), mode(target))


def sidebar(source):
    return {"manifest.json": (source / "files/folio.json").read_bytes(),
            "capacity.py": (source / "files/capacity.py").read_bytes()}


def managed_sidebar(source):
    if PLUGIN.is_symlink() or not PLUGIN.is_dir():
        return False
    expected = sidebar(source)
    return all(f.name in expected and f.is_file() and read(f) == expected[f.name]
               for f in PLUGIN.iterdir())


def desktop(separate):
    return DATA / "applications" / (NAME + ".desktop" if separate else "folio.desktop")


def entry(separate):
    launcher = str(APP / "addon/launch")
    require(not any(c in launcher for c in '\n\r"\\`$%:'), "Unsupported character in home path")
    text = SYSTEM.read_text()
    require("Exec=folio %U" in text, "Unexpected Folio launcher format")
    text = text.replace("Exec=folio %U", f'Exec="{launcher}" %U')
    text = text.replace("Keywords=folder;file manager;", "Keywords=folder;")
    if separate:
        text = text.replace("Name=Files\n", "Name=Drive Storage Plus\n")
    return text.encode()


def keys(contents):
    run("luac", "-p", "-", input=contents)
    write(KEYS, contents, stat.S_IMODE(KEYS.stat().st_mode) if KEYS.exists() else 0o600)
    if os.getenv("HYPRLAND_INSTANCE_SIGNATURE"):
        run("hyprctl", "reload")
        errors = run("hyprctl", "configerrors", capture_output=True, text=True).stdout.strip()
        require(not errors, "Hyprland rejected the bindings. " + errors)


def preflight(separate):
    missing = [n for n in TOOLS if not shutil.which(n)]
    require(not missing, "Missing dependencies: " + ", ".join(missing))
    run("pkg-config", "--exists", "Qt6Quick", "Qt6Test")
    require(DATA.is_absolute(), "XDG_DATA_HOME must be an absolute path")
    for name in FILES:
        require((HERE / name).is_file(), f"Missing package file {name}")
    for path in (APP, STATE, HOOK, PLUGIN, desktop(separate)):
        require(not path.is_symlink(), f"Existing link left untouched at {path}")
    for path in (APP, STATE, HOOK):
        require(not path.exists(), f"Already present: {path}. Use repair or uninstall first.")
    require(not desktop(separate).exists(), "Custom Files entry found. Try --separate.")
    require(not PLUGIN.exists(),
            f"Existing plugin at {PLUGIN} left untouched. Move it aside first.")
    if not separate:
        require(shutil.which("luac") and KEYS.is_file(), "Omarchy Lua bindings required. Try --separate.")
        helpers = Path("/usr/share/omarchy/default/hypr/helpers.lua")
        require(helpers.exists() and all(s in helpers.read_text() for s in ("o.rebind", "o.shell_quote")),
                "Unsupported keybinding helpers. Try --separate.")
        current = read(KEYS)
        require(b"drive-storage-plus" not in current,
                "Existing storage shortcut found. Try --separate.")
        run("luac", "-p", "-", input=current + BLOCK)


def install(separate, check_only):
    preflight(separate)
    APP.parent.mkdir(parents=True, exist_ok=True)
    dest = desktop(separate)
    with tempfile.TemporaryDirectory(dir=APP.parent, prefix=".folio-check-") as tmp:
        stage = Path(tmp) / NAME
        copy_sources(HERE, stage)
        launcher = entry(separate)
        trial = Path(tmp) / dest.name
        write(trial, launcher)
        run("desktop-file-validate", trial)
        print("Building and checking Files in a temporary profile…", flush=True)
        run(stage / "addon/rebuild")
        if check_only:
            print("Ready to install. No launchers, shortcuts or plugins were changed.")
            return
        previous = None if separate else read(KEYS)
        record = {"version": (stage / "VERSION").read_text().strip(), "separate": separate,
                  "data": str(DATA)}
        STATE.mkdir(mode=0o700, parents=True)
        try:
            copy_sources(stage, SOURCE)
            write(STATE / "launcher.desktop", launcher)
            if previous is not None:
                write(STATE / "bindings.before", previous)
            stage.rename(APP)
            PLUGIN.mkdir(parents=True)
            for name, data in sidebar(APP).items():
                write(PLUGIN / name, data, 0o644)
            write(dest, launcher, 0o644)
            run("update-desktop-database", dest.parent)
            run("omarchy", "hook", "install", "post-update", APP / HOOK.name)
            require(read(HOOK) == read(APP / HOOK.name), "Hook installation failed")
            write(RECEIPT, json.dumps(record).encode())
            if previous is not None:
                keys(previous + BLOCK)
        except BaseException:
            print("Install failed. Rolling back managed files.", file=sys.stderr)
            if previous is not None and read(KEYS) == previous + BLOCK:
                write(KEYS, previous, stat.S_IMODE(KEYS.stat().st_mode))
                if os.getenv("HYPRLAND_INSTANCE_SIGNATURE"):
                    subprocess.run(["hyprctl", "reload"])
                    subprocess.run(["hyprctl", "configerrors"])
            if read(HOOK) == read(HERE / HOOK.name):
                HOOK.unlink()
            if read(dest) == launcher:
                dest.unlink()
                subprocess.run(["update-desktop-database", dest.parent])
            if managed_sidebar(HERE):
                shutil.rmtree(PLUGIN)
            if APP.exists() and not stage.exists():
                APP.rename(stage)
            shutil.rmtree(STATE)
            raise
    print("Installed. Open a new " + ("Drive Storage Plus" if separate else "Files") + " window.")


def receipt():
    require(RECEIPT.is_file(), "No Drive Storage Plus installation found.")
    record = json.loads(RECEIPT.read_text())
    require(record["data"] == str(DATA), "Please use the same XDG_DATA_HOME as at installation.")
    return record


def repair(storage_only):
    record = receipt()
    require(not PLUGIN.is_symlink(), "Storage path is a link.")
    for name, contents in sidebar(SOURCE).items():
        dest = PLUGIN / name
        current = read(dest)
        if current is None:
            write(dest, contents, 0o644)
        elif current != contents:
            print(f"Kept a local change in {dest}", file=sys.stderr)
    if storage_only:
        return
    require(not any(path.is_symlink() for path in (APP, APP / "addon", APP / "files")),
            "The installed application directory contains a link.")
    copy_sources(SOURCE, APP, missing_only=True)
    dest = desktop(record["separate"])
    current = read(dest)
    if current is None or (not record["separate"] and current == read(SYSTEM)):
        write(dest, read(STATE / "launcher.desktop"), 0o644)
        run("update-desktop-database", dest.parent)
    elif current != read(STATE / "launcher.desktop"):
        print("Preserved a customized launcher.", file=sys.stderr)
    if not record["separate"]:
        before = read(STATE / "bindings.before")
        current = read(KEYS)
        if current is None or current == before or current == read(STOCK):
            merged = (before if current is None else current) + BLOCK
            try:
                keys(merged)
            except BaseException:
                if current is None:
                    KEYS.unlink(missing_ok=True)
                else:
                    write(KEYS, current, stat.S_IMODE(KEYS.stat().st_mode))
                if os.getenv("HYPRLAND_INSTANCE_SIGNATURE"):
                    subprocess.run(["hyprctl", "reload"])
                    subprocess.run(["hyprctl", "configerrors"])
                raise
        elif BLOCK not in current:
            print("Preserved customized shortcuts.", file=sys.stderr)
    if read(HOOK) is None:
        run("omarchy", "hook", "install", "post-update", APP / HOOK.name)
    run(APP / "addon/ensure")


def uninstall():
    record = receipt()
    dest = desktop(record["separate"])
    # Refuse to discard user changes. Extra bindings outside our block survive.
    require(read(HOOK) in (None, read(SOURCE / HOOK.name)), "Modified update hook. Preserve it first.")
    require(read(dest) in (None, read(STATE / "launcher.desktop")), "Modified launcher. Preserve it first.")
    require(not PLUGIN.is_symlink() and (not PLUGIN.exists() or managed_sidebar(SOURCE)),
            "The Storage folder was edited. Move it aside first.")
    require(not APP.is_symlink() and not STATE.is_symlink(), "Unexpected installation link.")
    known = set(FILES + ["addon/.checked", "addon/.failed", "addon/.build.lock",
                         "addon/last-check.log", "addon/generic/libdrivestorageplus.so"])
    for p in APP.rglob("*"):
        name = str(p.relative_to(APP))
        require(not p.is_symlink() and (p.is_dir() or name in known), f"Preserve {p} first.")
        if name in FILES:
            require(read(p) == read(SOURCE / name), f"Modified source. Preserve {p} first.")
    state_files = {"installed.json", "bindings.before", "launcher.desktop"}
    state_files.update("source/" + name for name in FILES)
    for p in STATE.rglob("*"):
        require(not p.is_symlink() and (p.is_dir() or str(p.relative_to(STATE)) in state_files),
                f"Preserve {p} before removing the recovery folder.")
    if not record["separate"] and KEYS.exists():
        current = read(KEYS)
        if BLOCK in current:
            keys(current.replace(BLOCK, b"", 1))
        else:
            require(b"drive-storage-plus" not in current, "Remove the modified shortcut block first.")
    HOOK.unlink(missing_ok=True)
    dest.unlink(missing_ok=True)
    if dest.parent.exists():
        run("update-desktop-database", dest.parent)
    if PLUGIN.exists():
        shutil.rmtree(PLUGIN)
    if APP.exists():
        shutil.rmtree(APP)
    shutil.rmtree(STATE)
    print("Removed Drive Storage Plus. Reopen Files.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "check", "repair", "uninstall"), nargs="?", default="install")
    parser.add_argument("--separate", action="store_true", help="Create a separate launcher and leave shortcuts alone")
    parser.add_argument("--storage-only", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    require(os.geteuid() != 0, "Run this as your normal desktop user, without sudo.")
    os.umask(0o022)
    if args.action in ("install", "check"):
        install(args.separate, args.action == "check")
    elif args.action == "repair":
        repair(args.storage_only)
    else:
        uninstall()


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, subprocess.CalledProcessError, ValueError, KeyError) as error:
        sys.exit(f"Drive Storage Plus — {error}")
