import QtQuick

Picker {
    id: root
    required property var actions
    Accessible.name: "Gesture action"
    model: actions.map(c => c.name)
    sections: actions.map(c => {
        if (["ignore", "confirm", "cancel"].includes(c.id)) return "Control"
        if (["pause", "play"].includes(c.id)) return "Media"
        if (c.id.startsWith("workspace_")) return "Workspaces"
        return "Windows"
    })
}
