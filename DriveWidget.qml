import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Reading.js" as Reading

BarWidget {
    id: root
    moduleName: "axenhiem.drive-storage-plus"
    readonly property bool showIcon: String(setting("showIcon", true)) !== "false"
    visible: showIcon
    implicitWidth: !showIcon ? 0 : (root.vertical ? root.barSize : display.implicitWidth)
    implicitHeight: !showIcon ? 0 : (root.vertical ? display.implicitHeight : root.barSize)

    property var sample: null
    readonly property bool automatic: String(setting("autoRefresh", true)) !== "false"
    readonly property string driveIcon: "󰋊"
    readonly property real fraction: sample ? sample.used / sample.total : 0
    readonly property string title: Reading.plain(strings.t("drive"))
    readonly property string available: sample ? Reading.plain(strings.t("free").arg(amount(sample.free))) : ""
    readonly property string summary: sample ? Commons.I18n.formatNumber(Math.round(fraction * 100), 0) +
        "% · " + Reading.plain(strings.t("usage").arg(amount(sample.used)).arg(amount(sample.total))) :
        Reading.plain(strings.t("missing"))

    function amount(n) {
        const unit = n > 0 && n < 1e9 ? 1e6 : 1e9
        const value = n / unit
        const places = value > 0 && value < 100 && (Math.round(value * 10) % 10) ? 1 : 0
        const digits = value > 0 && value < 0.1 ? "‹" + Commons.I18n.formatNumber(0.1, 1)
                                               : Commons.I18n.formatNumber(value, places)
        return digits + (unit === 1e6 ? " MB" : " GB")
    }

    function refresh() {
        if (showIcon && !probe.running) probe.running = true
    }

    Commons.Translations {
        id: strings
        directory: decodeURIComponent(String(Qt.resolvedUrl("i18n")))
    }
    Process {
        id: probe
        command: ["/usr/bin/timeout", "5", "/usr/bin/stat", "-f", "--printf=%S %b %f %a",
                  "--", Quickshell.env("HOME") || "/"]
        stdout: StdioCollector {
            waitForEnd: true
            onStreamFinished: root.sample = Reading.parse(text)
        }
        onExited: function(code) { if (code !== 0) root.sample = null }
    }
    Component.onCompleted: Qt.callLater(function() { if (!root.sample) root.refresh() })
    onShowIconChanged: {
        if (showIcon) Qt.callLater(root.refresh)
        else root.close()
    }
    Timer {
        interval: 60000
        repeat: true
        running: root.showIcon && root.automatic && !root.underFullscreen
        onTriggered: root.refresh()
    }

    // A passive panel can be read without clicking or taking keyboard focus.
    property bool popupOpen: false
    function close() {
        reveal.stop()
        dismiss.stop()
        popupOpen = false
    }
    function hoverChanged() {
        if (display.tooltipHovered && root.showIcon) {
            dismiss.stop()
            if (!popupOpen) reveal.restart()
        } else {
            reveal.stop()
            if (popupOpen && !panel.containsMouse) dismiss.restart()
        }
    }
    Timer {
        id: reveal
        interval: Style.duration(240)
        onTriggered: {
            if (!display.tooltipHovered || !root.showIcon || !root.bar || root.bar.activePopout) return
            root.popupOpen = true
            root.refresh()
        }
    }
    Timer {
        id: dismiss
        interval: Style.duration(160)
        onTriggered: if (!display.tooltipHovered && !panel.containsMouse) root.close()
    }
    WidgetButton {
        id: display
        anchors.fill: parent
        bar: root.bar
        text: root.driveIcon
        Accessible.name: root.title
        Accessible.description: root.summary + " " + root.available
        onTooltipHoveredChanged: root.hoverChanged()
        active: !!root.sample && root.sample.free / root.sample.total < 0.05
        onPressed: function(button) {
            root.refresh()
            if (button === Qt.LeftButton && root.bar) {
                root.close()
                root.bar.run('if [ -x "$HOME/.local/share/drive-storage-plus/addon/launch" ]; then exec "$HOME/.local/share/drive-storage-plus/addon/launch"; else exec omarchy-launch-files; fi')
            }
        }
    }

    PopupCard {
        id: panel
        anchorItem: root
        bar: root.bar
        owner: root
        triggerMode: "hover"
        open: root.popupOpen && root.showIcon
        onContainsMouseChanged: {
            if (containsMouse) dismiss.stop()
            else if (open && !display.tooltipHovered) dismiss.restart()
        }
        contentWidth: panel.fittedContentWidth(Style.space(280))
        contentHeight: panel.fittedContentHeight(body.implicitHeight)
        padding: Style.space(13)
        Column {
            id: body
            width: parent.width
            spacing: Style.space(8)
            Item {
                width: parent.width
                height: Math.max(titleLabel.implicitHeight, availableLabel.implicitHeight)
                Text {
                    id: titleLabel
                    textFormat: Text.PlainText
                    text: root.title
                    anchors.left: parent.left
                    anchors.right: availableLabel.left
                    anchors.rightMargin: Style.space(8)
                    anchors.verticalCenter: parent.verticalCenter
                    elide: Text.ElideRight
                    font.family: Style.font.family
                    font.pixelSize: Style.font.subtitle
                    font.bold: true
                    color: Commons.Color.popups.text
                }
                Text {
                    id: availableLabel
                    textFormat: Text.PlainText
                    text: root.available
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    font.family: Style.font.family
                    font.pixelSize: Style.font.body
                    color: display.active ? display.activeColor : Commons.Color.popups.text
                }
            }
            Rectangle {
                id: frame
                visible: !!root.sample
                width: parent.width
                height: Style.space(15)
                color: "transparent"
                border.width: Math.max(2, Style.space(1.5))
                border.color: display.active ? display.activeColor : Commons.Color.popups.text
                Rectangle {
                    x: frame.border.width + 1
                    y: x
                    width: root.fraction > 0 ? Math.max(1, Math.round((frame.width - x * 2) * root.fraction)) : 0
                    height: frame.height - 2 * y
                    color: frame.border.color
                }
            }
            Text {
                textFormat: Text.PlainText
                text: root.summary
                width: parent.width
                wrapMode: Text.Wrap
                font.family: Style.font.family
                font.pixelSize: Style.font.body
                color: Commons.Color.popups.text
            }
        }
    }
}
