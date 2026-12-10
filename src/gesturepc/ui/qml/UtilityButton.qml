import QtQuick
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts

Basic.Button {
    id: button
    property string glyph: ""
    property string emphasis: "default"
    property bool selected: false
    leftPadding: 10
    rightPadding: 10
    topPadding: 6
    bottomPadding: 6
    implicitHeight: 34
    hoverEnabled: true
    font.family: colors.family
    font.pixelSize: 12
    font.weight: Font.DemiBold

    MonitorTheme { id: colors }

    readonly property color ink: !enabled ? colors.muted : emphasis === "primary" ? "#17132C"
                                    : emphasis === "stop" ? "#FFB4BA" : colors.text
    background: Rectangle {
        radius: 6
        color: !button.enabled ? "#22242A" : button.emphasis === "primary" ? (button.hovered ? "#A392FF" : colors.accent)
               : button.emphasis === "stop" ? (button.hovered ? "#412830" : "#2B2028")
               : button.selected ? colors.violetSurface : button.hovered ? colors.hover : colors.button
        border.width: 1
        border.color: button.visualFocus ? colors.lightAccent : button.emphasis === "stop" ? "#663741"
                      : button.selected ? "#493C6C" : button.emphasis === "primary" && button.enabled ? "#A99DFF" : "#333641"
    }
    contentItem: RowLayout {
        spacing: 6
        UtilityIcon {
            visible: button.glyph.length > 0
            glyph: button.glyph
            ink: button.ink
            implicitWidth: 14
            implicitHeight: 14
        }
        Text {
            text: button.text
            font: button.font
            color: button.ink
            verticalAlignment: Text.AlignVCenter
        }
    }
}
