import QtQuick
import Local.DrivePlus 1.0

QtObject {
    id: addon
    required property QtObject win
    required property Item side

    // Both context menus are loaded on demand. The split pane gets its own.
    function watch(parent, file, place) {
        if (!parent) return
        for (const loader of parent.children) {
            if (!loader.loaded || !String(loader.source).endsWith(file)) continue
            function attach() {
                const menu = loader.item
                if (!menu || !menu.insertItem || (place ? menu.place === undefined
                                                         : menu.forFolder === undefined)) return
                // The background owns the header for the full life of this popup.
                // Keeping it outside the scrolling list also preserves keyboard indices.
                if (!menu.background) return
                for (const child of menu.background.children)
                    if (child.objectName === "folderSizeHeader") return
                header.createObject(menu.background, { popup: menu, placeMenu: place })
            }
            loader.loaded.connect(attach)
            if (loader.item) attach()
            return
        }
    }
    Component.onCompleted: {
        watch(side, "PlaceMenu.qml", true)
        watch(win.activePane, "FileMenu.qml", false)
    }
    property Connections split: Connections {
        target: addon.win
        ignoreUnknownSignals: true
        function onRightPaneChanged() { addon.watch(addon.win.rightPane, "FileMenu.qml", false) }
    }

    property Component header: Component {
        Item {
            id: entry
            objectName: "folderSizeHeader"
            required property var popup
            required property bool placeMenu
            readonly property string path: {
                if (!popup) return ""
                const path = placeMenu ? popup.place?.path :
                    (popup.forFolder && popup.forFiles && !popup.trashView && !popup.forSelection
                     ? popup.target?.path : "")
                return path && path.startsWith("/") ? path : ""
            }
            readonly property bool shown: path.length > 0
            visible: shown
            anchors.left: parent.left
            anchors.right: parent.right
            y: 4
            height: Math.round(65 * theme.textScale)
            Binding {
                target: entry.popup
                property: "topPadding"
                value: entry.height + entry.y
                when: entry.shown
            }
            Binding {
                target: entry.parent
                property: "implicitWidth"
                value: Math.max(240, Math.round(230 * theme.textScale))
                when: entry.shown
            }
            property FolderMeter meter: FolderMeter {}
            readonly property string scanPath: popup?.visible ? path : ""
            onScanPathChanged: {
                if (scanPath) meter.start(scanPath)
                else meter.stop()
            }

            function format(bytes) {
                let unit = 0
                while (bytes >= 1000 && unit < 5) { bytes /= 1000; ++unit }
                const precision = !unit || bytes >= 100 ? 0 : 2
                return Number(bytes.toFixed(precision)) + " " + ["B","KB","MB","GB","TB","PB"][unit]
            }
            readonly property string amount: meter.bytes === -1 ? "Measuring…"
                : meter.bytes === -2 ? "Unavailable" : format(meter.bytes)
            readonly property string label: meter.partial ? "Partial size" : "Size on disk"
            Accessible.name: label + " " + amount

            Item {
                anchors.fill: parent
                Text {
                    id: label
                    anchors.left: parent.left
                    anchors.leftMargin: 14
                    y: Math.round(5 * theme.textScale)
                    text: entry.label
                    font.family: theme.fontFamily
                    font.pixelSize: Math.round(12 * theme.textScale)
                    color: theme.foreground
                }
                Text {
                    objectName: "folderSizeValue"
                    anchors.right: parent.right
                    anchors.rightMargin: 14
                    anchors.baseline: label.baseline
                    text: entry.amount
                    font.family: theme.fontFamily
                    font.pixelSize: Math.round(13 * theme.textScale)
                    font.weight: Font.DemiBold
                    color: entry.meter.bytes < 0 ? theme.secondaryForeground : theme.accent
                }
                StorageMeter {
                    id: track
                    objectName: "folderTrack"
                    fillName: "folderFill"
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.margins: 14
                    y: Math.round(25 * theme.textScale)
                    height: Math.max(12, Math.round(12 * theme.textScale))
                    ink: theme.accent
                    scaleFactor: theme.textScale
                    divisions: true
                    readonly property bool large: entry.meter.bytes > 1e12
                    readonly property real level: Math.log(Math.max(1, entry.meter.bytes)) / Math.log(1000)
                    fraction: entry.meter.bytes <= 0 ? 0 : Math.max(0.01, (level - (large ? 2 : 1)) / 3)
                    Repeater {
                        model: track.large ? ["MB", "GB", "TB", "PB"] : ["KB", "MB", "GB", "TB"]
                        Text {
                            required property int index
                            required property string modelData
                            x: index === 0 ? 0 : index === 3 ? track.width - width
                               : Math.round(track.width * index / 3 - width / 2)
                            y: track.height + Math.round(4 * theme.textScale)
                            font.family: theme.fontFamily
                            font.pixelSize: Math.round(10 * theme.textScale)
                            text: modelData
                            color: theme.secondaryForeground
                        }
                    }
                }
                Rectangle {
                    anchors.bottom: parent.bottom
                    width: parent.width
                    height: 1
                    color: Qt.alpha(theme.foreground, 0.12)
                }
            }
        }
    }
}
