# Testing Drive Storage Plus

Run the following in a source checkout or extracted ZIP as an ordinary Omarchy desktop user.

```sh
omarchy plugin validate .
node tests/widget.js
python3 tests/run.py
```

Node.js is needed only for the widget unit test. It checks numeric parsing, reserved blocks, invalid output and markup handling. The Python test exercises the drive reader with simulated mounts, then builds the Files extension under a temporary home directory. It checks installation, recovery after missing files, protection of custom edits and removal. The test uses a separate runtime directory and skips live shortcut reloads.

The Qt compatibility check opens Folio offscreen with three internal volumes and three USB volumes, including two named Backup. It verifies all six device identifiers, the two icon styles and the System label. On the example 900 GB system volume it looks for the meter, the line with 89% used and 100 GB free, and the hover text. It checks the drive icon and both meters, right-clicks a temporary folder, adds a second file, forces QML garbage collection, then checks that the menu still shows the updated measurement. This covers a disappearing folder header in 1.0.0.

The refresh check changes the example system volume from 100 GB to 90 GB free, presses F5 and requires the original meter and caption to stay in place while the fill, percentage and free-space text change. It also checks the updated tooltip. This guards against the blink on automatic refresh in 1.2.0.

The navigation check starts in a temporary folder. It verifies that clicking System opens Home, that a right-click leaves the current location alone until a command is chosen, and that the root command opens `/`. The other test drive opens its own folder. A drive labeled System with a different mount point is also covered by the Python test.

To review the widget on a desktop, run `omarchy agent look plugin "$PWD"`. With the extension installed, try a fresh Files window, the current-folder shortcut and a pinned folder. Check the bar in light and dark themes. Verify a regular file menu has no folder meter. Check that an ordinary Folio launch still shows the basic drive reading.

For a dock check, launch Files from the bottom dock, right-click a folder, then a sidebar folder, navigate to a different directory and right-click a folder again. The header should stay visible while the actions scroll. Close any open submenu before dismissing the menu. Right-click a regular file between two folder checks to confirm that only folders receive the header.

With both components installed, right-click System in Files and hide the icon. Verify the bar space closes and the sidebar still works. Open the same menu again to show the icon. Confirm it returns to its previous position, shows no digits and reveals the meter, percentage, used, total and available space on hover. Move the pointer away and confirm the panel closes.
