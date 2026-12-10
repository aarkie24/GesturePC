import QtQuick
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts

Rectangle {
    id: sequence
    objectName: "actionSequence"
    property var steps: []
    signal editRequested(int index, var step)
    signal moveRequested(int source, int target)
    signal removeRequested(int index)

    readonly property int stride: 65
    property int pressedRow: -1
    property real pressY: 0
    property real pointerY: 0
    property bool dragging: false
    readonly property real scrollOffset: cards.contentY - cards.originY
    readonly property int insertionSlot: Math.max(0, Math.min(steps.length, Math.round((scrollOffset + pointerY) / stride)))

    color: theme.background
    border.color: theme.border
    radius: 7

    MonitorTheme { id: theme }

    function move(source, target) {
        if (source === target || target < 0 || target >= steps.length)
            return
        moveRequested(source, target)
        Qt.callLater(function() { cards.positionViewAtIndex(target, ListView.Contain) })
    }

    function revealLastAction() {
        Qt.callLater(function() { cards.positionViewAtIndex(cards.count - 1, ListView.Contain) })
    }

    function stopDrag() {
        dragging = false
        pressedRow = -1
    }

    component Copy: Text {
        color: theme.text
        textFormat: Text.PlainText
        font.family: theme.family
        font.pixelSize: 13
    }

    component StepButton: Basic.Button {
        id: button
        property string glyph
        implicitWidth: 28
        implicitHeight: 28
        hoverEnabled: true
        Accessible.name: text
        Basic.ToolTip.visible: hovered
        Basic.ToolTip.text: text
        Basic.ToolTip.delay: 450
        background: Rectangle {
            radius: 5
            color: button.hovered ? theme.hover : "transparent"
            border.color: button.visualFocus ? theme.accent : "transparent"
        }
        contentItem: Item {
            UtilityIcon {
                anchors.centerIn: parent
                width: 14
                height: 14
                glyph: button.glyph
                ink: button.enabled ? theme.text : "#656978"
            }
        }
    }

    Column {
        anchors.centerIn: parent
        width: parent.width - 24
        spacing: 8
        visible: cards.count === 0
        UtilityIcon {
            anchors.horizontalCenter: parent.horizontalCenter
            glyph: "workflow"
            ink: theme.lightAccent
            width: 25
            height: 25
        }
        Copy {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            text: "Add an action to start this workflow."
            color: theme.muted
        }
    }

    ListView {
        id: cards
        objectName: "actionCards"
        anchors.fill: parent
        anchors.margins: 8
        clip: true
        spacing: 7
        model: sequence.steps
        boundsBehavior: Flickable.StopAtBounds
        Basic.ScrollBar.vertical: Basic.ScrollBar { policy: Basic.ScrollBar.AsNeeded }

        delegate: Rectangle {
            id: card
            required property int index
            required property var modelData
            width: Math.max(0, cards.width - 8)
            height: sequence.stride - cards.spacing
            radius: 6
            color: theme.surface
            border.color: theme.border
            opacity: sequence.dragging && sequence.pressedRow === index ? 0.38 : 1

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 7
                anchors.rightMargin: 7
                spacing: 7

                UtilityIcon {
                    glyph: "grip"
                    ink: theme.muted
                    Layout.preferredWidth: 18
                    Layout.preferredHeight: 18
                }
                Rectangle {
                    implicitWidth: 24
                    implicitHeight: 24
                    radius: 5
                    color: theme.violetSurface
                    Copy {
                        anchors.centerIn: parent
                        text: card.index + 1
                        color: theme.lightAccent
                        font.pixelSize: 11
                    }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    spacing: 2
                    Copy {
                        Layout.fillWidth: true
                        text: card.modelData.label
                        elide: Text.ElideRight
                        font.weight: Font.DemiBold
                    }
                    Copy {
                        Layout.fillWidth: true
                        visible: text.length > 0
                        text: card.modelData.detail
                        elide: Text.ElideMiddle
                        font.pixelSize: 11
                        color: theme.muted
                    }
                }

                RowLayout {
                    spacing: 2
                    StepButton {
                        objectName: "moveUp" + card.index
                        text: "Move up"
                        glyph: "up"
                        enabled: card.index > 0
                        onClicked: sequence.move(card.index, card.index - 1)
                    }
                    StepButton {
                        objectName: "moveDown" + card.index
                        text: "Move down"
                        glyph: "down"
                        enabled: card.index + 1 < cards.count
                        onClicked: sequence.move(card.index, card.index + 1)
                    }
                    StepButton {
                        objectName: "editAction" + card.index
                        text: "Edit action"
                        glyph: "edit"
                        onClicked: sequence.editRequested(card.index, card.modelData)
                    }
                    StepButton {
                        objectName: "removeAction" + card.index
                        text: "Remove action"
                        glyph: "close"
                        onClicked: sequence.removeRequested(card.index)
                    }
                }
            }
        }

        MouseArea {
            objectName: "actionDragHandle"
            anchors.left: parent.left
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            width: 31
            enabled: cards.count > 1
            preventStealing: true
            hoverEnabled: true
            cursorShape: sequence.dragging ? Qt.ClosedHandCursor : Qt.OpenHandCursor
            onPressed: mouse => {
                const listY = sequence.scrollOffset + mouse.y
                const row = Math.floor(listY / sequence.stride)
                if (row < 0 || row >= cards.count || listY % sequence.stride >= sequence.stride - cards.spacing) {
                    mouse.accepted = false
                    return
                }
                sequence.pressY = mouse.y
                sequence.pointerY = mouse.y
                sequence.pressedRow = row
            }
            onPositionChanged: mouse => {
                if (sequence.pressedRow < 0)
                    return
                sequence.pointerY = mouse.y
                if (Math.abs(mouse.y - sequence.pressY) >= Qt.styleHints.startDragDistance)
                    sequence.dragging = true
            }
            onReleased: mouse => {
                if (sequence.dragging && mouse.x >= 0 && mouse.x < cards.width && mouse.y >= 0 && mouse.y < cards.height) {
                    sequence.pointerY = mouse.y
                    const source = sequence.pressedRow
                    const slot = sequence.insertionSlot
                    const target = slot > source ? slot - 1 : slot
                    sequence.stopDrag()
                    sequence.move(source, target)
                } else {
                    sequence.stopDrag()
                }
            }
            onCanceled: sequence.stopDrag()
        }

        Rectangle {
            visible: sequence.dragging
            x: 1
            y: Math.max(1, Math.min(cards.height - height - 1, sequence.insertionSlot * sequence.stride - sequence.scrollOffset - 4))
            width: Math.max(0, cards.width - 10)
            height: 2
            color: theme.accent
            radius: 1
        }

        Rectangle {
            visible: sequence.dragging && sequence.pressedRow >= 0 && sequence.pressedRow < sequence.steps.length
            x: 31
            y: Math.max(0, Math.min(cards.height - height, sequence.pointerY - height / 2))
            width: Math.min(cards.width - x - 10, ghostLabel.implicitWidth + 22)
            height: 32
            color: theme.violetSurface
            border.color: theme.accent
            radius: 5
            Copy {
                id: ghostLabel
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 10
                verticalAlignment: Text.AlignVCenter
                text: parent.visible ? sequence.steps[sequence.pressedRow].label : ""
                elide: Text.ElideRight
            }
        }
    }

    Timer {
        interval: 24
        repeat: true
        running: sequence.dragging && (sequence.pointerY < 26 || sequence.pointerY > cards.height - 26)
        onTriggered: {
            const direction = sequence.pointerY < 26 ? -1 : 1
            const maximum = Math.max(0, cards.contentHeight - cards.height)
            cards.contentY = cards.originY + Math.max(0, Math.min(maximum, sequence.scrollOffset + direction * 12))
        }
    }
}
