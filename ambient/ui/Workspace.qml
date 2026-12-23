import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "Style.js" as S

Item {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property bool modelReady: prefs.models.gaze === "ready"
    readonly property bool ready: prefs.calibrated && shell.camera
    readonly property bool fetching: prefs.download === "gaze"
    readonly property bool connected: prefs.cameras.length > 0
    readonly property bool small: height < 480
    readonly property string aim: shell.live.aim
    readonly property var prompt: {
        if (!prefs.layoutOK) return ["Displays changed", "Review the detected outputs before starting your camera.", "Review displays", "display"]
        if (prefs.level < 2) return ["Camera disabled", "Change the attention level in Settings to use gaze control.", "Open settings", "Settings"]
        if (fetching) return ["Getting the gaze model", prefs.progress, "Cancel", "close"]
        if (prefs.models.gaze === "mismatch") return ["Check the gaze model", "The local file differs from the expected version.", "Open settings", "Settings"]
        if (!modelReady) return ["Set up your gaze", "Download the 3.8 MB face model. Camera frames stay on this computer.", "Get gaze model", "download"]
        if (shell.busy) return ["Starting camera", "Keep both eyes in view while the local model loads.", "Cancel", "close"]
        if (!shell.camera && !connected) return ["Connect your camera", "Plug in a webcam. Ambient will detect it automatically.", "Refresh devices", "refresh"]
        if (!shell.camera) return ["Ready when you are", "Start your camera to align and calibrate your gaze.", "Start camera", "camera"]
        if (prefs.review) return ["Your results are ready", "Review the five check points on each display before saving.", "View results", "Calibration"]
        if (!ready) return ["Calibrate your gaze", "Follow the targets on each display to map where you look.", "Set up gaze", "Calibration"]
        if (aim) return [shell.aimLabel + "   ·   " + shell.live.aimSeconds + "s",
                        "Look at the target, then press Enter. Esc cancels.",
                        "Cancel", "close"]
        if (!prefs.canEnable) return ["Preview only", prefs.linux ? "Try another calibration to improve accuracy." : "Desktop control requires a Linux X11 session.", "Review accuracy", "Calibration"]
        if (!prefs.control && !prefs.accuracy.some(a => a.grade === "Pointer"))
            return ["Try the precision lens", "Look at a small target and " + shell.commandHint("lens") + ". Use G in the lens to preview a point.", "Review accuracy", "Calibration"]
        if (!prefs.control) return ["Try a shortcut", (prefs.options.show_marker ? "Wait for the ring to close" : "Hold your gaze still") + ", then " + shell.commandHint("point") + ". Your pointer stays put in Preview.", "Review accuracy", "Calibration"]
        return ["Desktop control is on", "Hold your gaze on a target, then use a shortcut or an armed command.", "Switch to preview", "eye"]
    }
    Flickable {
        anchors.fill: parent
        contentWidth: width; contentHeight: Math.max(height, 355)
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        ScrollBar.vertical: ScrollBar { policy: parent.height < 355 ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff }
        ColumnLayout {
            width: parent.width; height: parent.height
            spacing: root.small ? 9 : 24
            DisplayMap {
                shell: root.shell
                Layout.fillWidth: true; Layout.fillHeight: true
                Layout.minimumHeight: 165
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 24
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    Copy { Layout.fillWidth: true; text: root.prompt[0]; strong: true; size: 19 }
                    Copy {
                        Layout.fillWidth: true; wrapMode: Text.Wrap
                        color: S.sub; size: 14; text: root.prompt[1]
                    }
                }
                ActionButton {
                    objectName: "next"
                    text: root.prompt[2]; glyph: root.prompt[3]
                    primary: !root.ready && !root.fetching && !root.shell.busy
                    enabled: !root.prefs.download || root.fetching || root.shell.camera
                    onClicked: {
                        if (root.aim) desk.action("cancel")
                        else if (root.fetching) desk.action("cancel-download")
                        else if (!root.prefs.layoutOK || !root.shell.camera) root.shell.cameraAction(true)
                        else if (root.prefs.control) desk.action("preview")
                        else root.shell.go("Calibration")
                    }
                }
            }
            Rectangle { Layout.fillWidth: true; height: 1; color: S.divider }
            ColumnLayout {
                Layout.fillWidth: true; spacing: root.small ? 6 : 14
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 14
                    Copy { text: "Quick actions"; size: 15; strong: true }
                    Copy {
                        Layout.fillWidth: true; color: S.dim; size: 13
                        text: root.ready && !root.prefs.review ? "Point, Lens and Focus wait for Enter." : ""
                    }
                    ActionButton {
                        objectName: "seeCommands"
                        text: "All commands"; small: true; quiet: true; tint: S.accent
                        onClicked: root.shell.go("Commands")
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    Repeater {
                        model: [
                            ["point", "Point", "point"],
                            ["lens", root.width < 680 ? "Lens" : "Precision lens", "lens"],
                            ["focus", root.width < 680 ? "Focus" : "Focus window", "focus"],
                            ["arm", root.shell.whistlesOnly ? "Whistles" : root.shell.voice ? "Speak" : root.prefs.models.voice === "ready" ? "Turn on mic" : "Set up voice", "voice"]
                        ]
                        Button {
                            id: quick
                            required property var modelData
                            readonly property bool aiming: modelData[0] === root.aim
                            objectName: "quick" + modelData[0]
                            Layout.fillWidth: true
                            Layout.preferredWidth: 160
                            Layout.preferredHeight: root.small ? 64 : 82
                            Accessible.name: modelData[1]
                            hoverEnabled: true
                            background: Rectangle {
                                radius: 11
                                color: quick.aiming ? S.wash : quick.hovered ? S.raised : S.surface
                                border.color: quick.visualFocus || quick.aiming ? S.accent : quick.hovered ? "#45565b" : S.divider
                            }
                            contentItem: ColumnLayout {
                                spacing: 6
                                RowLayout {
                                    Layout.leftMargin: 8; Layout.rightMargin: 6; Layout.fillWidth: true
                                    spacing: 8
                                    Glyph { name: quick.modelData[2]; color: S.accent; width: 18 }
                                    Copy { Layout.fillWidth: true; text: quick.modelData[1]; size: root.width < 680 ? 12 : 14; strong: true }
                                }
                                Copy {
                                    Layout.leftMargin: 8; Layout.fillWidth: true
                                    text: quick.aiming ? "Enter   ·   Esc to cancel" :
                                          quick.modelData[0] === "arm" && root.shell.whistlesOnly ? "Shortcuts" :
                                          quick.modelData[0] === "arm" && !root.shell.voice ? "Optional" : root.shell.shortKey(quick.modelData[0])
                                    color: quick.aiming ? S.accent : S.dim; size: 12
                                }
                            }
                            onClicked: {
                                if (!root.ready || root.prefs.review) root.shell.go("Calibration")
                                else if (modelData[0] === "arm" && root.shell.whistlesOnly) root.shell.whistles()
                                else if (modelData[0] === "arm" && !root.shell.voice) root.shell.voiceAction()
                                else if (modelData[0] === "arm") desk.action("arm")
                                else desk.action(quick.aiming ? "cancel" : "aim-" + modelData[0])
                            }
                            HoverHandler { cursorShape: Qt.PointingHandCursor }
                        }
                    }
                }
            }
        }
    }
}
