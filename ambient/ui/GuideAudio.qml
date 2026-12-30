import QtQuick

ActionButton {
    id: root
    required property bool audible
    property bool compact: false
    property bool shortcutActive: false
    objectName: "guideAudio"
    small: true
    glyph: audible ? "speaker" : "speakerOff"
    text: compact ? "" : audible ? "Mute" : "Unmute"
    Accessible.name: audible ? "Mute calibration audio" : "Unmute calibration audio"
    help: (audible ? "Mute" : "Enable") + " spoken instructions and success sounds" +
        (shortcutActive ? " (M)" : "")
    onClicked: desk.edit("feedback.calibration_audio", !audible)
    Shortcut {
        sequence: "M"
        enabled: root.shortcutActive
        autoRepeat: false
        onActivated: root.click()
    }
}
