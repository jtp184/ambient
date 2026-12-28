.pragma library

// Keep the next step and its label together across Workspace, Devices and Calibration.
function camera(p) {
    function step(action, title, detail, button, glyph) {
        return {action, title, detail, button, glyph}
    }
    if (p.camera === "starting")
        return step("stop", "Starting camera", "Keep both eyes in view while the model loads.", "Cancel", "close")
    if (p.camera === "on") {
        if (p.review)
            return step("calibration", "Your results are ready", "Review the accuracy checks on each display before saving.", "View results", "Calibration")
        if (!p.calibrated)
            return step("calibration", "Calibrate your gaze", "Check your eyes in the mirror, then follow the dots.", "Set up gaze", "Calibration")
        if (p.feedback.target !== "os")
            return step("profiles", "Desktop commands paused", "Choose a profile with the OS target to try desktop commands.", "Profiles", "profile")
        if (!p.canRequest)
            return step("calibration", "Preview only", "Check your camera alignment and recalibrate.", "Review accuracy", "Calibration")
        return step("calibration", "Gaze calibrated", "Review accuracy or practice pointing.", "Calibration", "Calibration")
    }
    if (!p.layoutOK)
        return step("displays", "Displays changed", "Review your display layout before starting the camera.", "Review displays", "display")
    if (p.level < 2)
        return step("tracking", "Camera disabled", "Choose Watching or Attentive in Tracking to use gaze.", "Open tracking", "Settings")
    if (p.download === "gaze")
        return step("cancel-download", "Getting the gaze model", p.progress, "Cancel", "close")
    if (p.models.gaze === "missing")
        return step("get-gaze", "Get the gaze model", "Download 3.8 MB once. The camera stays off until you start it.", "Get gaze model", "download")
    if (p.models.gaze !== "ready")
        return step("models", "Check the gaze model", "Check access to the model and verify the file in Devices.", "Review files", "Settings")
    if (p.options.camera !== "auto" && !p.cameras.some(c => [c.path, c.id].includes(p.options.camera)))
        return step("devices", "Saved camera disconnected", "Reconnect it or choose another camera in Devices.", "Choose camera", "camera")
    if (!p.cameras.length)
        return step("refresh", "Connect your camera", "Plug in a webcam and refresh devices.", "Refresh devices", "refresh")
    return step("camera", "Gaze tracking", "", "Start camera", "camera")
}

