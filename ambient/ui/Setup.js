.pragma library

// Keep the next step and its label together across Workspace, Setup and Calibration.
function camera(p) {
    function step(action, title, detail, button, glyph) {
        return {action, title, detail, button, glyph}
    }
    if (p.camera === "starting")
        return step("stop", "Starting camera", "Keep both eyes in view while the model loads.", "Cancel", "close")
    if (p.camera === "on") {
        if (p.review)
            return step("calibration", "Your results are ready", "Review the five checks on each display before saving.", "View results", "Calibration")
        if (!p.calibrated)
            return step("calibration", "Calibrate your gaze", "Check your eyes in the mirror, then follow the dots.", "Set up gaze", "Calibration")
        if (p.feedback.target !== "os")
            return step("profiles", "Desktop commands paused", "Choose a profile with the OS target to try desktop commands.", "Profiles", "profile")
        if (!p.canRequest)
            return step("calibration", "Preview only", "Try a detailed pass to improve your calibration.", "Review accuracy", "Calibration")
        return step("calibration", "Gaze calibrated", "You can check accuracy again or practice on a grid.", "Calibration", "Calibration")
    }
    if (!p.layoutOK)
        return step("displays", "Displays changed", "Review your display layout before starting the camera.", "Review displays", "display")
    if (p.level < 2)
        return step("tracking", "Camera disabled", "Choose Watching or Attentive in Tracking to use gaze.", "Open tracking", "Settings")
    if (p.download === "gaze")
        return step("cancel-download", "Getting the gaze model", p.progress, "Cancel", "close")
    if (p.models.gaze === "missing")
        return step("get-gaze", "Get the face model", "Download 3.8 MB once. The camera stays off until you start it.", "Get gaze model", "download")
    if (p.models.gaze !== "ready")
        return step("models", "Check the gaze model", "Check access to the model and verify the file in Devices.", "Review files", "Settings")
    if (p.options.camera !== "auto" && !p.cameras.some(c => [c.path, c.id].includes(p.options.camera)))
        return step("devices", "Saved camera disconnected", "Reconnect it or choose another camera in Devices.", "Choose camera", "camera")
    if (!p.cameras.length)
        return step("refresh", "Connect your camera", "Plug in a webcam or try Notes and whistles without one.", "Refresh devices", "refresh")
    return step("camera", "Start in Preview", "Check the camera mirror and follow the dots. Looking alone never moves your pointer.", "Start camera", "camera")
}
