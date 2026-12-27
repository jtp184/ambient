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
    function jump(item) {
        contentY = Math.max(0, Math.min(item.y, contentHeight - height))
    }
    function loadTune(tune) {
        if (tune) editor.load(tune, "")
        revealTune.restart()
    }
    Timer { id: revealTune; interval: 1; onTriggered: root.jump(editor) }
    onVisibleChanged: if (visible) contentY = 0
    RowLayout {
        Layout.fillWidth: true
        ActionButton { objectName: "practiceWhistles"; text: "Calibrate"; glyph: "mic"; small: true; onClicked: root.shell.tryWhistle("") }
        ActionButton { objectName: "toMelodies"; text: "Melodies"; small: true; quiet: true; onClicked: root.jump(editor) }
        ActionButton { objectName: "toRange"; text: "Pitch & timing"; small: true; quiet: true; onClicked: root.shell.tryWhistle("", true) }
    }
    Section {
        visible: !root.testing
        OptionRow {
            title: "Live whistles"
            detail: !root.allowed ? "Disabled in this profile." :
                !root.configured ? "" : !root.prefs.whistleConfirm ? "Whistles can act immediately in Control. Review Settings → Safety." :
                !root.prefs.canRequest ? "Save a usable gaze calibration before going live." :
                "Choose a mic mode in the bottom bar."
            Toggle {
                objectName: "liveWhistles"; Accessible.name: "Live whistles"
                enabled: root.allowed; checked: root.configured
                onToggled: desk.edit("desktop.whistle", checked)
            }
        }
        OptionRow {
            title: "Recognize"
            detail: "Glides and bends use one breath. Melodies use separate notes."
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
            detail: "Show matching tunes and the final pause after two notes."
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
                    onClicked: root.shell.tryWhistle(modelData)
                }
                Picker {
                    objectName: modelData + "Meaning"
                    Accessible.name: S.label(modelData) + " glide"
                    readonly property var values: root.settings.bends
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
    }
    MelodyEditor {
        id: editor
        objectName: "melodies"
        visible: !root.testing
        prefs: root.prefs
        lastTune: root.trace.lastTune || ""
        onReveal: root.jump(editor)
        onRehearse: pattern => root.shell.tryWhistle(pattern)
    }
}
