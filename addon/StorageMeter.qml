import QtQuick

// A square frame and an inset fill, shared by drive usage and folder size.
Rectangle {
    id: frame
    required property real fraction
    required property color ink
    required property real scaleFactor
    property string fillName: ""
    property bool divisions: false

    color: "transparent"
    border.width: Math.max(2, Math.round(1.7 * scaleFactor))
    border.color: ink
    height: Math.max(16, Math.round(16 * scaleFactor))

    Item {
        anchors.fill: parent
        anchors.margins: frame.border.width + 1
        clip: true
        Rectangle {
            objectName: frame.fillName
            width: frame.fraction > 0 ? Math.max(1, Math.round(parent.width * Math.min(1, frame.fraction))) : 0
            height: parent.height
            color: frame.ink
        }
        Repeater {
            model: frame.divisions ? 2 : 0
            Rectangle {
                required property int index
                readonly property real tick: (index + 1) / 3
                x: Math.round(parent.width * tick)
                width: 1
                height: parent.height
                color: frame.fraction >= tick ? theme.background : Qt.alpha(frame.ink, 0.5)
            }
        }
    }
}
