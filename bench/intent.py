"""Closed action classification on synthetic text using loopback Ollama."""

import json
import time
import urllib.request

import numpy as np

from ambient.intent import parse
from bench.commands import cases


def label(intent):
    if not intent:
        return "ignore"
    return " ".join(
        [intent["action"]]
        + [intent[k] for k in ("destination", "argument") if k in intent]
    )


def classify(text, labels):
    body = dict(
        model="qwen2.5:0.5b",
        stream=False,
        options=dict(temperature=0, num_gpu=0, num_predict=24),
        format=dict(
            type="object",
            properties=dict(action=dict(type="string", enum=labels)),
            required=["action"],
        ),
        prompt="Choose the computer action. Use ignore for unrelated or negated speech. Use type for dictated text. Output JSON. Choices: "
        + ", ".join(labels)
        + "\nSpeech: "
        + text,
    )
    with urllib.request.urlopen(
        "http://127.0.0.1:16549/api/generate", json.dumps(body).encode(), timeout=60
    ) as response:
        return json.loads(json.load(response)["response"])["action"]


if __name__ == "__main__":
    samples = list(cases()) + [
        (s, None)
        for s in [
            "do not close",
            "type of material",
            "do not play",
            "good morning",
            "the window is open",
            "we are close",
            "look to the left",
            "take a pause",
            "please wait",
            "play it tomorrow",
        ]
    ]
    labels = sorted({label(expected) for _, expected in samples})
    classify("good morning", labels)
    for group in (samples[:50], samples[50:]):
        timings = []
        grammar = model = 0
        for text, expected in group:
            start = time.perf_counter()
            got = classify(text, labels)
            timings.append(time.perf_counter() - start)
            grammar += label(parse(text)) == label(expected)
            model += got == label(expected)
            if got != label(expected):
                print(text, got)
        print(
            "RESULT",
            len(group),
            grammar,
            model,
            np.percentile(timings, [50, 95]) * 1000,
            flush=True,
        )
