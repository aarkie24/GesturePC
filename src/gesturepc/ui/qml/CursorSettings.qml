import QtQuick
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts

Rectangle {
    id: root
    objectName: "cursorSettingsView"
    width: 468
    height: 392
    color: theme.background
    readonly property var settings: cursorPreferences.view
    signal dismissRequested()

    MonitorTheme { id: theme }

    component Copy: Text {
        color: theme.text
        textFormat: Text.PlainText
        font.family: theme.family
        font.pixelSize: 13
    }

    component FieldLabel: Copy {
        font.weight: Font.DemiBold
    }

    component Hint: Copy {
        Layout.fillWidth: true
        color: theme.muted
        wrapMode: Text.Wrap
        font.pixelSize: 12
    }

    component PosePicker: Basic.ComboBox {
        id: picker
        property var poses
        property int selectedKey
        signal poseSelected(int key)
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        implicitHeight: 36
        model: [{key: 0, label: "None"}].concat(poses)
        textRole: "label"
        valueRole: "key"
        currentIndex: Math.max(0, model.findIndex(pose => pose.key === selectedKey))
        onActivated: poseSelected(currentValue)
        font.family: theme.family
        font.pixelSize: 13
        palette.text: theme.text
        palette.buttonText: enabled ? theme.text : theme.muted
        palette.window: theme.button
        palette.highlight: theme.violetSurface
        palette.highlightedText: theme.text
        indicator: UtilityIcon {
            x: picker.width - width - 10
            y: (picker.height - height) / 2
            width: 14
            height: 14
            glyph: "down"
            ink: theme.muted
        }
        background: Rectangle {
            radius: 6
            color: theme.background
            border.color: picker.visualFocus ? theme.accent : theme.border
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 12

        RowLayout {
            spacing: 8
            UtilityIcon { glyph: "settings"; ink: theme.lightAccent; implicitWidth: 19; implicitHeight: 19 }
            Copy { text: "Cursor settings"; font.pixelSize: 21; font.weight: Font.DemiBold }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: controls.implicitHeight + 24
            radius: 9
            color: theme.surface
            border.color: theme.border

            ColumnLayout {
                id: controls
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: 12
                spacing: 10

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 5
                    FieldLabel { text: "Cursor toggle pose" }
                    PosePicker {
                        objectName: "cursorTogglePicker"
                        Accessible.name: "Cursor toggle pose"
                        poses: root.settings.togglePoses
                        selectedKey: root.settings.toggleKey
                        enabled: poses.length > 0
                        onPoseSelected: key => cursorPreferences.selectToggle(key)
                    }
                    Hint {
                        text: root.settings.togglePoses.length === 0 ? "Save a single-hand pose in Gesture Studio first."
                              : "Hold this pose to turn cursor control on or off."
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 5
                    FieldLabel { text: "Left-click pose" }
                    PosePicker {
                        objectName: "cursorClickPicker"
                        Accessible.name: "Left-click pose"
                        poses: root.settings.clickPoses
                        selectedKey: root.settings.clickKey
                        enabled: poses.length > 0
                        onPoseSelected: key => cursorPreferences.selectClick(key)
                    }
                    Hint {
                        text: !root.settings.toggleKey ? "Choose a cursor toggle pose first."
                              : root.settings.clickPoses.length === 0 ? "Save another pose for the same hand to enable left-click."
                              : "Choose a different pose for the same hand."
                    }
                }

                Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: theme.border }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4
                        FieldLabel { text: "Smooth cursor movement" }
                        Hint { text: "Reduces small jumps from hand tracking." }
                    }
                    Basic.Switch {
                        id: smoothing
                        objectName: "cursorSmoothingSwitch"
                        Accessible.name: "Smooth cursor movement"
                        text: checked ? "On" : "Off"
                        checked: root.settings.smooth
                        onToggled: cursorPreferences.setSmoothing(checked)
                        font.family: theme.family
                        font.pixelSize: 12
                        palette.windowText: theme.text
                        indicator: Rectangle {
                            x: smoothing.leftPadding
                            y: (smoothing.height - height) / 2
                            implicitWidth: 36
                            implicitHeight: 20
                            radius: 10
                            color: smoothing.checked ? theme.accent : theme.button
                            border.color: smoothing.visualFocus ? theme.lightAccent : smoothing.checked ? theme.accent : "#55596A"
                            Rectangle {
                                x: smoothing.checked ? parent.width - width - 3 : 3
                                y: 3
                                width: 14
                                height: 14
                                radius: 7
                                color: smoothing.checked ? "#17132C" : theme.muted
                            }
                        }
                    }
                }
            }
        }

        Item { Layout.fillHeight: true }

        RowLayout {
            Layout.fillWidth: true
            Hint { text: "Changes save automatically." }
            UtilityButton {
                objectName: "settingsDone"
                text: "Done"
                emphasis: "primary"
                onClicked: root.dismissRequested()
            }
        }
    }
}
