#!/usr/bin/env python3
"""Run from an extracted checkout. All installer writes go to a temporary home."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'files'))
from capacity import Volume, volumes, Identity
from types import SimpleNamespace


def readings():
    mounts = [
        rb'33 22 0:1 /@ / rw - btrfs /dev/root rw',
        rb'34 22 0:1 /@home /home rw - btrfs /dev/root rw',
        rb'35 22 8:1 / /boot rw - vfat /dev/boot rw',
        rb'36 22 0:4 / /tmp rw - tmpfs tmpfs rw',
        rb'37 22 8:2 / /run/media/My\040Stick rw - ext4 /dev/stick rw',
        rb'38 22 8:3 / /mnt/blocked rw - ext4 /dev/noread rw',
        rb'39 22 8:4 / /mnt/other rw - ext4 /dev/repeat rw',
        rb'40 22 8:5 / /mnt/bad rw - ext4 /dev/zero rw',
        b'bad input',
    ]

    def fs(path):
        if path == '/mnt/blocked':
            raise PermissionError()
        return SimpleNamespace(f_fsid=2 if path.endswith('Stick') else 1, f_frsize=1000000,
                               f_blocks=0 if path.endswith('bad') else 900000,
                               f_bfree=100000, f_bavail=100000 if path == '/' else 400)
    system, usb = [v.as_item() for v in volumes(mounts, fs, lambda _: Identity())]
    assert system['id'] == '/' and system['open']['path'] == str(Path.home())
    assert system['subtitle'] == '800 of 900 GB used'
    assert usb['open']['path'] == usb['id']
    other = Volume('/mnt/other', 10**9, 0, 10**9, Identity('System', 'sdb1', 'USB')).as_item()
    assert other['open']['path'] == other['id'] == '/mnt/other'
    assert system['name'].endswith('89%  100 GB Free')
    # A small write must not invalidate Folio's fallback model.
    minor = Volume('/', 900 * 10**9, 800 * 10**9 + 256000, 100 * 10**9 - 256000)
    assert minor.as_item() == system
    assert float(Volume('/', 10**9, 1, 10**9 - 1).as_item()['details'][0][1]) > 0
    assert usb['id'] == '/run/media/My Stick' and usb['name'].endswith('400 MB Free')
    assert len(usb['name'].splitlines()[0]) == 14
    assert Volume('/', 10**9, 0, 10**9).as_item()['name'].endswith('0%  1 GB Free')
    assert Volume('/', 10**9, 10**9, 0).as_item()['name'].endswith('100%  0 GB Free')
    assert Volume('/', 10**9, 1, 10**9-1).as_item()['name'].endswith('<1%  1000 MB Free')
    assert Volume('/', 10**9, 10**9-1, 1).as_item()['name'].endswith('>99%  <1 MB Free')
    assert '<' not in Volume('/media/<b>', 10**9, 10**8, 9*10**8).as_item()['subtitle']
    print('Drive, mount, duplicate, reserved space, formatting and error checks passed.', flush=True)


def device_names(home):
    from capacity import identify, drive_name
    sysfs, udev = home / 'block', home / 'properties'
    sysfs.mkdir()
    udev.mkdir()
    def create(name, group, number, label, removable=False):
        node = home / group / name
        node.mkdir(parents=True)
        (node / 'removable').write_text('1' if removable else '0')
        (node / 'dev').write_text(number)
        (udev / ('b' + number)).write_text('E:ID_FS_LABEL_ENC=' + label + '\n')
        (sysfs/name).symlink_to(node, target_is_directory=True)
        return node

    def lookup(source):
        return identify(source, sysfs, udev)

    first = create('sdb1', 'usb7', '8:17', r'My\x20Backup')
    create('sdc1', 'usb7', '8:33', r'My\x20Backup')
    create('sdd1', 'usb8', '8:49', '')
    create('sda1', 'sata', '8:1', 'Games')
    create('mmcblk0', 'reader', '179:0', 'Camera', True)
    crypt = create('dm-9', 'virtual', '253:9', 'Encrypted')
    (crypt/'dm').mkdir()
    (crypt/'dm/uuid').write_text('CRYPT-test')
    (crypt/'slaves').mkdir()
    (crypt/'slaves/sdb1').symlink_to(first, target_is_directory=True)
    assert lookup('/dev/dm-9').device == 'sdb1'
    assert lookup('/dev/dm-9').kind == 'USB'
    assert lookup('/dev/dm-9').label == 'Encrypted'
    assert lookup('/dev/mmcblk0').kind == 'Removable'
    assert lookup('/dev/sda1').kind == 'Internal'
    assert drive_name('/', lookup('/dev/sda1')) == 'System'
    assert drive_name('/media/0123-ABCD', lookup('/dev/sdd1')) == 'USB Drive'
    assert drive_name('/mnt/local', lookup('/dev/sda1')) == 'Games'
    mounts = [f'37 22 8:2 / /media/drive{i} rw - exfat /dev/sd{letter}1 rw'.encode()
              for i, letter in enumerate('bcd')]
    fs = SimpleNamespace(f_fsid=7, f_frsize=1000, f_blocks=1000, f_bfree=500, f_bavail=500)
    rows = [v.as_item() for v in volumes(mounts, lambda _: fs, lookup)]
    assert [r['details'][3][1] for r in rows] == ['sdb1','sdc1','sdd1']
    assert all(r['details'][4][1] == 'USB' for r in rows)
    assert rows[0]['details'][2][1] == rows[1]['details'][2][1] == 'My Backup'
    assert rows[0]['subtitle'] != rows[1]['subtitle']
    assert len({r['open']['path'] for r in rows}) == 3
    print('Internal, removable, encrypted USB, duplicate labels and matching filesystem IDs passed.')


def verify(home):
    device_names(home)
    env = dict(os.environ, HOME=str(home), XDG_RUNTIME_DIR=str(home/'run'),
               DBUS_SESSION_BUS_ADDRESS='unix:path=' + str(home/'absent'))
    for key in ('WAYLAND_DISPLAY', 'DISPLAY', 'HYPRLAND_INSTANCE_SIGNATURE',
                'XDG_CONFIG_HOME', 'XDG_CACHE_HOME', 'XDG_DATA_HOME', 'XDG_STATE_HOME'):
        env.pop(key, None)
    (home/'run').mkdir(mode=0o700)
    def setup(*args, success=True):
        result = subprocess.run([sys.executable, ROOT/'install.py', *args],
                                env=env, cwd=home, capture_output=True, text=True)
        assert (result.returncode == 0) == success, result.stdout + result.stderr

    bindings = home/'.config/hypr/bindings.lua'
    bindings.parent.mkdir(parents=True)
    bindings.write_text('-- prior settings\n')
    app = home/'.local/share/drive-storage-plus'
    hook = home/'.config/omarchy/hooks/post-update.d/drive-storage-plus.hook'
    desktop = home/'.local/share/applications/folio.desktop'
    disk = home/'.local/share/folio/plugins/drive-storage-plus/capacity.py'
    desktop.parent.mkdir(parents=True, exist_ok=True)
    desktop.write_text('custom')
    setup('install', success=False)
    assert desktop.read_text() == 'custom'
    desktop.unlink()
    setup('install')
    assert (app/'addon/generic/libdrivestorageplus.so').is_file()
    assert disk.is_file() and os.access(hook, os.X_OK)
    assert str(app/'addon/launch') in desktop.read_text()
    assert 'BEGIN drive-storage-plus' in bindings.read_text()
    setup('install', success=False)
    disk.unlink()
    (app/'addon/FolderMenus.qml').unlink()
    desktop.unlink()
    bindings.write_text('-- prior settings\n')
    subprocess.run([hook], check=True, cwd=home, env=env)
    assert (app/'addon/FolderMenus.qml').read_bytes() == (ROOT/'addon/FolderMenus.qml').read_bytes()
    assert desktop.exists() and disk.read_bytes() == (ROOT/'files/capacity.py').read_bytes()
    assert 'BEGIN drive-storage-plus' in bindings.read_text()
    disk.write_text('# local edit\n')
    setup('repair')
    assert disk.read_text() == '# local edit\n'
    setup('uninstall', success=False)
    disk.write_bytes((ROOT/'files/capacity.py').read_bytes())
    with bindings.open('a') as f:
        f.write('-- later settings\n')
    setup('uninstall')
    assert bindings.read_text() == '-- prior settings\n-- later settings\n'
    assert not any(p.exists() for p in (app, desktop, disk.parent, hook,
                                        home/'.local/state/drive-storage-plus'))
    print('Install, offscreen UI, recovery, conflict and uninstall checks passed.')


if __name__ == '__main__':
    readings()
    subprocess.run(['omarchy', 'plugin', 'validate', ROOT], check=True)
    with tempfile.TemporaryDirectory(prefix='folio test ') as tmp:
        verify(Path(tmp))
