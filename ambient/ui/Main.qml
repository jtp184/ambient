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
    // A non-modal dialog lets i3 float this panel without bypassing the WM.
    flags: Qt.Dialog | Qt.FramelessWindowHint
    readonly property var initial: desk.panelGeometry
    x: initial.x; y: initial.y
    width: initial.width; height: initial.height
    // i3 can apply its default decoration offset even to a frameless dialog.
    // Correct it once after mapping, before accepting the next user move.
    property point panelOrigin: Qt.point(initial.x, initial.y)
    property bool placing: true
    onVisibleChanged: {
        if (!visible && !placing) panelOrigin = Qt.point(x, y)
        placing = true
    }
    onFrameSwapped: {
        if (!placing || !visible) return
        placing = false
        if (prefs.i3Running) {
            x = panelOrigin.x
            y = panelOrigin.y
        }
    }
    color: width > panel.width * panelScale ? "#0c0f12" : S.base
    minimumWidth: Math.min(480, initial.width)
    minimumHeight: Math.min(340, initial.height)
    // Keep the command editors usable on small screens. Enlarge controls
    // only when both axes have room, so a wide, short panel stays compact.
    readonly property real panelScale: Math.min(width / 700, height / 500,
        Math.max(1, Math.min(width / 1360, height / 900, 1.5)))
    property string page: "Workspace"
    readonly property bool touring: welcome.active
    readonly property bool guided: welcome.visible && welcome.here && !prefs.control
    readonly property bool showDemo: guided && welcome.step === 1 && !activeCapture
    readonly property string demoPhase: workspace.demoPhase
    readonly property bool demoPending: showDemo && demoPhase !== "done"
    readonly property string tourTarget: guided ? welcome.guide.target || "" : ""
    function startTour() { welcome.visit(0) }
    Component.onCompleted: if (prefs.welcome) startTour()
    readonly property var pages: ["Workspace", "Calibration", "Commands", "Settings"]
    readonly property bool narrow: width < 960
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
    readonly property bool viewingScene: !!desk.scene.state.source
    readonly property bool canInspect: !prefs.control && !prefs.review && !prefs.rehearsing &&
        !requesting && !busy && !live.lens && !live.capturing && prefs.mic === "off"
    function inspectDepth(source) {
        if (prefs.models.depth === "ready") desk.scene.open(source)
        else if (prefs.download === "depth") desk.action("cancel-download")
        else getModel("depth")
    }
    readonly property bool quietBackground: prefs.appearance.quiet_background && (prefs.compact || !active)
    readonly property bool micOn: prefs.mic === "on"
    readonly property bool handTesting: prefs.hand.testing
    readonly property bool testing: ["voice-test", "practice"].includes(prefs.micMode)
    readonly property bool whistlesOnly: prefs.micMode === "whistle"
    readonly property bool voice: micOn && prefs.micMode === "voice"
    readonly property bool voiceReady: prefs.models.voice === "ready"
    readonly property bool hotkeyVoice: prefs.triggers.includes("hotkey")
    readonly property bool whistlesEnabled: prefs.options.whistle && prefs.triggers.includes("whistle")
    readonly property bool startingOnce: prefs.oneCommand && prefs.mic === "starting"
    readonly property bool requesting: startingOnce || live.armed || live.listening || live.confirm || !!live.aim
    readonly property int actionsTab: 5
    readonly property bool practicingActions: page === "Calibration" && calibrationIndex === actionsTab && prefs.rehearsing
    readonly property bool localEnter: active && (practicingActions || (page === "Workspace" && prefs.control))
        && !live.sensitive && !consent.visible && !download.visible && !micModes.visible
    readonly property string confirmHint: localEnter ? "press Enter" : commandHint("confirm")
    readonly property string confirmGuide: (live.onTarget ? "On target   ·   " :
        live.outline.length ? "Look back at the target and " : "Look back at the display and ") + confirmHint + whistleHint + handHint
    readonly property var cameraStep: Guide.camera(prefs)
    readonly property bool canTakeStep: cameraStep.action !== "get-gaze" || !prefs.download
    readonly property string whistleHint: {
        if (!live.canWhistle || !micOn || !whistlesEnabled || audio.blocked) return ""
        const w = prefs.whistle
        if (["glides", "both"].includes(w.mode)) {
            if (w.rising === "confirm") return " or whistle a rising glide"
            if (w.falling === "confirm") return " or whistle a falling glide"
        }
        if (w.mode === "bends") {
            if (w.arch === "confirm") return " or whistle an arch"
            if (w.dip === "confirm") return " or whistle a dip"
        }
        return w.mode !== "glides" && w.patterns.confirm ? " or whistle " + S.tune(w.patterns.confirm) : ""
    }
    readonly property string handHint: !live.canGesture ? "" :
        !live.handReady ? "   ·   Lower your hands first" :
        live.handProgress ? "   ·   Hold " + Math.round(live.handProgress * 100) + "%" :
        " or hold " + prefs.hand.poses.filter(p => p.enabled && p.action === "confirm").map(p => p.name).join(" / ")
    readonly property string micLabel: prefs.mic === "starting" ? "Starting mic…" :
        testing ? "Mic test · " + live.testSeconds + "s" :
        micOn && audio.blocked ? "Mic paused" :
        prefs.oneCommand ? "One command" :
        whistlesOnly ? "Whistles only" : voice ? (whistlesEnabled ? "Voice + whistles" : "Voice on") : "Mic off"
    readonly property string armHint: live.preparing ? "Getting ready…" : (live.armedByWhistle ? "Whistle heard   ·   " : "") +
        "Speak now   ·   " + live.armSeconds + "s"
    readonly property bool busy: prefs.camera === "starting"
    readonly property bool activeCapture: camera || busy || prefs.mic !== "off"
    readonly property bool calibrating: desk.guideState.active
    property int settingsIndex: 0
    property int commandIndex: 0
    property int calibrationIndex: 0
    function getModel(name) {
        if (prefs.models[name] === "missing" && !prefs.download) download.ask(name)
        else settings(0, "models")
    }
    function handSetup() {
        if (prefs.models.hands !== "ready") { getModel("hands"); return }
        if (!camera && cameraStep.action !== "camera") {
            cameraAction()
            return
        }
        if (prefs.level < 3) desk.edit("level", 3)
        if (!prefs.gestures) desk.edit("controls.gestures", true)
        if (prefs.level < 3 || !prefs.gestures) return
        desk.hands.practice(true)
        if (handTesting && !camera) cameraAction()
    }
    function calibrate(index) {
        if (index === 0) welcome.follow("Calibration")
        if (index !== 0 && prefs.mirror) desk.action("mirror")
        calibrationIndex = index
        go("Calibration")
    }
    function showGazeStep() { calibration.showGazeStep() }
    function commandsPage(index) {
        commandIndex = index
        go("Commands")
    }
    function tryVoice(phrase) {
        calibrate(1)
        calibration.choosePhrase(phrase)
    }
    function tryWhistle(pattern, range = false) {
        calibrate(2)
        calibration.tryWhistle(pattern, range)
    }
    function assignTune(pattern) {
        commandsPage(2)
        Qt.callLater(commands.loadTune, pattern)
    }
    font.family: S.font
    font.pixelSize: 14

    function go(section) {
        if (viewingScene) desk.scene.close()
        if (section === "Calibration" && page !== section && prefs.review) calibrationIndex = 0
        if (page === "Calibration" && section !== page && prefs.mirror) desk.action("mirror")
        page = section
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
    function followCameraStep() {
        if (cameraStep.action === "profiles") settings(3)
        else if (camera) calibrate(0)
        else cameraAction(true)
    }
    function cameraAction(explicitDownload = false) {
        if (viewingScene) desk.scene.close()
        const action = cameraStep.action
        if (camera) desk.action("stop")
        else if (action === "tracking") settings(1, "attention")
        else if (["devices", "displays", "models"].includes(action)) settings(0, action)
        else if (action === "get-gaze" && !explicitDownload) download.ask("gaze")
        else desk.action(action)
    }
    Connections {
        target: desk
        function onNavigate(section) {
            welcome.follow(section)
            if (section === "Calibration" && !root.handTesting) root.calibrationIndex = 0
            root.go(section)
        }
    }
    readonly property bool canHide: !handTesting && !testing && !calibrating && !prefs.settingsError
        && !consent.visible && !download.visible && !settingsPage.choosingSound
    onClosing: event => {
        if (prefs.appearance.close_to_dock && activeCapture && canHide && !prefs.compact) {
            event.accepted = false
            desk.action("hide")
        } else Qt.quit()
    }
    Shortcut {
        sequence: "Ctrl+Q"
        context: Qt.ApplicationShortcut
        autoRepeat: false
        onActivated: Qt.quit()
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
        if (viewingScene) desk.scene.pause()
        if (testing) desk.action("cancel")
    }
    onPageChanged: {
        if (viewingScene) desk.scene.close()
        dropAim()
    }
    Shortcut {
        sequences: ["Return", "Enter"]
        enabled: (root.localEnter && (!!root.live.aim || root.live.confirm)) ||
                 (root.active && workspace.demoPlaying && !consent.visible && !download.visible)
        autoRepeat: false
        onActivated: {
            if (workspace.demoPlaying) workspace.demoEnter()
            else desk.action(root.live.confirm ? "confirm" : "take-aim")
        }
    }
    Shortcut {
        sequence: "Escape"
        enabled: !consent.visible && !download.visible && !recovery.visible && !micModes.visible
                 && !settingsPage.choosingSound
        onActivated: {
            if (root.viewingScene) desk.scene.close()
            else if (root.handTesting || root.testing || root.calibrating || root.requesting || live.lens) desk.action("cancel")
            else if (workspace.demoPlaying) workspace.demoCancel()
            else if (root.audio.busy) desk.playback.stop()
            else if (root.practicingActions) desk.action("preview")
            else if (root.touring) welcome.finish(false)
            else desk.action("dismiss")
        }
    }
    Timer {
        interval: 3500
        running: root.visible && !root.activeCapture
        repeat: true
        onTriggered: desk.detectCameras()
    }

    // Keep resize targets on the window edges, including outside the centered panel.
    Repeater {
        model: [Qt.LeftEdge, Qt.RightEdge, Qt.TopEdge, Qt.BottomEdge,
                Qt.LeftEdge | Qt.TopEdge, Qt.RightEdge | Qt.TopEdge,
                Qt.LeftEdge | Qt.BottomEdge, Qt.RightEdge | Qt.BottomEdge]
        MouseArea {
            required property int modelData
            readonly property bool horizontal: !!(modelData & (Qt.LeftEdge | Qt.RightEdge))
            readonly property bool vertical: !!(modelData & (Qt.TopEdge | Qt.BottomEdge))
            readonly property bool corner: horizontal && vertical
            z: 5
            width: corner ? 14 : horizontal ? 6 : root.width
            height: corner ? 14 : vertical ? 6 : root.height
            x: modelData & Qt.RightEdge ? root.width - width : 0
            y: modelData & Qt.BottomEdge ? root.height - height : 0
            cursorShape: !corner ? (horizontal ? Qt.SizeHorCursor : Qt.SizeVerCursor) :
                (x === 0) === (y === 0) ? Qt.SizeFDiagCursor : Qt.SizeBDiagCursor
            onPressed: root.startSystemResize(modelData)
        }
    }

    // Keep navigation and inputs together on wide and portrait displays.
    Rectangle {
        id: panel
        objectName: "panel"
        anchors.centerIn: parent
        scale: root.panelScale
        width: Math.min(root.width / scale, 1720)
        height: root.height / scale
        color: S.base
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
                    Layout.bottomMargin: root.height < 550 ? 16 : 34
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
            anchors.topMargin: root.height < 550 ? 11 : root.height < 650 ? 16 : 26
            anchors.bottomMargin: root.height < 550 ? 10 : 18
            spacing: root.height < 550 ? 10 : root.height < 650 ? 14 : 22

            RowLayout {
                Layout.fillWidth: true
                Copy {
                    Layout.fillWidth: true
                    text: root.page
                    size: root.narrow ? 22 : 27; strong: true; font.letterSpacing: -0.6
                    MouseArea {
                        objectName: "panelMove"
                        anchors.fill: parent
                        cursorShape: Qt.SizeAllCursor
                        onPressed: root.startSystemMove()
                    }
                }
                ActionButton {
                    objectName: "cameraDock"
                    small: true
                    glyph: root.busy ? "close" : "camera"
                    text: root.camera ? "Stop camera" : root.busy ? "Cancel" : "Start camera"
                    primary: !root.camera && !root.busy && !root.testing && (!root.guided || guided)
                    guided: root.tourTarget === objectName
                    enabled: !root.testing && root.canTakeStep && root.prefs.download !== "gaze"
                    help: root.camera || root.busy ? "Stop camera and microphone" :
                        root.cameraStep.action === "camera" ? "" : root.cameraStep.detail
                    onClicked: root.cameraAction()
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
                    border.color: root.guided && root.page === "Workspace" ? S.accent : S.divider
                    RowLayout {
                        id: modes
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
                            enabled: !root.viewingScene
                            small: true; quiet: true; selected: root.prefs.control
                            glyph: root.prefs.canEnable ? "point" : "lock"; text: "Control"
                            help: root.prefs.canEnable ? "Use calibrated targets for desktop actions" : "Requires a checked calibration on X11"
                            onClicked: {
                                if (root.prefs.control) return
                                if (root.prefs.canEnable) consent.open()
                                else root.settings(0)
                            }
                        }
                    }
                }
                ActionButton {
                    objectName: "closePanel"
                    small: true; quiet: true; glyph: "close"; tint: S.sub
                    help: "Close panel"
                    onClicked: root.close()
                }
            }
            Welcome { id: welcome; shell: root }
            Item {
                Layout.fillWidth: true; Layout.fillHeight: true
                Layout.minimumHeight: 0
                StackLayout {
                    anchors.fill: parent
                    // Keep a frozen hand pose and the mirror alive under the inspector.
                    enabled: !root.viewingScene
                    opacity: enabled ? 1 : 0
                    currentIndex: root.pages.indexOf(root.page)
                    Workspace { id: workspace; shell: root }
                    Calibration { id: calibration; shell: root }
                    Commands { id: commands; shell: root }
                    SettingsPage { id: settingsPage; shell: root }
                }
                SceneView { anchors.fill: parent; shell: root; visible: root.viewingScene }
            }
        }

        Rectangle {
            id: footer
            color: S.rail
            height: root.height < 550 ? 54 : 66
            anchors.bottom: parent.bottom; anchors.left: rail.right; anchors.right: parent.right
            Rectangle { color: S.divider; width: parent.width; height: 1 }
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: root.narrow ? 16 : 27
                anchors.rightMargin: root.narrow ? 20 : 32
                spacing: 12
                RowLayout {
                    spacing: 8
                    Glyph { name: "camera"; width: 16; color: cameraStatus.color }
                    Copy {
                        id: cameraStatus
                        size: 13; strong: true
                        color: root.camera ? S.accent : S.sub
                        text: root.camera ? (root.prefs.hands ? "Camera + hands" : "Camera on") : root.busy ? "Starting…" : "Camera off"
                    }
                }
                Rectangle { width: 1; height: 18; color: S.line }
                RowLayout {
                    id: microphone
                    spacing: 0
                    readonly property bool choose: root.whistlesEnabled && root.voiceReady && root.prefs.canRequest
                        && !root.requesting && !root.audio.blocked && root.prefs.mic !== "starting"
                    onChooseChanged: if (!choose) micModes.close()
                    ActionButton {
                        objectName: "micDock"
                        enabled: !root.viewingScene && (root.prefs.mic !== "off" || (!root.requesting && !root.audio.blocked))
                        glyph: root.live.listening ? "voice" : "mic"; small: true; quiet: true
                        tint: root.micOn ? S.accent : S.sub
                        text: root.micLabel
                        help: root.prefs.mic !== "off" ? "Stop microphone" + (root.camera ? "   ·   " + root.shortKey("mic-off") : "") :
                              microphone.choose ? "Choose microphone mode" :
                              !root.prefs.canRequest ? "Set up voice commands" :
                              root.whistlesEnabled ? "Start whistles only" : "Keep the mic on between commands"
                        onClicked: {
                            if (root.prefs.mic !== "off") desk.action("mic-off")
                            else if (microphone.choose) micModes.open()
                            else if (root.prefs.canRequest && root.whistlesEnabled) desk.action("use-whistles")
                            else if (!root.voiceReady) root.getModel("voice")
                            else if (!root.prefs.canRequest) root.settings(0)
                            else desk.action("use-voice")
                        }
                    }
                    ActionButton {
                        objectName: "micOptions"
                        visible: microphone.choose
                        glyph: "down"; small: true; quiet: true
                        help: "Choose microphone mode"
                        onClicked: micModes.open()
                    }
                    Popup {
                        id: micModes
                        y: -height - 6
                        padding: 6; focus: true
                        background: Rectangle { color: S.raised; border.color: S.line; radius: 10 }
                        contentItem: ColumnLayout {
                            spacing: 3
                            ActionButton {
                                objectName: "inputWhistles"
                                Layout.fillWidth: true
                                text: "Whistles only"; glyph: "mic"; quiet: true
                                selected: root.whistlesOnly
                                onClicked: { micModes.close(); desk.action("use-whistles") }
                            }
                            ActionButton {
                                objectName: "inputVoice"
                                Layout.fillWidth: true
                                text: "Voice + whistles"; glyph: "voice"; quiet: true
                                selected: root.voice
                                onClicked: { micModes.close(); desk.action("use-voice") }
                            }
                        }
                    }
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
                    visible: root.page !== "Workspace" && !root.practicingActions &&
                             (root.live.armed || root.live.listening || root.startingOnce)
                    quiet: true; text: "Cancel"; small: true
                    onClicked: desk.action("cancel")
                }
            }
        }

        Rectangle {
            id: toast
            z: 3
            visible: root.page !== "Workspace" && !root.practicingActions &&
                     (root.live.confirm || root.msg.text.length > 0) && !root.calibrating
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
        readonly property bool hands: group === "hands"
        readonly property bool depth: group === "depth"
        function ask(name) {
            group = name
            open()
        }
        heading: depth ? "Set up scene depth" : hands ? "Set up hand gestures" : voice ? "Set up voice control" : "Set up gaze tracking"
        Copy {
            Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub
            text: download.depth ? "Depth Anything V2 Small estimates what’s near and far in a camera frame. It runs locally when you ask. Images stay in memory. Downloading leaves the camera as it is." :
                download.hands ? "Download the hand model once to preview poses and record your own gestures. You can start the camera separately." :
                download.voice ? "Download the English speech models once. Voice commands run on your computer. Turn on the mic separately when you’re ready."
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
                text: download.depth ? "Get 27.3 MB" : download.hands ? "Get 8.4 MB" : download.voice ? "Get 289 MB" : "Get 3.8 MB"
                glyph: "download"; primary: true
                enabled: !root.prefs.download
                onClicked: { download.close(); desk.action("get-" + download.group) }
            }
        }
    }
    Prompt {
        id: consent
        objectName: "consent"
        readonly property bool available: root.prefs.canEnable && !root.prefs.compact
        onAvailableChanged: if (!available) close()
        onAboutToShow: root.dropAim()
        width: Math.min(520, root.width - 50)
        heading: "Enable desktop control?"
        Copy {
            Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub
            text: (root.prefs.confirmActions.includes("point") && root.prefs.confirmActions.includes("focus") ?
                    "Point and Focus ask first. " : "Shortcuts can move your pointer or change focus immediately. ") +
                (root.whistlesEnabled && root.prefs.whistleConfirm && root.prefs.voiceConfirm ?
                "Voice and whistle commands ask first." :
                (root.prefs.voiceConfirm ? "Voice commands ask first. " : "Voice commands started by hotkey can run immediately. ") +
                (root.whistlesEnabled ? (root.prefs.whistleConfirm ? "Whistled actions ask first." : "Whistled actions can run immediately.") : ""))
        }
        Copy {
            Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.amber
            objectName: "controlPermissions"
            readonly property var actions: [
                root.prefs.options.allow_typing ? "typing" : "",
                root.prefs.options.allow_close ? "closing windows" : "",
                root.prefs.customEffects ? "sending hotkeys, launching apps or running scripts" : ""
            ].filter(Boolean)
            readonly property var sources: [
                root.prefs.options.allow_whistle_confirmation ? "whistle" : "",
                root.prefs.options.allow_gesture_confirmation ? "gesture" : ""
            ].filter(Boolean)
            visible: !!actions.length
            text: "Ambient always asks before " + actions.join(actions.length === 2 ? " or " : ", ") + "." +
                  (sources.length ? " A mapped " + sources.join(" or ") + " can approve." : "")
        }
        Copy {
            Layout.fillWidth: true; wrapMode: Text.Wrap
            color: S.accent
            text: "Return to Preview with " + root.shortKey("preview") + ". Stop both inputs with " +
                  root.shortKey("stop") + "."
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
