import QtQuick

// The desktop, practice board and display map all follow the same live hold.
CalibrationReticle {
    property var marker: ({})
    width: 38
    highContrast: true
    status: marker.status || "aim"
    progress: marker.progress || 0
    opacity: marker.opacity ?? 1
}
