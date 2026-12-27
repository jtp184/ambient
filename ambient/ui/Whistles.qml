import QtQuick
import QtQuick.Layouts
import "Style.js" as S

ColumnLayout {
    id: root
    spacing: 12
    objectName: "whistlePage"
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var settings: prefs.whistle
    readonly property bool allowed: prefs.triggers.includes("whistle")
    readonly property bool configured: allowed && prefs.options.whistle
    readonly property bool bends: settings.mode === "bends"
    readonly property bool tunes: settings.mode !== "glides"
    readonly property bool listening: configured && shell.micOn && !prefs.oneCommand &&
        !shell.audio.blocked && (shell.whistlesOnly || shell.voice)
    readonly property string status: !allowed ? "Disabled in this profile" :
        !configured ? "Off" : !prefs.canRequest ? "Needs a calibrated camera" :
        shell.audio.blocked ? "Paused during playback" :
        prefs.mic === "starting" ? "Starting mic…" :
        !listening ? "Ready   ·   Mic off" :
        shell.live.listening || shell.live.armed ? "Listening for speech" :
        prefs.control ? "Listening   ·   Control" : "Listening   ·   Preview"
    readonly property string profile: prefs.profile
    readonly property var bindings: settings.commands.filter(c => settings.patterns[c.id])
    readonly property int shown: collection < 0 ? (bindings.length ? 0 : 1) : collection
    readonly property var chart: shown === 1 ? settings.starters : shown === 2 ? settings.sixNotes : settings.patterns
    readonly property var rows: settings.commands.filter(c => chart[c.id])
    property int collection: -1
    property bool editing: false
    property real previousY: 0
    function loadTune(tune, key = "") {
        previousY = scroller.contentY
        editor.load(tune, key)
        editing = true
        scroller.contentY = 0
    }
    function showList(saved) {
        editing = false
        if (saved) collection = 0
        Qt.callLater(() => {
            scroller.contentY = Math.max(0, Math.min(saved ? library.y : previousY, scroller.contentHeight - scroller.height))
        })
    }
    onProfileChanged: {
        editing = false
        collection = -1
        scroller.contentY = 0
    }
    onVisibleChanged: if (visible && scroller) scroller.contentY = 0

    RowLayout {
        visible: !root.editing
        Layout.fillWidth: true; Layout.rightMargin: 13; spacing: 12
        Toggle {
            objectName: "liveWhistles"; Accessible.name: "Live whistles"
            enabled: root.allowed; checked: root.configured
            onToggled: desk.edit("desktop.whistle", checked)
        }
        ColumnLayout {
            Layout.fillWidth: true; spacing: 3
            Copy { text: "Live whistles"; strong: true }
            Copy {
                objectName: "whistleStatus"
                Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13
                color: root.listening ? S.accent : S.sub; text: root.status
            }
        }
        Picker {
            objectName: "whistleMode"; Accessible.name: "Whistle mode"
            readonly property var values: ["glides","both","melodies","bends"]
            model: ["Glides only","Glides + melodies","Melodies only","Bends + melodies"]
            currentIndex: values.indexOf(root.settings.mode)
            onActivated: i => desk.edit("whistle.mode",values[i])
        }
        ActionButton {
            objectName: "newMelody"; text: "New melody"; glyph: "plus"
            primary: true; small: true; onClicked: root.loadTune("")
        }
    }
    WhistleMatch {
        Layout.rightMargin: 13
        shell: root.shell
        visible: !root.editing && !!pattern
        onAssign: pattern => root.loadTune(pattern)
    }
    PageScroll {
        id: scroller
        objectName: "whistleLibrary"
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 0
        Section {
            visible: !root.editing && root.settings.mode !== "melodies"
            inset: 16; gap: 12
            heading: (root.bends ? "Bends" : "Glides") + "   ·   One breath"
            Repeater {
                model: root.bends ? ["arch", "dip"] : ["rising", "falling"]
                RowLayout {
                    id: shape
                    required property string modelData
                    readonly property string pattern: modelData === "rising" ? "rise" : modelData === "falling" ? "fall" : modelData
                    readonly property string label: S.whistleLabel(pattern)
                    readonly property var meaning: S.whistleBinding(root.settings, pattern)
                    Layout.fillWidth: true; spacing: 14
                    WhistleCue {
                        pattern: shape.pattern
                        Layout.preferredWidth: root.width < 650 ? 52 : 76; Layout.preferredHeight: 32
                        tint: shape.meaning.assigned ? S.accent : S.dim
                    }
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 3
                        Copy { Layout.fillWidth: true; text: shape.label; strong: true }
                        Copy {
                            objectName: shape.modelData + "Effect"
                            Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub; size: 12
                            text: shape.meaning.use
                        }
                    }
                    Glyph { name: "right"; width: 16; color: S.dim }
                    Picker {
                        objectName: shape.modelData + "Meaning"
                        Accessible.name: shape.label + " action"
                        readonly property var values: root.settings.bends
                        model: values.map(k => k === "ignore" ? "Ignore" : root.settings.commands.find(c => c.id === k).name)
                        currentIndex: values.indexOf(root.settings[shape.modelData])
                        onActivated: i => desk.edit((root.bends ? "whistle." : "controls.") + shape.modelData, values[i])
                    }
                    ActionButton {
                        objectName: "try-" + shape.modelData
                        text: "Try"; small: true; quiet: true
                        help: "Practice " + shape.label.toLowerCase()
                        onClicked: root.shell.tryWhistle(shape.pattern)
                    }
                }
            }
        }
        Section {
            id: library
            visible: !root.editing
            inset: 16; gap: 12
            RowLayout {
                Layout.fillWidth: true
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 4
                    Copy { text: "Melodies"; size: 17; strong: true }
                    Copy {
                        objectName: "melodyStatus"
                        Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13
                        color: root.tunes ? S.sub : S.amber
                        text: !root.tunes ? "Off in Glides only" : !root.bindings.length ? "No melodies assigned" :
                              "Pause between notes to separate them."
                    }
                }
                Picker {
                    objectName: "melodySet"
                    Accessible.name: "Browse melodies"
                    // Keep the model stable. Replacing it resets the selection to
                    // the first row, even when we're still browsing a preset.
                    model: ["Assigned", "Short tunes", "Six notes"]
                    displayText: currentIndex === 0 ? "Assigned (" + root.bindings.length + ")" : currentText
                    currentIndex: root.shown
                    onActivated: i => root.collection = i
                }
                ActionButton {
                    objectName: "addStarters"
                    visible: !root.bindings.length && root.shown !== 0
                    text: "Assign all " + root.rows.length; small: true
                    onClicked: {
                        desk.whistles.starters(root.shown === 2)
                        root.collection = -1
                    }
                }
            }
            OptionRow {
                visible: root.tunes && !!root.bindings.length
                title: "Show matches as I whistle"
                Toggle {
                    objectName: "whistleGuidance"; Accessible.name: "Show matches as I whistle"
                    checked: root.settings.guidance
                    onToggled: desk.edit("whistle.guidance", checked)
                }
            }
            Copy {
                visible: root.shown !== 0 || !root.rows.length
                Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13; color: S.sub
                text: root.shown ? "Presets   ·   Try a tune to edit or assign it." :
                                   "Choose a preset or create a melody."
            }
            Repeater {
                model: root.rows.length
                ColumnLayout {
                    id: row
                    required property int index
                    readonly property var command: root.rows[index] || ({id:"", name:"", use:""})
                    readonly property string tune: root.chart[command.id] || ""
                    readonly property bool assigned: root.settings.patterns[command.id] === tune
                    Layout.fillWidth: true; spacing: 11
                    Rectangle { Layout.fillWidth: true; height: 1; color: S.divider }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 12
                        TuneLine { pattern: row.tune; Layout.preferredWidth: root.width < 650 ? 66 : 90 }
                        Copy {
                            Layout.fillWidth: true; Layout.preferredWidth: 200
                            text: S.tune(row.tune); strong: true; color: S.accent; wrapMode: Text.Wrap
                        }
                        Glyph { name: "right"; width: 16; color: S.dim }
                        ColumnLayout {
                            Layout.fillWidth: true; Layout.preferredWidth: 172; spacing: 3
                            Copy { Layout.fillWidth: true; text: row.command.name; strong: true; wrapMode: Text.Wrap }
                            Copy {
                                objectName: "melodyEffect-" + row.command.id
                                Layout.fillWidth: true; wrapMode: Text.Wrap; size: 12; color: S.sub
                                text: !row.assigned ? "Preset" : root.tunes ? row.command.use : "Off in this mode"
                            }
                        }
                        ActionButton {
                            objectName: "loadMelody-" + row.command.id
                            small: true; text: root.shown === 0 ? "Edit" : "Try"
                            help: "Edit " + row.command.name
                            onClicked: root.loadTune(row.tune, row.command.id)
                        }
                        ActionButton {
                            objectName: "removeMelody-" + row.command.id
                            visible: root.shown === 0
                            glyph: "close"; small: true; quiet: true
                            help: "Remove melody for " + row.command.name
                            onClicked: desk.whistles.bind(row.command.id, "")
                        }
                    }
                }
            }
        }
        MelodyEditor {
            id: editor
            objectName: "melodies"
            visible: root.editing
            prefs: root.prefs
            lastTune: desk.whistles.trace.lastTune || ""
            onCloseEditor: saved => root.showList(saved)
            onRehearse: pattern => root.shell.tryWhistle(pattern)
        }
    }
}
