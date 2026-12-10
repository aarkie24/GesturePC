import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as Basic

Rectangle {
    id: root
    objectName: "gestureStudioView"
    width: 850
    height: 650
    color: theme.background
    readonly property bool wide: width >= 730
    readonly property var capture: studio.view
    readonly property var camera: monitorState.state
    property int selectedKey: -1
    readonly property var selection: studio.library.find(gesture => gesture.key === selectedKey)

    MonitorTheme { id: theme }

    component Copy: Text {
        color: theme.text
        textFormat: Text.PlainText
        font.family: theme.family
        font.pixelSize: 13
    }

    component Heading: Copy {
        font.pixelSize: 14
        font.weight: Font.DemiBold
    }

    component Panel: Rectangle {
        radius: 9
        color: theme.surface
        border.color: theme.border
    }

    component NameField: Basic.TextField {
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        implicitHeight: 34
        selectByMouse: true
        color: theme.text
        placeholderTextColor: theme.muted
        selectionColor: theme.accent
        selectedTextColor: theme.background
        font.family: theme.family
        font.pixelSize: 13
        background: Rectangle {
            radius: 6
            color: theme.background
            border.color: parent.activeFocus ? theme.accent : theme.border
        }
    }

    Connections {
        target: studio
        function onGestureSaved() { poseName.clear() }
    }

    Flickable {
        id: viewport
        anchors.fill: parent
        contentWidth: width
        contentHeight: Math.max(height, page.implicitHeight + 40)
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        Basic.ScrollBar.vertical: Basic.ScrollBar { policy: Basic.ScrollBar.AsNeeded }

        ColumnLayout {
            id: page
            x: 20
            y: 20
            width: viewport.width - 40
            spacing: 14

            Copy {
                text: "Gesture Studio"
                font.pixelSize: 25
                font.weight: Font.DemiBold
            }

            GridLayout {
                Layout.fillWidth: true
                columns: root.wide ? 2 : 1
                columnSpacing: 13
                rowSpacing: 13

                Panel {
                    Layout.row: root.wide ? 0 : 1
                    Layout.column: 0
                    Layout.fillWidth: !root.wide
                    Layout.fillHeight: root.wide
                    Layout.preferredWidth: 226
                    Layout.preferredHeight: root.wide ? 280 : 248

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 12
                        spacing: 9

                        RowLayout {
                            Layout.fillWidth: true
                            Heading { Layout.fillWidth: true; text: "Saved gestures" }
                            Copy { text: studio.library.length; color: theme.muted }
                        }

                        Item {
                            Layout.fillWidth: true
                            Layout.fillHeight: true

                            Column {
                                anchors.centerIn: parent
                                width: parent.width - 10
                                spacing: 9
                                visible: studio.library.length === 0
                                UtilityIcon {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    glyph: "hand"
                                    ink: theme.lightAccent
                                    width: 25
                                    height: 25
                                }
                                Copy {
                                    width: parent.width
                                    horizontalAlignment: Text.AlignHCenter
                                    wrapMode: Text.Wrap
                                    text: "Saved poses appear here after registration."
                                    color: theme.muted
                                }
                            }

                            ListView {
                                anchors.fill: parent
                                clip: true
                                spacing: 5
                                model: studio.library
                                boundsBehavior: Flickable.StopAtBounds
                                Basic.ScrollBar.vertical: Basic.ScrollBar { policy: Basic.ScrollBar.AsNeeded }

                                delegate: Basic.Button {
                                    id: entry
                                    required property var modelData
                                    objectName: "gestureEntry" + modelData.key
                                    readonly property bool chosen: root.selectedKey === modelData.key
                                    width: ListView.view.width - 7
                                    height: 52
                                    hoverEnabled: true
                                    text: modelData.name
                                    Accessible.description: modelData.mode
                                    onClicked: root.selectedKey = modelData.key
                                    background: Rectangle {
                                        radius: 6
                                        color: entry.chosen ? theme.violetSurface : entry.hovered ? theme.hover : theme.button
                                        border.color: entry.visualFocus ? theme.accent : entry.chosen ? "#493C6C" : theme.border
                                    }
                                    contentItem: RowLayout {
                                        spacing: 8
                                        Rectangle {
                                            implicitWidth: 36
                                            implicitHeight: 36
                                            radius: 5
                                            color: theme.background
                                            Canvas {
                                                id: sketch
                                                anchors.fill: parent
                                                anchors.margins: 4
                                                readonly property var hands: entry.modelData.hands
                                                onHandsChanged: requestPaint()
                                                onPaint: {
                                                    const ctx = getContext("2d")
                                                    ctx.reset()
                                                    ctx.strokeStyle = theme.lightAccent
                                                    ctx.lineWidth = 1.2
                                                    ctx.lineCap = "round"
                                                    for (const hand of hands) {
                                                        for (const chain of handChains) {
                                                            ctx.beginPath()
                                                            ctx.moveTo(hand[chain[0]][0] * width, hand[chain[0]][1] * height)
                                                            for (let index = 1; index < chain.length; ++index) {
                                                                const point = hand[chain[index]]
                                                                ctx.lineTo(point[0] * width, point[1] * height)
                                                            }
                                                            ctx.stroke()
                                                        }
                                                    }
                                                }
                                            }
                                            UtilityIcon {
                                                anchors.centerIn: parent
                                                visible: sketch.hands.length === 0
                                                glyph: "hand"
                                                ink: theme.lightAccent
                                            }
                                        }
                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            spacing: 2
                                            Copy {
                                                Layout.fillWidth: true
                                                text: entry.text
                                                elide: Text.ElideRight
                                                font.weight: Font.DemiBold
                                            }
                                            Copy { text: entry.modelData.mode; color: theme.muted; font.pixelSize: 11 }
                                        }
                                    }
                                }
                            }
                        }

                        UtilityButton {
                            objectName: "renameGesture"
                            Layout.fillWidth: true
                            text: "Rename selected"
                            enabled: root.selection !== undefined
                            onClicked: {
                                renameName.text = root.selection.name
                                renameDialog.key = root.selection.key
                                renameDialog.error = ""
                                renameDialog.open()
                            }
                        }
                    }
                }

                Panel {
                    Layout.row: 0
                    Layout.column: root.wide ? 1 : 0
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    Layout.preferredHeight: recording.implicitHeight + 24

                    ColumnLayout {
                        id: recording
                        anchors.top: parent.top
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.margins: 12
                        spacing: 10

                        RowLayout {
                            Layout.fillWidth: true
                            Heading { Layout.fillWidth: true; text: "Camera preview" }
                            UtilityButton {
                                text: "Landmarks"
                                glyph: "scan"
                                Accessible.description: root.camera.landmarks ? "Hand landmarks shown" : "Hand landmarks hidden"
                                selected: root.camera.landmarks
                                enabled: root.camera.cameraActive
                                onClicked: monitorState.toggleLandmarks()
                            }
                            UtilityButton {
                                objectName: "studioCamera"
                                text: root.camera.cameraActive ? "Pause camera" : "Start camera"
                                glyph: "camera"
                                onClicked: monitorState.toggleCamera()
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: root.wide ? Math.max(170, Math.min(340, width * 0.54))
                                                    : Math.max(160, Math.min(230, root.height * 0.35))
                            radius: 6
                            color: theme.background
                            border.color: theme.border

                            Image {
                                objectName: "studioPreview"
                                anchors.fill: parent
                                anchors.margins: 1
                                source: root.visible ? monitorState.frameUrl : ""
                                visible: monitorState.frameUrl.length > 0
                                cache: false
                                fillMode: Image.PreserveAspectFit
                            }
                            Column {
                                anchors.centerIn: parent
                                width: parent.width - 24
                                spacing: 8
                                visible: monitorState.frameUrl.length === 0
                                UtilityIcon {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    glyph: "cameraOff"
                                    ink: theme.lightAccent
                                    width: 24
                                    height: 24
                                }
                                Copy {
                                    width: parent.width
                                    text: root.camera.cameraStatus
                                    horizontalAlignment: Text.AlignHCenter
                                    wrapMode: Text.Wrap
                                    color: theme.muted
                                }
                            }
                        }

                        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: theme.border }

                        Heading { text: "Register a gesture" }

                        GridLayout {
                            Layout.fillWidth: true
                            columns: 2
                            columnSpacing: 10
                            rowSpacing: 5

                            Copy { text: "Gesture name"; color: theme.muted; font.pixelSize: 12 }
                            Copy { text: "Hand"; color: theme.muted; font.pixelSize: 12 }
                            NameField {
                                id: poseName
                                objectName: "gestureName"
                                placeholderText: "Enter a name"
                                Accessible.name: "Gesture name"
                                onAccepted: if (saveButton.enabled) studio.saveGesture(text)
                            }
                            Basic.ComboBox {
                                id: handPicker
                                objectName: "gestureHand"
                                Accessible.name: "Hand"
                                Layout.preferredWidth: 140
                                implicitHeight: 34
                                model: studio.modes
                                currentIndex: studio.modes.indexOf(root.capture.mode)
                                enabled: !root.capture.capturing && root.capture.holds === 0
                                onActivated: studio.chooseHand(currentText)
                                font.family: theme.family
                                font.pixelSize: 13
                                palette.text: theme.text
                                palette.buttonText: theme.text
                                palette.window: theme.button
                                palette.highlight: theme.violetSurface
                                palette.highlightedText: theme.text
                                background: Rectangle {
                                    radius: 6
                                    color: handPicker.enabled ? theme.background : theme.button
                                    border.color: handPicker.visualFocus ? theme.accent : theme.border
                                }
                            }
                        }

                        RowLayout {
                            spacing: 6
                            Repeater {
                                model: 3
                                delegate: Rectangle {
                                    required property int index
                                    readonly property bool done: index < root.capture.holds
                                    readonly property bool active: index === root.capture.holds && root.capture.capturing
                                    implicitWidth: holdLabel.implicitWidth + 16
                                    implicitHeight: 25
                                    radius: 5
                                    color: done ? "#1C312B" : active ? theme.violetSurface : theme.button
                                    border.color: done ? "#355449" : active ? theme.accent : theme.border
                                    Copy {
                                        id: holdLabel
                                        anchors.centerIn: parent
                                        text: "Hold " + (index + 1) + (done ? " ✓" : "")
                                        color: done ? theme.green : active ? theme.lightAccent : theme.muted
                                        font.pixelSize: 11
                                    }
                                }
                            }
                        }

                        Copy {
                            objectName: "registrationFeedback"
                            Layout.fillWidth: true
                            Layout.minimumHeight: 20
                            text: root.capture.feedback
                            wrapMode: Text.Wrap
                            color: root.capture.tone === "error" ? theme.red : root.capture.tone === "warning" ? theme.amber
                                   : root.capture.tone === "success" ? theme.green : theme.muted
                            font.pixelSize: 12
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            Item { Layout.fillWidth: true }
                            UtilityButton {
                                objectName: "resetGesture"
                                text: "Reset"
                                enabled: root.capture.capturing || root.capture.holds > 0
                                onClicked: studio.resetRecording()
                            }
                            UtilityButton {
                                objectName: "recordHold"
                                text: root.capture.capturing ? "Recording…" : root.capture.ready ? "Holds recorded"
                                      : "Record hold " + (root.capture.holds + 1)
                                emphasis: root.capture.ready ? "default" : "primary"
                                enabled: monitorState.frameUrl.length > 0 && !root.capture.capturing && !root.capture.ready
                                onClicked: studio.recordHold()
                            }
                            UtilityButton {
                                id: saveButton
                                objectName: "saveGesture"
                                text: "Save gesture"
                                emphasis: root.capture.ready ? "primary" : "default"
                                enabled: root.capture.ready
                                onClicked: studio.saveGesture(poseName.text)
                            }
                        }
                    }
                }
            }
        }
    }

    Basic.Dialog {
        id: renameDialog
        objectName: "renameDialog"
        anchors.centerIn: parent
        modal: true
        width: Math.min(340, root.width - 32)
        padding: 14
        property int key: -1
        property string error: ""

        function submit() {
            error = studio.renameGesture(key, renameName.text)
            if (!error)
                accept()
        }

        onOpened: {
            renameName.forceActiveFocus()
            renameName.selectAll()
        }

        background: Panel {}
        contentItem: ColumnLayout {
            spacing: 10
            Heading { text: "Rename gesture" }
            NameField {
                id: renameName
                objectName: "renameName"
                Accessible.name: "New gesture name"
                onAccepted: renameDialog.submit()
            }
            Copy {
                Layout.fillWidth: true
                text: renameDialog.error
                visible: text.length > 0
                color: theme.red
                wrapMode: Text.Wrap
            }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                UtilityButton { text: "Cancel"; onClicked: renameDialog.reject() }
                UtilityButton { objectName: "confirmRename"; text: "Rename"; emphasis: "primary"; onClicked: renameDialog.submit() }
            }
        }
    }
}
