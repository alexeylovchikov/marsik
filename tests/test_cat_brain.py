"""Replays a recorded session of the original desktop cat.

The fixture holds 6644 steps of pointer movement, clicks and holds, and what
the original PySide program did on each of them: running, grooming, sleeping,
reactions, being carried and thrown, sulking and avoiding the pointer.
"""
import gzip
import json
import unittest
from pathlib import Path

from marsik.cat_brain import CatBrain

FIXTURE = Path(__file__).with_name("fixtures") / "cat_scenario.json.gz"


class ReplayTest(unittest.TestCase):
    def test_matches_the_original(self):
        with gzip.open(FIXTURE, "rt") as file:
            data = json.load(file)
        reference = data["reference"]
        bounds = tuple(reference["bounds"])
        cat = CatBrain(reference["size"], *reference["start"], bounds_at=lambda x, y: bounds,
                       stop_distance=reference["stop"], choice=lambda items: items[0])

        states = set()
        for index, ((x, y, action), expected) in enumerate(zip(data["steps"], reference["rows"])):
            cursor = (x, y)
            if action == "press":
                cat.press(cursor)
            elif action == "release":
                cat.release(cursor)
            cat.tick(0.016, cursor)
            states.add(cat.state)
            self.assertAlmostEqual(cat.x, expected[0], places=6, msg=f"x at step {index}")
            self.assertAlmostEqual(cat.y, expected[1], places=6, msg=f"y at step {index}")
            self.assertEqual([cat.state, cat.sprite, cat.frame, cat.mirrored], expected[2:],
                             f"step {index}")

        self.assertEqual(states, {"run", "groom", "sleep", "reaction", "held", "thrown",
                                  "landed", "avoid"})


if __name__ == "__main__":
    unittest.main()
