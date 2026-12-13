from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from preferences import load, save, settings_path
from board_logic import BY_KEY
from speech import clip_path
from release_check import assets
import sys


class PreferenceTest(TestCase):
    def test_round_trip_and_invalid_file(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'settings.json'
            self.assertEqual(load(path),{'mode':'mouse','voice':'leda'})
            save('gaze','aoede',path)
            self.assertEqual(load(path),{'mode':'gaze','voice':'aoede'})
            path.write_text('{',encoding='utf-8')
            self.assertEqual(load(path),{'mode':'mouse','voice':'leda'})

    def test_frozen_settings_live_beside_exe(self):
        with patch.object(sys,'frozen',True,create=True),patch.object(sys,'executable','ArabicAAC.exe'):
            self.assertEqual(settings_path(),Path('settings.json').resolve())

    def test_thirty_distinct_assets(self):
        self.assertEqual(len(set(assets().values())),30)
        self.assertEqual(clip_path('water','charon').parent.name,'charon')
        self.assertEqual(clip_path('water','aoede').parent.name,'aoede')
        self.assertEqual(clip_path('water','leda').parent.name,'voices')
