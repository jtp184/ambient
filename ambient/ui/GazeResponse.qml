import QtQuick
import QtQuick.Layouts

Section {
    id: root
    required property var prefs
    readonly property var opts: prefs.options
    heading: "Gaze response"
    gap: 16
    OptionRow {
        title: "Gaze marker"
        detail: "The ring closes when your gaze settles."
        Picker {
            objectName: "markerMode"; Accessible.name: "Gaze marker"
            model: ["While tracking", "During commands", "Off"]
            currentIndex: !root.opts.show_marker ? 2 : root.prefs.appearance.marker_on_demand ? 1 : 0
            onActivated: index => {
                const show = index !== 2
                if (show && root.prefs.appearance.marker_on_demand !== (index === 1))
                    desk.edit("appearance.marker_on_demand", index === 1)
                if (root.opts.show_marker !== show) desk.edit("desktop.show_marker", show)
            }
        }
    }
    ScaleRow {
        title: "Hold time"
        detail: "Increase this if glances settle too quickly."
        key: "desktop.dwell_ms"; low: 80; high: 1500; step: 20
        current: root.opts.dwell_ms
    }
    ScaleRow {
        title: "Smoothing"
        detail: "Higher values reduce jitter and add delay. Set to 0 to turn off glide and prediction."
        key: "desktop.smoothing_ms"; low: 0; high: 400; step: 10
        current: root.opts.smoothing_ms
    }
}