// Tour navigation only visits panes. Each cue names the real control the
// user can choose separately if they want to try this part of setup now.
function tour(index, shell, saved, practiced) {
    const p = shell.prefs
    const camera = shell.cameraStep
    function cue(title, detail, next, target = "", jump = "") {
        return { title, detail, next, target, jump }
    }
    if (p.control)
        return cue("Control is on", "Choose Preview above to follow the tour with desktop actions off.", "", "preview")
    if (index === 0) {
        if (shell.activeCapture)
            return cue("Welcome to Ambient", "Look at a target, then use a command to point or focus. Stay in Preview to practice without changing your desktop.", "Workspace")
        return cue("Welcome to Ambient",
            "Look at a target, then use a shortcut to move the pointer there. In Preview, you can practice without changing your desktop.", "Try demo")
    }
    if (index === 1) {
        if (!shell.activeCapture) {
            if (shell.demoPhase === "done")
                return cue("Demo complete",
                    "Next, see how to line up your eyes. The camera stays off until you choose Start camera.", "Set up gaze")
            if (shell.demoPhase === "cancelled")
                return cue("Move cancelled",
                    "You can cancel even after choosing a target. Try Point again or continue to gaze setup.", "Set up gaze")
            if (shell.demoPhase === "confirm")
                return cue("Check before you confirm",
                    "In practice, look back at the same spot to confirm. If you chose the wrong spot, cancel and aim again.", "Set up gaze")
            if (shell.demoPhase === "aim" || shell.demoPhase === "ready")
                return cue("Look at the square",
                    "The ring shows where you’re aiming. With a camera, it follows your eyes. Looking alone won’t move the pointer.", "Set up gaze")
            return cue("Try a camera-free demo",
                "Choose Point below. Watch the ring, then follow the prompts to choose and confirm a target. Esc cancels the move.", "Set up gaze")
        }
        if (!p.canRequest)
            return cue("Find your displays",
                "Workspace maps your screens. The ring will show where you’re looking once you’ve calibrated your gaze.", "Set up gaze")
        return cue("Check your aim in Preview",
            "Look from one corner of a display to another. The ring should follow. If it misses by a little, try Recenter in Gaze.", "Check gaze")
    }
    if (index === 2) {
        if (saved && !shell.camera) {
            if (shell.busy)
                return cue("Loading your calibration", "Keep your eyes in view while the camera starts.", "See practice")
            if (camera.action === "camera")
                return cue("Your calibration is saved", "Choose Start camera to try it again. Use the same camera position and framing.", "See practice", "cameraDock")
            return cue(camera.title, camera.detail, "See practice", "next")
        }
        if (saved)
            return p.canRequest ?
                cue("Calibration saved", "Look around your displays. When the ring follows your eyes, try a command in Preview.", "Practice") :
                cue("Calibration saved", camera.detail, "See practice", "next")
        if (p.review) {
            const usable = p.accuracy.some(a => a.grade !== "Preview")
            const worse = p.accuracy.some(a => a.regression)
            return cue("Check each display before saving",
                worse ? "One or more grades dropped. Compare the rows and choose Keep previous to keep your saved calibration." :
                usable ? "Pointer allows direct moves. Window uses the lens for pointing. Preview blocks actions. Save the results if they match your aim." :
                "All displays are Preview only. Check lighting and framing, then try again. No desktop actions are available yet.",
                "See practice", worse ? "discardMap" : usable ? "saveMap" : "retryMap", "Show grades")
        }
        if (!shell.camera) {
            if (shell.busy)
                return cue("Starting the camera", "Sit where you normally work. The mirror will show a mint marker over each eye.", "See practice")
            if (p.download === "gaze")
                return cue("Getting the gaze model", "When the download finishes, you can start the camera. You can also keep exploring with it off.", "See practice")
            if (camera.action === "get-gaze")
                return cue("How Ambient finds your eyes", "The gaze model runs on your computer. Choose Get gaze model below, or continue the tour without a camera.", "See practice", "align")
            if (camera.action !== "camera")
                return cue(camera.title, "Follow the camera instructions below. You can also finish the tour now and return to Calibration → Gaze later.", "See practice", "align")
            return cue("Teach Ambient where you look",
                "Choose Start camera above. Look for two mint eye markers in the mirror. Your camera images stay on this computer.", "See practice", "cameraDock")
        }
        if (p.calibrated) {
            if (p.canRequest)
                return cue("A saved calibration is ready",
                    "Use Check again if you’ve moved your camera or chair. Otherwise, go straight to Practice.", "Practice", "checkMap", "Show checks")
            if (camera.action === "profiles")
                return cue(camera.title, camera.detail, "See practice")
            return cue("Improve your calibration", "These results only allow Preview. Check the lighting and framing, then follow the dots again.", "See practice", "beginCalibration", "Show steps")
        }
        if (!p.mirror)
            return cue("Line up your eyes", "Choose Show mirror. Sit in your usual position and check for a mint marker over each eye.", "See practice", "align")
        if (!shell.live.eyesInView)
            return cue("Line up your eyes", "Center your face in even light. Use Close for a small face or Wide if you turn out of view. Look for two mint eye markers.", "See practice", "", "Show steps")
        return cue("Both eyes are in view",
            "Choose Begin calibration. Look at the filled dot until the ring closes. Follow each head prompt. Esc exits without saving.", "See practice", "beginCalibration", "Show steps")
    }
    if (index === 3) {
        if (camera.action === "profiles")
            return cue(camera.title, camera.detail, "Commands", "rehearse")
        if (!p.canRequest)
            return cue("Rehearse before using Control",
                p.review ? "Return to Gaze to save or discard your results before practicing." :
                "A saved calibration lets you try a real target with desktop actions off. Return to Gaze for setup or continue to Commands.", "Commands", "rehearse")
        if (!p.rehearsing)
            return cue("Practice a command", "Choose Start practice. Even a confirmed action stays in Preview. Leaving this tab ends practice.", "Commands", "rehearse")
        if (practiced)
            return cue("Practice complete", "Your desktop stayed unchanged. Try another target or explore other ways to give commands.", "Commands")
        const point = p.accuracy.some(a => a.grade === "Pointer") && !p.disabled.includes("point")
        return cue("Choose a target", point ?
            "Choose Point, look at a target and press Enter when the ring closes. Look back and press Enter to confirm, or Esc to cancel." :
            "Try an available action below. Keep Ambient in front, look at your target and press Enter. Esc cancels.", "Commands", point ? "practice-point" : "")
    }
    if (index === 4) {
        if (shell.page === "Calibration" && shell.calibrationIndex === 3) {
            if (p.models.hands !== "ready")
                return cue("Set up hand tracking",
                    "The optional hand model runs on this computer. Check the example fingertips below. You can continue without downloading it.", "Safety", "previewHands")
            if (!shell.camera && camera.action !== "camera")
                return cue(camera.title, "Complete the camera setup below, then choose Preview hands. You can also skip this input.", "Safety", "previewHands")
            return cue("See what the camera detects",
                "Choose Preview hands. Raise an open hand and check the dots on your fingertips. End preview returns to the tour with the camera on.", "Safety", "previewHands")
        }
        if (shell.commandIndex === 3)
            return cue("Try a hand pose", "Choose Record pose to try the hand mirror. You can get the optional hand model there. Come back here to assign an action.", "Safety", "addPose")
        if (shell.commandIndex === 2)
            return cue("Choose a whistle", "Assign a shape here. Calibration → Whistles measures your pitch and pauses. Live whistles use the microphone.", "Safety")
        if (shell.commandIndex === 0)
            return cue("Check your shortcuts", "Global shortcuts work while the camera is on. To try one locally, stop both inputs and open Calibration → Keyboard.", "Safety")
        return cue("Add other inputs if you like",
            "You can start with the keyboard alone. Pick a phrase to see its action, or open Hands or Whistles. Calibration is where you test each input.", "Safety")
    }
    const preview = shell.hasKey("preview") ? " (" + shell.shortKey("preview") + ")" : ""
    const stop = shell.hasKey("stop") ? " (" + shell.shortKey("stop") + ")" : ""
    return cue("Stay in control",
        "Control lets commands change your desktop. Preview" + preview + " turns actions off. Stop all" + stop + " also stops the camera and mic. " +
        (p.canRequest ? "Finish returns to Workspace." : shell.camera ? "Finish returns to Gaze." : "Finish returns to Devices."), "Finish")
}
