import QtQuick
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts

Rectangle {
    id: root
    objectName: "workflowStudioView"
    width: 850
    height: 650
    color: theme.background
    readonly property bool wide: width >= 720
    readonly property var draft: workflowStudio.draft
    readonly property var runState: workflowStudio.status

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
        background: Rectangle {
            radius: 6
            color: theme.background
            border.color: parent.activeFocus ? theme.accent : theme.border
        }
    }

    function loadWorkflow(key) {
        if (key === draft.key)
            return
        if (draft.dirty) {
            discardDialog.nextKey = key
            discardDialog.open()
        } else {
            workflowStudio.selectWorkflow(key)
        }
    }

    Flickable {
        id: viewport
        anchors.fill: parent
        contentWidth: width
        contentHeight: Math.max(height, root.wide ? 510 : 695)
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        Basic.ScrollBar.vertical: Basic.ScrollBar { policy: Basic.ScrollBar.AsNeeded }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 20
            spacing: 14
            Copy {
                text: "Workflow Studio"
                font.pixelSize: 25
                font.weight: Font.DemiBold
            }

            GridLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                columns: root.wide ? 2 : 1
                columnSpacing: 13
                rowSpacing: 13

                Panel {
                    Layout.row: root.wide ? 0 : 1
                    Layout.column: 0
                    Layout.preferredWidth: 226
                    Layout.preferredHeight: root.wide ? 200 : 170
                    Layout.fillWidth: !root.wide
                    Layout.fillHeight: root.wide

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 12
                        spacing: 9

                        RowLayout {
                            Layout.fillWidth: true
                            Heading { Layout.fillWidth: true; text: "Saved workflows" }
                            Copy { text: workflowStudio.library.length; color: theme.muted }
                        }
                        UtilityButton {
                            Layout.fillWidth: true
                            objectName: "newWorkflow"
                            text: "New workflow"
                            glyph: "plus"
                            selected: root.draft.key === 0
                            enabled: root.draft.key !== 0 || root.draft.dirty
                            onClicked: {
                                if (root.draft.key === 0) {
                                    discardDialog.nextKey = 0
                                    discardDialog.open()
                                } else {
                                    root.loadWorkflow(0)
                                }
                            }
                        }

                        Item {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Copy {
                                visible: workflowStudio.library.length === 0
                                anchors.centerIn: parent
                                width: parent.width - 12
                                horizontalAlignment: Text.AlignHCenter
                                wrapMode: Text.Wrap
                                text: "Saved workflows appear here."
                                color: theme.muted
                            }
                            ListView {
                                anchors.fill: parent
                                clip: true
                                spacing: 5
                                model: workflowStudio.library
                                boundsBehavior: Flickable.StopAtBounds
                                Basic.ScrollBar.vertical: Basic.ScrollBar { policy: Basic.ScrollBar.AsNeeded }

                                delegate: Basic.Button {
                                    id: entry
                                    required property var modelData
                                    objectName: "workflowEntry" + modelData.key
                                    readonly property bool chosen: root.draft.key === modelData.key
                                    width: ListView.view.width - 8
                                    height: 48
                                    hoverEnabled: true
                                    text: modelData.name
                                    onClicked: root.loadWorkflow(modelData.key)
                                    background: Rectangle {
                                        radius: 6
                                        color: entry.chosen ? theme.violetSurface : entry.hovered ? theme.hover : theme.button
                                        border.color: entry.visualFocus ? theme.accent : entry.chosen ? "#493C6C" : theme.border
                                    }
                                    contentItem: RowLayout {
                                        spacing: 8
                                        UtilityIcon { glyph: "workflow"; ink: entry.chosen ? theme.lightAccent : theme.muted }
                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            spacing: 2
                                            Copy {
                                                Layout.fillWidth: true
                                                text: entry.text
                                                elide: Text.ElideRight
                                                font.weight: Font.DemiBold
                                            }
                                            Copy {
                                                text: entry.modelData.count + (entry.modelData.count === 1 ? " action" : " actions")
                                                color: theme.muted
                                                font.pixelSize: 11
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                Panel {
                    Layout.row: 0
                    Layout.column: root.wide ? 1 : 0
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumWidth: 0
                    Layout.minimumHeight: 340

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 13
                        spacing: 10
                        RowLayout {
                            Layout.fillWidth: true
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 5
                                Copy { text: "Workflow name"; color: theme.muted; font.pixelSize: 12 }
                                InputField {
                                    objectName: "workflowName"
                                    text: root.draft.name
                                    placeholderText: "Enter a name"
                                    Accessible.name: "Workflow name"
                                    onTextEdited: workflowStudio.setName(text)
                                }
                            }
                            UtilityButton {
                                objectName: "runSaved"
                                Layout.alignment: Qt.AlignBottom
                                text: root.runState.running ? "Running…" : "Run saved"
                                glyph: "play"
                                enabled: root.draft.key !== 0 && !root.runState.running
                                onClicked: workflowStudio.runSaved()
                            }
                            UtilityButton {
                                objectName: "saveWorkflow"
                                Layout.alignment: Qt.AlignBottom
                                text: "Save workflow"
                                emphasis: "primary"
                                enabled: root.draft.dirty && workflowStudio.steps.length > 0
                                onClicked: workflowStudio.saveWorkflow()
                            }
                        }

                        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: theme.border }

                        RowLayout {
                            Layout.fillWidth: true
                            Heading { Layout.fillWidth: true; text: "Action sequence" }
                            Copy {
                                visible: root.draft.dirty
                                text: "Unsaved changes"
                                font.pixelSize: 11
                                color: theme.amber
                            }
                            UtilityButton {
                                objectName: "addAction"
                                text: "Add action"
                                glyph: "plus"
                                onClicked: actionDialog.edit(-1, null)
                            }
                        }

                        ActionSequence {
                            id: actionSequence
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            steps: workflowStudio.steps
                            onEditRequested: (index, step) => actionDialog.edit(index, step)
                            onMoveRequested: (source, target) => workflowStudio.moveStep(source, target)
                            onRemoveRequested: index => workflowStudio.removeStep(index)
                        }

                        Copy {
                            objectName: "workflowFeedback"
                            Layout.fillWidth: true
                            Layout.minimumHeight: 16
                            text: root.runState.text
                            font.pixelSize: 12
                            color: root.runState.tone === "error" ? theme.red : root.runState.tone === "warning" ? theme.amber
                                   : root.runState.tone === "success" ? theme.green : theme.muted
                            wrapMode: Text.Wrap
                        }
                    }
                }
            }
        }
    }

    Basic.Dialog {
        id: actionDialog
        anchors.centerIn: parent
        modal: true
        width: Math.min(450, root.width - 34)
        padding: 14
        property int editedIndex: -1
        property string appId: ""
        property string executable: ""
        property string appLabel: ""
        property string error: ""

        function edit(index, step) {
            editedIndex = index
            actionKind.currentIndex = step ? actionKind.indexOfValue(step.kind) : 0
            urlInput.text = step ? step.url : ""
            appId = step ? step.appId : ""
            executable = step ? step.executable : ""
            appLabel = step && step.kind === "launch_app" ? step.detail : ""
            error = ""
            open()
            actionKind.forceActiveFocus()
        }

        function submit() {
            error = workflowStudio.putStep(editedIndex, actionKind.currentValue, urlInput.text, appId, executable)
            if (!error) {
                if (editedIndex === -1)
                    actionSequence.revealLastAction()
                accept()
            }
        }

        background: Panel {}
        contentItem: ColumnLayout {
            spacing: 9
            Heading { text: actionDialog.editedIndex === -1 ? "Add action" : "Edit action" }
            Basic.ComboBox {
                id: actionKind
                objectName: "actionKind"
                Layout.fillWidth: true
                Accessible.name: "Action type"
                implicitHeight: 34
                model: workflowStudio.catalog
                textRole: "label"
                valueRole: "kind"
                font.family: theme.family
                font.pixelSize: 13
                palette.text: theme.text
                palette.buttonText: theme.text
                palette.window: theme.button
                palette.highlight: theme.violetSurface
                palette.highlightedText: theme.text
                background: Rectangle {
                    radius: 6
                    color: theme.background
                    border.color: actionKind.visualFocus ? theme.accent : theme.border
                }
            }
            InputField {
                id: urlInput
                objectName: "actionUrl"
                visible: actionKind.currentValue === "open_chrome_url"
                Accessible.name: "Chrome URL"
                placeholderText: "https://www.example.com"
                onAccepted: actionDialog.submit()
            }
            RowLayout {
                Layout.fillWidth: true
                visible: actionKind.currentValue === "launch_app"
                Copy {
                    Layout.fillWidth: true
                    text: actionDialog.appLabel || "Select an installed app or an EXE file."
                    elide: Text.ElideMiddle
                    color: theme.muted
                }
                UtilityButton {
                    objectName: "chooseApp"
                    text: "Choose target"
                    onClicked: workflowStudio.chooseApp(actionDialog.appId, actionDialog.executable)
                }
            }
            Copy {
                Layout.fillWidth: true
                text: actionDialog.error
                visible: text.length > 0
                wrapMode: Text.Wrap
                color: theme.red
            }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                UtilityButton { text: "Cancel"; onClicked: actionDialog.reject() }
                UtilityButton {
                    objectName: "applyAction"
                    text: actionDialog.editedIndex === -1 ? "Add to workflow" : "Apply changes"
                    emphasis: "primary"
                    onClicked: actionDialog.submit()
                }
            }
        }
        Connections {
            target: workflowStudio
            function onAppTargetChosen(appId, executable, label) {
                actionDialog.appId = appId
                actionDialog.executable = executable
                actionDialog.appLabel = label
                actionDialog.error = ""
            }
        }
    }

    Basic.Dialog {
        id: discardDialog
        modal: true
        anchors.centerIn: parent
        width: Math.min(375, root.width - 34)
        padding: 14
        property int nextKey: 0
        background: Panel {}
        contentItem: ColumnLayout {
            spacing: 9
            Heading { text: "Discard unsaved changes?" }
            Copy {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: "Save this workflow before switching if you want to keep these changes."
                color: theme.muted
            }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                UtilityButton { text: "Keep editing"; onClicked: discardDialog.reject() }
                UtilityButton {
                    objectName: "discardDraft"
                    text: "Discard changes"
                    emphasis: "stop"
                    onClicked: {
                        workflowStudio.selectWorkflow(discardDialog.nextKey)
                        discardDialog.accept()
                    }
                }
            }
        }
    }
}
