"""Stress test yaw calibration drift with noisy click labels."""

import numpy as np


def simulate(rate, seed):
    rng = np.random.default_rng(seed)
    centers = np.array([-25.0, 0.0, 25.0])
    learned = centers.copy()
    correct = wrong = 0
    for drift in np.linspace(0, 13, 1000):
        target = rng.integers(3)
        sample = centers[target] + drift + rng.normal(0, 4)
        distances = abs(learned - sample)
        i, j = distances.argsort()[:2]
        if distances[i] <= 15 and distances[j] - distances[i] >= 3:
            correct += int(i == target)
            wrong += int(i != target)
        noisy = rng.integers(3)
        label = noisy if rng.random() < 0.15 else target
        if distances[label] < 10:
            learned[label] += rate * (sample - learned[label])
    return correct, wrong


if __name__ == "__main__":
    for rate in [0, 0.05, 0.2]:
        print(rate, np.mean([simulate(rate, i) for i in range(30)], axis=0))
