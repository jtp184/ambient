import QtQuick
import QtQuick.Layouts
import "Style.js" as S

ColumnLayout {
    id: root
    required property var prefs
    Layout.fillWidth: true
    spacing: 16
    Repeater {
        model: [
            ["gaze", "Gaze tracking", "MediaPipe Face Landmarker · required for the camera", "3.8 MB", "eye"],
            ["hands", "Hand gestures", "MediaPipe · built-in and custom poses", "8.4 MB", "hand"],
            ["voice", "English voice commands", "Silero and Moonshine Base · speech recognition", "289 MB", "voice"],
            ["speech", "Neural speech", "Piper LibriTTS-R · spoken instructions and replies", "23 MB", "speaker"]
        ]
        OptionRow {
            required property var modelData
            readonly property string group: modelData[0]
            readonly property string status: root.prefs.models[group]
            readonly property bool needsReview: S.needsReview(status)
            readonly property var problems: root.prefs.modelProblems[group] || {}
            readonly property bool fetching: group === root.prefs.download
            title: modelData[1]
            glyph: modelData[4]
            detail: {
                if (fetching) return root.prefs.progress
                if (!needsReview) return modelData[2]
                const files = Object.keys(problems).filter(k => problems[k] === status)
                const hint = status === "unreadable" ? "Check access, then refresh." :
                    "Move changed files out of the model folder, then refresh."
                return S.label(status) + " · " + files.join(", ") + "\n" + hint
            }
            RowLayout {
                visible: status === "ready"
                Glyph { name: "check"; color: S.accent; width: 16 }
                Copy { text: "Ready"; color: S.accent; size: 13; strong: true }
            }
            ActionButton {
                objectName: "model-" + group
                visible: status !== "ready"
                enabled: !root.prefs.download || fetching
                text: fetching ? "Cancel" : needsReview ? "Refresh" : "Get " + modelData[3]
                glyph: fetching ? "close" : needsReview ? "refresh" : "download"
                small: true
                onClicked: desk.action(fetching ? "cancel-download" : needsReview ? "refresh" : "get-" + group)
            }
        }
    }
}
