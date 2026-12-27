"""Phrase-scoped effects, discovery and explicit consent. No real desktop input."""

import shlex
import sys
from dataclasses import replace

import pytest

from ambient.config import Config
from ambient.desktop import actuation, launcher, x11
from ambient.desktop.destinations import display_aliases, positions, workspace_rows
from ambient.desktop.mapping import Screen
from ambient.desktop.preferences import Preferences
from ambient.desktop.session import Session
from ambient.effects import VoiceEffect, key_symbols, launch_args
from tests.test_desktop import POINT, SCREEN

WINDOW = actuation.Window(
    1, 2, (0, 0, 800, 600), (220, 120), (0, 0, 800, 600), "editor"
)


@pytest.mark.parametrize(
    "kind,value",
    [
        ("hotkey", "Ctrl+Shift+S"),
        ("launch", 'editor --open "my file"'),
        ("python", "print('my private code')\nprint(2)"),
        ("shell", "echo 'my private code'\necho 2"),
    ],
)
def test_saved_effects_require_explicit_confirmation_even_if_voice_does_not(
    tmp_path, monkeypatch, kind, value
):
    prefs = Preferences(tmp_path / "config.toml", [SCREEN])
    prefs.edit(
        {
            "desktop.confirm_speech": False,
            'vocabulary.applications.editor.phrases."do my thing"': [kind, value],
        }
    )
    observed = []
    window = WINDOW
    monkeypatch.setattr(actuation, "current_window", lambda point: window)
    monkeypatch.setattr(actuation, "start_program", observed.append)
    monkeypatch.setattr(
        x11,
        "hotkey",
        lambda xid, chord, check_only=False: (
            None if check_only else observed.append((xid, chord))
        ),
    )
    session = Session(prefs, lambda *_: pytest.fail("moved"), set)
    session.observe(1000, POINT)

    def say(ms, words="Do my thing!"):
        serial, _ = session.arm(ms, "hotkey")
        session.onset(ms + 1, ms, serial)
        return session.final(ms + 2, serial, words)

    assert say(1000).kind == "preview"
    session.rehearsing = True
    assert say(1010).kind == "preview"
    session.rehearsing = False
    session.enabled = True
    assert say(1020, "Do my thing with unconfigured arguments").kind == "cancel"
    assert say(1030).kind == "confirm"
    assert not session.gesture_allowed
    assert "my private code" not in str(session.pending) + str(session.confirmation())
    window = replace(WINDOW, xid=12)
    assert session.confirm(1040).kind == "cancel"
    assert not observed
    assert say(1050).kind == "confirm"
    assert session.confirm(1060).kind == "done"
    assert observed == (
        [(12, value)] if kind == "hotkey" else [VoiceEffect(kind, value)]
    )
    assert not session.pending


@pytest.mark.parametrize(
    "invalid",
    [
        '["hotkey","Ctrl+ThisKeyDoesNotExist"]',
        '["hotkey","Ctrl+ctrl+X"]',
        '["launch",""]',
        '["shell",42]',
        '["sh","date"]',
        '["python","foo","bar"]',
        '["launch","-oops"]',
    ],
)
def test_invalid_literal_effects_rejected(invalid):
    with pytest.raises(ValueError):
        Config("[vocabulary.phrases]\nhello = " + invalid)


def test_chords_and_launcher_arguments_are_parsed_before_execution():
    from Xlib import XK

    assert key_symbols("Ctrl+Shift+S") == [XK.XK_Control_L, XK.XK_Shift_L, ord("s")]
    assert key_symbols("Alt+F12") == [XK.XK_Alt_L, XK.XK_F12]
    assert key_symbols("Super+Page Down") == [XK.XK_Super_L, XK.XK_Next]
    assert key_symbols("Ctrl++")[-1] == ord("+")
    assert key_symbols("XF86AudioMute")
    assert key_symbols("Shift+Backtab")[-1] == XK.XK_ISO_Left_Tab
    assert key_symbols("Ctrl+Num++") == [XK.XK_Control_L, XK.XK_KP_Add]
    assert key_symbols("Num+1") == [XK.XK_KP_1]
    assert key_symbols("Num+Enter") == [XK.XK_KP_Enter]
    assert key_symbols("Ctrl+É")[-1] == XK.XK_eacute
    assert key_symbols("Toggle Media Play/Pause") == key_symbols("XF86AudioPlay")
    assert key_symbols("Home Page") == key_symbols("XF86HomePage")
    assert launch_args('editor "two words" ";" "$HOME"') == [
        "editor",
        "two words",
        ";",
        "$HOME",
    ]
    with pytest.raises(ValueError):
        launch_args('editor "unclosed')


