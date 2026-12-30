import QtQuick
import QtQuick.Layouts
import "Style.js" as S

Section {
    id: root
    required property var shell
    required property bool testing
    readonly property var coach: desk.whistles
    readonly property var trace: coach.trace
    readonly property var settings: shell.prefs.whistle
    readonly property var draft: coach.draft
    readonly property int stage: ["range", "timing", "patterns", "review"].indexOf(draft.stage || "range")
    readonly property int tones: (draft.pitches || []).length
    readonly property int beats: draft.count || 0
    readonly property var matches: draft.matched || []
    readonly property var shapes: draft.patterns || []
    readonly property string target: shapes[matches.length] || ""
    readonly property bool review: stage === 3
    readonly property bool small: shell.height < 650
    readonly property var gaps: draft.gaps || []
    readonly property string lastGap: !gaps.length ? "" :
        (gaps.length === 3 ? "Break" : "Note gap") + "   " + gaps[gaps.length-1] + " ms"
    readonly property bool ready: testing && shell.micOn
    readonly property string band: stage > 0 ? draft.band[0] + "–" + draft.band[1] + " Hz" : ""
    readonly property string title: [
        tones ? "Hold a higher note" : "Hold a comfortable low note",
        "Whistle two groups of three",
        "Match " + S.tune(target).toLowerCase(),
        "Your whistle settings"
    ][stage]
    readonly property string instruction: {
        if (review) return "All shapes matched. Save to " + S.label(shell.prefs.profile) + "?"
        if (stage === 0) return "Whistle one steady " + (tones ? "high" : "low") + " note for half a second, then pause for a second."
        if (stage === 1) return "Whistle three short notes at any pitch. Pause as you would between commands, then repeat. Taller bars are louder. Look for gaps between notes."
        const prompt = {
            rise: "Glide up smoothly", fall: "Glide down smoothly",
            arch: "Sweep up and back down", dip: "Sweep down and back up"
        }[target]
        return (prompt ? prompt + " in one breath for about half a second." :
            "Whistle three separate notes, " + (target === "up-down" ? "low, high, low." : "high, low, high.")) +
            " End with at least " + (draft.pause || 0) + " ms of silence."
    }
    gap: small ? 9 : 14
    inset: small ? 15 : 21
    edge: testing || review ? "#426f60" : S.divider

    RowLayout {
        Layout.fillWidth: true; spacing: 10
        Repeater {
            model: ["Range", "Pauses", "Patterns", "Review"]
            ColumnLayout {
                required property string modelData
                required property int index
                readonly property bool current: index === root.stage
                Layout.fillWidth: true; Layout.preferredWidth: 1
                spacing: 8
                RowLayout {
                    spacing: 7
                    Glyph { visible: index < root.stage; width: 15; name: "check"; color: S.accent }
                    Copy { visible: index >= root.stage; text: "0" + (index + 1); size: 12; color: current ? S.accent : S.dim }
                    Copy { text: modelData; strong: true; size: 13; color: current ? S.text : S.sub }
                }
                Rectangle {
                    Layout.fillWidth: true; height: 3; radius: 2
                    color: current ? S.accent : index < root.stage ? "#4d8575" : S.line
                }
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true; spacing: 14
        Copy { objectName: "whistleStep"; Layout.fillWidth: true; wrapMode: Text.Wrap; size: 19; strong: true; text: root.title }
        ActionButton {
            objectName: "startWhistleGuide"
            visible: !root.review
            glyph: root.testing ? "stop" : "mic"
            text: root.testing ? "Stop" : root.draft.stage ? "Continue" : "Start calibration"
            small: root.small; primary: !root.testing; danger: root.testing
            enabled: !root.shell.prefs.review && !root.shell.audio.blocked
            onClicked: if (root.testing) root.coach.finish(); else root.coach.calibrate()
        }
    }
    Copy {
        Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub; lineHeight: 1.2
        text: root.instruction
    }
    RowLayout {
        visible: root.stage === 0
        Layout.fillWidth: true; spacing: 12
        Repeater {
            model: ["low", "high"]
            Rectangle {
                id: note
                required property string modelData
                required property int index
                readonly property bool current: root.tones === index
                readonly property bool done: root.tones > index
                Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: root.small ? 44 : 64
                radius: 9; color: done ? S.wash : S.rail
                border.color: current ? S.accent : S.divider
                RowLayout {
                    anchors.fill: parent; anchors.margins: 12; spacing: 12
                    Glyph { visible: note.done; name: "check"; width: 16; color: S.accent }
                    Copy {
                        text: note.done ? root.draft.pitches[note.index] + " Hz" : S.label(note.modelData) + " note"
                        strong: note.current; color: note.done ? S.accent : note.current ? S.text : S.dim
                    }
                    WhistleCue {
                        Layout.fillWidth: true; Layout.preferredHeight: root.small ? 20 : 32
                        pattern: note.modelData; tint: note.current || note.done ? S.accent : S.dim
                    }
                }
            }
        }
    }
    RowLayout {
        visible: root.stage === 1
        Layout.fillWidth: true; spacing: 9
        Repeater {
            model: 7
            Item {
                id: beat
                required property int index
                readonly property int slot: index > 3 ? index - 1 : index
                readonly property bool done: root.beats > slot
                readonly property real level: done ? (root.draft.volumes || [])[slot] || 0 :
                    root.beats === slot ? root.draft.currentLevel || 0 : 0
                Layout.fillWidth: index !== 3; Layout.preferredWidth: index === 3 ? 62 : 1
                implicitHeight: 30
                Rectangle {
                    visible: beat.index !== 3
                    objectName: "whistleBeat" + beat.index
                    anchors.centerIn: parent; width: parent.width
                    height: 6 + 22 * beat.level; radius: 4
                    color: beat.done ? S.accent : beat.level ? S.amber : S.line
                }
                Copy {
                    anchors.centerIn: parent; visible: beat.index === 3
                    text: "Pause"; color: root.beats === 3 ? S.accent : S.dim; size: 13
                }
            }
        }
    }
    RowLayout {
        visible: root.stage === 1
        Layout.fillWidth: true
        Copy { text: root.band; color: S.sub; size: 13 }
        Item { Layout.fillWidth: true }
        Copy { text: root.lastGap; color: S.accent; size: 13 }
    }
    RowLayout {
        visible: root.stage >= 2
        Layout.fillWidth: true; spacing: 10
        Repeater {
            model: root.shapes
            Rectangle {
                required property string modelData
                readonly property bool matched: root.matches.includes(modelData)
                readonly property bool current: root.target === modelData
                Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: 48
                radius: 8; color: matched ? S.wash : S.rail
                border.color: current ? S.accent : "transparent"
                RowLayout {
                    anchors.centerIn: parent; spacing: 8
                    Glyph { visible: matched; name: "check"; width: 16; color: S.accent }
                    WhistleCue {
                        visible: !matched; Layout.preferredWidth: 52; Layout.preferredHeight: 26
                        pattern: modelData; tint: current ? S.accent : S.dim
                    }
                    Copy { text: S.tune(modelData); size: 13; strong: current; color: matched ? S.accent : current ? S.text : S.sub }
                }
            }
        }
    }
    WhistlePlot {
        objectName: "guidePitch"
        visible: !root.review && root.testing
        Layout.fillWidth: true
        Layout.preferredHeight: root.small ? 88 : 124
        result: root.trace
    }
    Copy {
        objectName: "whistleGuideFeedback"
        visible: !root.review
        Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13
        color: root.testing ? root.draft.retry ? S.amber : S.accent : S.sub
        text: root.testing ? !root.ready ? "Starting the microphone…" :
              (root.draft.feedback || "Listening for a clear note…") + (root.trace.hz && !root.trace.finished ? "    ·    " + root.trace.hz + " Hz" : "") :
              (root.shell.activeCapture ? "This stops the camera, voice and Control. " : "") +
              (root.draft.stage ? "Listening stopped. Continue from this step." :
              "Mic only  ·  " + root.settings.seconds + " seconds  ·  Esc to stop")
    }
    RowLayout {
        visible: root.review
        Layout.fillWidth: true; spacing: 12
        Repeater {
            model: [["Pitch range", root.band, root.settings.low_hz + "–" + root.settings.high_hz + " Hz"],
                    ["Final pause", (root.draft.pause || 0) + " ms", root.settings.pause_ms + " ms"]]
            ColumnLayout {
                required property var modelData
                Layout.fillWidth: true; Layout.preferredWidth: 1
                Copy { text: modelData[0]; size: 13; color: S.sub }
                Copy { text: modelData[1]; size: 20; strong: true; color: S.accent }
                Copy { text: "Current   " + modelData[2]; size: 13; color: S.dim }
            }
        }
    }
    RowLayout {
        visible: !root.testing && !!root.draft.stage
        Layout.fillWidth: true
        ActionButton { objectName: "restartWhistleGuide"; text: root.review ? "Discard" : "Start over"; small: true; quiet: true; onClicked: root.coach.clear() }
        ActionButton {
            visible: root.stage >= 2; objectName: "redoWhistlePauses"
            text: "Redo pauses"; small: true; quiet: true
            onClicked: root.coach.redoPauses()
        }
        Item { Layout.fillWidth: true }
        ActionButton {
            objectName: "saveWhistleGuide"; visible: root.review
            text: "Save calibration"; glyph: "check"; primary: true; small: root.small
            onClicked: root.coach.applyCalibration()
        }
    }
}
