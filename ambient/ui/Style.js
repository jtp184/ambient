.pragma library

const font = ["Inter", "Adwaita Sans", "Noto Sans", "Fira Sans", "Liberation Sans", "DejaVu Sans"].find(f => Qt.fontFamilies().includes(f)) || "Sans Serif"
const base = "#101316"
const rail = "#14181c"
const surface = "#191e23"
const raised = "#212830"
const hover = "#29333c"
const line = "#303941"
const divider = "#283038"
const text = "#f1f5f5"
const sub = "#b6c0c6"
const dim = "#8e9da9"
const accent = "#9bf1cf"
const ink = "#0b2720"
const wash = "#213932"
const amber = "#f1c383"
const red = "#ffac9f"
function label(value) { return value.charAt(0).toUpperCase() + value.slice(1) }
function key(command) { return command.replace("Return","Enter").replace("Escape","Esc") }
function needsReview(status) { return status === "mismatch" || status === "unreadable" }

function tune(value) { return value ? value.split("-").map(label).join(" · ") : "" }

const fingertips = [amber, accent, "#96caff", "#c6b5ff", "#ffaac7"]
const handChains = [[0,1,2,3,4], [0,5,6,7,8], [5,9,10,11,12], [9,13,14,15,16], [13,17,18,19,20], [17,0]]

const icons = ({
        "back": "M20 12H4M10 6l-6 6 6 6",
        "scene": "M12 2l9 5v10l-9 5-9-5V7zM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5",
        "depth": "M3 8l9-5 9 5-9 5zM3 12l9 5 9-5M3 16l9 5 9-5",
        "minus": "M5 12h14",
        "hand": "M6 13V6a1.5 1.5 0 0 1 3 0v5-7a1.5 1.5 0 0 1 3 0v7-6a1.5 1.5 0 0 1 3 0v6-4a1.5 1.5 0 0 1 3 0v7c0 5-3 8-7 8-3 0-5-2-6-4l-2-4q-1-3 2-2l2 2",
        "speakerOff": "M3 9h4l5-5v16l-5-5H3zM16 9l6 6M22 9l-6 6",
        "speaker": "M3 9h4l5-5v16l-5-5H3zM16 8q4 4 0 8M19 5q6 7 0 14",
        "dock": "M4 4h16q2 0 2 2v12q0 2-2 2H4q-2 0-2-2V6q0-2 2-2zM6 8h6M6 12h3M14 15h4",
        "panel": "M4 4h16q2 0 2 2v12q0 2-2 2H4q-2 0-2-2V6q0-2 2-2zM9 4v16M13 9h5M13 13h3",
        "power": "M12 2v10M6.3 5.8a9 9 0 1 0 11.4 0",
        "muted": "M3 3l18 18M9 5.5a3 3 0 0 1 6 .5v5M9 9v2a3 3 0 0 0 4 3M5 10v1a7 7 0 0 0 11.5 5.4M19 10v1l-.3 2M12 18v3M9 21h6",
        "play": "M7 4l12 8-12 8V4z",
        "pause": "M6 5h4v14H6zM14 5h4v14h-4z",
        "undo": "M9 4L3 10l6 6M4 10h10a6 6 0 0 1 0 12h-3",
        "Workspace": "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z",
        "Calibration": "M9 3H5q-2 0-2 2v4M15 3h4q2 0 2 2v4M3 15v4q0 2 2 2h4M21 15v4q0 2-2 2h-4M12 7a5 5 0 1 1 0 10a5 5 0 1 1 0-10M12 12h.01",
        "Commands": "M5 5h14q2 0 2 2v10q0 2-2 2H5q-2 0-2-2V7q0-2 2-2zM7 9h.01M12 9h.01M17 9h.01M7 12h.01M12 12h.01M17 12h.01M9 15h6",
        "Settings": "M3 6h4M11 6h10M3 12h10M17 12h4M3 18h4M11 18h10M9 4a2 2 0 1 1 0 4a2 2 0 1 1 0-4M15 10a2 2 0 1 1 0 4a2 2 0 1 1 0-4M9 16a2 2 0 1 1 0 4a2 2 0 1 1 0-4",
        "camera": "M5 6h9q2 0 2 2v8q0 2-2 2H5q-2 0-2-2V8q0-2 2-2zM16 10l5-3v10l-5-3",
        "mic": "M9 6a3 3 0 0 1 6 0v5a3 3 0 1 1-6 0zM5 10v1a7 7 0 0 0 14 0v-1M12 18v3M9 21h6",
        "check": "M4 12l5 5L20 6",
        "down": "M6 9l6 6 6-6",
        "right": "M9 6l6 6-6 6",
        "arrow": "M4 12h16M14 6l6 6-6 6",
        "close": "M6 6l12 12M18 6L6 18",
        "plus": "M5 12h14M12 5v14",
        "lock": "M7 10V8a5 5 0 0 1 10 0v2M6 10h12q1 0 1 1v9q0 1-1 1H6q-1 0-1-1v-9q0-1 1-1zM12 14v3",
        "lens": "M10 3a7 7 0 1 1 0 14a7 7 0 1 1 0-14M15 15l6 6M7 10h6M10 7v6",
        "point": "M4 3l7 18 2.5-7.5L21 11z",
        "focus": "M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2zM3 9h18M7 6.5h.01M10 6.5h.01",
        "display": "M5 4h14q2 0 2 2v10q0 2-2 2H5q-2 0-2-2V6q0-2 2-2zM12 18v3M8 21h8",
        "eye": "M2 12Q12-3 22 12Q12 27 2 12zM12 8.8a3.2 3.2 0 1 0 0 6.4a3.2 3.2 0 1 0 0-6.4",
        "target": "M12 5a7 7 0 1 0 0 14a7 7 0 1 0 0-14M12 2v6M12 16v6M2 12h6M16 12h6",
        "profile": "M12 3a4 4 0 1 1 0 8a4 4 0 1 1 0-8M5 21v-2q0-4 4-4h6q4 0 4 4v2",
        "stop": "M6 5h12q1 0 1 1v12q0 1-1 1H6q-1 0-1-1V6q0-1 1-1z",
        "refresh": "M4 10a8 8 0 0 1 14-3l2 2M20 4v5h-5M20 14a8 8 0 0 1-14 3l-2-2M4 20v-5h5",
        "download": "M12 3v12M7 10l5 5 5-5M4 15v4q0 2 2 2h12q2 0 2-2v-4",
        "copy": "M10 9h9q2 0 2 2v8q0 2-2 2h-9q-2 0-2-2v-8q0-2 2-2zM15 5V4q0-1-2-1H5q-2 0-2 2v8q0 2 2 2",
        "shield": "M12 2L4 5v6q0 6 8 11 8-5 8-11V5zM8 11l3 3 5-5",
        "info": "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M12 8h.01M12 11v5",
        "voice": "M3 10v4M7.5 6v12M12 3v18M16.5 7v10M21 10v4"
    })

