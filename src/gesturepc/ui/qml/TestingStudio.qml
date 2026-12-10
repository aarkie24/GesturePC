import QtQuick
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts

Rectangle {
    id: root
    objectName: "testingStudioView"
    width: 850
    height: 650
    color: theme.background
    readonly property bool wide: width >= 725
    readonly property var readings: testingStudio.readings
    readonly property var camera: monitorState.state

    MonitorTheme { id: theme }

    component Copy: Text {
        color: theme.text
        textFormat: Text.PlainText
        font.family: theme.family
        font.pixelSize: 13
    }

    component Heading: Copy {
        font.weight: Font.DemiBold
        font.pixelSize: 14
    }

    component Panel: Rectangle {
        radius: 9
        color: theme.surface
        border.color: theme.border
    }

    component Metric: ColumnLayout {
        id: metric
        property string label
        property string value
        property color valueColor: theme.text
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        spacing: 3
        Copy { text: metric.label; color: theme.muted; font.pixelSize: 11 }
        Copy {
            Layout.fillWidth: true
            text: metric.value || "—"
            color: metric.valueColor
            font.weight: Font.DemiBold
            elide: Text.ElideRight
        }
    }

    RowLayout {
        id: header
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 20
        spacing: 12
        Copy {
            Layout.fillWidth: true
            text: "Testing Studio"
            font.pixelSize: 25
            font.weight: Font.DemiBold
        }
        Rectangle {
            implicitWidth: safetyStatus.implicitWidth + 20
            implicitHeight: 30
            radius: 6
            color: "#20362F"
            border.color: "#36554A"
            RowLayout {
                id: safetyStatus
                anchors.centerIn: parent
                spacing: 6
                UtilityIcon { glyph: "shield"; ink: theme.green; implicitWidth: 14; implicitHeight: 14 }
                Copy {
                    objectName: "workflowSafetyLabel"
                    text: "Workflows disabled"
                    color: theme.green
                    font.weight: Font.DemiBold
                    font.pixelSize: 12
                }
            }
        }
    }

    Flickable {
        id: viewport
        anchors.top: header.bottom
        anchors.topMargin: 14
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        clip: true
        contentWidth: width
        contentHeight: Math.max(height, dashboard.implicitHeight + 20)
        boundsBehavior: Flickable.StopAtBounds
        Basic.ScrollBar.vertical: Basic.ScrollBar { policy: Basic.ScrollBar.AsNeeded }

        GridLayout {
            id: dashboard
            x: 20
            width: viewport.width - 40
            columns: root.wide ? 2 : 1
            columnSpacing: 13
            rowSpacing: 13

            Panel {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                Layout.preferredHeight: cameraContent.implicitHeight + 24
                ColumnLayout {
                    id: cameraContent
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 12
                    spacing: 9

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
                            objectName: "testingCamera"
                            text: root.camera.cameraActive ? "Pause camera" : "Start camera"
                            glyph: "camera"
                            onClicked: monitorState.toggleCamera()
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: root.wide ? Math.max(170, Math.min(310, width * 0.49))
                                                : Math.max(160, Math.min(235, root.height * 0.35))
                        color: theme.background
                        border.color: theme.border
                        radius: 6

                        Image {
                            objectName: "testingPreview"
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
                            visible: !monitorState.frameUrl.length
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

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Metric {
                            objectName: "testingTracking"
                            label: "Hand tracking"
                            value: root.readings.tracking
                            valueColor: root.readings.handCount > 0 ? theme.green : theme.text
                        }
                        Rectangle { implicitWidth: 1; implicitHeight: 27; color: theme.border }
                        Metric {
                            objectName: "testingTrackingLatency"
                            label: "Tracking latency"
                            value: root.readings.trackingMs
                        }
                        Rectangle { implicitWidth: 1; implicitHeight: 27; color: theme.border }
                        Metric {
                            objectName: "testingMatchLatency"
                            label: "Matching latency"
                            value: root.readings.matchingMs
                        }
                    }
                }
            }

            Panel {
                Layout.fillWidth: !root.wide
                Layout.fillHeight: root.wide
                Layout.preferredWidth: root.wide ? 315 : -1
                Layout.preferredHeight: root.wide ? 225 : 280

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 12
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        Heading { Layout.fillWidth: true; text: "Gesture candidates" }
                        Copy { text: root.readings.candidates.length; color: theme.muted }
                    }
                    Copy {
                        objectName: "testingResult"
                        Layout.fillWidth: true
                        text: root.readings.result
                        color: root.readings.accepted ? theme.green : theme.muted
                        elide: Text.ElideRight
                        font.weight: Font.DemiBold
                    }
                    Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: theme.border }

                    Item {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Copy {
                            anchors.centerIn: parent
                            width: parent.width - 12
                            text: root.readings.handCount > 0 ? "No candidates scored for the tracked hands."
                                                               : "Show a saved pose to see candidate scores."
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                            color: theme.muted
                            visible: !candidateList.count
                        }
                        ListView {
                            id: candidateList
                            objectName: "testingCandidates"
                            anchors.fill: parent
                            clip: true
                            spacing: 6
                            model: root.readings.candidates.length
                            boundsBehavior: Flickable.StopAtBounds
                            Basic.ScrollBar.vertical: Basic.ScrollBar { policy: Basic.ScrollBar.AsNeeded }

                            delegate: Rectangle {
                                id: candidateCard
                                required property int index
                                readonly property var candidate: root.readings.candidates[index]
                                width: ListView.view.width - 7
                                height: 61
                                radius: 5
                                color: theme.button
                                border.color: candidate && candidate.accepted ? "#36554A" : theme.border
                                Accessible.role: Accessible.ListItem
                                Accessible.name: candidate ? candidate.name + ", " + candidate.hand + ", " + candidate.score
                                                             + ", " + candidate.decision : ""

                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.margins: 8
                                    spacing: 3
                                    RowLayout {
                                        Layout.fillWidth: true
                                        Copy {
                                            Layout.fillWidth: true
                                            text: candidateCard.candidate ? candidateCard.candidate.name : ""
                                            elide: Text.ElideRight
                                            font.weight: Font.DemiBold
                                        }
                                        Copy {
                                            text: candidateCard.candidate ? candidateCard.candidate.score : ""
                                            color: candidateCard.candidate && candidateCard.candidate.accepted ? theme.green : theme.lightAccent
                                            font.weight: Font.DemiBold
                                        }
                                    }
                                    RowLayout {
                                        Layout.fillWidth: true
                                        Copy { text: candidateCard.candidate ? candidateCard.candidate.hand : ""; color: theme.muted; font.pixelSize: 11 }
                                        Copy {
                                            Layout.fillWidth: true
                                            text: candidateCard.candidate ? candidateCard.candidate.decision : ""
                                            horizontalAlignment: Text.AlignRight
                                            elide: Text.ElideRight
                                            color: candidateCard.candidate && candidateCard.candidate.accepted ? theme.green : theme.amber
                                            font.pixelSize: 11
                                        }
                                    }
                                    Rectangle {
                                        Layout.fillWidth: true
                                        implicitHeight: 3
                                        radius: 1.5
                                        color: theme.border
                                        Rectangle {
                                            height: parent.height
                                            width: candidateCard.candidate ? parent.width * Math.max(0, Math.min(1, candidateCard.candidate.fraction)) : 0
                                            radius: parent.radius
                                            color: candidateCard.candidate && candidateCard.candidate.accepted ? theme.green : theme.accent
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            ScoreGraph {
                Layout.fillWidth: true
                Layout.preferredHeight: 208
                samples: testingStudio.scores
            }

            Panel {
                Layout.fillWidth: !root.wide
                Layout.fillHeight: root.wide
                Layout.preferredWidth: root.wide ? 315 : -1
                Layout.preferredHeight: root.wide ? 160 : 195

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 12
                    spacing: 7
                    Heading { text: "Session detections" }

                    Item {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Copy {
                            anchors.centerIn: parent
                            width: parent.width - 12
                            text: "Accepted poses appear here."
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                            color: theme.muted
                            visible: !detectionLog.count
                        }
                        ListView {
                            id: detectionLog
                            objectName: "testingDetections"
                            anchors.fill: parent
                            clip: true
                            model: testingStudio.detections
                            boundsBehavior: Flickable.StopAtBounds
                            Basic.ScrollBar.vertical: Basic.ScrollBar { policy: Basic.ScrollBar.AsNeeded }

                            delegate: Item {
                                id: eventRow
                                required property var modelData
                                width: ListView.view.width - 6
                                height: 29
                                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: theme.border }
                                RowLayout {
                                    anchors.fill: parent
                                    spacing: 7
                                    Copy { text: eventRow.modelData.time; color: theme.muted; font.pixelSize: 11 }
                                    Copy { Layout.fillWidth: true; text: eventRow.modelData.name; elide: Text.ElideRight }
                                    Copy { text: eventRow.modelData.score; color: theme.green; font.pixelSize: 11 }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
