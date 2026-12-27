import QtQuick
import QtQuick.Layouts
import "Style.js" as S

ColumnLayout {
    id: root
    required property var coach
    required property var settings
    required property string reference
    required property var choices
    readonly property var attempts: coach.trace.recent || []
    readonly property int frameMs: settings.quick_notes ? 16 : 32
    readonly property real pause: Math.ceil(Math.ceil(settings.pause_ms / frameMs) * frameMs / 10) / 100
    readonly property int matches: attempts.filter(p => p === reference).length
    signal selectPattern(string pattern)
    spacing: 10
    Layout.fillWidth: true
    RowLayout {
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
        Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13
        text: "Up to five detected attempts, newest first. Leave " + root.pause.toFixed(2) +
              " s or more between tries. Unheard notes don’t count."
        color: S.sub
    }
    ColumnLayout {
        visible: !!root.attempts.length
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
}
