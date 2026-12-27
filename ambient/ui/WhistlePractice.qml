import QtQuick
import QtQuick.Layouts
import "Style.js" as S

PageScroll {
    id: root
    objectName: "whistlePractice"
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var settings: prefs.whistle
    readonly property var coach: desk.whistles
    readonly property var trace: coach.trace
    readonly property bool testing: prefs.micMode === "practice"
    readonly property bool bends: settings.mode === "bends"
    readonly property bool mic: prefs.mic !== "off"
    readonly property bool recorded: !!trace.trace && !!trace.trace.length
    readonly property bool example: !testing && !recorded
    property bool single: false
    property bool manual: false
    property string selected: bends ? "arch" : "up-down"
    onBendsChanged: selected = bends ? "arch" : "up-down"
    readonly property var examples: {
        const choices = (bends ? ["arch", "dip"] : ["rise", "fall"]).concat(["up-down", "down-up", "up-same-down", "down-down"])
        for (const p of [selected, tune, ...Object.values(settings.patterns)])
            if (p && !choices.includes(p)) choices.push(p)
        return choices
    }
    readonly property var result: {
        // Invalidate the reference when the user changes pitch range or timing.
        const options = settings
        return single && example && visible && options ? coach.preview(selected) : trace
    }
    readonly property string heard: result.pattern || ""
    readonly property string tune: trace.lastTune || ""
    readonly property string guidance: {
        if (!example) {
            if (!heard) return result.tip || (bends ? "Sweep up and back, or down and back. Pause briefly to finish." :
                                                    "Try a smooth glide or 3–7 short, separate notes.")
            const key = settings.commands.find(c => settings.patterns[c.id] === heard)
            const mapping = heard === "rise" ? settings.rising : heard === "fall" ? settings.falling :
                            ["arch", "dip"].includes(heard) ? settings[heard] : (key ? key.id : "")
            const action = settings.commands.find(c => c.id === mapping)
            const description = mapping === "ignore" ? "Ignored" : (action ? action.name : "Unassigned")
            const enabled = heard.includes("-") ? settings.mode !== "glides" :
                            ["arch", "dip"].includes(heard) ? bends : ["glides","both"].includes(settings.mode)
            return S.tune(heard) + "  →  " + description + (!enabled ? "  ·  Off in this mode" : "") +
                   (testing && result.tip ? "    " + result.tip : "")
        }
        if (selected === "arch" || selected === "dip")
            return "In one breath, sweep " + (selected === "arch" ? "up" : "down") + " and back to your starting pitch in about half a second. Pause briefly."
        if (selected === "rise" || selected === "fall")
            return "Start anywhere in your range. Glide " + (selected === "rise" ? "up" : "down") + " smoothly for about half a second."
        if (selected === "up-down") return "Whistle low, high, low. Leave a short gap between the three notes, then pause. Match the shape at any starting pitch."
        return "Whistle " + (selected.split("-").length + 1) + " notes. Each step is relative to the last note. Leave a short gap between notes, then pause."
    }
    function jump(item) {
        item.forceActiveFocus(Qt.OtherFocusReason)
        contentY = Math.max(0, Math.min(item.y, contentHeight - height))
    }
    function choose(pattern, range) {
        coach.clearTest()
        if (pattern) selected = pattern
        single = !!pattern && !range
        contentY = 0
        manual = range
        if (range) Qt.callLater(() => root.jump(tuning))
    }
    onVisibleChanged: {
        if (!visible && testing) coach.finish()
        if (visible) contentY = 0
    }
    WhistleGuide {
        shell: root.shell
        visible: !root.single
        testing: root.testing && !root.single
    }
    RowLayout {
        visible: !root.testing
        Layout.fillWidth: true
        ActionButton {
            objectName: "togglePatternTest"
            text: root.single ? "Guided calibration" : "Test a pattern"; small: true; glyph: root.single ? "Calibration" : "voice"
            onClicked: { root.coach.clearTest(); root.single = !root.single; root.contentY = 0 }
        }
        ActionButton {
            text: root.manual ? "Hide settings" : "Pitch & timing"; small: true; quiet: true
            objectName: "togglePitch"
            onClicked: {
                root.manual = !root.manual
                if (root.manual) Qt.callLater(() => root.jump(tuning))
            }
        }
        Item { Layout.fillWidth: true }
        ActionButton { objectName: "practiceToLive"; text: "Whistle commands"; small: true; quiet: true; glyph: "right"; onClicked: root.shell.commandsPage(2) }
    }
    Section {
        visible: root.single
        id: practice
        gap: 12
        edge: root.testing ? S.accent : S.divider
        RowLayout {
            Layout.fillWidth: true
            ColumnLayout {
                Layout.fillWidth: true; spacing: 5
                Copy {
                    Layout.fillWidth: true; size: 13; wrapMode: Text.Wrap; color: S.sub
                    text: root.testing ? "Mic only. Esc stops the test." :
                        (root.shell.activeCapture ? "The test stops the camera, voice and Control. " : "") +
                        "Match the example with your mic for up to " + root.settings.seconds + " seconds. The line rises with pitch. Gaps are pauses."
                }
            }
            ActionButton {
                objectName: "whistleTest"
                glyph: root.testing ? "stop" : "mic"
                text: root.testing ? "Stop test" : "Test pattern"
                primary: !root.testing; danger: root.testing
                enabled: !root.prefs.review
                onClicked: if (root.testing) root.coach.finish(); else root.coach.start()
            }
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 10
            Copy { text: root.example ? "Example" : root.testing ? "Live pitch" : "Last attempt"; size: 13; strong: true; color: S.sub }
            Picker {
                objectName: "whistleExample"
                visible: root.example
                Accessible.name: "Whistle example"
                model: root.examples.map(p => p === "rise" ? "Rising glide" : p === "fall" ? "Falling glide" : S.tune(p))
                currentIndex: root.examples.indexOf(root.selected)
                onActivated: i => root.selected = root.examples[i]
                implicitWidth: 180; implicitHeight: 36
            }
            ActionButton {
                objectName: "playWhistle"
                visible: root.example && root.settings.player
                enabled: !root.mic && !root.result.error
                text: "Play"; small: true; glyph: "play"
                onClicked: root.coach.play(root.selected)
            }
            ActionButton {
                objectName: "clearWhistle"
                visible: root.recorded && !root.testing
                small: true; quiet: true; text: "Clear"; glyph: "close"
                help: "Clear results and return to examples"
                onClicked: root.coach.clearTest()
            }
            Item { Layout.fillWidth: true }
            Copy {
                Layout.fillWidth: false; size: 13; color: S.sub
                text: root.result.hz ? (root.result.notes.length && !["rise","fall","arch","dip"].includes(root.heard) ? root.result.notes.length + (root.result.notes.length === 1 ? " note   ·   " : " notes   ·   ") : "") +
                        (root.result.duration / 1000).toFixed(2) + " s" : ""
            }
        }
        WhistlePlot {
            objectName: "pitchPlot"
            Layout.fillWidth: true; Layout.preferredHeight: root.shell.height < 650 ? 106 : 145
            result: root.result
        }
        RowLayout {
            Layout.fillWidth: true
            Copy {
                objectName: "whistleFeedback"
                Layout.fillWidth: true; size: 13; wrapMode: Text.Wrap
                text: root.guidance; color: root.heard && !root.example ? S.accent : S.sub
            }
            Copy {
                visible: !root.example && !!root.result.hz
                text: (root.result.hz || 0) + " Hz"; strong: true; color: S.accent
            }
        }
        RowLayout {
            visible: !root.testing
            Layout.fillWidth: true; spacing: 6
            ActionButton {
                objectName: "assignHeard"
                visible: !!root.tune; text: "Use last tune"; glyph: "plus"; small: true
                onClicked: root.shell.assignTune(root.tune)
            }
        }
        WhistleReview {
            visible: root.testing || root.recorded
            coach: root.coach; settings: root.settings
            reference: root.selected; choices: root.examples
            onSelectPattern: pattern => root.selected = pattern
        }
    }
    Section {
        id: tuning
        visible: root.manual && !root.testing
        heading: "Pitch & timing"
        description: root.coach.draft.stage ? "Changing pitch or timing here discards the unfinished calibration." :
            "Choose a comfortable range. A wider range can also pick up more background sounds."
        ScaleRow {
            title: "Lowest pitch"; suffix: " Hz"; key: "whistle.low_hz"
            low: 500; high: root.settings.high_hz - 500; step: 50; current: root.settings.low_hz
        }
        ScaleRow {
            title: "Highest pitch"; suffix: " Hz"; key: "whistle.high_hz"
            low: root.settings.low_hz + 500; high: 5000; step: 50; current: root.settings.high_hz
        }
        ScaleRow {
            title: "Final pause"; key: "whistle.pause_ms"
            detail: "Shorter gaps join notes. A longer pause finishes the melody."
            low: 256; high: 800; step: 32; current: root.settings.pause_ms
        }
        OptionRow {
            title: "Quick notes"
            detail: "For short, distinct chirps. Try notes of 0.1–0.3 s instead of 0.2–0.4 s."
            Toggle {
                objectName: "quickNotes"; Accessible.name: "Quick notes"
                checked: root.settings.quick_notes
                onToggled: desk.edit("whistle.quick_notes", checked)
            }
        }
        RowLayout {
            Layout.fillWidth: true
            ActionButton {
                objectName: "findRange"; text: "Guided calibration"; small: true; glyph: "Calibration"
                onClicked: { root.single = root.manual = false; root.contentY = 0 }
            }
            ActionButton { text: "Microphone settings"; small: true; quiet: true; onClicked: root.shell.settings(0) }
        }
    }
}
