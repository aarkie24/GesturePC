import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as Basic

Rectangle {
    id: root
    width: 188
    height: 650
    color: colors.sidebar
    objectName: "desktopSidebar"

    MonitorTheme { id: colors }

    component SidebarButton: Basic.Button {
        id: navigation
        property string glyph
        property bool current: false
        Layout.fillWidth: true
        implicitHeight: 38
        leftPadding: 8
        rightPadding: 8
        font.family: colors.family
        font.pixelSize: 13
        font.weight: current ? Font.DemiBold : Font.Normal
        hoverEnabled: true
        background: Rectangle {
            radius: 7
            color: navigation.current ? colors.violetSurface : navigation.hovered ? colors.surface : "transparent"
            border.width: 1
            border.color: navigation.visualFocus ? colors.lightAccent : navigation.current ? "#3C315B" : "transparent"
        }
        contentItem: RowLayout {
            spacing: 9
            UtilityIcon { glyph: navigation.glyph; ink: navigation.current ? colors.lightAccent : colors.muted }
            Text {
                Layout.fillWidth: true
                text: navigation.text
                color: navigation.current ? colors.text : colors.muted
                font: navigation.font
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight
            }
        }
    }

    Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.right: parent.right; width: 1; color: colors.border }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 12
        anchors.rightMargin: 12
        anchors.topMargin: 20
        anchors.bottomMargin: 13
        spacing: 5

        RowLayout {
            Layout.leftMargin: 7
            Layout.bottomMargin: 21
            spacing: 10
            Rectangle {
                implicitWidth: 32
                implicitHeight: 32
                color: "#29213F"
                border.color: "#443760"
                radius: 8
                UtilityIcon { anchors.centerIn: parent; glyph: "hand"; ink: colors.lightAccent; width: 19; height: 19 }
            }
            Text { text: "GesturePC"; color: colors.text; font.family: colors.family; font.pixelSize: 17; font.weight: Font.DemiBold }
        }

        Repeater {
            model: sidebarState.pages
            delegate: SidebarButton {
                required property var modelData
                objectName: modelData.icon + "Navigation"
                text: modelData.name
                glyph: modelData.icon
                current: sidebarState.currentIndex === modelData.index
                onClicked: sidebarState.navigate(modelData.index)
            }
        }

        Item { Layout.fillHeight: true }

        SidebarButton {
            objectName: "settingsButton"
            text: "Settings"
            glyph: "settings"
            onClicked: sidebarState.openSettings()
        }
        Rectangle { Layout.fillWidth: true; Layout.leftMargin: 8; Layout.rightMargin: 8; implicitHeight: 1; color: colors.border }
        RowLayout {
            Layout.leftMargin: 9
            Layout.topMargin: 7
            spacing: 7
            Rectangle { implicitWidth: 6; implicitHeight: 6; radius: 3; color: colors.green }
            Text { text: "Local processing"; color: colors.muted; font.family: colors.family; font.pixelSize: 12 }
        }
    }
}
