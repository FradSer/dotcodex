"""Fit a simple motion rule to training misses, from straight travel to repeated reflections."""

import json
import re
import sys


def edit(strategy, plan, body):
    return {
        "option": {
            "id": strategy,
            "plan": plan,
            "scores": {"success": 80, "fit": 90, "maintainability": 90, "efficiency": 95, "safety": 90},
        },
        "source": f"def predict(x, velocity, ticks, width):\n    {body}\n",
    }


def proposals(trace):
    misses = []
    for line in trace.split(" | "):
        if line.startswith("predict("):
            x, velocity, ticks, width, _, expected = map(int, re.findall(r"-?\d+", line))
            misses.append((x + velocity * ticks, width, expected))
    if not misses:
        return []
    if any(end == expected for end, _, expected in misses):
        return [
            edit(
                "linear",
                "Project velocity and clamp to the corridor.",
                "return min(width, max(0, x + velocity * ticks))",
            )
        ]
    if any(min(abs(end), 2 * width - abs(end)) == expected for end, width, expected in misses):
        return [
            edit(
                "reflect",
                "Reflect the overshoot at the wall.",
                "end = abs(x + velocity * ticks)\n    return max(0, min(end, 2 * width - end))",
            )
        ]

    # Infer the shortest consistent period in units of corridor width.
    for period in range(1, 9):
        if all(width - abs(end % (period * width) - width) == expected for end, width, expected in misses):
            return [
                edit(
                    "periodic",
                    f"Fold travel modulo {period} corridor widths.",
                    f"phase = (x + velocity * ticks) % ({period} * width)\n    return width - abs(phase - width)",
                )
            ]
    return []


if __name__ == "__main__":
    print(json.dumps(proposals(json.load(sys.stdin)["best"]["trace"])))
