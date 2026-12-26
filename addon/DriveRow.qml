import QtQuick
import "qrc:/FolioUI"

QtObject {
    id: controller
    required property Item side
    required property QtObject barIcon
    property string iconState: ""
    // Folio rebuilds its section delegates when the model changes. Keep the
    // presentation rows alive across meter readings. Only a change in a drive's
    // identity, destination or other sidebar data should replace the list.
    property var sectionRepeater: null
    property var layoutRows: []
    property string layoutKey: ""
    property var readings: ({})
    property Binding stableLayout: Binding {
        target: controller.sectionRepeater
        property: "model"
        when: controller.sectionRepeater !== null
        value: controller.layoutRows
    }
    property Connections changes: Connections {
        target: controller.side
        function onPluginRowsChanged() { controller.sync() }
    }
    property Connections added: Connections {
        target: controller.sectionRepeater
        ignoreUnknownSignals: true
        function onItemAdded(index, item) { controller.discover(item) }
    }
    Component.onCompleted: Qt.callLater(sync)

    function sync() {
        const sections = plugins.sections
        const latest = {}
        let present = false
        const structure = sections.map(section => {
            if (!section.rows.some(row => row.plugin === "drive-storage-plus")) return section
            const rows = section.rows.map(row => {
                if (row.plugin !== "drive-storage-plus") return row
                present = true
                latest[row.id] = row
                return { id: row.id, path: row.path, folder: row.folder, root: row.root, plugin: row.plugin }
            })
            return { title: section.title, rows: rows, view: section.view }
        })
        readings = latest
        if (!present) {
            sectionRepeater = null
            layoutKey = ""
            layoutRows = []
            return
        }
        const key = JSON.stringify(structure)
        if (key === layoutKey && sectionRepeater) return
        layoutKey = key
        layoutRows = sections.slice()
        Qt.callLater(refresh)
    }
    function refresh() {
        if (!sectionRepeater) {
            // Only bind the Repeater whose actual delegates own our drive rows.
            const list = findList(side)
            if (list) sectionRepeater = list
        }
        discover(side)
    }
    function findList(node) {
        if (!node) return null
        if (node.itemAdded && node.itemAt) {
            for (let i = 0; i < node.count; i++) {
                const section = node.itemAt(i)?.modelData
                if (section?.rows?.some(row => row.plugin === "drive-storage-plus")) return node
            }
        }
        for (const child of node.children) {
            const found = findList(child)
            if (found) return found
        }
        return null
    }
    function discover(node) {
        if (!node) return
        if (node.detail === "" && node.modelData?.plugin === "drive-storage-plus") {
            meter.createObject(node, { host: node })
            return
        }
        for (const child of node.children) discover(child)
    }
    // Own the popup on the sidebar so a drive refresh cannot discard its actions.
    property FolioMenu systemMenu: FolioMenu {
        parent: controller.side
        FolioMenuItem {
            objectName: "openSystemHome"
            text: "Open Home"
            onTriggered: controller.side.go(places.home)
        }
        FolioMenuItem {
            objectName: "openFilesystemRoot"
            text: "Open Filesystem Root (/)"
            onTriggered: controller.side.go("/")
        }
        MenuLine { shown: controller.iconState !== "" }
        FolioMenuItem {
            objectName: "toggleDriveIcon"
            shown: controller.iconState !== ""
            text: controller.iconState === "visible" ? "Hide Drive Icon in Bar" : "Show Drive Icon in Bar"
            onTriggered: controller.barIcon.setShown(controller.iconState !== "visible")
        }
    }
    property Component meter: Component {
        Item {
            id: gauge
            required property Item host
            anchors.fill: parent
            readonly property var disk: controller.readings[host?.modelData?.id] || host?.modelData
            readonly property real ratio: Math.min(1, Math.max(0, Number(disk?.details?.[0]?.[1]) / 100 || 0))
            readonly property color ink: theme.foreground
            readonly property real s: theme.textScale
            readonly property bool rtl: !!host?.mirrored
            readonly property string caption: ((disk?.name || "").split("\n")[1] || "").replace("  ", " · ")
            readonly property string label: disk?.details?.[2]?.[1] || "Drive"
            readonly property string device: disk?.details?.[3]?.[1] || ""
            readonly property bool portable: ["USB", "Removable"].includes(disk?.details?.[4]?.[1])
            Accessible.name: label + " " + device + " " + caption
            Binding { target: gauge.host; property: "text"; value: "\u00a0" }
            Binding { target: gauge.host; property: "detail"; value: "\u00a0" }
            Binding { target: gauge.host; property: "implicitHeight"; value: Math.max(61, Math.round(59 * gauge.s)) }
            Binding { target: gauge.host; property: "glyph"; value: "" }
            // A drive chassis with a sloped lid, front panel and two activity lights.
            Canvas {
                id: drive
                objectName: "hardDriveIcon"
                width: Math.round(22 * gauge.s)
                height: width
                anchors.verticalCenter: parent.verticalCenter
                anchors.left: parent.left
                anchors.leftMargin: Math.round((frame.anchors.leftMargin - width) / 2)
                property color ink: gauge.ink
                property bool external: gauge.portable
                onExternalChanged: requestPaint()
                onInkChanged: requestPaint()
                onWidthChanged: requestPaint()
                onPaint: {
                    const pen = getContext("2d")
                    pen.reset()
                    pen.scale(width / 24, height / 24)
                    pen.strokeStyle = ink
                    pen.fillStyle = ink
                    pen.lineWidth = 1.8
                    pen.lineJoin = "miter"
                    if (external) {
                        pen.strokeRect(5, 9, 14, 13)
                        pen.beginPath()
                        pen.moveTo(7, 9)
                        pen.lineTo(7, 2)
                        pen.lineTo(17, 2)
                        pen.lineTo(17, 9)
                        pen.stroke()
                        pen.fillRect(9, 4, 2, 3)
                        pen.fillRect(13, 4, 2, 3)
                        pen.fillRect(9, 17, 6, 2)
                        return
                    }
                    pen.beginPath()
                    pen.moveTo(2, 12)
                    pen.lineTo(5, 4)
                    pen.lineTo(19, 4)
                    pen.lineTo(22, 12)
                    pen.lineTo(22, 20)
                    pen.lineTo(2, 20)
                    pen.closePath()
                    pen.moveTo(2, 12)
                    pen.lineTo(22, 12)
                    pen.stroke()
                    pen.fillRect(5, 15, 2, 2)
                    pen.fillRect(9, 15, 2, 2)
                    pen.fillRect(15, 15, 4, 2)
                }
            }
            Text {
                id: labelText
                objectName: "driveLabel"
                anchors.left: frame.left
                anchors.right: deviceText.left
                anchors.rightMargin: 5
                anchors.bottom: frame.top
                anchors.bottomMargin: 3
                text: gauge.label
                textFormat: Text.PlainText
                elide: Text.ElideRight
                font.family: theme.fontFamily
                font.pixelSize: Math.round(12 * gauge.s)
                color: gauge.ink
            }
            Text {
                id: deviceText
                objectName: "driveDevice"
                anchors.right: frame.right
                anchors.baseline: labelText.baseline
                text: gauge.device === "–" ? "" : gauge.device
                textFormat: Text.PlainText
                width: Math.min(implicitWidth, frame.width * 0.52)
                horizontalAlignment: Text.AlignRight
                elide: Text.ElideMiddle
                font.family: theme.fontFamily
                font.pixelSize: Math.round(10 * gauge.s)
                color: theme.secondaryForeground
            }
            StorageMeter {
                id: frame
                objectName: "driveTrack"
                fillName: "driveFill"
                anchors.left: parent.left
                anchors.leftMargin: Math.round(18 * gauge.s) + 28
                anchors.right: parent.right
                anchors.rightMargin: 18
                y: Math.round((parent.height - height) / 2)
                fraction: gauge.ratio
                scaleFactor: gauge.s
                ink: gauge.ink
            }
            Text {
                id: captionText
                objectName: "driveCaption"
                anchors.top: frame.bottom
                anchors.topMargin: 2
                anchors.left: frame.left
                anchors.leftMargin: 0
                anchors.right: parent.right
                anchors.rightMargin: 8
                text: gauge.caption
                textFormat: Text.PlainText
                font.family: theme.fontFamily
                font.pixelSize: Math.round(11 * gauge.s)
                fontSizeMode: Text.HorizontalFit
                minimumPixelSize: Math.max(9, Math.round(9 * gauge.s))
                color: gauge.ink
            }
            TapHandler {
                acceptedButtons: Qt.RightButton
                enabled: gauge.disk?.id === "/"
                onTapped: (point) => {
                    controller.iconState = controller.barIcon.state()
                    controller.systemMenu.openAt(null, point.scenePosition)
                }
            }
            FolioToolTip {
                parent: gauge.host
                text: gauge.disk?.subtitle || ""
                visible: !!gauge.host?.hovered && !controller.systemMenu.visible && text.length > 0
                x: gauge.rtl ? -width - 6 : gauge.width + 6
                y: (gauge.height - height) / 2
            }
        }
    }
}
