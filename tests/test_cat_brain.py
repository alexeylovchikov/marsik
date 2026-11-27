"""Replays a recorded session of the original desktop cat.

The fixture holds 6644 steps of pointer movement, clicks and holds, and what
the original PySide program did on each of them: running, grooming, sleeping,
reactions, being carried and thrown, sulking and avoiding the pointer.
"""
import gzip
import json
import unittest
from pathlib import Path

from marsik.cat_brain import (AVOID_SECONDS, FLEE_SECONDS, PET_FRAME_ORDER, PET_FRAME_SECONDS,
                              SAD_SECONDS, CatBrain)

FIXTURE = Path(__file__).with_name("fixtures") / "cat_scenario.json.gz"


class ReplayTest(unittest.TestCase):
    def test_matches_the_original(self):
        with gzip.open(FIXTURE, "rt") as file:
            data = json.load(file)
        reference = data["reference"]
        bounds = tuple(reference["bounds"])
        cat = CatBrain(reference["size"], *reference["start"], bounds_at=lambda x, y: bounds,
                       stop_distance=reference["stop"], choice=lambda items: items[0],
                       ambient_animations=False)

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


class PetTest(unittest.TestCase):
    STEP = 0.016

    def setUp(self):
        bounds = (0, 0, 1000, 1000)
        self.cat = CatBrain(128, 500, 500, bounds_at=lambda x, y: bounds,
                            choice=lambda items: items[0])

    def run_for(self, seconds, cursor):
        for _ in range(round(seconds / self.STEP)):
            self.cat.tick(self.STEP, cursor)

    def click(self, cursor):
        self.cat.press(cursor)
        self.cat.release(cursor)
        self.cat.tick(self.STEP, cursor)

    def make_sad(self):
        """Shakes the pointer next to the cat until it flees and then sulks."""
        x, y = self.cat.x, self.cat.y
        for index in range(12):
            self.cat.tick(self.STEP, (x + (20 if index % 2 else -20), y))
        self.assertEqual(self.cat.state, "avoid")
        self.run_for(FLEE_SECONDS + 0.1, (x, y))
        self.assertEqual(self.cat.sprite, "sad")

    def test_click_on_the_sad_cat_pets_it_and_ends_the_sulking(self):
        self.make_sad()
        cursor = (self.cat.x, self.cat.y)
        self.click(cursor)
        self.assertEqual(self.cat.state, "pet")
        self.assertEqual((self.cat.sprite, self.cat.frame), ("pet", 0))

        shown = [self.cat.frame]
        for _ in range(round(len(PET_FRAME_ORDER) * PET_FRAME_SECONDS / self.STEP) - 2):
            self.cat.tick(self.STEP, cursor)
            if shown[-1] != self.cat.frame:
                shown.append(self.cat.frame)
            self.assertEqual(self.cat.sprite, "pet")
        self.assertEqual(tuple(shown), PET_FRAME_ORDER)

        # A press during the petting is ignored
        self.cat.press(cursor)
        self.assertFalse(self.cat.pressing)

        self.run_for(0.1, cursor)
        self.assertNotIn(self.cat.state, ("pet", "avoid"))
        # The cat no longer avoids the pointer that comes near
        self.run_for(SAD_SECONDS + AVOID_SECONDS / 2, cursor)
        self.assertNotEqual(self.cat.state, "avoid")

    def test_click_on_the_fleeing_cat_does_nothing(self):
        x, y = self.cat.x, self.cat.y
        for index in range(12):
            self.cat.tick(self.STEP, (x + (20 if index % 2 else -20), y))
        self.assertEqual(self.cat.state, "avoid")
        self.assertNotEqual(self.cat.sprite, "sad")
        self.click((self.cat.x, self.cat.y))
        self.assertEqual(self.cat.state, "avoid")


if __name__ == "__main__":
    unittest.main()
