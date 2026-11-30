import unittest

from marsik.cat_brain import SPRITES, CatBrain


class AmbientAnimationsTest(unittest.TestCase):
    def setUp(self):
        self.cat = CatBrain(128, 500, 500, lambda _x, _y: (40, 40, 960, 960))

    def advance(self, seconds, cursor):
        for _ in range(round(seconds * 50)):
            self.cat.tick(0.02, cursor)

    def frames_for(self, seconds, cursor, sprite):
        frames = {self.cat.frame} if self.cat.sprite == sprite else set()
        for _ in range(round(seconds * 50)):
            self.cat.tick(0.02, cursor)
            if self.cat.sprite == sprite:
                frames.add(self.cat.frame)
        return frames

    def test_hunt_and_pounce(self):
        self.advance(1.6, (560, 500))
        self.assertEqual(self.cat.state, "hunt")
        self.assertIn(self.cat.frame, (4, 5, 6))
        original = self.cat.x
        self.advance(0.02, (585, 500))
        self.assertEqual(self.cat.state, "pounce")
        frames = self.frames_for(0.8, (585, 500), "hunt")
        self.assertEqual(frames, set(range(7, 14)))
        self.assertAlmostEqual(self.cat.x, 560)
        self.assertGreater(self.cat.x, original)
        # After the pounce the cat grooms itself, without looking away
        self.assertEqual((self.cat.state, self.cat.sprite), ("groom", "groom"))

    def test_abandoned_hunt_returns_to_the_chase(self):
        self.advance(1, (560, 500))
        self.assertEqual(self.cat.state, "hunt")
        self.advance(0.02, (800, 500))
        self.assertNotEqual(self.cat.sprite, "look-away")
        self.advance(0.1, (800, 500))
        self.assertEqual(self.cat.state, "run")

    def test_hunt_that_waits_in_vain_ends_in_grooming(self):
        self.advance(0.8, (560, 500))
        self.assertEqual(self.cat.state, "hunt")
        self.advance(2, (560, 500))
        self.assertEqual(self.cat.state, "groom")

    def test_slow_approach_does_not_sniff_and_head_click_pets(self):
        self.advance(0.02, (550, 500))
        shown = set()
        for i in range(30):
            self.advance(0.02, (550 - i, 500))
            shown.add(self.cat.sprite)
        self.assertNotIn("sniff", shown)
        self.assertEqual(self.cat.state, "groom")
        head = (520, 482)
        self.cat.press(head)
        self.cat.release(head)
        self.assertEqual(self.cat.state, "happy-pet")
        self.assertEqual(self.frames_for(1.5, head, "happy-pet"), set(range(SPRITES["happy-pet"])))
        self.assertEqual(self.cat.state, "groom")

    def test_sleep_ear_and_stretch(self):
        self.advance(4.1, (500, 500))
        self.assertEqual(self.cat.state, "sleep")
        self.advance(0.02, (515, 500))
        self.assertEqual(self.cat.state, "sleep-ear")
        self.assertEqual(self.frames_for(0.8, (515, 500), "sleep-ear"), set(range(SPRITES["sleep-ear"])))
        self.assertEqual(self.cat.state, "sleep")
        self.advance(10, (515, 500))
        self.advance(0.02, (800, 500))
        self.assertEqual(self.cat.state, "stretch")
        self.assertEqual(self.frames_for(2, (800, 500), "stretch"), set(range(SPRITES["stretch"])))
        self.assertEqual(self.cat.state, "run")

    def test_hard_turn_returns_to_chase(self):
        self.advance(0.26, (850, 500))
        self.advance(0.02, (200, 500))
        self.assertEqual(self.cat.state, "turn")
        self.assertFalse(self.cat.mirrored)
        self.assertEqual(self.frames_for(0.8, (200, 500), "turn"), set(range(SPRITES["turn"])))
        self.assertEqual((self.cat.state, self.cat.sprite), ("run", "left"))
