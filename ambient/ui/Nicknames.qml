import QtQuick
import QtQuick.Layouts
import "Style.js" as S

ColumnLayout {
    id: root
    required property var prefs
    property bool setup: false
    function savePending() {
        if (!nickname.text.trim()) return true
        if (!add.enabled || !desk.alias(group, nickname.text, destinations[target.currentIndex].id)) return false
        nickname.clear()
        return true
    }
    readonly property string group: kind.currentIndex === 0 ? "outputs" : "workspaces"
    readonly property var aliases: prefs.vocabulary[group] || {}
    Layout.fillWidth: true
    spacing: 10
    readonly property bool displays: group === "outputs"
    readonly property var active: {
        const phrases = {}
        if (visible) for (const entry of prefs.phrases)
            if (entry.enabled) phrases[entry.phrase] = entry.target
        return phrases
    }
    function displayNames(label) {
        const names = []
        for (const [name, destination] of Object.entries(prefs.displayNames)) {
            if (destination !== label) continue
            const focus = [name, "the " + name].find(n => active["focus " + n] === "focus " + label)
            const move = [name, "the " + name].find(n => active["move this to " + n] === "move this to " + label)
            if (focus && focus === move) names.push(focus)
            else {
                if (focus) names.push("Focus " + focus)
                if (move) names.push("Move this to " + move)
            }
        }
        return names
    }
    readonly property var destinations: displays ? prefs.screens.map(s => ({id:s.label, name:S.label(s.label)})) :
        prefs.workspaces
    Section {
        heading: "Add a nickname"
        gap: 12
        RowLayout {
            Layout.fillWidth: true; spacing: 8
            Picker {
                id: kind; objectName: "aliasKind"
                Accessible.name: "Nickname for"
                implicitWidth: 132; model: ["Display", "Workspace"]
                currentIndex: root.setup ? 1 : 0
                onActivated: target.currentIndex = 0
            }
            Field {
                id: nickname; objectName: "alias"
                Accessible.name: "Spoken name"
                Layout.fillWidth: true; maximumLength: 64
                placeholderText: kind.currentIndex === 0 ? "Big screen" : "Research"
                onAccepted: if (add.enabled) add.clicked()
            }
            Glyph { name: "arrow"; width: 17 }
            Picker {
                id: target; objectName: "aliasTarget"
                Accessible.name: "Destination"
                implicitWidth: root.width > 690 ? 175 : 108
                model: root.destinations.map(item => item.name)
            }
            ActionButton {
                id: add; objectName: "addAlias"
                small: true; text: "Add"
                enabled: !!nickname.text.trim() && !!target.currentText
                onClicked: root.savePending()
            }
        }
        Copy {
            Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub; size: 13
            readonly property string words: nickname.text.trim() || nickname.placeholderText
            text: kind.currentIndex === 0 ? "Adds “Focus " + words + "” and “Move this to " + words + "”, with and without “the”." :
                "Adds “Workspace " + words + "”."
        }
        Repeater {
            model: root.visible ? Object.keys(root.aliases) : []
            RowLayout {
                required property string modelData
                readonly property bool local: Object.keys(root.prefs.explicit[root.group] || {}).includes(modelData)
                Layout.fillWidth: true
                Copy { Layout.fillWidth: true; wrapMode: Text.Wrap; text: modelData + "   →   " + root.aliases[modelData] }
                Copy { visible: !parent.local; text: "From Base"; color: S.dim; size: 12 }
                ActionButton {
                    visible: parent.local; small: true; glyph: "close"; help: "Remove nickname"
                    onClicked: desk.alias(root.group, parent.modelData, "")
                }
            }
        }
    }
    Section {
        gap: 13
        RowLayout {
            Layout.fillWidth: true
            Copy { Layout.fillWidth: true; text: "Available automatically"; strong: true; size: 17 }
            ActionButton {
                text: "Refresh"; small: true; glyph: "refresh"
                objectName: "refreshNames"
                onClicked: desk.refreshDestinations()
            }
        }
        Copy {
            Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub
            text: root.displays ? "Say “Focus” or “Move this to” followed by a display name. Your saved names take priority." :
                "Say “Workspace” followed by a number or an unambiguous i3 name. Workspaces 1–10 are included by default."
        }
        Repeater {
            model: root.displays ? root.prefs.screens : root.prefs.workspaces
            ColumnLayout {
                required property var modelData
                readonly property var labels: {
                    if (root.displays) return root.displayNames(modelData.label)
                    const target = "workspace " + modelData.id
                    const names = /^\d+$/.test(modelData.id) ? [modelData.id] : []
                    if (modelData.word) names.push(modelData.word)
                    if (modelData.alias) names.push(modelData.alias)
                    return names.filter(name => root.active["workspace " + name] === target)
                                .map(name => "Workspace " + name)
                }
                Layout.fillWidth: true; spacing: 9
                Rectangle { Layout.fillWidth: true; height: 1; color: S.divider }
                RowLayout {
                    Layout.fillWidth: true; spacing: 18
                    Copy { Layout.preferredWidth: Math.min(root.width * 0.25, 180); wrapMode: Text.Wrap; text: modelData.name; strong: true }
                    Copy {
                        Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub
                        objectName: "spokenNames-" + (root.displays ? modelData.label : modelData.id)
                        text: labels.join("   ·   ") || "No active names"
                    }
                }
            }
        }
    }
}
