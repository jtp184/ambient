import QtQuick
import QtQuick.Layouts
import "Style.js" as S

// Only offer action buttons in Control or an explicit calibration rehearsal.
// A shortcut can still need a cancel button or feedback in ordinary Preview.
ColumnLayout {
    id: root
    required property var shell
    property bool practice: false
    readonly property var prefs: shell.prefs
    readonly property var live: shell.live
    readonly property bool available: prefs.canRequest && (practice ? prefs.rehearsing : prefs.control)
    readonly property bool canPoint: prefs.accuracy.some(a => a.grade === "Pointer")
    readonly property bool canSpeak: shell.hotkeyVoice && shell.voiceReady && !shell.whistlesOnly
    readonly property bool requesting: shell.requesting
    readonly property string title: live.confirm ? live.prompt :
        live.aim ? shell.aimLabel + "   ·   " + live.aimSeconds + "s" :
        shell.startingOnce ? "Starting microphone…" : live.listening ? "Listening…" :
        live.armed ? shell.armHint : ""
    readonly property string detail: live.confirm ? shell.confirmGuide :
        live.aim ? "Look at the target and press Enter. Esc cancels." :
        requesting ? (prefs.oneCommand ? "The mic will turn off after this command. " : "") +
            "Look at the target as you start speaking." :
        shell.msg.text ? shell.feedback : practice ? "Choose an action or use a shortcut." : ""

    Layout.fillWidth: true
    spacing: 12
    RowLayout {
        visible: root.practice || root.requesting || !!root.shell.msg.text
        Layout.minimumHeight: root.practice ? 46 : 0
        Layout.fillWidth: true; spacing: 12
        ColumnLayout {
            Layout.fillWidth: true; spacing: 5
            Copy {
                objectName: root.practice ? "practicePrompt" : "actionPrompt"
                visible: !!root.title
                Layout.fillWidth: true; wrapMode: Text.Wrap; elide: Text.ElideNone
                text: root.title; size: 16; strong: true
                color: root.live.confirm ? S.amber : S.text
            }
            Copy {
                objectName: root.practice ? "practiceFeedback" : "actionFeedback"
                Layout.fillWidth: true; wrapMode: Text.Wrap; elide: Text.ElideNone
                text: root.detail
                color: root.requesting || !root.shell.msg.text ? S.sub : root.shell.msg.kind === "error" ? S.red :
                    root.shell.msg.kind === "cancel" ? S.amber : S.accent
            }
        }
        ActionButton {
            objectName: root.practice ? "practiceConfirm" : "workspaceConfirm"
            visible: root.live.confirm
            text: "Confirm  " + root.live.remaining.toFixed(1) + "s"
            small: true; primary: true
            onClicked: desk.action("confirm")
        }
        ActionButton {
            objectName: root.practice ? "practiceCancel" : "workspaceCancel"
            visible: root.requesting
            text: "Cancel"; small: true
            onClicked: desk.action("cancel")
        }
    }

    RowLayout {
        visible: root.available
        Layout.fillWidth: true
        spacing: 8
        component AimButton: ActionButton {
            required property string verb
            objectName: (root.practice ? "practice-" : "quick") + verb; guided: root.shell.tourTarget === objectName
            Layout.fillWidth: true
            glyph: verb
            selected: root.live.aim === verb
            enabled: root.available && !root.prefs.disabled.includes(verb) &&
                     (!root.requesting || !!root.live.aim)
            help: "Aim and press Enter, or use " + root.shell.shortKey(verb)
            onClicked: desk.action(selected ? "cancel" : "aim-" + verb)
        }
        AimButton { verb: "point"; text: "Point"; visible: root.canPoint }
        AimButton { verb: "lens"; text: root.width < 670 ? "Lens" : "Precision lens" }
        AimButton { verb: "focus"; text: root.width < 670 ? "Focus" : "Focus window" }
        ActionButton {
            objectName: root.practice ? "practice-arm" : "quickarm"
            Layout.fillWidth: true
            visible: root.canSpeak
            enabled: root.available && !root.requesting && root.prefs.mic !== "starting"
            text: root.shell.voice ? "Speak once" : "One command"
            glyph: "voice"
            help: root.shell.voice ? root.shell.shortKey("arm") : "Turn on the microphone for one command"
            onClicked: desk.action(root.shell.voice ? "arm" : "speak-once")
        }
    }
}
