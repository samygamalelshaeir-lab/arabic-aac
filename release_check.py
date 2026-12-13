"""Build-time and frozen runtime checks, invoked with --verify-release PATH."""
from hashlib import sha256
from pathlib import Path
import json
import wave

from board_logic import BY_KEY
from preferences import VOICES
from speech import AUDIO,clip_path

MODELS = {
    'hand': ['hand_landmark/hand_landmark_tracking_cpu.binarypb',
             'hand_landmark/hand_landmark_full.tflite','palm_detection/palm_detection_full.tflite'],
    'face': ['face_landmark/face_landmark_front_cpu.binarypb',
             'face_landmark/face_landmark_with_attention.tflite','face_detection/face_detection_short_range.tflite'],
}


def assets():
    return {str(clip_path(key,voice).relative_to(AUDIO)): sha256(clip_path(key,voice).read_bytes()).hexdigest()
            for voice in VOICES for key in BY_KEY}


def verify(destination):
    import sys
    import numpy as np
    import mediapipe as mp
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest
    from app import Board, RTL, load_fonts, parse

    clips=assets()
    if len(clips)!=30 or len(set(clips.values()))!=30: raise ValueError('Expected 30 distinct WAVs')
    for filename in clips:
        with wave.open(str(AUDIO / filename)) as f:
            if (f.getnchannels(),f.getsampwidth(),f.getframerate())!=(1,2,24000) or f.getnframes()<6000:
                raise ValueError(filename)
    modules=Path(mp.__file__).parent/'modules'
    for needed in MODELS.values():
        for model in needed:
            if not (modules/model).is_file(): raise FileNotFoundError(model)
    blank=np.zeros((240,320,3),dtype=np.uint8)
    with mp.solutions.hands.Hands() as m: m.process(blank)
    with mp.solutions.face_mesh.FaceMesh(refine_landmarks=True) as m: m.process(blank)
    app=QApplication([]);app.setLayoutDirection(RTL);load_fonts()
    board=Board(parse(['--mode','mouse']));screen=app.primaryScreen().availableGeometry()
    board.resize(min(1120,screen.width()),min(690,screen.height()));board.show();QTest.qWait(350)
    if not board.isVisible() or any(board.findChildren(cls)==[] for cls in (type(board.setup_button),)):
        raise RuntimeError('Board or settings button failed to show')
    screenshot=destination.with_suffix('.png'); pix=board.grab()
    if pix.isNull() or not pix.save(str(screenshot)): raise RuntimeError('Screenshot failed')
    result={'frozen':getattr(sys,'frozen',False),'platform':sys.platform,'clips':clips,'models':MODELS,'ui':'started','screenshot':screenshot.name}
    destination.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');board.close()
