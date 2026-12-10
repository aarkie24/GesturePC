import QtQuick
import QtQuick.Layouts

Rectangle {
    id: graph
    objectName: "scoreGraph"
    property var samples: []
    readonly property var latest: samples.length ? samples[samples.length - 1].score : null
    readonly property bool hasScore: samples.some(sample => typeof sample.score === "number")
    readonly property real windowSeconds: 10

    radius: 9
    color: theme.surface
    border.color: theme.border
    MonitorTheme { id: theme }

    component Label: Text {
        color: theme.muted
        textFormat: Text.PlainText
        font.family: theme.family
        font.pixelSize: 11
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 8

        RowLayout {
            Layout.fillWidth: true
            Label {
                Layout.fillWidth: true
                text: "Top similarity"
                color: theme.text
                font.pixelSize: 14
                font.weight: Font.DemiBold
            }
            Label {
                text: typeof graph.latest === "number" ? Math.round(graph.latest * 100) + "%" : "—"
                font.weight: Font.DemiBold
                color: theme.lightAccent
                font.pixelSize: 14
            }
        }
        Label {
            Layout.fillWidth: true
            text: "Highest candidate score over the last 10 seconds, including rejected poses."
            wrapMode: Text.Wrap
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 8

            Item {
                Layout.preferredWidth: 35
                Layout.fillHeight: true
                Label { anchors.top: parent.top; anchors.right: parent.right; text: "100%" }
                Label { anchors.verticalCenter: parent.verticalCenter; anchors.right: parent.right; text: "50%" }
                Label { anchors.bottom: parent.bottom; anchors.right: parent.right; text: "0%" }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: 5
                color: theme.background
                border.color: theme.border
                Accessible.role: Accessible.Chart
                Accessible.name: "Top gesture similarity over the last 10 seconds"
                Accessible.description: typeof graph.latest === "number" ? "Most recent score " + Math.round(graph.latest * 100) + "%" : "No current score"

                Canvas {
                    id: plot
                    anchors.fill: parent
                    anchors.margins: 6
                    antialiasing: true
                    readonly property var samples: graph.samples
                    onSamplesChanged: requestPaint()
                    onWidthChanged: requestPaint()
                    onHeightChanged: requestPaint()

                    onPaint: {
                        const ctx = getContext("2d")
                        ctx.reset()
                        ctx.strokeStyle = theme.border
                        ctx.lineWidth = 1
                        ctx.beginPath()
                        ctx.moveTo(width / 2, 0)
                        ctx.lineTo(width / 2, height)
                        ctx.moveTo(0, height / 2)
                        ctx.lineTo(width, height / 2)
                        ctx.stroke()

                        ctx.strokeStyle = theme.lightAccent
                        ctx.lineWidth = 1.8
                        ctx.lineJoin = "round"
                        ctx.beginPath()
                        let previous = null
                        const dots = []
                        for (const sample of samples) {
                            if (typeof sample.score !== "number") {
                                previous = null
                                continue
                            }
                            const x = (1 - sample.age / graph.windowSeconds) * (width - 4) + 2
                            const y = (1 - Math.max(0, Math.min(1, sample.score))) * (height - 4) + 2
                            if (previous !== null && previous.age - sample.age <= 0.35)
                                ctx.lineTo(x, y)
                            else {
                                ctx.moveTo(x, y)
                                dots.push([x, y])
                            }
                            previous = sample
                        }
                        ctx.stroke()
                        ctx.fillStyle = theme.lightAccent
                        for (const dot of dots) {
                            ctx.beginPath()
                            ctx.arc(dot[0], dot[1], 1.4, 0, Math.PI * 2)
                            ctx.fill()
                        }
                    }
                }

                Label {
                    anchors.centerIn: parent
                    width: parent.width - 20
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap
                    text: "Waiting for a scored pose"
                    visible: !graph.hasScore
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 43
            Label { Layout.fillWidth: true; text: "−10 s" }
            Label { Layout.fillWidth: true; text: "−5 s"; horizontalAlignment: Text.AlignHCenter }
            Label { Layout.fillWidth: true; text: "Now"; horizontalAlignment: Text.AlignRight }
        }
    }
}
