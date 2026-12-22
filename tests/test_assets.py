import hashlib
from io import BytesIO

import pytest

from bench import assets


def test_assets_only_fetch_missing_and_never_overwrite(monkeypatch, tmp_path):
    calls = []

    def fetch(url, timeout):
        calls.append(url)
        return BytesIO(b"fixture")

    monkeypatch.setattr(assets.urllib.request, "urlopen", fetch)
    monkeypatch.setitem(
        assets.FILES,
        "test",
        dict(
            size=7,
            sha256=hashlib.sha256(b"fixture").hexdigest(),
            url="https://example.invalid/test",
        ),
    )
    assert not assets.check(tmp_path, {"test"})
    assert not calls
    assert assets.check(tmp_path, {"test"}, True)
    assert assets.check(tmp_path, {"test"}, True)
    path = tmp_path / "test"
    path.write_bytes(b"changed")
    assert not assets.check(tmp_path, {"test"}, True)
    assert len(calls) == 1 and path.read_bytes() == b"changed"


def test_bad_asset_removed(tmp_path):
    with pytest.raises(ValueError, match="Unexpected contents"):
        assets.install(tmp_path, "face.jpg", BytesIO(b"short"))
    assert not list(tmp_path.iterdir())


def test_groups_have_known_files():
    for keys in assets.GROUPS.values():
        assert keys and keys <= assets.FILES.keys()
