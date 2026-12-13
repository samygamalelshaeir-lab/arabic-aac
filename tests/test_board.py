import math
import unittest
from pathlib import Path
from types import SimpleNamespace
import wave

from board_logic import BY_KEY, CATEGORIES, Confirmation, Pages
from inputs import HeadPointer, Stabilizer, hand_point
from tests.hand_geometry import landmarks


class ConfirmationTest(unittest.TestCase):
    def setUp(self):
        self.c = Confirmation()

    def choose(self):
        self.assertIsNone(self.c.step('water', 1.0))
        self.assertIsNone(self.c.step('water', 1.56))
        self.assertEqual(self.c.pending, 'water')

    def test_select_and_independent_confirm(self):
        self.choose()
        self.assertIsNone(self.c.step('doctor', 2.0))
        self.assertEqual(self.c.pending, 'water')
        self.assertIsNone(self.c.step('confirm', 3.0))
        self.assertIsNone(self.c.step('confirm', 3.84))
        self.assertEqual(self.c.step('confirm', 3.86), 'water')
        self.assertIsNone(self.c.step('confirm', 5.0))
        self.assertIsNone(self.c.step('water', 6.0))
        self.assertIsNone(self.c.step(None, 6.1))
        self.assertIsNone(self.c.step('no', 6.2))
        self.assertIsNone(self.c.step('no', 6.8))
        self.assertEqual(self.c.pending, 'no')

    def test_early_confirm_has_no_effect(self):
        self.assertIsNone(self.c.step('confirm', 3.0))
        self.assertIsNone(self.c.step('confirm', 5.0))
        self.assertIsNone(self.c.pending)

    def test_cancel(self):
        self.choose()
        self.assertIsNone(self.c.step('cancel', 2.0))
        self.assertIsNone(self.c.step('cancel', 2.33))
        self.assertIsNone(self.c.pending)
        self.assertIsNone(self.c.step('confirm', 3.0))
        self.assertIsNone(self.c.step('confirm', 4.0))

    def test_timeout(self):
        self.choose()
        self.assertIsNone(self.c.step('confirm', 13.1))
        self.assertIsNone(self.c.step('confirm', 13.6))
        self.assertIsNone(self.c.pending)

    def test_tracking_loss_interrupts_confirmation(self):
        self.choose()
        self.c.step('confirm', 2.)
        self.c.step(None, 2.7)
        self.assertIsNone(self.c.step('confirm', 2.9))
        self.assertIsNone(self.c.step('confirm', 3.65))
        self.assertEqual(self.c.step('confirm', 3.80), 'water')

    def test_brief_crossing_does_not_select(self):
        self.c.step('doctor', 1.)
        self.c.step('water', 1.3)
        self.c.step(None, 1.6)
        self.assertIsNone(self.c.pending)


class InputTest(unittest.TestCase):
    def test_hand_reuses_landmark_classifier_for_palm_and_index(self):
        for pose in ('index_up', 'index_right', 'palm'):
            with self.subTest(pose=pose):
                left = hand_point(landmarks(pose, size=46, center=(210, 300)), 640, 480)
                right = hand_point(landmarks(pose, size=46, center=(350, 300)), 640, 480)
                self.assertLess(left[0], right[0])
        for pose in ('fist', 'pinch', 'thumb_up'):
            self.assertIsNone(hand_point(landmarks(pose, size=48), 640, 480))

    def test_head_calibrates_and_moves(self):
        def face(x, y):
            return SimpleNamespace(landmark=(None, SimpleNamespace(x=x, y=y)))
        head = HeadPointer()
        self.assertEqual(head(face(.53, .49)), (.5, .5))
        x, y = head(face(.59, .41))
        self.assertGreater(x, .5)
        self.assertLess(y, .5)
        head.center = None
        self.assertEqual(head(face(.61, .42)), (.5, .5))

    def test_smoothing_does_not_keep_stale_target(self):
        stabilizer = Stabilizer()
        self.assertEqual(stabilizer.apply((.2, .5)), (.2, .5))
        self.assertIsNone(stabilizer.apply(None))
        self.assertEqual(stabilizer.apply((.8, .5)), (.8, .5))
        self.assertIsNone(stabilizer.apply((.8, math.nan)))

    def test_every_phrase_has_non_silent_offline_wave(self):
        folder = Path(__file__).parents[1] / 'assets' / 'voices'
        self.assertEqual({p.stem for p in folder.glob('*.wav')}, set(BY_KEY))
        for key in BY_KEY:
            with self.subTest(key=key), wave.open(str(folder / f'{key}.wav')) as wav:
                self.assertEqual((wav.getnchannels(), wav.getsampwidth()), (1, 2))
                self.assertGreater(wav.getnframes(), wav.getframerate() / 4)
                self.assertGreater(len(set(wav.readframes(wav.getnframes()))), 200)


class PagesTest(unittest.TestCase):
    def test_every_category_has_eight_unique_speech_cells_and_navigation(self):
        board = Pages()
        for key in CATEGORIES:
            self.assertIsNone(board.commit('more'))
            self.assertIsNone(board.commit(key))
            cells = board.cells()
            self.assertEqual(len(cells), 10)
            self.assertEqual(len({c.key for c in cells}), 10)
            for c in cells[:8]:
                self.assertEqual(board.commit(c.key), (None, c.label))
            self.assertIsNone(board.commit('write'))
            self.assertEqual(board.page, 'keyboard')
            self.assertIsNone(board.commit('back'))
            self.assertEqual(board.page, key)
            self.assertIsNone(board.commit('back'))
            self.assertIsNone(board.commit('back'))
            self.assertEqual(board.page, 'home')

    def test_keyboard_exact_text_and_no_empty_or_repeated_space(self):
        board = Pages()
        board.commit('more')
        board.commit('write')
        for key in ('say-typed', 'space', 'delete'):
            self.assertIsNone(board.commit(key))
        self.assertEqual(board.typed, '')
        for c in 'أنا':
            board.commit('key-' + c)
        for _ in range(3):
            board.commit('space')
        for c in 'بخير':
            board.commit('key-' + c)
        self.assertEqual(board.commit('say-typed'), (None, 'أنا بخير'))
        board.commit('delete')
        self.assertEqual(board.typed, 'أنا بخي')

    def test_all_bundled_keys_match_clip_dispatch(self):
        board = Pages()
        for phrase in BY_KEY.values():
            self.assertEqual(board.commit(phrase.key), (phrase.key, phrase.label))
        self.assertIsNone(board.commit('food-0'))


if __name__ == '__main__':
    unittest.main()
