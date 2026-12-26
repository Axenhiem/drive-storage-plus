# Drive Storage Plus

**Axenhiem · 1.2.2 · Omarchy**

See how much storage you have left without opening a properties window. A single hard-drive icon sits in the Omarchy bar. Hover for a progress bar, the percentage used and the used, total and available space on the drive that holds your home folder. An optional Files extension adds a meter for each local drive and measures a folder when you right-click it.

![The drive icon in the Omarchy bar](docs/widget.png)

Click the icon to open Files or right-click to refresh. The widget checks once a minute, pauses its timer under a full-screen window and highlights low space below 5% available.

## In Files

![A themed drive meter, the free-space line and the used-space tooltip](docs/drive-hover.png)

The **Drives** section shows a hard-drive icon and a square-edged bar that fills as you use space. The icon, border, fill and free-space line share the sidebar text color. The line below gives the percentage used and the space available to your account. Hover for used and total capacity. The meter and free-space line update in place as you use storage. Press F5 to refresh between automatic updates.

- Click **System** to open your Home folder. The meter still measures the entire system filesystem.
- Right-click **System** and choose **Open Filesystem Root (/)** to browse the top level in the current pane. This uses your normal account permissions.
- Right-click **System** and select **Hide Drive Icon in Bar** or **Show Drive Icon in Bar** to change the top bar without affecting the Files meters. This option appears when the bar widget is installed.
- Click any other drive to open its mount point directly.

![Drive Storage Plus in Files showing a folder size at the top of a right-click menu](preview.png)

### Which drive is which?

**System** is the volume running Linux. Other rows use filesystem labels, such as **Games** or **Archive**, and fall back to the mount name when no label is available. A hard-drive symbol marks internal storage. A flash-drive symbol marks USB or removable storage. The smaller text beside the label is the Linux device name. Two sticks named **Backup** might appear as **sdb1** and **sdc1**. Linux can reassign these names after a restart or reconnect.

Folio's **Devices** section still handles mounting and ejecting. If a connected drive is not mounted, open it there first. **Drives** checks mounted filesystems every ten seconds. Separate data partitions on one disk can have distinct space totals. Subvolumes that share space normally have one meter.

### Folder sizes

Right-click **one folder** in the file pane or a local folder in the sidebar. **Size on disk** stays above the actions as the menu scrolls. The bar and value follow your theme accent. The labeled marks on the bar represent powers of 1,000. Close the menu to cancel a scan. Reopen it after changing the folder to get a fresh measurement. The screenshots use example data.

## Install

Run these commands as your normal desktop user. Review the source first. The widget runs inside Omarchy Shell and the optional extension loads a locally built Qt plugin in Files.

### From a ZIP

Extract the archive and open a terminal inside the extracted directory. Run either or both commands.

| Command | Installs |
| --- | --- |
| `bash install-widget` | The widget on the right of the Omarchy bar |
| `python3 install.py` | The drive meter, tooltip and folder menus in Files |

### From the Omarchy marketplace or GitHub

Add **Drive Storage Plus** from the marketplace once listed, or give `omarchy plugin add` the public GitHub repository URL followed by `--enable`. This installs the bar widget. To add the Files features, review and run the separate installer in that checkout.

```sh
cd ~/.config/omarchy/plugins/axenhiem.drive-storage-plus
python3 install.py
```

### Files setup

Open a **new** Files window from the launcher or with **Super + Shift + F**. **Super + Alt + Shift + F** opens the current folder. Existing windows keep their old code.

The default setup creates a user-level Files launcher and adds a marked block to the two Omarchy shortcuts in `~/.config/hypr/bindings.lua`. If you have a custom launcher or prefer to keep your shortcuts, run `python3 install.py --separate` instead. Launch **Drive Storage Plus** to use the full extension. The sidebar plugin is visible in ordinary Folio windows too, with a basic text meter. Remove any other disk sidebar plugin separately if you see duplicate rows.

To test compatibility before installation, use `python3 install.py check` or `python3 install.py check --separate`.

## Requirements

- **Widget** requires Omarchy Shell with bar widget support, Quickshell, Bash, GNU coreutils and the standard Omarchy font. Local installation also uses the Omarchy CLI and jq.
- **Files** requires Folio, Linux procfs, Python 3.10+, Bash, GNU coreutils, util-linux, desktop-file-utils, GCC with C++17, pkgconf, Qt 6 Base and Declarative including Qt Test, moc and rcc, and the Omarchy hook command. The standard shortcut setup uses Hyprland and luac. Desktop notifications are optional.
- Tested with Omarchy 4.6.1, Folio 0.8.7 and Qt 6.12.1. No system packages are replaced. The components work independently. No network service or background folder index is required.

## Readings and privacy

One GB is 1,000,000,000 bytes. Space reserved by the filesystem and rounding can cause used and available values to add up to less than total capacity. The sidebar shows the root filesystem and mounted local storage devices. It groups shared capacity pools and skips boot partitions, virtual filesystems, optical and loop devices. The home drive and root drive may differ.

A folder scan runs GNU du at reduced priority for up to two minutes. It counts allocated blocks, including hidden items. It follows the selected folder link, skips internal symlinks, and stays on the same filesystem. Shared, sparse or compressed data can make size on disk differ from file lengths or space recovered by deletion. **Partial size** means some data was skipped. **Unavailable** means the scan failed or timed out. The extension does not transmit paths or readings.

## Settings and recovery

To hide the drive icon from a terminal, run `omarchy bar set axenhiem.drive-storage-plus showIcon false --json`. Replace `false` with `true` to show it again. The hidden widget stops polling and keeps its position.

Disable automatic widget checks with `omarchy bar set axenhiem.drive-storage-plus autoRefresh false --json`. Use `true` to restore them.

The optional Files installer puts its code in `~/.local/share/drive-storage-plus`, the sidebar reader under `$XDG_DATA_HOME/folio/plugins/drive-storage-plus` (normally in `~/.local/share`) and recovery files in `~/.local/state/drive-storage-plus`. It installs a per-user Omarchy post-update hook. Missing files can be restored from that copy. A change to Folio or Qt triggers a rebuild and an offscreen compatibility check. This can take a few seconds. If that check fails, the launcher opens standard Files and the basic meter remains available. Future changes to Folio's internal interface may require a new release.

To repair the Files installation, run the following command. Check `~/.local/share/drive-storage-plus/addon/last-check.log` if the extension is paused.

```sh
python3 ~/.local/state/drive-storage-plus/source/install.py repair
```

The repair command preserves local edits. For a new Files release, remove the old extension before running the new installer. Widget updates from Git do not silently replace your locally installed Files code. Keep a copy of your ZIP for recovery after a reset of your home directory.

## Remove

Run the command for each component you installed, then reopen Files. The Files uninstaller removes its own shortcut block, launcher, update hook, sidebar plugin and recovery files. If it finds a modified managed file it may ask you to preserve or move that file first.

```sh
python3 ~/.local/state/drive-storage-plus/source/install.py uninstall
omarchy plugin remove axenhiem.drive-storage-plus
```

## Development

See the [test guide](docs/TESTING.md) and [marketplace checklist](docs/SUBMISSION.md). Released under the [MIT license](LICENSE).