function voiceAction(target, workspaces) {
    const names = {point: "Move pointer", focus: "Focus window", type: "Type dictated text",
                   close: "Close window", reply: "Reply only", pause: "Pause media", play: "Play media",
                   hotkey: "Send hotkey", launch: "Launch application",
                   shell: "Run shell snippet", python: "Run Python snippet"}
    if (target && target.startsWith("workspace ") && workspaces) {
        const row = workspaces.find(w => w.id === target.slice(10))
        if (row) return "Workspace " + row.name
    }
    return names[target] || (target ? label(target) : "")
}

const voiceGroups = ["Windows", "Media", "System", "Custom code", "Displays", "Workspaces", "Replies"]
function voiceGroup(target) {
    if (target === "pause" || target === "play") return "Media"
    if (target === "hotkey" || target === "launch") return "System"
    if (target === "shell" || target === "python") return "Custom code"
    if (target === "reply") return "Replies"
    if (target.startsWith("workspace ")) return "Workspaces"
    if (target.startsWith("focus ") || target.startsWith("move this to ")) return "Displays"
    return "Windows"
}

const hotkeys = [
        ["toggle", "Hide or show panel", "Keep a small dock on screen while using other apps. Ctrl+H also hides the active panel.", "dock"],
        ["point", "Move pointer", "Move to your gaze without clicking.", "point"],
        ["lens", "Precision lens", "Enlarge one frozen area. Press Z again for up to 16×, then G to point or F to focus. Esc closes it.", "lens"],
        ["focus", "Focus window", "Select the i3 window under your gaze.", "focus"],
        ["display", "Focus display", "Activate the display you’re looking at.", "display"],
        ["arm", "Speak once", "Start one command with the microphone on.", "mic"],
        ["confirm", "Confirm", "Look at the original target and confirm before time runs out.", "check"],
        ["cancel", "Cancel", "Dismiss a command or close the lens.", "close"],
        ["mic-off", "Turn off mic", "Stop voice and whistles. Keep gaze tracking on.", "mic"],
        ["preview", "Return to Preview", "Cancel any request and turn off desktop actions. Keep your inputs on.", "eye"],
        ["stop", "Stop all", "Turn off the camera and microphone. Return to Preview.", "stop"]
    ]

function whistleLabel(pattern) {
    return pattern === "rise" ? "Rising glide" : pattern === "fall" ? "Falling glide" : tune(pattern)
}

function whistleBinding(settings, pattern) {
    const melody = pattern.includes("-")
    const bend = pattern === "arch" || pattern === "dip"
    const key = melody ? Object.keys(settings.patterns).find(k => settings.patterns[k] === pattern) :
                bend ? settings[pattern] : pattern === "rise" ? settings.rising : settings.falling
    const command = settings.commands.find(c => c.id === key)
    const enabled = melody ? settings.mode !== "glides" :
                    bend ? settings.mode === "bends" : ["glides", "both"].includes(settings.mode)
    return { assigned: !!command,
             name: command ? command.name : key === "ignore" ? "Ignored" : "Unassigned",
             use: !enabled ? "Off in this mode" : command ? command.use : "No action", enabled }
}
