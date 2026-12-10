import QtQuick
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts

Rectangle {
    id: root
    objectName: "integrationsView"
    width: 850
    height: 650
    color: theme.background
    readonly property bool wide: width >= 760
    property bool pair: false
    property int singleKey: 0
    property int leftKey: 0
    property int rightKey: 0
    property int workflowKey: 0
    property string contextKind: "base"
    readonly property var choices: integrationStudio.choices
    readonly property var status: integrationStudio.status
    readonly property bool ready: (pair ? leftPicker.currentValue > 0 && rightPicker.currentValue > 0 : singlePicker.currentValue > 0)
                                  && workflowPicker.currentValue > 0
    readonly property string contextHint: contextKind === "site" ? "Matches an exact hostname in Chrome. Requires the GesturePC Chrome extension."
                                         : contextKind === "app" ? "Matches this executable when its window is in the foreground."
                                         : "Used when no matching Chrome site or app integration exists."

    MonitorTheme { id: theme }

    function changeContext(kind) {
        contextKind = kind
        integrationStudio.clearStatus()
    }

    function save() {
        if (!ready)
            return
        const first = pair ? leftPicker.currentValue : singlePicker.currentValue
        const second = pair ? rightPicker.currentValue : 0
        const value = contextKind === "app" ? applicationPath.text : contextKind === "site" ? hostname.text : ""
        integrationStudio.saveBinding(first, second, workflowPicker.currentValue, contextKind, value)
    }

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

    component Help: Copy {
        Layout.fillWidth: true
        color: theme.muted
        font.pixelSize: 12
        wrapMode: Text.Wrap
    }

    component Panel: Rectangle {
        radius: 9
        color: theme.surface
        border.color: theme.border
    }

    component ModeButton: UtilityButton {
        Accessible.checkable: true
        Accessible.checked: selected
    }

    component Picker: Basic.ComboBox {
        id: choice
        property var options: []
        property string placeholder
        property int selectedKey: 0
        signal chosen(int key)
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        implicitHeight: 35
        model: [{key: 0, label: placeholder}].concat(options)
        textRole: "label"
        valueRole: "key"
        currentIndex: Math.max(0, model.findIndex(option => option.key === selectedKey))
        onActivated: chosen(currentValue)
        font.family: theme.family
        font.pixelSize: 13
        palette.text: theme.text
        palette.buttonText: enabled ? theme.text : theme.muted
        palette.window: theme.button
        palette.highlight: theme.violetSurface
        palette.highlightedText: theme.text
        indicator: UtilityIcon {
            x: choice.width - width - 10
            y: (choice.height - height) / 2
            width: 14
            height: 14
            glyph: "down"
            ink: theme.muted
        }
        background: Rectangle {
            radius: 6
            color: theme.background
            border.color: choice.visualFocus ? theme.accent : theme.border
        }
    }

    component InputField: Basic.TextField {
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
        onTextEdited: integrationStudio.clearStatus()
        onAccepted: root.save()
        background: Rectangle {
            radius: 6
            color: theme.background
            border.color: parent.activeFocus ? theme.accent : theme.border
        }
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
                text: "Integrations"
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
                    Layout.preferredWidth: 296
                    Layout.preferredHeight: root.wide ? 270 : 265

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 12
                        spacing: 9

                        RowLayout {
                            Layout.fillWidth: true
                            Heading { Layout.fillWidth: true; text: "Saved integrations" }
                            Copy { text: integrationStudio.bindings.length; color: theme.muted }
                        }

                        Item {
                            Layout.fillWidth: true
                            Layout.fillHeight: true

                            Column {
                                anchors.centerIn: parent
                                width: parent.width - 20
                                spacing: 9
                                visible: integrationStudio.bindings.length === 0
                                UtilityIcon {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    glyph: "plug"
                                    ink: theme.lightAccent
                                    width: 25
                                    height: 25
                                }
                                Copy {
                                    width: parent.width
                                    horizontalAlignment: Text.AlignHCenter
                                    wrapMode: Text.Wrap
                                    text: "Saved integrations appear here."
                                    color: theme.muted
                                }
                            }

                            ListView {
                                anchors.fill: parent
                                clip: true
                                spacing: 6
                                model: integrationStudio.bindings
                                boundsBehavior: Flickable.StopAtBounds
                                Basic.ScrollBar.vertical: Basic.ScrollBar { policy: Basic.ScrollBar.AsNeeded }
                                delegate: Rectangle {
                                    id: savedEntry
                                    required property var modelData
                                    objectName: "integrationEntry" + modelData.key
                                    width: ListView.view.width - 8
                                    height: 78
                                    radius: 6
                                    color: theme.button
                                    border.color: theme.border
                                    Accessible.role: Accessible.ListItem
                                    Accessible.name: modelData.trigger + " → " + modelData.workflow + " · " + (modelData.detail || modelData.context)

                                    ColumnLayout {
                                        anchors.fill: parent
                                        anchors.margins: 9
                                        spacing: 5
                                        RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 7
                                            UtilityIcon { glyph: "hand"; ink: theme.lightAccent; implicitWidth: 14; implicitHeight: 14 }
                                            Copy {
                                                Layout.fillWidth: true
                                                text: savedEntry.modelData.trigger
                                                elide: Text.ElideRight
                                                font.weight: Font.DemiBold
                                            }
                                        }
                                        RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 7
                                            UtilityIcon { glyph: "workflow"; ink: theme.muted; implicitWidth: 14; implicitHeight: 14 }
                                            Copy {
                                                Layout.fillWidth: true
                                                text: savedEntry.modelData.workflow
                                                elide: Text.ElideRight
                                                font.pixelSize: 12
                                            }
                                        }
                                        RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 7
                                            UtilityIcon {
                                                visible: savedEntry.modelData.glyph.length > 0
                                                glyph: savedEntry.modelData.glyph
                                                ink: theme.muted
                                                implicitWidth: 14
                                                implicitHeight: 14
                                            }
                                            Copy {
                                                Layout.fillWidth: true
                                                text: savedEntry.modelData.context
                                                elide: Text.ElideMiddle
                                                color: theme.muted
                                                font.pixelSize: 11
                                            }
                                        }
                                    }

                                    HoverHandler { id: savedHover }
                                    Basic.ToolTip.visible: savedHover.hovered && modelData.detail.length > 0
                                    Basic.ToolTip.text: modelData.detail
                                    Basic.ToolTip.delay: 450
                                }
                            }
                        }
                    }
                }

                Panel {
                    Layout.row: 0
                    Layout.column: root.wide ? 1 : 0
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    Layout.preferredHeight: form.implicitHeight + 26

                    ColumnLayout {
                        id: form
                        anchors.top: parent.top
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.margins: 13
                        spacing: 11

                        Heading { text: "Create integration" }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 6
                            Copy { text: "Gesture trigger"; color: theme.muted; font.pixelSize: 12 }
                            RowLayout {
                                spacing: 6
                                ModeButton {
                                    objectName: "singleTrigger"
                                    text: "Single gesture"
                                    selected: !root.pair
                                    onClicked: {
                                        root.pair = false
                                        integrationStudio.clearStatus()
                                    }
                                }
                                ModeButton {
                                    objectName: "pairTrigger"
                                    text: "Simultaneous pair"
                                    selected: root.pair
                                    onClicked: {
                                        root.pair = true
                                        integrationStudio.clearStatus()
                                    }
                                }
                            }

                            Picker {
                                id: singlePicker
                                objectName: "singleGesturePicker"
                                visible: !root.pair
                                Accessible.name: "Saved gesture"
                                options: root.choices.single
                                selectedKey: root.singleKey
                                placeholder: "Select a saved gesture"
                                onChosen: key => {
                                    root.singleKey = key
                                    integrationStudio.clearStatus()
                                }
                            }

                            GridLayout {
                                visible: root.pair
                                Layout.fillWidth: true
                                columns: 2
                                columnSpacing: 8
                                rowSpacing: 5
                                Copy { text: "Left hand"; color: theme.muted; font.pixelSize: 11 }
                                Copy { text: "Right hand"; color: theme.muted; font.pixelSize: 11 }
                                Picker {
                                    id: leftPicker
                                    objectName: "leftGesturePicker"
                                    Accessible.name: "Left-hand gesture"
                                    options: root.choices.left
                                    selectedKey: root.leftKey
                                    placeholder: "Select left-hand gesture"
                                    onChosen: key => {
                                        root.leftKey = key
                                        integrationStudio.clearStatus()
                                    }
                                }
                                Picker {
                                    id: rightPicker
                                    objectName: "rightGesturePicker"
                                    Accessible.name: "Right-hand gesture"
                                    options: root.choices.right
                                    selectedKey: root.rightKey
                                    placeholder: "Select right-hand gesture"
                                    onChosen: key => {
                                        root.rightKey = key
                                        integrationStudio.clearStatus()
                                    }
                                }
                            }

                            Help {
                                visible: root.pair || root.choices.single.length === 0
                                text: !root.pair ? "Save a pose in Gesture Studio first."
                                      : root.choices.left.length && root.choices.right.length ? "Hold both selected poses at the same time."
                                      : "Save one left-hand and one right-hand pose in Gesture Studio first."
                            }
                        }

                        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: theme.border }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 6
                            Copy { text: "Context"; color: theme.muted; font.pixelSize: 12 }
                            RowLayout {
                                spacing: 6
                                ModeButton {
                                    objectName: "baseContext"
                                    text: "No context"
                                    selected: root.contextKind === "base"
                                    onClicked: root.changeContext("base")
                                }
                                ModeButton {
                                    objectName: "appContext"
                                    text: "Windows app"
                                    selected: root.contextKind === "app"
                                    onClicked: root.changeContext("app")
                                }
                                ModeButton {
                                    objectName: "siteContext"
                                    text: "Chrome site"
                                    selected: root.contextKind === "site"
                                    onClicked: root.changeContext("site")
                                }
                            }

                            RowLayout {
                                visible: root.contextKind === "app"
                                Layout.fillWidth: true
                                InputField {
                                    id: applicationPath
                                    objectName: "applicationPath"
                                    Accessible.name: "Application executable path"
                                    placeholderText: "Full path to an .exe"
                                }
                                UtilityButton {
                                    objectName: "browseApplication"
                                    text: "Browse…"
                                    onClicked: {
                                        applicationPath.text = integrationStudio.browseApplication(applicationPath.text)
                                        integrationStudio.clearStatus()
                                    }
                                }
                            }
                            InputField {
                                id: hostname
                                objectName: "chromeHostname"
                                visible: root.contextKind === "site"
                                Accessible.name: "Chrome hostname"
                                placeholderText: "example.com"
                            }
                            Help { text: root.contextHint }
                        }

                        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: theme.border }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 6
                            Copy { text: "Workflow to run"; color: theme.muted; font.pixelSize: 12 }
                            Picker {
                                id: workflowPicker
                                objectName: "bindingWorkflowPicker"
                                Accessible.name: "Saved workflow"
                                options: root.choices.workflows
                                selectedKey: root.workflowKey
                                placeholder: "Select a saved workflow"
                                onChosen: key => {
                                    root.workflowKey = key
                                    integrationStudio.clearStatus()
                                }
                            }
                            Help {
                                visible: !root.choices.workflows.length
                                text: "Save a workflow in Workflow Studio first."
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            Help {
                                objectName: "integrationFeedback"
                                Layout.minimumHeight: 17
                                text: root.status.message
                                color: root.status.tone === "error" ? theme.red : root.status.tone === "success" ? theme.green : theme.muted
                            }
                            UtilityButton {
                                objectName: "saveIntegration"
                                text: "Save integration"
                                emphasis: "primary"
                                enabled: root.ready
                                onClicked: root.save()
                            }
                        }
                    }
                }
            }
        }
    }
}
