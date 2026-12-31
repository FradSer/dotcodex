"""Fixed judge. Simulate one tick at a time independently of the predictor."""

import json
import random
import runpy
import sys


def evaluate(predict, split):
    seed, count = {"train": (4921, 400), "holdout": (71851, 1000)}[split]
    rng = random.Random(seed)
    hits, valid, misses = 0, True, []
    for _ in range(count):
        width = rng.randint(40, 120)
        x = rng.randint(0, width)
        velocity = rng.choice((-4, -3, -2, -1, 1, 2, 3, 4))
        ticks = rng.randint(1, width)
        position, speed = x, velocity
        for _ in range(ticks):
            position += speed
            if position < 0:
                position, speed = -position, -speed
            if position > width:
                position, speed = 2 * width - position, -speed
        guess = predict(x, velocity, ticks, width)
        valid &= type(guess) is int and 0 <= guess <= width
        if position == guess:
            hits += 1
        elif split == "train" and len(misses) < 4:
            misses.append(f"predict({x}, {velocity}, {ticks}, {width}) got {guess}, expected {position}")
    return {
        "value": 100 * hits / count,
        "checks": {"inside-corridor": valid},
        "trace": " | ".join(misses) or "No trace",
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(runpy.run_path(sys.argv[1])["predict"], sys.argv[2])))
