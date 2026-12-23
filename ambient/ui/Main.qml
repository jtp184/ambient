import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "Style.js" as S
import "Setup.js" as Guide

ApplicationWindow {
    id: root
    objectName: "main"
    visible: !prefs.compact
    title: "Ambient"
    color: S.base
    minimumWidth: 700
    minimumHeight: 530
    width: Math.min(1112, Screen.desktopAvailableWidth - 52)
    height: Math.min(776, Screen.desktopAvailableHeight - 52)
    property string page: "Workspace"
    readonly property var pages: ["Workspace", "Setup", "Calibration", "Commands", "Notes", "Settings"]
    readonly property bool narrow: width < 910
    readonly property var prefs: desk.state
    readonly property var live: desk.live
    readonly property var audio: desk.playback.state
    readonly property string aimLabel: live.aim === "lens" ? "Open the lens" :
        live.aim === "focus" ? (prefs.control ? "Focus a window" : "Preview window focus") :
                               (prefs.control ? "Move the pointer" : "Preview pointer move")
    readonly property var msg: desk.message
    readonly property string feedback: (msg.kind === "preview" ? "Preview  ·  " :
                                        msg.kind === "done" ? "Sent  ·  " : "") + msg.text
    readonly property bool camera: prefs.camera === "on"
    readonly property bool quietBackground: prefs.appearance.quiet_background && (prefs.compact || !active)
    readonly property bool micOn: prefs.mic === "on"
    readonly property bool testing: prefs.micMode === "practice"
    readonly property bool dictating: prefs.micMode === "notes"
    readonly property bool whistlesOnly: prefs.micMode === "whistle"
    readonly property bool voice: micOn && prefs.micMode === "voice"
    readonly property bool voiceReady: prefs.models.voice === "ready"
    readonly property bool hotkeyVoice: prefs.triggers.includes("hotkey")
    readonly property bool whistlesEnabled: prefs.options.whistle && prefs.triggers.includes("whistle")
    readonly property bool startingOnce: prefs.oneCommand && prefs.mic === "starting"
    readonly property bool requesting: startingOnce || live.armed || live.listening || live.confirm || !!live.aim
    readonly property bool localEnter: active && page === "Workspace" && !live.sensitive && !consent.visible && !download.visible
    readonly property string confirmHint: localEnter ? "press Enter" : commandHint("confirm")
    readonly property string confirmGuide: (live.onTarget ? "On target   ·   " :
        live.outline.length ? "Look back at the target and " : "Look back at the display and ") + confirmHint + handHint
    readonly property var cameraStep: Guide.camera(prefs)
    readonly property bool canTakeStep: cameraStep.action !== "get-gaze" || !prefs.download
    readonly property string handHint: !live.canGesture ? "" :
        !live.handReady ? "   ·   Lower your hand first" :
        live.handProgress ? "   ·   Hold thumb up " + Math.round(live.handProgress * 100) + "%" : " or hold a thumbs-up"
    readonly property string micLabel: prefs.mic === "starting" ? "Starting mic…" :
        dictating ? (live.finishing ? "Finishing…" : "Dictating · " + live.noteSeconds + "s") :
        testing ? "Mic test · " + live.testSeconds + "s" :
        micOn && audio.blocked ? "Mic paused" :
        prefs.oneCommand ? "One command" :
        whistlesOnly ? "Whistles only" : voice ? (whistlesEnabled ? "Voice + whistles" : "Voice on") : "Mic off"
    readonly property string armHint: live.preparing ? "Getting ready…" : (live.armedByWhistle ? "Whistle heard   ·   " : "") +
        "Speak now   ·   " + live.armSeconds + "s"
    readonly property bool busy: prefs.camera === "starting"
    readonly property bool activeCapture: camera || busy || prefs.mic !== "off"
    readonly property bool calibrating: desk.guideState.active
    readonly property string modifier: prefs.options.modifiers
    property int settingsIndex: 0
    property int commandIndex: 0
    font.family: S.font
    font.pixelSize: 14

    function go(section) {
        if (page === "Calibration" && section !== page && prefs.mirror) desk.action("mirror")
        page = section
    }
    function whistles(liveSettings = false) {
        commandIndex = 2
        go("Commands")
        if (liveSettings) Qt.callLater(commands.showLiveWhistles)
    }
    function settings(index, section = "") {
        settingsIndex = index
        go("Settings")
        Qt.callLater(settingsPage.jump, section)
    }
    function shortKey(action) {
        return hasKey(action) ? S.key(prefs.shortcuts[action]) : "ambient control " + action
    }
    function hasKey(action) {
        return prefs.keysAvailable && prefs.options.shortcuts && !prefs.conflicts.includes(action)
    }
    function commandHint(action) {
        const key = shortKey(action)
        return (key.startsWith("ambient ") ? "run " : "press ") + key
    }
    function cameraAction(explicitDownload = false) {
        const action = cameraStep.action
        if (camera) desk.action("stop")
        else if (action === "tracking") settings(1, "attention")
        else if (["devices", "displays", "models"].includes(action)) settings(0, action)
        else if (action === "get-gaze" && !explicitDownload) download.ask("gaze")
        else desk.action(action)
    }
    function voiceAction() {
        if (prefs.mic !== "off") desk.action("mic-off")
        else if (prefs.models.voice === "missing") download.ask("voice")
        else if (!voiceReady) settings(0, "models")
        else if (!prefs.canRequest) go("Setup")
        else desk.action("use-voice")
    }
    Connections {
        target: desk
        function onNavigate(section) { root.go(section) }
    }
    readonly property bool canHide: !testing && !calibrating && !prefs.settingsError
        && !consent.visible && !download.visible
    onClosing: event => {
        if (prefs.appearance.close_to_dock && activeCapture && canHide && !prefs.compact) {
            event.accepted = false
            desk.action("hide")
        } else Qt.quit()
    }
    Shortcut {
        sequence: "Ctrl+H"
        enabled: root.active && root.canHide
        autoRepeat: false
        onActivated: desk.action("hide")
    }
    function dropAim() {
        if (live && live.aim) desk.action("dismiss")
    }
    onActiveChanged: if (!active) {
        dropAim()
        if (testing) desk.whistles.finish()
        if (dictating) desk.notes.cancel()
    }
    onPageChanged: {
        dropAim()
        if (page !== "Notes" && dictating) desk.notes.cancel()
    }
    Shortcut {
        sequences: ["Return", "Enter"]
        enabled: root.localEnter && (!!root.live.aim || root.live.confirm)
        autoRepeat: false
        onActivated: desk.action(root.live.confirm ? "confirm" : "take-aim")
    }
    Shortcut {
        sequence: "Escape"
        enabled: !consent.visible && !download.visible && !recovery.visible
        onActivated: {
            if (root.testing || root.dictating || root.calibrating || root.requesting || live.lens) desk.action("cancel")
            else if (root.audio.busy) desk.playback.stop()
            else desk.action("dismiss")
        }
    }
    Timer {
        interval: 3500
        running: root.visible && !root.activeCapture
        repeat: true
        onTriggered: desk.detectCameras()
    }

    Rectangle {
        id: rail
        width: root.narrow ? 74 : 202
        anchors.top: parent.top; anchors.bottom: parent.bottom
        color: S.rail
        Rectangle { width: 1; height: parent.height; color: S.divider; anchors.right: parent.right }
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: root.narrow ? 11 : 15
            anchors.topMargin: 27
            anchors.bottomMargin: 23
            spacing: 6
            RowLayout {
                Layout.leftMargin: root.narrow ? 8 : 9
                Layout.bottomMargin: 34
                spacing: 10
                Image { source: "ambient.svg"; sourceSize: Qt.size(72, 72); Layout.preferredWidth: 36; Layout.preferredHeight: 36 }
                Copy { visible: !root.narrow; text: "Ambient"; strong: true; size: 22; font.letterSpacing: -0.5 }
            }
            Repeater {
                model: root.pages
                delegate: Button {
                    id: nav
                    required property string modelData
                    readonly property bool here: root.page === modelData
                    objectName: "nav" + modelData
                    Accessible.name: modelData
                    Layout.fillWidth: true
                    Layout.preferredHeight: 44
                    hoverEnabled: true
                    background: Rectangle {
                        color: nav.here ? S.wash : nav.hovered ? S.raised : "transparent"
                        radius: 10
                        border.color: nav.visualFocus ? S.accent : "transparent"
                    }
                    contentItem: RowLayout {
                        spacing: 12
                        Item { Layout.preferredWidth: root.narrow ? 0 : 1 }
                        Glyph { name: nav.modelData; width: 19; color: nav.here ? S.accent : S.sub }
                        Copy { visible: !root.narrow; Layout.fillWidth: true; text: nav.modelData; color: nav.here ? S.accent : S.sub; strong: nav.here }
                        Item { visible: root.narrow; Layout.fillWidth: true }
                    }
                    ToolTip.visible: root.narrow && hovered
                    ToolTip.text: modelData
                    onClicked: root.go(modelData)
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                }
            }
            Item { Layout.fillHeight: true }
            ColumnLayout {
                visible: !root.narrow
                Layout.fillWidth: true
                Layout.leftMargin: 6; Layout.rightMargin: 7
                spacing: 10
                Copy { size: 12; strong: true; color: S.dim; text: "Profile" }
                Picker {
                    id: profile
                    objectName: "profile"
                    Layout.fillWidth: true
                    Accessible.name: "Profile"
                    model: root.prefs.profiles.map(S.label)
                    currentIndex: root.prefs.profiles.indexOf(root.prefs.profile)
                    onActivated: index => {
                        if (root.prefs.profiles[index] !== root.prefs.profile) desk.profile(root.prefs.profiles[index], false)
                    }
                }
                RowLayout {
                    Layout.topMargin: 13
                    spacing: 8
                    Glyph { name: "shield"; width: 16; color: S.dim }
                    Copy { text: "Local processing"; color: S.dim; size: 12 }
                }
            }
            ActionButton {
                visible: root.narrow
                Layout.alignment: Qt.AlignHCenter
                glyph: "profile"; help: "Profile settings"; quiet: true
                onClicked: root.settings(3)
            }
        }
    }

    ColumnLayout {
        anchors.left: rail.right
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: footer.top
        anchors.leftMargin: root.narrow ? 22 : 34
        anchors.rightMargin: anchors.leftMargin
        anchors.topMargin: root.height < 650 ? 16 : 26
        anchors.bottomMargin: 18
        spacing: root.height < 650 ? 14 : 22

        RowLayout {
            Layout.fillWidth: true
            Copy {
                Layout.fillWidth: true
                text: root.page
                size: 27; strong: true; font.letterSpacing: -0.6
            }
            ActionButton {
                objectName: "hidePanel"
                small: true; quiet: true
                glyph: "dock"; text: root.narrow ? "" : "Hide panel"
                tint: S.sub; enabled: root.canHide
                help: "Hide panel and keep the floating dock   ·   Ctrl+H"
                onClicked: desk.action("hide")
            }
            Rectangle {
                implicitWidth: modes.implicitWidth + 8
                implicitHeight: 42; color: S.rail; radius: 12
                border.color: S.divider
                RowLayout {
                    id: modes
                    enabled: !root.dictating
                    anchors.centerIn: parent
                    spacing: 1
                    ActionButton {
                        objectName: "preview"
                        small: true; quiet: true; selected: !root.prefs.control
                        glyph: "eye"; text: "Preview"
                        onClicked: if (root.prefs.control || root.prefs.rehearsing) desk.action("preview")
                    }
                    ActionButton {
                        objectName: "control"
                        small: true; quiet: true; selected: root.prefs.control
                        glyph: root.prefs.canEnable ? "point" : "lock"; text: "Control"
                        help: root.prefs.canEnable ? "Use calibrated targets for desktop actions" : "Requires a checked calibration on X11"
                        onClicked: {
                            if (root.prefs.control) return
                            if (root.prefs.canEnable) consent.open()
                            else root.go("Setup")
                        }
                    }
                }
            }
        }
        StackLayout {
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.minimumHeight: 0
            currentIndex: root.pages.indexOf(root.page)
            Workspace { shell: root }
            Setup { shell: root }
            Calibration { shell: root }
            Commands { id: commands; shell: root }
            Notes { shell: root }
            SettingsPage { id: settingsPage; shell: root }
        }
    }

    Rectangle {
        id: footer
        color: S.rail
        height: 66
        anchors.bottom: parent.bottom; anchors.left: rail.right; anchors.right: parent.right
        Rectangle { color: S.divider; width: parent.width; height: 1 }
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: root.narrow ? 16 : 27
            anchors.rightMargin: root.narrow ? 20 : 32
            spacing: 12
            ActionButton {
                objectName: "cameraDock"
                glyph: "camera"; small: true; quiet: true
                enabled: !root.testing && !root.dictating
                tint: root.camera ? S.accent : S.sub
                text: root.camera ? (root.prefs.hands ? "Camera + hands" : "Camera on") : root.busy ? "Starting…" : "Camera off"
                help: root.camera || root.busy ? "Stop camera and microphone" : "Set up or start the camera"
                onClicked: root.cameraAction()
            }
            Rectangle { width: 1; height: 18; color: S.line }
            ActionButton {
                objectName: "micDock"
                glyph: root.live.listening ? "voice" : "mic"; small: true; quiet: true
                tint: root.micOn ? S.accent : S.sub
                text: root.micLabel
                help: root.prefs.mic !== "off" ? "Stop microphone" + (root.camera ? "   ·   " + root.shortKey("mic-off") : "") :
                      root.prefs.canRequest && root.voiceReady ? "Keep the microphone on for armed commands" : "Set up voice commands"
                onClicked: root.voiceAction()
            }
            Row {
                visible: root.micOn && !root.audio.blocked && !(root.narrow && (root.requesting || root.prefs.download))
                spacing: 3
                Repeater {
                    model: 7
                    Rectangle {
                        required property int index
                        width: 3; height: 7 + index * 1.6; y: (18-height)/2; radius: 1.5
                        color: root.live.level * 7 > index + 0.05 ? S.accent : S.line
                    }
                }
            }
            Item { Layout.fillWidth: true }
            Copy {
                visible: !root.activeCapture && !root.narrow && !root.prefs.download && !root.audio.busy
                text: "No sensors active"
                color: S.dim; size: 13
            }
            ActionButton {
                objectName: "downloadStatus"
                visible: !!root.prefs.download && !(root.live.confirm || root.live.armed || root.live.listening)
                glyph: "close"; small: true; quiet: true
                text: root.narrow ? "Cancel download" : S.label(root.prefs.download) + "   " + root.prefs.progress
                help: "Cancel download"
                onClicked: desk.action("cancel-download")
            }
            ActionButton {
                objectName: "stopAudio"
                visible: root.audio.busy
                small: true; glyph: "speaker"
                text: root.narrow ? "" : "Silence"
                help: "Stop playback"
                onClicked: desk.playback.stop()
            }
            ActionButton {
                objectName: "stop"
                visible: root.activeCapture
                glyph: "stop"; text: "Stop all"; small: true
                danger: true
                help: root.testing ? "End practice and clear results" : root.camera ? root.shortKey("stop") : "Stop all inputs"
                onClicked: desk.action("stop")
            }
            ActionButton {
                visible: root.live.confirm || root.live.armed || root.live.listening || root.startingOnce
                quiet: true; text: "Cancel"; small: true
                onClicked: desk.action("cancel")
            }
        }
    }

    Rectangle {
        id: toast
        z: 3
        visible: root.page !== "Workspace" && (root.live.confirm || root.msg.text.length > 0) && !root.calibrating
        anchors.horizontalCenter: footer.horizontalCenter
        anchors.bottom: footer.top
        anchors.bottomMargin: 9
        width: Math.min(footer.width - 48, toastRow.implicitWidth + 30)
        height: toastRow.implicitHeight + 18
        radius: 12
        property color ink: root.msg.kind === "error" ? S.red : root.msg.kind === "confirm" ? S.amber : S.accent
        color: S.raised; border.color: Qt.alpha(ink, 0.45)
        RowLayout {
            id: toastRow
            width: parent.width - 26
            anchors.centerIn: parent
            spacing: 10
            Glyph { name: root.msg.kind === "done" ? "check" : "info"; color: toast.ink; width: 19 }
            Copy {
                Layout.fillWidth: true; wrapMode: Text.Wrap; elide: Text.ElideNone
                text: root.live.confirm ? root.live.prompt + "   ·   " + root.confirmGuide : root.feedback
            }
            ActionButton {
                visible: root.live.confirm; small: true
                objectName: "confirmCommand"
                text: "Confirm  " + root.live.remaining + "s"
                onClicked: desk.action("confirm")
            }
            ActionButton {
                glyph: "close"; small: true; quiet: true; help: root.live.confirm ? "Cancel action" : "Dismiss"
                onClicked: desk.action(root.live.confirm ? "cancel" : "dismiss")
            }
        }
    }

    Prompt {
        id: recovery
        objectName: "recovery"
        visible: !!root.prefs.settingsError
        closePolicy: Popup.NoAutoClose
        width: Math.min(510, root.width - 50)
        heading: "Check your configuration"
        Copy {
            Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.red
            maximumLineCount: 6
            text: root.prefs.settingsError
        }
        Copy {
            Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub
            text: "Correct the file below and reload it. Your camera and microphone are off."
        }
        Copy { Layout.fillWidth: true; wrapMode: Text.Wrap; maximumLineCount: 3; text: root.prefs.path }
        RowLayout {
            Layout.topMargin: 8
            ActionButton { text: "Quit"; quiet: true; onClicked: Qt.quit() }
            Item { Layout.fillWidth: true }
            ActionButton {
                text: root.msg.kind === "info" && root.msg.text ? "Copied" : "Copy path"
                glyph: "copy"; onClicked: desk.action("copy-path")
            }
            ActionButton { objectName: "retrySettings"; text: "Reload from disk"; primary: true; onClicked: desk.action("reload") }
        }
    }
    Prompt {
        id: download
        objectName: "download"
        onAboutToShow: root.dropAim()
        property string group: ""
        readonly property bool voice: group === "voice"
        function ask(name) {
            group = name
            open()
        }
        heading: voice ? "Set up voice control" : "Set up gaze tracking"
        Copy {
            Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub
            text: download.voice
                ? "Download the English speech models once. Voice commands run on your computer. Turn on the mic separately when you’re ready."
                : "Download the face model once. Eye tracking runs on your computer. Start the camera separately when you’re ready."
        }
        Copy {
            Layout.fillWidth: true; visible: !!root.prefs.download
            wrapMode: Text.Wrap; color: S.accent
            text: S.label(root.prefs.download) + " download   ·   " + root.prefs.progress
        }
        RowLayout {
            Layout.topMargin: 10
            Item { Layout.fillWidth: true }
            ActionButton { text: "Later"; quiet: true; onClicked: download.close() }
            ActionButton {
                objectName: "allowDownload"
                text: download.voice ? "Get 289 MB" : "Get 3.8 MB"
                glyph: "download"; primary: true
                enabled: !root.prefs.download
                onClicked: { download.close(); desk.action("get-" + download.group) }
            }
        }
    }
    Prompt {
        id: consent
        objectName: "consent"
        readonly property bool available: root.prefs.canEnable && !root.prefs.compact && !root.dictating
        onAvailableChanged: if (!available) close()
        onAboutToShow: root.dropAim()
        heading: "Enable desktop control?"
        Copy {
            Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub
            text: "Looking alone never takes an action. " +
                (root.prefs.confirmActions.includes("point") && root.prefs.confirmActions.includes("focus") ?
                    "Point and Focus will ask for confirmation. " : "Shortcuts can move your pointer or change focus immediately. ") +
                (root.prefs.voiceConfirm ? "Spoken actions need confirmation. " : "Voice commands armed by key can run immediately. ") +
                (root.whistlesEnabled ? "Whistled actions always ask first." : "")
        }
        Copy {
            Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.amber
            visible: root.prefs.options.allow_typing || root.prefs.options.allow_close
            text: (root.prefs.options.allow_typing && root.prefs.options.allow_close ? "Typing and closing are" :
                root.prefs.options.allow_typing ? "Typing is" : "Closing windows is") +
                " allowed with key or button confirmation."
        }
        Copy {
            Layout.fillWidth: true; wrapMode: Text.Wrap
            color: S.accent
            text: "Use " + root.shortKey("preview") + " to return to Preview. Choose Stop all or use " +
                  root.shortKey("stop") + " to release both inputs."
        }
        RowLayout {
            Layout.topMargin: 10
            Item { Layout.fillWidth: true }
            ActionButton { text: "Stay in preview"; quiet: true; onClicked: consent.close() }
            ActionButton {
                objectName: "allowControl"
                text: "Enable control"; primary: true; enabled: consent.available
                onClicked: { consent.close(); desk.action("control") }
            }
        }
    }
    Overlays { shell: root }
}
