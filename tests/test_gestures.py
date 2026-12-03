import unittest
from types import SimpleNamespace

import numpy as np

from config import PALETTES
from effects import HudEffects, PullRectangleEffect
from hud_renderer import _draw_fireworks, draw_pull_rectangle
from tracker import is_middle_finger, is_peace_sign


def landmarks(extended):
    points = [(0.0, 0.0)] * 21
    points = list(points)
    for tip, pip, x in ((8, 6, 0), (12, 10, 1), (16, 14, 2), (20, 18, 3)):
        points[pip] = (float(x), 2.0)
        points[tip] = (float(x), 4.0 if tip in extended else 1.5)
    return points


def make_hand(center, peace_sign=False, middle_finger=False, finger_count=2):
    return SimpleNamespace(
        center=center,
        palm_size=60.0,
        peace_sign=peace_sign,
        middle_finger=middle_finger,
        finger_count=finger_count,
        spread_ratio=1.8,
        fingertips={"middle": (center[0], center[1] - 30)},
    )


class GestureTests(unittest.TestCase):
    def test_detects_peace_sign_and_middle_finger(self):
        self.assertTrue(is_peace_sign(landmarks({8, 12})))
        self.assertTrue(is_middle_finger(landmarks({12})))
        self.assertFalse(is_middle_finger(landmarks({8, 12})))
        self.assertFalse(is_peace_sign(landmarks({12})))

    def test_fireworks_require_reality_bend_and_middle_finger(self):
        effects = HudEffects()
        hand = make_hand((320, 240), middle_finger=True, finger_count=1)

        effects.update(hand, 1 / 30, reality_bend_enabled=False)
        self.assertEqual(effects.fireworks, [])

        effects.update(hand, 1 / 30, reality_bend_enabled=True)
        self.assertEqual(len(effects.fireworks), 1)
        self.assertEqual(effects.fireworks[0].center, (320, 210))

        image = np.zeros((480, 640, 3), dtype=np.uint8)
        _draw_fireworks(image, effects, PALETTES[0])
        self.assertGreater(int(image.sum()), 0)

        hand.middle_finger = False
        for _ in range(40):
            effects.update(hand, 1 / 30, reality_bend_enabled=True)
        self.assertEqual(effects.fireworks, [])

    def test_fist_open_blast_still_works(self):
        effects = HudEffects()
        hand = make_hand((320, 240), finger_count=0)
        for _ in range(6):
            effects.update(hand, 1 / 30)

        hand.finger_count = 4
        effects.update(hand, 1 / 30)
        self.assertEqual(len(effects.shockwaves), 1)
        self.assertEqual(effects.state, "DISCHARGE")

    def test_portal_requires_reality_bend_and_tracks_hand_spacing(self):
        portal = PullRectangleEffect()
        hands = [make_hand((220, 240), peace_sign=True), make_hand((420, 240))]

        portal.update(hands, 1 / 30)
        self.assertFalse(portal.visible)
        portal.update(hands, 1 / 30, reality_bend_enabled=True)
        self.assertTrue(portal.visible)
        initial_width = portal.endpoints[1][0] - portal.endpoints[0][0]

        hands = [make_hand((120, 240), peace_sign=True), make_hand((520, 240))]
        portal.update(hands, 1 / 30, reality_bend_enabled=True)
        self.assertGreater(portal.endpoints[1][0] - portal.endpoints[0][0], initial_width)

        image = np.zeros((480, 640, 3), dtype=np.uint8)
        rendered = draw_pull_rectangle(image, portal, PALETTES[0], reality_bend=1.0)
        self.assertEqual(rendered.shape, image.shape)
        self.assertGreater(int(rendered.sum()), 0)


if __name__ == "__main__":
    unittest.main()
