import json
import subprocess
from pathlib import Path

from ambient.evaluation import Evaluation


def test_counts_do_not_leak_payloads():
    score = Evaluation()
    item = dict(action="type", text="secret")
    score.add(dict(preview=item), dict(expect=None))
    score.add(
        dict(preview={"action": "confirm_required", "proposal": item}),
        dict(expect=None),
    )
    score.add(dict(preview=None), dict(expect=item))
    score.add(dict(preview=item), dict(expect=dict(action="pause")))
    score.add(dict(preview=None), {})
    assert score.summary() == dict(
        events=5,
        first_mismatch=1,
        correct=0,
        quiet=0,
        unexpected=1,
        wrong=1,
        missed=1,
        unexpected_confirmation=1,
        unlabeled=1,
    )


def test_strict_cli():
    text = Path("example-scored.jsonl").read_text()
    for extra, expected in [([], 0), (["--set", "controls.triggers=[]"], 1)]:
        result = subprocess.run(
            ["ambient", "evaluate", "--strict", "--config", "example.toml", *extra],
            input=text,
            text=True,
            capture_output=True,
            timeout=10,
        )
        assert result.returncode == expected
        assert json.loads(result.stdout)["missed"] == expected
        assert "move this" not in result.stdout


def test_issues_are_opt_in_and_redacted():
    events = [
        dict(ms=0, kind="input", expect=None),
        dict(ms=1, kind="final", value="secret"),
        dict(ms=2, kind="input", expect=dict(action="private")),
    ]
    for flags in ([], ["--issues"]):
        result = subprocess.run(
            ["ambient", "evaluate", "--config", "example.toml", *flags],
            input="\n".join(map(json.dumps, events)),
            text=True,
            capture_output=True,
            check=True,
            timeout=10,
        )
        assert result.stderr == ("line 2: unlabeled\nline 3: missed\n" if flags else "")
        assert json.loads(result.stdout)["first_mismatch"] == 3
