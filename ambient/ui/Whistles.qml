import QtQuick
import QtQuick.Layouts
import "Style.js" as S

PageScroll {
    id: root
    objectName: "whistlePage"
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var settings: prefs.whistle
    readonly property var coach: desk.whistles
    readonly property var trace: coach.trace
    readonly property bool testing: shell.testing
    readonly property bool allowed: prefs.triggers.includes("whistle")
    readonly property bool configured: allowed && prefs.options.whistle
    readonly property bool bends: settings.mode === "bends"
    readonly property bool mic: prefs.mic !== "off"
    readonly property bool recorded: !!trace.trace && !!trace.trace.length
    readonly property bool example: !testing && !recorded
    property bool findRange: false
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
        return example && visible && options ? coach.preview(selected) : trace
    }
    readonly property string heard: result.pattern || ""
    readonly property string tune: trace.lastTune || ""
    readonly property string guidance: {
        if (!example) {
            if (findRange && testing)
                return "Hold each note steady. Wait a second between notes."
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
        return "Start in your range. Whistle " + (selected.split("-").length + 1) + " steady notes with a small gap between them. Pause to finish."
    }
    function jump(item) {
        item.forceActiveFocus(Qt.OtherFocusReason)
        contentY = Math.max(0, Math.min(item.y, contentHeight - height))
    }
    function showLive() { if (!testing) jump(livePanel) }
    onVisibleChanged: {
        if (!visible && testing) coach.finish()
        if (visible) contentY = 0
    }
    Section {
        id: practice
        gap: 12
        edge: root.testing ? S.accent : S.divider
        RowLayout {
            Layout.fillWidth: true
            ColumnLayout {
                Layout.fillWidth: true; spacing: 5
                Copy { Layout.fillWidth: true; strong: true; size: 18; text: root.testing ? "Practicing   ·   " + root.shell.live.testSeconds + "s" : "Practice whistles" }
                Copy {
                    Layout.fillWidth: true; size: 13; wrapMode: Text.Wrap; color: S.sub
                    text: root.testing ? "Mic only. Speech, camera and actions are off. Esc stops practice." :
                        (root.shell.activeCapture ? "Practice stops the camera, voice and Control. " : "") +
                        "Use your mic for " + root.settings.seconds + " seconds. No actions or saved audio."
                }
            }
            ActionButton {
                objectName: "whistleTest"
                glyph: root.testing ? "stop" : "mic"
                text: root.testing ? "Stop practice" : "Start practice"
                primary: !root.testing; danger: root.testing
                enabled: !root.prefs.review
                onClicked: if (root.testing) root.coach.finish(); else root.coach.start()
            }
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 10
            Copy { text: root.example ? "Example" : root.testing ? "Live pitch" : "Last attempt"; size: 13; strong: true; color: S.sub }
            Picker {
                id: sample; objectName: "whistleExample"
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
                help: "Clear practice results and return to examples"
                onClicked: root.coach.clear()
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
                onClicked: editor.load(root.tune, "")
            }
            ActionButton { objectName: "toLive"; text: "Live whistles"; small: true; quiet: true; onClicked: root.jump(livePanel) }
            ActionButton { objectName: "toMelodies"; text: "Melodies"; small: true; quiet: true; onClicked: root.jump(editor) }
            ActionButton { objectName: "toRange"; text: "Pitch & timing"; small: true; quiet: true; onClicked: root.jump(tuning) }
        }
    }
    WhistleReview {
        id: review
        visible: root.testing || root.recorded || root.findRange
        testing: root.testing
        coach: root.coach; settings: root.settings
        reference: root.selected; choices: root.examples
        findRange: root.findRange
        onSelectPattern: pattern => root.selected = pattern
        onChooseRange: enabled => root.findRange = enabled
    }
    Section {
        id: livePanel
        visible: !root.testing
        OptionRow {
            title: "Live whistles"
            detail: root.allowed ? S.whistleSummary(root.settings) + ". Whistled desktop actions always ask for confirmation." :
                "Disabled in this profile. Choose a profile that allows whistles to use them live."
            Toggle {
                objectName: "liveWhistles"; Accessible.name: "Live whistles"
                enabled: root.allowed; checked: root.configured
                onToggled: desk.edit("desktop.whistle", checked)
            }
        }
        OptionRow {
            title: "Recognize"
            detail: root.bends ? "Arch up and back, or dip down and back, in one breath. Both wait for a short pause." :
                    "Try Bends for a quick out-and-back whistle. Melodies use separate notes."
            Picker {
                objectName: "whistleMode"; Accessible.name: "Whistle mode"
                readonly property var values: ["glides","both","melodies","bends"]
                model: ["Glides only","Glides + melodies","Melodies only","Bends + melodies"]
                currentIndex: values.indexOf(root.settings.mode)
                onActivated: i => desk.edit("whistle.mode",values[i])
            }
        }
        OptionRow {
            visible: root.settings.mode !== "glides"
            title: "Guide me as I whistle"
            detail: "After two notes, show matching tunes, the next step and the final pause over your desktop."
            Toggle {
                objectName: "whistleGuidance"; Accessible.name: "Live melody guidance"
                checked: root.settings.guidance
                onToggled: desk.edit("whistle.guidance", checked)
            }
        }
        Repeater {
            model: root.bends ? ["arch","dip"] : ["rising","falling"]
            OptionRow {
                required property string modelData
                visible: root.settings.mode !== "melodies"
                title: S.label(modelData) + (root.bends ? "" : " glide")
                detail: root.bends ? (modelData === "arch" ? "Low to high to low" : "High to low to high") : ""
                ActionButton {
                    visible: root.bends
                    text: "Try"; small: true; quiet: true
                    objectName: "try-" + modelData
                    onClicked: {
                        root.coach.clear()
                        root.selected = modelData
                        root.findRange = false
                        root.jump(practice)
                    }
                }
                Picker {
                    objectName: modelData + "Meaning"
                    Accessible.name: S.label(modelData) + " glide"
                    readonly property var values: root.bends ? root.settings.bends : ["arm","cancel","ignore"]
                    model: values.map(k => k === "ignore" ? "Ignore" : root.settings.commands.find(c => c.id === k).name)
                    currentIndex: values.indexOf(root.settings[modelData])
                    onActivated: i => desk.edit((root.bends ? "whistle." : "controls.") + modelData, values[i])
                }
            }
        }
        Copy {
            visible: root.settings.mode !== "glides" && editor.empty
            Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13; color: S.amber
            text: "Assign a melody below to use it live."
        }
        Copy {
            visible: root.configured
            Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13; color: S.sub
            text: (!root.prefs.canRequest ? "Save a usable gaze calibration before going live. " : "") +
                (root.settings.mode === "glides" ?
                    "Glides can arm voice or cancel. Choose Use with voice for Speak once. To act with whistles alone, assign bends or melodies." :
                    "Whistles only skips speech recognition. For Speak once, choose Use with voice. Keep looking through the final pause.")
        }
        RowLayout {
            visible: root.configured
            Layout.fillWidth: true; spacing: 10
            ActionButton {
                visible: !root.mic && !root.prefs.canRequest
                text: "Camera setup"; small: true; glyph: "camera"; onClicked: root.shell.go("Setup")
            }
            ActionButton {
                objectName: "whistleMic"
                visible: root.mic || root.prefs.canRequest
                glyph: root.mic ? "stop" : "mic"; small: true
                text: root.mic ? "Turn off mic" : "Start whistles only"
                onClicked: desk.action(root.mic ? "mic-off" : "use-whistles")
            }
            ActionButton {
                visible: !root.mic && root.prefs.canRequest
                text: "Use with voice"; small: true; glyph: "voice"
                onClicked: root.shell.voiceAction()
            }
        }
    }
    MelodyEditor {
        id: editor
        objectName: "melodies"
        visible: !root.testing
        prefs: root.prefs
        lastTune: root.tune
        onReveal: root.jump(editor)
        onRehearse: pattern => {
            root.coach.clear()
            root.selected = pattern
            root.findRange = false
            root.jump(practice)
        }
    }
    Section {
        id: tuning
        visible: !root.testing
        heading: "Pitch & timing"
        description: "Choose a comfortable range. A wider range can also pick up more background sounds."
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
                objectName: "findRange"; text: "Find my range"; small: true; glyph: "voice"
                onClicked: { root.findRange = true; root.jump(practice) }
            }
            ActionButton { text: "Microphone settings"; small: true; quiet: true; onClicked: root.shell.settings(0) }
        }
    }
}