def test_literal_program_and_both_interpreters_receive_only_their_saved_inputs(
    monkeypatch, tmp_path
):
    import subprocess

    programs = []
    popen = subprocess.Popen

    def launch(*args, **kwargs):
        assert not kwargs.get("shell")
        process = popen(*args, **kwargs)
        programs.append(process)
        return process

    monkeypatch.setattr(actuation.subprocess, "Popen", launch)
    for kind in ("launch", "shell", "python"):
        output = tmp_path / (kind + " test.txt")
        code = f"from pathlib import Path\nPath({str(output)!r}).write_text('ok')"
        value = {
            "launch": shlex.join([sys.executable, "-c", code.replace("\n", "; ")]),
            "shell": "printf 'ok' > " + shlex.quote(str(output)),
            "python": code,
        }[kind]
        actuation.start_program(VoiceEffect(kind, value))
        assert programs[-1].wait(timeout=5) == 0
        assert output.read_text() == "ok"
    with pytest.raises(ValueError, match="Could not start"):
        actuation.start_program(VoiceEffect("launch", "/nonexistent/ambient-fake-app"))
    with pytest.raises(ValueError, match="Missing configured"):
        actuation.execute(
            {"output": "left", "action": "shell", "argument": "date"},
            POINT,
            None,
            {"left": SCREEN.name},
            None,
        )


def test_desktop_entry_discovery_prefers_local_and_never_uses_exec_as_shell(
    tmp_path, monkeypatch
):
    root = tmp_path / "applications"
    root.mkdir()
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_DIRS", str(tmp_path))
    monkeypatch.setattr("shutil.which", lambda program: "/usr/bin/" + program)
    entry = "[Desktop Entry]\nType=Application\nName=Editor\nExec=editor %F\n"
    (root / "editor.desktop").write_text(entry)
    (root / "secret.desktop").write_text(entry + "NoDisplay=true\n")
    (root / "bad.desktop").write_text("unreadable")
    assert launcher.installed_apps() == [
        {"name": "Editor", "value": "gtk-launch editor.desktop"}
    ]


def test_display_and_workspace_names_are_unambiguous():
    upper = Screen("DP-2", 0, -1200, 1920, 1200)
    lower = Screen("eDP-1", 0, 0, 1920, 1080)
    assert positions([upper, lower]) == ["top", "bottom"]
    names = display_aliases(
        [upper, lower], {"top": "DP-2", "bottom": "eDP-1"}, lower.name
    )
    assert (
        names["top screen"] == "top"
        and names["main screen"] == names["laptop"] == "bottom"
    )
    rows = workspace_rows(
        [
            {"name": "1: Research", "num": 1},
            {"name": "2: research", "num": 2},
            {"name": "Build", "num": -1},
            {"name": "unsafe;name", "num": -1},
        ]
    )
    assert not rows[0]["alias"] and not rows[1]["alias"]
    assert rows[-1] == {"id": "Build", "name": "Build", "alias": "build"}
    assert len(rows) == 11
    assert workspace_rows([{"name": "2: \uf269 Web", "num": 2}])[1]["alias"] == "web"


def test_detected_commands_refresh_and_yield_to_manual_aliases(workspace, monkeypatch):
    d = workspace
    d.i3 = True
    calls = []
    workspaces = [
        {"name": "2: Research", "num": 2},
        {"name": "Writing", "num": -1},
        {"name": "13: Labs", "num": 13},
    ]

    def i3(kind, command=None):
        if kind == "get_workspaces":
            return workspaces
        if kind == "get_outputs":
            return [{"name": d.screens[0].name, "active": True}]
        calls.append(command)
        return [{"success": True}]

    monkeypatch.setattr(actuation, "i3", i3)
    d.refreshDestinations()
    vocab = d.session.router.vocabulary
    assert vocab.resolve("Focus the main screen")["destination"] == "center"
    assert vocab.resolve("Workspace research")["argument"] == "2"
    assert vocab.resolve("workspace labs")["argument"] == "13"
    assert vocab.resolve("workspace writing")["argument"] == "Writing"
    assert d.prefs.saved is None
    for name in ("workspace labs", "workspace writing"):
        action = {**vocab.resolve(name), "output": "center"}
        actuation.execute(
            action, replace(POINT, screen=d.screens[0]), None, d.session.outputs, None
        )
    assert calls[1::2] == ["workspace number 13", 'workspace "Writing"']
    workspaces.append({"name": "4: Writing", "num": 4})
    with pytest.raises(ValueError, match="Workspace changed"):
        actuation.execute(
            action, replace(POINT, screen=d.screens[0]), None, d.session.outputs, None
        )
    assert len(calls) == 4
    workspaces.clear()
    with pytest.raises(ValueError, match="Workspace changed"):
        actuation.execute(
            action, replace(POINT, screen=d.screens[0]), None, d.session.outputs, None
        )
    assert d.alias("workspaces", "research", "3")
    assert d.session.router.vocabulary.resolve("workspace research")["argument"] == "3"
    d.refreshDestinations()
    assert not d.session.router.vocabulary.resolve("workspace labs")
    assert d.session.router.vocabulary.resolve("workspace research")["argument"] == "3"


