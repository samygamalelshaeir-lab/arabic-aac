# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

source = Path(SPECPATH).resolve()
mp_data, mp_binaries, mp_imports = collect_all('mediapipe')
# Keep mediapipe/modules intact: the native graph resolves these relative paths.
# Includes binarypb and TFLite models, including face_landmark_with_attention.tflite.
datas = mp_data + [(str(source / 'assets'), 'assets'),
                   (str(source / 'windows_voice.ps1'), '.')]
a = Analysis([str(source / 'app.py')], pathex=[str(source)], binaries=mp_binaries,
             datas=datas, hiddenimports=mp_imports,
             excludes=['PyQt5','PyQt6','tkinter','IPython','pytest','torch','tensorflow'])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='ArabicAAC',
          console=False, debug=False, strip=False, upx=False)
