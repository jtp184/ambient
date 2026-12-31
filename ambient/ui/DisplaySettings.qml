import QtQuick
import QtQuick.Layouts
import "Style.js" as S

Section {
    id: root
    required property var prefs
    heading: "Displays"
    description: root.prefs.layoutOK ? "" : "The connected displays differ from your saved configuration."
    Repeater {
        model: root.prefs.screens
        OptionRow {
            required property var modelData
            title: S.label(modelData.label)
            glyph: "display"
            Copy { text: modelData.name + "   ·   " + modelData.width + " × " + modelData.height; color: S.sub }
        }
    }
    ActionButton { visible: !root.prefs.layoutOK; text: "Use this layout"; onClicked: desk.action("layout") }
}
