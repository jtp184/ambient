import QtQuick
import QtQuick.Layouts
import "Style.js" as S

PageScroll {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var result: prefs.voiceTest
    property string selected: ""
    readonly property bool testing: prefs.micMode === "voice-test"
    readonly property var examples: prefs.phrases.filter(p => p.enabled && p.action !== "type" && p.action !== "close")
    onVisibleChanged: if (!visible) desk.clearVoiceTest()
    Section {
        description: root.shell.voiceReady ? "Choose Test phrase, wait for “Speak now” and say the phrase once. No desktop action runs." :
            "Get the English model to test recognition."
        OptionRow {
            glyph: "mic"
            title: root.prefs.micName || (root.prefs.options.microphone === "default" ? "System microphone" : root.prefs.options.microphone)
            ActionButton { text: "Change input"; small: true; enabled: !root.testing; onClicked: root.shell.settings(0, "devices") }
        }
        PhraseScope { prefs: root.prefs; testing: root.testing; prefix: "test" }
        RowLayout {
            Layout.fillWidth: true
            Picker {
                id: sample; objectName: "voiceExample"
                Accessible.name: "Example phrase"
                Layout.fillWidth: true; enabled: !root.testing
                model: root.examples.map(p => p.phrase)
                currentIndex: Math.max(0, model.indexOf(root.selected))
                onActivated: i => { root.selected = model[i]; desk.clearVoiceTest() }
            }
            ActionButton {
                objectName: "voiceTest"
                primary: !root.testing; danger: root.testing; enabled: !root.prefs.review
                text: root.testing ? "Stop test" : root.shell.voiceReady ? "Test phrase" : "Get voice model"
                onClicked: {
                    if (root.testing) desk.action("cancel")
                    else if (!root.shell.voiceReady) root.shell.getModel("voice")
                    else desk.testVoice()
                }
            }
        }
        Copy {
            Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub
            visible: root.shell.voiceReady && (!root.result.heard || root.result.phrase !== sample.currentText || (root.shell.activeCapture && !root.testing))
            text: (root.shell.activeCapture && !root.testing ? "Testing stops your other inputs. " : "") +
                (root.examples[sample.currentIndex] ? "Expected action   ·   " + S.voiceAction(root.examples[sample.currentIndex].target, root.prefs.workspaces) : "")
        }
        Rectangle {
            visible: root.testing
            Layout.fillWidth: true; height: 9; radius: 5; color: S.raised
            Rectangle { height: parent.height; radius: 5; color: S.accent; width: parent.width * (root.testing ? root.shell.live.level : 0) }
        }
        Copy {
            objectName: "voiceMatch"
            visible: root.testing || !!root.result.heard || !!root.result.prompt
            Layout.fillWidth: true; wrapMode: Text.Wrap; size: 17; strong: true
            readonly property bool mismatch: !!root.result.heard && !!sample.currentText && root.result.phrase !== sample.currentText
            color: mismatch ? S.amber : S.accent
            text: (root.result.heard ? (mismatch ? "Different phrase. Heard “" : "Heard “") + root.result.heard + "”   →   " : "") +
                (root.result.target ? S.voiceAction(root.result.target, root.prefs.workspaces) : root.result.prompt || "Starting microphone…")
        }
        OptionRow {
            visible: !!root.result.response
            title: "Reply"
            detail: root.result.response || ""
            ActionButton { text: "Listen"; small: true; onClicked: desk.playback.read(root.result.response) }
        }
    }
    Section {
        ScaleRow {
            title: "Pause after speaking"
            detail: "Increase this if Ambient cuts you off between words."
            enabled: !root.testing; key: "timing.command_pause_ms"
            low: 160; high: 960; step: 32; current: root.prefs.timing.command_pause_ms
        }
        ActionButton { text: "Edit phrases"; small: true; onClicked: root.shell.commandsPage(1) }
    }
}
