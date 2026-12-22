import json
import subprocess
import sys
from pathlib import Path

from bench.offline.evaluation import Evaluation


def test_counts_do_not_leak_payloads():
    score = Evaluation()
    item = {"action": "type", "text": "secret"}
    score.add({"preview": item}, {"expect": None})
    score.add(
        {"preview": {"action": "confirm_required", "proposal": item}},
        {"expect": None},
    )
    score.add({"preview": None}, {"expect": item})
    score.add({"preview": item}, {"expect": {"action": "pause"}})
    score.add({"preview": None}, {})
    assert score.summary() == {
        "events": 5,
        "first_mismatch": 1,
        "correct": 0,
        "quiet": 0,
        "unexpected": 1,
        "wrong": 1,
        "missed": 1,
        "unexpected_confirmation": 1,
        "unlabeled": 1,
    }


def test_strict_cli():
    text = Path("bench/examples/example-scored.jsonl").read_text()
    for extra, expected in [([], 0), (["--set", "controls.triggers=[]"], 1)]:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "bench",
                "evaluate",
                "--strict",
                "--config",
                "bench/examples/example.toml",
                *extra,
            ],
            check=False,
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
        {"ms": 0, "kind": "input", "expect": None},
        {"ms": 1, "kind": "final", "value": "secret"},
        {"ms": 2, "kind": "input", "expect": {"action": "private"}},
    ]
    for flags in ([], ["--issues"]):
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "bench",
                "evaluate",
                "--config",
                "bench/examples/example.toml",
                *flags,
            ],
            input="\n".join(map(json.dumps, events)),
            text=True,
            capture_output=True,
            check=True,
            timeout=10,
        )
        assert result.stderr == ("line 2: unlabeled\nline 3: missed\n" if flags else "")
        assert json.loads(result.stdout)["first_mismatch"] == 3


def test_score_files_independently_and_keep_going_after_mismatch(tmp_path):
    first = tmp_path / "first.jsonl"
    first.write_text('{"ms":100,"kind":"hotkey","expect":{"action":"focus"}}\n')
    second = Path("bench/examples/example-scored.jsonl")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "bench",
            "evaluate",
            "--config",
            "bench/examples/example.toml",
            "--strict",
            "--issues",
            first,
            second,
        ],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert result.returncode == 1
    assert result.stderr == f"{first}: line 1: missed\n"
    summaries = list(map(json.loads, result.stdout.splitlines()))
    assert [row["file"] for row in summaries] == [str(first), str(second)]
    assert [row["first_mismatch"] for row in summaries] == [1, None]


def test_bad_label_reports_file_and_line(tmp_path):
    source = tmp_path / "bad.jsonl"
    source.write_text('{"ms":0,"kind":"input","expect":false}\n')
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "bench",
            "evaluate",
            "--config",
            "bench/examples/example.toml",
            source,
        ],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert result.returncode == 2
    assert f"{source}: line 1: expect must be" in result.stderr


def test_confirmation_fixture():
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "bench",
            "evaluate",
            "--strict",
            "--config",
            "bench/examples/example.toml",
            "bench/examples/example-confirmation.jsonl",
        ],
        check=True,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert json.loads(result.stdout)["correct"] == 2
