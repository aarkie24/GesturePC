import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as Basic

Rectangle {
    id: root
    objectName: "liveMonitorView"
    width: 850
    height: 650
    color: colors.background
    readonly property var presentation: monitorState.state
    readonly property bool wide: width >= 660

    MonitorTheme { id: colors }

    component Copy: Text {
        color: colors.text
        font.family: colors.family
        font.pixelSize: 13
    }

    component Detail: ColumnLayout {
        id: detail
        property string glyph
        property string label
        property string value
        property string secondary
        property color secondaryColor: colors.muted
        spacing: 4
        RowLayout {
            spacing: 7
            UtilityIcon { glyph: detail.glyph; ink: colors.lightAccent; implicitWidth: 15; implicitHeight: 15 }
            Copy { text: detail.label; color: colors.muted; font.pixelSize: 12; Layout.fillWidth: true }
        }
        Copy {
            text: detail.value
            textFormat: Text.PlainText
            font.pixelSize: 16
            font.weight: Font.DemiBold
            elide: Text.ElideRight
            Layout.fillWidth: true
        }
        Copy {
            Layout.fillWidth: true
            text: detail.secondary
            textFormat: Text.PlainText
            color: detail.secondaryColor
            font.pixelSize: 11
            wrapMode: Text.Wrap
            maximumLineCount: 2
            elide: Text.ElideRight
        }
    }

    Flickable {
        id: viewport
        anchors.fill: parent
        clip: true
        contentWidth: width
        contentHeight: Math.max(height, stack.implicitHeight + 40)
        boundsBehavior: Flickable.StopAtBounds
        Basic.ScrollBar.vertical: Basic.ScrollBar { policy: Basic.ScrollBar.AsNeeded }

        ColumnLayout {
            id: stack
            x: 20
            y: 20
            width: Math.max(0, viewport.width - 40)
            spacing: 14

            RowLayout {
                Layout.fillWidth: true
                spacing: 9
                Copy {
                    Layout.fillWidth: true
                    text: "Live Monitor"
                    font.pixelSize: 25
                    font.weight: Font.DemiBold
                }
                Rectangle {
                    implicitWidth: modePill.implicitWidth + 16
                    implicitHeight: 27
                    radius: 5
                    color: root.presentation.live ? "#1C312B" : "#25262D"
                    RowLayout {
                        id: modePill
                        anchors.centerIn: parent
                        spacing: 6
                        Rectangle { implicitWidth: 6; implicitHeight: 6; radius: 3; color: root.presentation.live ? colors.green : colors.muted }
                        Copy {
                            objectName: "liveStateLabel"
                            text: root.presentation.live ? "Live on" : "Live off"
                            color: root.presentation.live ? colors.green : colors.muted
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                        }
                    }
                }
                UtilityButton {
                    objectName: "liveControl"
                    glyph: "power"
                    text: root.presentation.live ? "Stop automation" : "Enable Live"
                    emphasis: root.presentation.live ? "stop" : "primary"
                    enabled: root.presentation.liveAvailable || root.presentation.live
                    onClicked: monitorState.toggleLive()
                }
            }

            Copy {
                Layout.fillWidth: true
                visible: text.length > 0
                text: root.presentation.feedback
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                color: colors.amber
                font.pixelSize: 12
            }

            GridLayout {
                Layout.fillWidth: true
                columns: root.wide ? 2 : 1
                columnSpacing: 13
                rowSpacing: 13

                Rectangle {
                    id: cameraPanel
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    Layout.preferredHeight: cameraContent.implicitHeight + 20
                    radius: 9
                    color: colors.surface
                    border.color: colors.border
                    ColumnLayout {
                        id: cameraContent
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 10
                        spacing: 9
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 7
                            Copy { Layout.fillWidth: true; text: "Camera preview"; font.weight: Font.DemiBold; font.pixelSize: 14 }
                            UtilityButton {
                                objectName: "landmarksControl"
                                glyph: "scan"
                                text: "Landmarks"
                                Accessible.description: root.presentation.landmarks ? "Hand landmarks shown" : "Hand landmarks hidden"
                                selected: root.presentation.landmarks
                                enabled: root.presentation.cameraActive
                                onClicked: monitorState.toggleLandmarks()
                            }
                            UtilityButton {
                                objectName: "cameraControl"
                                glyph: "camera"
                                text: root.presentation.cameraActive ? "Pause camera" : "Start camera"
                                onClicked: monitorState.toggleCamera()
                            }
                        }
                        Rectangle {
                            id: video
                            Layout.fillWidth: true
                            Layout.preferredHeight: Math.max(190, Math.min(430, width / 1.6))
                            color: "#111217"
                            radius: 6
                            border.color: "#30323C"
                            Image {
                                objectName: "cameraImage"
                                anchors.fill: parent
                                anchors.margins: 1
                                source: monitorState.frameUrl
                                visible: monitorState.frameUrl.length > 0
                                cache: false
                                fillMode: Image.PreserveAspectFit
                            }
                            Column {
                                visible: monitorState.frameUrl.length === 0
                                anchors.centerIn: parent
                                width: Math.max(40, video.width - 40)
                                spacing: 8
                                UtilityIcon { anchors.horizontalCenter: parent.horizontalCenter; glyph: "cameraOff"; ink: colors.lightAccent; width: 24; height: 24 }
                                Copy {
                                    width: parent.width
                                    horizontalAlignment: Text.AlignHCenter
                                    wrapMode: Text.Wrap
                                    text: root.presentation.cameraStatus
                                    textFormat: Text.PlainText
                                    color: colors.muted
                                }
                            }
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6
                            Rectangle { implicitWidth: 6; implicitHeight: 6; radius: 3; color: monitorState.frameUrl.length > 0 ? colors.green : colors.muted }
                            Copy { Layout.fillWidth: true; text: root.presentation.hands; color: colors.muted; font.pixelSize: 11 }
                            Copy {
                                text: [root.presentation.resolution, root.presentation.latency].filter(Boolean).join(" · ")
                                color: colors.muted
                                font.pixelSize: 11
                            }
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: !root.wide
                    Layout.fillHeight: root.wide
                    Layout.preferredWidth: root.wide ? 222 : -1
                    Layout.preferredHeight: reading.implicitHeight + 24
                    color: colors.surface
                    border.color: colors.border
                    radius: 9
                    ColumnLayout {
                        id: reading
                        anchors.fill: parent
                        anchors.margins: 13
                        spacing: 11
                        Detail {
                            Layout.fillWidth: true
                            Layout.fillHeight: root.wide
                            glyph: "hand"
                            label: "Detected gesture"
                            value: root.presentation.gesture
                            secondary: root.presentation.gestureDetail
                            secondaryColor: root.presentation.recognitionTone === "warning" ? colors.amber : colors.lightAccent
                        }
                        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: colors.border }
                        Detail {
                            Layout.fillWidth: true
                            Layout.fillHeight: root.wide
                            glyph: "window"
                            label: "Active context"
                            value: root.presentation.application
                            secondary: root.presentation.contextDetail
                        }
                        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: colors.border }
                        Detail {
                            Layout.fillWidth: true
                            Layout.fillHeight: root.wide
                            glyph: "workflow"
                            label: "Last workflow"
                            value: root.presentation.workflow
                            secondary: root.presentation.workflowDetail
                            secondaryColor: root.presentation.workflowTone === "success" ? colors.green
                                            : root.presentation.workflowTone === "error" ? colors.red : colors.muted
                        }
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: activity.implicitHeight + 24
                color: colors.surface
                border.color: colors.border
                radius: 9
                ColumnLayout {
                    id: activity
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 12
                    spacing: 7
                    RowLayout {
                        Layout.fillWidth: true
                        Copy { Layout.fillWidth: true; text: "Activity log"; font.pixelSize: 14; font.weight: Font.DemiBold }
                        Copy { text: root.presentation.cursor; color: colors.muted; font.pixelSize: 11 }
                    }
                    Copy { visible: root.presentation.events.length === 0; text: "No activity yet"; color: colors.muted; font.pixelSize: 12 }
                    ListView {
                        Layout.fillWidth: true
                        Layout.preferredHeight: Math.min(count, 3) * 29
                        visible: count > 0
                        model: root.presentation.events
                        clip: true
                        delegate: Item {
                            required property var modelData
                            width: ListView.view.width
                            height: 29
                            Rectangle { anchors.top: parent.top; width: parent.width; height: 1; color: colors.border }
                            RowLayout {
                                anchors.fill: parent
                                spacing: 8
                                Copy { text: modelData.time; color: colors.muted; font.family: "Consolas"; font.pixelSize: 11; Layout.preferredWidth: 63 }
                                Copy {
                                    text: modelData.category; font.pixelSize: 12; Layout.preferredWidth: 85
                                    color: modelData.tone === "error" ? colors.red : modelData.tone === "success" ? colors.green
                                           : modelData.tone === "recognition" ? colors.lightAccent : colors.muted
                                }
                                Copy { Layout.fillWidth: true; text: modelData.text; textFormat: Text.PlainText; elide: Text.ElideRight; font.pixelSize: 12 }
                            }
                        }
                    }
                }
            }
        }
    }
}