def test_voice_editor_sections_filter_bulk_and_multiline_round_trip(workspace):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from tests.qt_helpers import click_control, item

    d = workspace
    w = d.window
    w.resize(1112, 800)
    click_control(d, "navCommands")
    click_control(d, "tabVoice")
    picker = item(w, "phraseAction")
    headings = picker.property("sections").toVariant()
    assert {"System", "Media", "Custom code", "Displays", "Workspaces"} <= set(headings)
    picker.forceActiveFocus()
    QTest.keyClick(w, Qt.Key_Home)
    for _ in range(len(headings)):
        if picker.property("currentText") == "Run Python snippet":
            break
        QTest.keyClick(w, Qt.Key_Down)
    source = "message = 'ok'\nprint(message)"
    item(w, "phraseWords").setProperty("text", "Run sample")
    item(w, "phraseCode").setProperty("text", source)
    item(w, "savePhrase").click()
    QTest.qWait(60)
    item(w, "edit-run sample").click()
    assert item(w, "phraseCode").property("text") == source
    assert (
        Config(d.prefs.path.read_text())
        .select()[0]
        .vocabulary.effects["run sample"]
        .value
        == source
    )
    item(w, "searchPhrases").setProperty("text", "pause media")
    assert item(w, "phraseList").property("count") == 1
    item(w, "searchPhrases").setProperty("text", "scroll")
    QTest.qWait(40)
    assert item(w, "phraseList").property("count") == 12
    click_control(d, "bulkPhrases")
    QTest.qWait(200)
    item(w, "applyBulkPhrases").click()
    assert not d.session.router.vocabulary.resolve("scroll up")
    assert d.session.router.vocabulary.resolve("play")


def test_record_chord_locally_and_cancel_without_triggering_shortcuts(workspace):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from tests.qt_helpers import click_control, item

    d = workspace
    w = d.window
    w.resize(1120, 805)
    assert d.phrase("save file", "hotkey", "", "", "Ctrl+S")
    assert d.state["customEffects"]
    click_control(d, "navCommands")
    click_control(d, "tabVoice")
    QTest.keyClick(w, Qt.Key_F, Qt.ControlModifier)
    field = item(w, "searchPhrases")
    assert field.hasActiveFocus()
    field.setProperty("text", "save file")
    QTest.qWait(50)
    click_control(d, "edit-save file")
    click_control(d, "recordHotkey")
    QTest.keyClick(w, Qt.Key_S, Qt.ControlModifier | Qt.ShiftModifier)
    value = item(w, "phraseValue")
    assert value.property("text") == "Ctrl+Shift+S"
    click_control(d, "recordHotkey")
    QTest.keyClick(w, Qt.Key_Escape)
    assert value.property("text") == "Ctrl+Shift+S"
    click_control(d, "recordHotkey")
    QTest.keyClick(w, Qt.Key_F, Qt.ControlModifier)
    assert value.property("text") == "Ctrl+F"
    click_control(d, "savePhrase")
    assert d.session.router.vocabulary.effects["save file"].value == "Ctrl+F"
    assert not d.devices.active


def test_toggling_a_phrase_preserves_the_library_scroll_position(workspace):
    from PySide6.QtTest import QTest

    from tests.qt_helpers import click_control, item

    d = workspace
    d.window.resize(1112, 776)
    click_control(d, "navCommands")
    click_control(d, "tabVoice")
    phrases = item(d.window, "phraseList")
    phrases.setProperty("contentY", 1040.0)
    QTest.qWait(50)
    item(d.window, "enable-scroll down").click()
    QTest.qWait(50)
    assert not d.session.router.vocabulary.resolve("scroll down")
    assert phrases.property("contentY") == pytest.approx(1040.0)


