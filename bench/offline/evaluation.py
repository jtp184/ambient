"""Aggregate labeled replay results without retaining input or preview payloads."""

import json
from collections import Counter


class Evaluation:
    def __init__(self):
        self.counts = Counter(
            correct=0,
            quiet=0,
            missed=0,
            wrong=0,
            unexpected=0,
            unexpected_confirmation=0,
            unlabeled=0,
        )
        self.events = 0
        self.first_failure = None

    def add(self, row, labels):
        self.events += 1
        if "expect" not in labels:
            self.counts["unlabeled"] += 1
            return "unlabeled"
        expected = labels["expect"]
        actual = row["preview"]
        if expected is not None and (
            not isinstance(expected, dict)
            or not isinstance(expected.get("action"), str)
        ):
            raise ValueError("expect must be null or a preview object with an action")
        if json.dumps(expected, sort_keys=True) == json.dumps(actual, sort_keys=True):
            key = "quiet" if actual is None else "correct"
        elif actual is None:
            key = "missed"
        elif expected is not None:
            key = "wrong"
        elif actual["action"] == "confirm_required":
            key = "unexpected_confirmation"
        else:
            key = "unexpected"
        self.counts[key] += 1
        if key not in ("quiet", "correct") and self.first_failure is None:
            self.first_failure = self.events
        return key

    def summary(self):
        if self.events == self.counts["unlabeled"]:
            raise ValueError("No expect labels supplied")
        return dict(
            events=self.events, first_mismatch=self.first_failure, **self.counts
        )
