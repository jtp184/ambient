import QtQuick
import QtQuick.Layouts
import "Style.js" as S

ColumnLayout {
    id: root
    required property var prefs
    readonly property string group: kind.currentIndex === 0 ? "outputs" : "workspaces"
    readonly property var aliases: prefs.vocabulary[group] || {}
    Layout.fillWidth: true
    spacing: 10
    RowLayout {
        Layout.fillWidth: true; spacing: 8
        Picker {
            id: kind; objectName: "aliasKind"
            Accessible.name: "Nickname for"
            implicitWidth: 132; model: ["Display", "Workspace"]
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
            model: kind.currentIndex === 0 ? root.prefs.screens.map(s => s.label) :
                Array.from({length:10}, (_,i) => String(i+1))
        }
        ActionButton {
            id: add; objectName: "addAlias"
            small: true; text: "Add"
            enabled: !!nickname.text.trim() && !!target.currentText
            onClicked: if (desk.alias(root.group, nickname.text, target.currentText)) nickname.clear()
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
