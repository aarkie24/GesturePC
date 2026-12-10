import QtQuick

Canvas {
    id: icon
    property string glyph: "monitor"
    property color ink: "#A4A8B5"
    implicitWidth: 16
    implicitHeight: 16
    onGlyphChanged: requestPaint()
    onInkChanged: requestPaint()
    onPaint: {
        const ctx = getContext("2d")
        ctx.reset()
        ctx.scale(width / 20, height / 20)
        ctx.strokeStyle = ink
        ctx.lineWidth = 1.45
        ctx.lineJoin = "round"
        ctx.lineCap = "round"
        function poly(points) {
            ctx.beginPath()
            ctx.moveTo(points[0][0], points[0][1])
            for (let i = 1; i < points.length; ++i) ctx.lineTo(points[i][0], points[i][1])
            ctx.stroke()
        }
        function circle(x, y, radius) {
            ctx.beginPath()
            ctx.arc(x, y, radius, 0, Math.PI * 2)
            ctx.stroke()
        }
        switch (glyph) {
        case "monitor":
            ctx.strokeRect(2.5, 3.2, 15, 10)
            poly([[10,13.5],[10,17],[6,17]])
            poly([[10,17],[14,17]])
            break
        case "hand":
            poly([[7,17],[4,12],[4,10],[6,10],[8,12],[8,5],[9,4],[10,5],[10,9],
                  [10,3],[11,2],[12,3],[12,9],[12,4],[13,3],[14,4],[14,10],[14,6],[15,5],[16,6],[16,12],[14,17],[7,17]])
            break
        case "workflow":
            ctx.strokeRect(2.5, 3, 6, 5)
            ctx.strokeRect(11.5, 12, 6, 5)
            poly([[5.5,8],[5.5,14.5],[11.5,14.5]])
            break
        case "plug":
            poly([[7,3],[7,7],[13,7],[13,3]])
            poly([[5,7],[15,7]])
            poly([[6,7],[6,11],[8,14],[12,14],[14,11],[14,7]])
            poly([[10,14],[10,18]])
            break
        case "scan":
            poly([[3,7],[3,3],[7,3]])
            poly([[13,3],[17,3],[17,7]])
            poly([[17,13],[17,17],[13,17]])
            poly([[7,17],[3,17],[3,13]])
            break
        case "settings":
            ctx.beginPath()
            for (let i = 0; i < 32; ++i) {
                const theta = i * Math.PI / 16
                const radius = i % 4 === 1 || i % 4 === 2 ? 8 : 6.5
                const x = 10 + radius * Math.cos(theta)
                const y = 10 + radius * Math.sin(theta)
                if (i === 0) ctx.moveTo(x, y)
                else ctx.lineTo(x, y)
            }
            ctx.closePath(); ctx.stroke()
            circle(10, 10, 2.8)
            break
        case "camera":
        case "cameraOff":
            ctx.strokeRect(2.5, 5.5, 10, 9)
            poly([[12.5,9],[17.5,6.5],[17.5,13.5],[12.5,11]])
            if (glyph === "cameraOff") poly([[2.5,2.5],[17.5,17.5]])
            break
        case "power":
            ctx.beginPath()
            ctx.arc(10, 10, 7, -0.95, Math.PI + 0.95)
            ctx.stroke()
            poly([[10,2],[10,10]])
            break
        case "window":
            ctx.strokeRect(2.5, 4, 15, 12)
            poly([[2.5,7.5],[17.5,7.5]])
            break
        case "plus":
            poly([[4,10],[16,10]])
            poly([[10,4],[10,16]])
            break
        case "play":
            poly([[6,3],[16,10],[6,17],[6,3]])
            break
        case "grip":
            for (let row = 0; row < 3; ++row) {
                circle(7, 5 + row * 5, 0.55)
                circle(13, 5 + row * 5, 0.55)
            }
            break
        case "up":
            poly([[4,12],[10,6],[16,12]])
            break
        case "down":
            poly([[4,8],[10,14],[16,8]])
            break
        case "edit":
            poly([[4,13],[13,4],[16,7],[7,16],[3,17],[4,13]])
            break
        case "close":
            poly([[5,5],[15,15]])
            poly([[15,5],[5,15]])
            break
        case "globe":
            circle(10, 10, 7)
            ctx.beginPath()
            ctx.ellipse(10, 10, 3, 7, 0, 0, Math.PI * 2)
            ctx.stroke()
            poly([[3,10],[17,10]])
            break
        case "shield":
            poly([[10,2.5],[16,5],[16,10],[14,14.5],[10,17.5],[6,14.5],[4,10],[4,5],[10,2.5]])
            poly([[7,10],[9,12],[13,8]])
            break
        }
    }
}