def test_grid_and_monitor_names_only_apply_to_one_screen():
    screens = [
        Screen(f"DP-{i}", (i % 2) * 1200, (i // 2) * 800, 1200, 800) for i in range(4)
    ]
    outputs = dict(zip(positions(screens), [s.name for s in screens], strict=True))
    aliases = display_aliases(
        screens,
        outputs,
        "DP-1",
        {
            "DP-0": ("Acme", "Paper View"),
            "DP-1": ("Acme", "Other"),
        },
    )
    assert aliases["top left"] == aliases["paper view"] == "screen1"
    assert aliases["bottom right screen"] == "screen4"
    assert aliases["top right"] == aliases["main"] == "screen2"
    assert "acme" not in aliases
    assert not workspace_rows(
        [{"name": "1:Read", "num": 1}, {"name": "1:Play", "num": 1}]
    )[0]["alias"]


def test_nickname_page_tracks_actual_enabled_workspace_names(workspace, monkeypatch):
    from PySide6.QtTest import QTest

    from tests.qt_helpers import click_control, item

    d = workspace
    d.i3 = True
    rows = [{"name": "2: Research", "num": 2}]
    monkeypatch.setattr(actuation, "i3", lambda _: rows)
    click_control(d, "navCommands")
    click_control(d, "tabVoice")
    click_control(d, "showNicknames")
    displays = item(d.window, "spokenNames-center")
    assert "main screen" in displays.property("text")
    d.enablePhrase("focus main screen", False)
    d.enablePhrase("focus the main screen", False)
    assert "Move this to main screen" in displays.property("text")
    item(d.window, "aliasKind").setProperty("currentIndex", 1)
    QTest.qWait(40)

    def names():
        return item(d.window, "spokenNames-2").property("text")

    assert "research" in names()
    assert d.alias("workspaces", "research", "3")
    assert "research" not in names()
    assert d.session.router.vocabulary.resolve("workspace research")["argument"] == "3"
    rows[0]["name"] = "2: Workspace Design"
    d.refreshDestinations()
    assert "design" in names()
    d.enablePhrase("workspace design", False)
    assert "design" not in names()
    d.enablePhrase("workspace 2", False)
    assert names() == "Workspace two"
    d.enablePhrase("workspace two", False)
    assert names() == "No active names"


def test_editing_and_testing_a_saved_effect_preserves_selection_until_removal(
    workspace,
):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from tests.qt_helpers import click_control, item

    d = workspace
    w = d.window
    w.resize(1112, 820)
    assert d.phrase("save draft", "hotkey", "", "", "Ctrl+Shift+S")
    click_control(d, "navCommands")
    click_control(d, "tabVoice")
    item(w, "searchPhrases").setProperty("text", "save")
    QTest.qWait(40)
    click_control(d, "edit-save draft")
    click_control(d, "testPhrase")
    assert item(w, "voiceExample").property("currentText") == "save draft"
    assert not d.devices.active and not d.session.pending
    click_control(d, "navCommands")
    assert item(w, "phraseValue").property("text") == "Ctrl+Shift+S"
    click_control(d, "removePhrase")
    QTest.keyClick(w, Qt.Key_Escape)
    QTest.qWait(40)
    assert d.session.router.vocabulary.resolve("save draft")
    click_control(d, "removePhrase")
    item(w, "confirmRemovePhrase").click()
    assert not d.session.router.vocabulary.resolve("save draft")
    assert "save draft" not in d.session.router.vocabulary.effects


def test_tab_reveals_the_code_view_and_reply_in_a_narrow_editor(workspace):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from tests.qt_helpers import click_control, item

    d = workspace
    w = d.window
    w.resize(700, 530)
    code = "print(123)\n" * 80
    assert d.phrase("mark task", "python", "Done.", "", code)
    click_control(d, "navCommands")
    click_control(d, "tabVoice")
    item(w, "searchPhrases").setProperty("text", "mark task")
    QTest.qWait(40)
    click_control(d, "edit-mark task")
    item(w, "phraseAction").forceActiveFocus(Qt.TabFocusReason)
    editor = item(w, "phraseEditor")
    for field, view in [
        ("phraseCode", "phraseCodeView"),
        ("phraseResponse", "phraseResponse"),
    ]:
        QTest.keyClick(w, Qt.Key_Tab)
        QTest.qWait(40)
        assert item(w, field).hasActiveFocus()
        box = item(w, view)
        top = box.mapToItem(editor, box.boundingRect().topLeft()).y()
        assert top >= 0 and top + box.height() <= editor.height()
    assert item(w, "phraseCode").property("text") == code
