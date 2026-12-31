import QtQuick
import QtQuick.Layouts
import "Style.js" as S

// A fresh spectrum from the microphone, independent of playback and arming.
RowLayout {
    id: root
    required property var shell
    readonly property var sound: desk.workspace.sound
    readonly property var live: shell.live
    readonly property var last: desk.whistles.latest
    readonly property bool active: shell.micOn && !shell.audio.blocked
    readonly property var bands: active ? sound.bands || [] : []
    readonly property bool tonal: active && !!sound.peak
    readonly property bool voice: active && (live.listening || live.armed)
    readonly property color ink: voice ? S.amber : S.accent
    objectName: "inputSpectrum"
    spacing: 14

    Glyph {
        Layout.leftMargin: 16
        name: root.active ? "voice" : "muted"; width: 19
        color: root.active ? root.ink : S.dim
    }
    ColumnLayout {
        Layout.preferredWidth: Math.min(242, root.width * 0.33)
        spacing: 4
        Copy {
            objectName: "inputActivity"
            Layout.fillWidth: true; strong: true; size: 13
            color: root.active ? root.ink : S.sub
            text: !root.active ? root.shell.micLabel :
                root.live.listening ? "Listening…" : root.live.armed ? root.shell.armHint :
                root.live.tune.title || root.shell.micLabel
        }
        Copy {
            Layout.fillWidth: true; size: 12; color: S.dim
            text: !root.shell.micOn ? "Microphone input" : !root.active ? "Playback in progress" :
                root.live.listening ? "Pause to finish" : root.live.armed ? "Waiting for speech" : root.live.tune.detail ||
                (root.last.pattern ? "Last heard   ·   " + S.whistleLabel(root.last.pattern) :
                root.shell.whistlesOnly ? "Whistle a pattern" : root.shell.hasKey("arm") ?
                    root.shell.shortKey("arm") + " to speak" : "Arm to speak")
        }
    }
    Row {
        id: graph
        Layout.fillWidth: true; Layout.fillHeight: true
        Layout.topMargin: 13; Layout.bottomMargin: 13
        spacing: 3
        Accessible.name: "Microphone spectrum, low to high frequencies"
        Repeater {
            id: bars
            model: root.bands.length || 36
            Rectangle {
                required property int index
                readonly property real level: root.bands[index] || 0
                width: Math.max(1, (graph.width + graph.spacing) / bars.count - graph.spacing)
                height: Math.max(3, level * graph.height)
                y: (graph.height - height) / 2; radius: Math.min(width, height) / 2
                color: level > 0 ? root.ink : S.line
                opacity: level > 0 ? 0.48 + 0.52 * level : 1
                Behavior on height { enabled: root.active; NumberAnimation { duration: 64 } }
            }
        }
    }
    Copy {
        objectName: "peakFrequency"
        Layout.preferredWidth: 72; Layout.rightMargin: 16
        horizontalAlignment: Text.AlignRight
        text: root.tonal ? root.sound.peak + " Hz" : "— Hz"
        size: 13; strong: true; color: root.tonal ? root.ink : S.dim
        Accessible.name: "Dominant frequency " + text
    }
}
