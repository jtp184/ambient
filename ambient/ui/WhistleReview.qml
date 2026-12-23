import QtQuick
import QtQuick.Layouts
import "Style.js" as S

Section {
    id: root
    required property var coach
    required property var settings
    required property bool testing
    required property string reference
    required property var choices
    required property bool findRange
    readonly property var attempts: coach.trace.recent || []
    readonly property var pitches: coach.trace.held || []
    readonly property var band: coach.trace.suggested || []
    readonly property bool applied: band.length === 2 && settings.low_hz === band[0] && settings.high_hz === band[1]
    readonly property int frameMs: settings.quick_notes ? 16 : 32
    readonly property real pause: Math.ceil(Math.ceil(settings.pause_ms / frameMs) * frameMs / 10) / 100
    readonly property int matches: attempts.filter(p => p === reference).length
    signal selectPattern(string pattern)
    signal chooseRange(bool enabled)
    gap: 11
    Tabs {
        names: ["Check repeats", "Find my range"]
        index: root.findRange ? 1 : 0
        onChoose: i => root.chooseRange(i === 1)
    }
    RowLayout {
        visible: !root.findRange
        Layout.fillWidth: true; spacing: 18
        Picker {
            objectName: "testReference"
            Accessible.name: "Compare detected attempts with this pattern"
            model: root.choices.map(S.tune)
            currentIndex: root.choices.indexOf(root.reference)
            onActivated: i => root.selectPattern(root.choices[i])
        }
        TuneLine {
            Layout.preferredWidth: 91
            pattern: root.reference === "rise" ? "up" : root.reference === "fall" ? "down" :
                     root.reference === "arch" ? "up-down" : root.reference === "dip" ? "down-up" : root.reference
        }
        Copy {
            objectName: "repeatResult"
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignRight
            wrapMode: Text.Wrap; strong: true
            text: root.attempts.length ? root.matches + " of " + root.attempts.length + " matched" : "Try it a few times"
            color: root.matches && root.matches === root.attempts.length ? S.accent : S.text
        }
    }
    Copy {
        visible: !root.findRange
        Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13
        text: "Up to five detected attempts, newest first. Leave " + root.pause.toFixed(2) +
              " s or more between tries. Unheard notes don’t count."
        color: S.sub
    }
    ColumnLayout {
        visible: !root.findRange && !!root.attempts.length
        Layout.fillWidth: true; spacing: 6
        Repeater {
            model: root.attempts
            RowLayout {
                required property string modelData
                readonly property bool correct: modelData === root.reference
                Layout.fillWidth: true; spacing: 9
                Glyph { name: correct ? "check" : "close"; color: correct ? S.accent : S.amber; width: 15 }
                Copy { Layout.fillWidth: true; wrapMode: Text.Wrap; text: S.tune(modelData) || "No clear pattern"; color: S.sub }
                Copy { size: 12; color: correct ? S.accent : S.amber; text: correct ? "Match" : "Miss" }
            }
        }
    }
    Copy {
        visible: root.findRange
        Layout.fillWidth: true; wrapMode: Text.Wrap; size: 14; color: S.sub
        text: (root.testing ? "" : "Start practice. ") +
            "Hold a comfortable low note for half a second. Pause for a second, then hold a high note. The last two steady tones set the suggestion."
    }
    OptionRow {
        visible: root.findRange
        title: root.pitches.length ? root.pitches.join(" Hz     ·     ") + " Hz" : "Waiting for two steady notes"
        detail: root.applied ? "Using this range" : root.band.length === 2 ?
            "Suggested with headroom    " + root.band[0] + " – " + root.band[1] + " Hz" :
            root.pitches.length === 2 ? "Try two notes farther apart." : "Measurable range    500 – 5000 Hz"
        ActionButton {
            objectName: "applyWhistleRange"
            visible: root.band.length === 2 && !root.applied
            text: root.testing ? "Stop & apply" : "Apply range"
            primary: true; small: true
            onClicked: root.coach.applyRange()
        }
    }
}
