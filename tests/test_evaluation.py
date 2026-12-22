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
