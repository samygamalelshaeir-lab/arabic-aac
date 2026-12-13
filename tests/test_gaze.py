import math
import unittest
from types import SimpleNamespace

from gaze import GazeCalibration, TARGETS


class GazeTest(unittest.TestCase):
    def sweep(self, points):
        cal=GazeCalibration()
        for i,xy in enumerate(points):
            for step in range(50):
                now = i*2 + step/25
                cal.feed((*xy,.5,.5),now,now)
                if len(cal.points)>i: break
        return cal

    def test_four_corners_and_center(self):
        values=((.30,-.04),(.66,.02),(.71,.22),(.35,.16))
        cal = self.sweep(values)
        self.assertTrue(cal.ready)
        for point, expected in zip(values,TARGETS):
            for actual,wanted in zip(cal.map(point),expected):
                self.assertAlmostEqual(actual,wanted)
        self.assertIsNone(cal.map(None))

    def test_reject_degenerate_calibration(self):
        self.assertFalse(self.sweep([(.4,.1)] * 4).ready)

    def test_no_repeated_frame_count(self):
        cal=GazeCalibration()
        for i in range(80): cal.feed((.4,.1,.5,.5), 1, i/20)
        self.assertEqual(len(cal.points),0)
