import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "Style.js" as S

// One scrollable library alongside a separately scrolling editor.
Rectangle {
    id: root
    required property var entries
    required property var groups
    required property string selected
    property bool gestures: false
    readonly property var filters: gestures ? ["All", "Custom", "Built-in", "On", "Off"] :
        ["All", "Custom", "Built-in", "Edited", "On", "Off", "Detected"]
    readonly property string filter: filters[status.currentIndex] || "All"
    readonly property string query: search.text.trim().toLowerCase()
    readonly property bool compact: height < 375
    readonly property string categoryName: groups[category.currentIndex - 1] || ""
    readonly property var matches: entries.filter(p => {
        if (category.currentIndex > 0 && p.group !== groups[category.currentIndex - 1]) return false
        if (filter === "On" && !p.enabled || filter === "Off" && p.enabled ||
            filter === "Custom" && !p.custom || filter === "Built-in" && (p.custom || p.detected) ||
            filter === "Edited" && !p.changed || filter === "Detected" && !p.detected) return false
        return !query || (p.name + " " + p.detail + " " + p.group).toLowerCase().includes(query)
    })
    signal choose(var entry)
    signal toggleEntry(string key, bool on)
    signal restore(string key)
    signal toggleMatches(var keys, bool on)
    Shortcut {
        sequence: "Ctrl+F"; enabled: root.visible; autoRepeat: false
        onActivated: { search.forceActiveFocus(); search.selectAll() }
    }
    function startList() {
        if (!list) return
        list.currentIndex = -1
        list.positionViewAtBeginning()
    }
    onQueryChanged: startList()
    onFilterChanged: startList()
    onCategoryNameChanged: startList()
    function reset(value = "") {
        category.currentIndex = 0
        status.currentIndex = 0
        search.text = value
        startList()
    }
    Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 0
    Layout.preferredWidth: 380; Layout.minimumWidth: 238
    radius: 13; color: S.surface; border.color: S.divider
    ColumnLayout {
        anchors.fill: parent; anchors.margins: root.width < 300 ? 10 : 14
        spacing: root.compact ? 6 : 10
        RowLayout {
            Layout.fillWidth: true
            Field {
                id: search
                objectName: root.gestures ? "searchGestures" : "searchPhrases"
                Accessible.name: placeholderText
                placeholderText: root.gestures ? "Search poses or actions" : "Search phrases or actions"
                Layout.fillWidth: true; implicitWidth: 1; implicitHeight: root.compact ? 32 : 36
                onAccepted: if (root.matches.length) root.choose(root.matches[0])
                Keys.onDownPressed: {
                    if (list.count) { list.currentIndex = 0; list.forceActiveFocus(Qt.TabFocusReason) }
                }
            }
            ActionButton {
                visible: !!search.text; small: true; quiet: true; glyph: "close"; help: "Clear search"
                onClicked: search.clear()
            }
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 6
            Picker {
                id: category
                objectName: root.gestures ? "gestureGroup" : "phraseGroup"
                Accessible.name: "Filter by category"
                model: [root.gestures ? "All hands" : "All actions", ...root.groups]
                Layout.fillWidth: true; implicitHeight: 34; implicitWidth: 130
            }
            Picker {
                id: status
                objectName: root.gestures ? "gestureStatus" : "phraseStatus"
                Accessible.name: "Filter by source or status"
                model: root.filters
                Layout.fillWidth: true; implicitHeight: 34; implicitWidth: 104
            }
        }
        ListView {
            id: list
            objectName: root.gestures ? "gestureList" : "phraseList"
            Layout.fillHeight: true; Layout.minimumHeight: 0; Layout.fillWidth: true
            boundsBehavior: Flickable.StopAtBounds
            clip: true; spacing: 3; currentIndex: -1
            // A fresh state snapshot must not jump to the top on every edit.
            model: root.matches.length
            keyNavigationEnabled: true
            Keys.onReturnPressed: if (currentIndex >= 0) root.choose(root.matches[currentIndex])
            ScrollBar.vertical: ScrollBar { policy: list.contentHeight > list.height ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff }
            delegate: Rectangle {
                id: row
                required property int index
                readonly property var modelData: root.matches[index] || ({id:"", name:"", detail:"", enabled:false})
                readonly property string key: modelData.id
                readonly property bool selected: root.selected === key
                width: Math.max(0, list.width - 9); height: root.compact ? 48 : 58; radius: 8
                color: selected ? S.wash : open.hovered ? S.raised : "transparent"
                border.color: open.visualFocus || list.activeFocus && list.currentIndex === index ? S.accent : "transparent"
                RowLayout {
                    anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 8
                    spacing: 4
                    ItemDelegate {
                        id: open
                        objectName: (root.gestures ? "pose-" : "edit-") + row.key
                        Accessible.name: row.modelData.name + ", " + row.modelData.detail
                        Layout.fillWidth: true; Layout.fillHeight: true
                        implicitWidth: 1; padding: 0
                        hoverEnabled: true
                        onClicked: root.choose(row.modelData)
                        background: Item {}
                        contentItem: ColumnLayout {
                            spacing: 2
                            Copy {
                                Layout.fillWidth: true; Layout.alignment: Qt.AlignBottom; strong: true
                                text: row.modelData.name; color: row.selected ? S.accent : row.modelData.enabled ? S.text : S.dim
                            }
                            Copy {
                                Layout.fillWidth: true; Layout.alignment: Qt.AlignTop
                                text: row.modelData.detail; color: S.sub; size: 12
                            }
                        }
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                    }
                    ActionButton {
                        objectName: "reset-" + row.key
                        visible: !root.gestures && row.modelData.changed && !row.modelData.removable
                        small: true; quiet: true; glyph: "undo"; help: "Restore inherited phrase"
                        onClicked: root.restore(row.key)
                    }
                    Toggle {
                        objectName: (root.gestures ? "enablePose-" : "enable-") + row.key
                        visible: !root.gestures || row.modelData.action !== "ignore"
                        Accessible.name: "Enable " + row.modelData.name
                        checked: row.modelData.enabled
                        onToggled: root.toggleEntry(row.key, checked)
                    }
                    Glyph {
                        visible: root.gestures && row.modelData.action === "ignore"; width: 16
                        name: "right"
                        color: row.selected ? S.accent : S.dim
                    }
                }
            }
            Copy {
                visible: !list.count
                anchors.centerIn: parent; width: parent.width - 20
                wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter
                text: "No matches. Try a different search or filter."; color: S.sub
            }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: S.divider }
        RowLayout {
            Layout.fillWidth: true; spacing: 0
            Copy {
                Layout.fillWidth: true; color: S.dim; size: 12
                text: root.matches.length + " of " + root.entries.length
            }
            ActionButton {
                id: bulk; objectName: "bulkPhrases"
                visible: !root.gestures && root.matches.length > 1
                readonly property bool enable: root.matches.every(p => !p.enabled)
                small: true; quiet: true
                text: (enable ? "Enable " : "Disable ") + root.matches.length
                help: "Change all matching phrases in this scope"
                onClicked: confirm.open()
                Prompt {
                    id: confirm
                    heading: bulk.text + " phrases?"
                    Copy { Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub; text: "This changes every phrase matching the current filters, including those off screen." }
                    RowLayout {
                        Layout.fillWidth: true
                        Item { Layout.fillWidth: true }
                        ActionButton { text: "Cancel"; small: true; onClicked: confirm.close() }
                        ActionButton {
                            objectName: "applyBulkPhrases"
                            text: bulk.text; small: true; primary: true
                            onClicked: { confirm.close(); root.toggleMatches(root.matches.map(p => p.id), bulk.enable) }
                        }
                    }
                }
            }
        }
    }
}
