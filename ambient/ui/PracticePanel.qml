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
                 (direct ? "Compare direct pointing with the lens on 12 targets." : "Try 6 targets with the lens. Direct pointing is unavailable on this display.") +
                 " Practice switches to Preview, turns off the mic and leaves your pointer in place."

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

        component Line: RowLayout {
            required property var cells
            property bool header: false
            Layout.fillWidth: true; spacing: 6
            Repeater {
                model: parent.cells
                Copy {
                    required property string modelData
                    required property int index
                    Layout.fillWidth: true
                    Layout.preferredWidth: index === 0 ? 115 : 88
                    size: parent.header ? 12 : 14
                    text: modelData
                    color: parent.header ? S.dim : index === 1 ? S.accent : S.text
                    strong: !parent.header && index < 2
                    horizontalAlignment: index === 0 ? Text.AlignLeft : Text.AlignHCenter
                }
            }
        }
        Line { header: true; cells: ["Method", "Hits", "24 px", "44 px", "Error", "Time"] }
        Repeater {
            model: root.round ? root.round.rows : []
            ColumnLayout {
                required property var modelData
                readonly property var dataRow: modelData
                Layout.fillWidth: true; spacing: 8
                function hits(row) { return row.hit + " / " + row.total }
                Rectangle { Layout.fillWidth: true; height: 1; color: S.divider }
                Line {
                    cells: [dataRow.method, hits(dataRow), hits(dataRow.sizes[0]), hits(dataRow.sizes[1]),
                            dataRow.placed ? dataRow.error + " px" : "—",
                            dataRow.placed ? (dataRow.ms / 1000).toFixed(1) + " s" : "—"]
                }
                Copy {
                    Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub; size: 13
                    text: "Misses " + dataRow.miss + "    ·    Neighbors " + dataRow.neighbor +
                          "    ·    Wrong display " + dataRow.other + "    ·    Withheld " + dataRow.withheld +
                          "    ·    Skipped " + dataRow.skip +
                          (dataRow.method === "Lens" ? "    ·    Out of view " + dataRow.lost + "    ·    Timed out " + dataRow.timeout : "")
                }
            }
        }
        Copy {
            Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.dim; size: 13; lineHeight: 1.2
            text: "Error and time are medians for points placed on this display, including misses. The last two rounds stay in memory for this setup."
        }
    }
}
