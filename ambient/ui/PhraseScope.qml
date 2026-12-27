import QtQuick
import QtQuick.Layouts
import "Style.js" as S

ColumnLayout {
    id: root
    required property var prefs
    property bool testing: false
    property string prefix: "edit"
    readonly property bool editing: prefix === "edit"
    Layout.fillWidth: true; spacing: 8
    enabled: !testing
    RowLayout {
        Layout.fillWidth: true; spacing: 8
        Copy { visible: !root.editing || root.width > 520; text: "Application"; color: S.sub }
        Picker {
            objectName: root.prefix + "PhraseApp"
            Accessible.name: "Application for phrases"
            Layout.fillWidth: true; Layout.maximumWidth: 300
            model: ["All apps", ...root.prefs.phraseApps]
            currentIndex: root.prefs.phraseApps.indexOf(root.prefs.phraseApp) + 1
            onActivated: i => desk.selectPhraseApp(i ? model[i] : "")
        }
        ActionButton {
            objectName: root.prefix + "FindApps"
            text: root.editing && root.width < 410 ? "" : "Find apps"; small: true; glyph: "refresh"
            help: "List open applications in i3"
            enabled: root.prefs.i3Running
            onClicked: desk.scanApps()
        }
        ActionButton {
            id: add; objectName: root.prefix + "NewApp"
            visible: root.editing
            small: true; quiet: true; checkable: true
            glyph: checked ? "close" : "plus"; help: "Enter an application class"
            onClicked: if (checked) app.forceActiveFocus()
        }
    }
    RowLayout {
        visible: add.checked
        Layout.fillWidth: true
        Field {
            id: app; objectName: root.prefix + "AppClass"
            Layout.fillWidth: true; maximumLength: 128
            placeholderText: "Window class, e.g. Firefox"
            Accessible.name: "Application window class"
            onAccepted: if (use.enabled) use.clicked()
        }
        ActionButton {
            id: use; objectName: root.prefix + "ChooseApp"
            text: "Use app"; small: true; enabled: !!app.text.trim()
            onClicked: if (desk.selectPhraseApp(app.text)) { app.clear(); add.checked = false }
        }
    }
    Copy {
        visible: !!root.prefs.phraseApp
        Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub; size: 13
        text: "Live commands use these phrases when you look inside a " + root.prefs.phraseApp + " window. Other phrases carry over from All apps."
    }
}
