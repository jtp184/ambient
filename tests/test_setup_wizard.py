"""First-run setup is opt-in at every device and download boundary."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from ambient import models
from ambient.desktop import bridge, workers
from ambient.desktop.displays import Images
from ambient.desktop.preferences import Preferences, data_path
from tests.qt_helpers import StubWorker, click_control, item


def choose_next(d, name, steps=1):
    click_control(d, name)
    for _ in range(steps):
        QTest.keyClick(d.window, Qt.Key_Down)
    QTest.keyClick(d.window, Qt.Key_Return)
    QTest.qWait(40)


def pending_on_restart(d):
    other = bridge.Bridge(d.prefs.path, None, Images())
    try:
        return other.state["setupPending"]
    finally:
        other.shutdown()
        other.deleteLater()


@pytest.mark.parametrize("workspace", ["first-visit"], indirect=True)
def test_first_visit_downloads_only_selected_models_and_saves_choices(
    workspace, monkeypatch
):
    d = workspace
    assert d.setup_pending and not d.devices.active and not d.prefs.path.exists()
    assert not d.window.property("canHide")
    assert pending_on_restart(d)
    assert item(d.window, "setupWizard").property("step") == 0
    camera = {"id": "desk", "path": "/dev/video2", "label": "Desk webcam"}
    monkeypatch.setattr(workers, "cameras", lambda: [camera])
    downloaded = []
    available = set()

    def worker(target, *args):
        if target is workers.microphones:
            return StubWorker(("inputs", ["USB mic", "Laptop"]))
        assert target is workers.fetch
        downloaded.append(args[-1])
        return StubWorker(("progress", 500000, 1000000))

    def inventory(_):
        return {
            name: "ready" if name in available else "missing"
            for name in models.GROUPS
            if name != "all"
        }, {}

    monkeypatch.setattr(workers, "Worker", worker)
    monkeypatch.setattr(models, "inventory", inventory)
    click_control(d, "refreshCamera")
    click_control(d, "refreshMic")
    d.pump()
    choose_next(d, "cameraInput")
    choose_next(d, "microphoneInput")
    assert d.state["options"]["camera"] == "desk"
    assert d.state["options"]["microphone"] == "USB mic"
    assert not d.devices.active
    click_control(d, "setupNext")
    for name in ("gaze", "hands", "voice", "speech"):
        item(d.window, "model-" + name)
    click_control(d, "model-hands")
    d.pump()
    assert d.devices.download == "hands"
    assert item(d.window, "model-hands").property("text") == "Cancel"
    click_control(d, "model-hands")
    assert not d.devices.download
    click_control(d, "model-speech")
    d.pump()
    click_control(d, "setupNext")
    assert "0.5 MB" in item(d.window, "setupStatus").property("text")
    available.add("speech")
    d.devices.active["models"].events_to_send.append(("installed", "speech"))
    d.pump()
    assert downloaded == ["hands", "speech"]
    assert not d.devices.active and not d.devices.download
    assert item(d.window, "aliasKind").property("currentText") == "Workspace"
    choose_next(d, "aliasTarget", 2)
    item(d.window, "alias").setProperty("text", "research")
    click_control(d, "setupNext")
    assert d.state["vocabulary"]["workspaces"]["research"] == 3
    d.playback.player = "/bin/cat"
    d.playback.espeak = True
    d.playback.changed.emit()
    choose_next(d, "speechEngine")
    click_control(d, "speaker77")
    click_control(d, "spokenReplies")
    played = []
    monkeypatch.setattr(
        d.playback, "speak", lambda text, kind: played.append((text, kind))
    )
    click_control(d, "sampleVoice")
    assert played
    click_control(d, "setupNext")
    click_control(d, "setupBack")
    assert item(d.window, "speaker77").property("selected")
    click_control(d, "setupNext")
    choose_next(d, "setupInput", 2)
    click_control(d, "setupNext")
    assert not d.setup_pending and not pending_on_restart(d)
    assert d.window.property("page") == "Calibration"
    assert d.window.property("calibrationIndex") == 2
    prefs = Preferences(d.prefs.path, d.screens)
    settings = prefs.router.settings
    assert (
        settings.desktop.camera == "desk" and settings.desktop.microphone == "USB mic"
    )
    assert settings.feedback.engine == "neural" and settings.feedback.speaker == 77
    assert settings.feedback.voice == "verbal"
    assert prefs.router.vocabulary.tables["workspaces"]["research"] == 3
    assert not d.session.enabled and not d.devices.active


@pytest.mark.parametrize("workspace", ["first-visit"], indirect=True)
def test_default_setup_and_reopening_are_device_free_and_skip_is_remembered(
    workspace, monkeypatch
):
    d = workspace

    def forbidden(*args):
        pytest.fail("unrequested microphone, camera or download")

    monkeypatch.setattr(workers, "Worker", forbidden)
    d.window.resize(480, 340)
    QTest.qWait(40)
    for step in range(5):
        assert item(d.window, "setupWizard").property("step") == step
        click_control(d, "setupNext")
    assert d.window.property("page") == "Calibration"
    assert d.window.property("calibrationIndex") == 0
    item(d.window, "gazeIntro")
    assert not d.prefs.path.exists() and not d.devices.active
    assert not pending_on_restart(d)
    click_control(d, "navSettings")
    item(d.window, "openSetup").click()
    QTest.qWait(40)
    item(d.window, "setupWizard")
    click_control(d, "skipSetup")
    assert d.window.property("page") == "Workspace"
    assert (data_path() / "setup-complete").is_file() and not d.prefs.path.exists()
    assert not pending_on_restart(d)


@pytest.mark.parametrize("workspace", ["first-visit"], indirect=True)
def test_skip_without_saving_preferences_and_upgrade_from_previous_alpha(workspace):
    d = workspace
    click_control(d, "skipSetup")
    assert not d.setup_pending and not d.devices.active
    assert not d.prefs.path.exists() and not pending_on_restart(d)
    (data_path() / "setup-complete").unlink()
    (data_path() / "tour-complete").touch()
    assert not pending_on_restart(d)
    d.devices.active["camera"] = StubWorker()
    d.beginSetup()
    assert not d.setup_pending
    d.devices.stop("camera")
    d.beginSetup()
    assert d.setup_pending
