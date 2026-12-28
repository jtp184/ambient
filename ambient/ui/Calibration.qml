import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: root
    required property var shell
    spacing: 16
    function choosePhrase(phrase) { if (phrase) voice.selected = phrase }
    function tryWhistle(pattern, range) { whistles.choose(pattern, range) }
    function showGazeStep() { gaze.showStep() }
    Tabs {
        guided: root.shell.guided
        prefix: "calibrate"
        names: ["Gaze", "Voice", "Whistles", "Hands", "Keyboard", "Actions"]
        index: root.shell.calibrationIndex
        onChoose: i => root.shell.calibrate(i)
    }
    StackLayout {
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 0
        currentIndex: root.shell.calibrationIndex
        GazeCalibration { id: gaze; shell: root.shell }
        VoiceCalibration { id: voice; shell: root.shell }
        WhistlePractice { id: whistles; shell: root.shell }
        HandCalibration { shell: root.shell }
        KeyCheck { shell: root.shell }
        ActionCalibration { shell: root.shell }
    }
}
