import QtQuick
import QtQuick.Layouts
import "Style.js" as S

Section {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var results: prefs.accuracy
    property string selected: ""
    readonly property int index: {
        const chosen = results.findIndex(r => r.name === selected)
        if (chosen >= 0) return chosen
        const pointer = results.findIndex(r => r.grade === "Pointer")
        if (pointer >= 0) return pointer
        return Math.max(0, results.findIndex(r => r.grade === "Window"))
    }
    readonly property var screen: results[index]
    readonly property var rounds: screen ? prefs.rounds[screen.name] || [] : []
    property bool previous: false
    readonly property var round: rounds[previous ? 1 : 0] || rounds[0]
    readonly property bool point: !!screen && screen.grade !== "Preview" && !prefs.disabled.includes("point")
    readonly property bool direct: !!screen && screen.grade === "Pointer"
    heading: "Practice pointing"
    description: !screen ? "" : !point ? prefs.disabled.includes("point") ? "Pointing is disabled in this profile." :
                 "This display needs a better calibration before you can practice." :
                 round ? "" :
                 (direct ? "Try six targets with and without the lens." : "Try six targets with the lens.") +
                 " Look at the square and press the indicated key when the ring closes."

    RowLayout {
        Layout.fillWidth: true
        spacing: 12
        Picker {
            objectName: "practiceDisplay"
            visible: root.results.length > 1
            implicitWidth: 155
            model: root.results.map(r => r.name)
            currentIndex: root.screen ? model.indexOf(root.screen.name) : -1
            Accessible.name: "Practice display"
            onActivated: i => {
                root.previous = false
                root.selected = root.results[i].name
            }
        }
        Copy {
            Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13; color: S.sub
            text: !root.shell.camera ? "Start the camera to practice." :
                  root.point ? "G to point   ·   Z to zoom   ·   Esc to exit" : ""
        }
        ActionButton {
            objectName: "practice"
            text: root.round ? "Practice again" : "Start practice"; glyph: "target"
            enabled: root.shell.camera && root.prefs.layoutOK && root.point
            onClicked: {
                root.previous = false
                desk.startPractice(root.screen.name)
            }
        }
    }
    ColumnLayout {
        visible: !!root.round
        Layout.fillWidth: true
        spacing: 11
        Rectangle { Layout.fillWidth: true; color: S.line; height: 1 }
        RowLayout {
            Layout.fillWidth: true
            Copy {
                Layout.fillWidth: true; strong: true
                text: root.previous && root.rounds.length > 1 ? "Previous round" : "Latest round"
            }
            ActionButton {
                objectName: "comparePractice"
                visible: root.rounds.length > 1; small: true; quiet: true; tint: S.accent
                text: root.previous ? "Show latest" : "Show previous"
                onClicked: root.previous = !root.previous
            }
            ActionButton {
                objectName: "copyPractice"
                text: root.rounds.length > 1 ? "Copy both" : "Copy results"
                help: "Copy numeric summaries to the clipboard"
                small: true; glyph: "copy"
                onClicked: desk.copyPractice(root.screen.name)
            }
        }

        ScoreRow {
            header: true
            cells: ["Method", "Hits", "24 px", "44 px", "Pairs", "Error", "Time"]
            hints: ({
                "24 px": "Hits on the smaller squares.",
                "44 px": "Hits on the larger squares.",
                "Pairs": "Pairs where you hit both neighboring squares.",
                "Error": "Typical distance from the center of the target.",
                "Time": "Typical time to place a point."
            })
        }
        Repeater {
            model: root.round ? root.round.rows : []
            ColumnLayout {
                required property var modelData
                readonly property var dataRow: modelData
                Layout.fillWidth: true; spacing: 8
                function hits(row) { return row.hit + "/" + row.total }
                Rectangle { Layout.fillWidth: true; height: 1; color: S.divider }
                ScoreRow {
                    emphasis: 1
                    cells: [dataRow.method, hits(dataRow), hits(dataRow.sizes[0]), hits(dataRow.sizes[1]),
                            dataRow.pair_hits + "/" + dataRow.pairs,
                            dataRow.placed ? dataRow.error + " px" : "—",
                            dataRow.placed ? (dataRow.ms / 1000).toFixed(1) + " s" : "—"]
                }
                Copy {
                    objectName: "outcomes-" + dataRow.method
                    visible: !!text
                    Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub; size: 13
                    text: [["Misses", dataRow.miss], ["Neighbors", dataRow.neighbor],
                           ["Wrong display", dataRow.other], ["Withheld", dataRow.withheld],
                           ["Skipped", dataRow.skip], ["Out of view", dataRow.lost], ["Timed out", dataRow.timeout]]
                          .filter(entry => entry[1] > 0).map(entry => entry.join(" ")).join("    ·    ")
                }
            }
        }
    }
}
