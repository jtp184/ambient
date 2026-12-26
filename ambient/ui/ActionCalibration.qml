import QtQuick
import QtQuick.Layouts
import "Style.js" as S

PageScroll {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var live: shell.live
    readonly property bool running: prefs.rehearsing
    readonly property bool canPoint: prefs.accuracy.some(a => a.grade === "Pointer") && !prefs.disabled.includes("point")
    onVisibleChanged: {
        if (!visible && running) desk.action("preview")
        contentY = 0
    }

    Section {
        gap: 10
        edge: root.running ? "#49655b" : S.divider
        OptionRow {
            title: root.running ? "Practicing in Preview" : "Practice confirming"
            detail: !root.prefs.canRequest ? root.shell.cameraStep.action === "profiles" ? root.shell.cameraStep.detail :
                "Start the camera and save a Pointer or Window calibration to practice." :
                root.running ? "Desktop actions are off. Leaving this tab ends practice." :
                "Start practice to switch to Preview. Ambient checks your target and timing without sending desktop actions."
            ActionButton {
                objectName: "rehearse"
                text: root.running ? "End practice" : root.prefs.canRequest ? "Start practice" :
                      root.shell.cameraStep.action === "profiles" ? "Profiles" : "Gaze calibration"
                glyph: root.running ? "close" : root.prefs.canRequest ? "target" : "Calibration"
                small: true; primary: !root.running
                enabled: root.running || !root.shell.requesting
                onClicked: {
                    if (root.shell.cameraStep.action === "profiles") root.shell.settings(3)
                    else if (!root.prefs.canRequest) root.shell.calibrate(0)
                    else desk.action(root.running ? "preview" : "rehearse")
                }
            }
        }
        RowLayout {
            visible: root.running
            Layout.fillWidth: true; spacing: 9
            Glyph { name: "eye"; width: 18; color: root.live.ready ? S.accent : S.amber }
            Copy {
                Layout.fillWidth: true; wrapMode: Text.Wrap; strong: true
                text: root.live.status + (root.live.valid ? "   ·   " + root.live.screen : "")
                color: root.live.ready ? S.accent : S.amber
            }
        }
        CommandPanel { shell: root.shell; practice: true; visible: root.running }
    }

    Section {
        gap: 11
        visible: root.prefs.canRequest
        OptionRow {
            glyph: "target"
            title: "Aim"
            detail: root.canPoint ? "Choose Point, look at a target and press Enter when your gaze settles." :
                root.prefs.disabled.includes("point") ? "Choose Focus, look inside a window and press Enter when your gaze settles." :
                "Choose Lens, look at a target and press Enter. Look at the enlarged target and press G."
        }
        OptionRow {
            glyph: "check"
            title: "Confirm or cancel"
            detail: "Look back at the marked target. Press Enter again to confirm or Esc to cancel. Try looking away or letting time run out."
        }
        OptionRow {
            glyph: "voice"
            title: "Combine inputs"
            detail: "Try a spoken command or mapped whistle. Confirm with a key, an assigned whistle or a held pose."
        }
    }
}
