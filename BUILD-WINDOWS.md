# Building the Windows file

Use Windows x64 and Python 3.11. From the source folder on Windows:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-build.txt
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean ArabicAAC.spec
```

The result is `dist/ArabicAAC.exe`, or the artifact produced by the `workflow_dispatch`
step when the included workflow runs. A tag like `v0.2.0` builds and then prepares a
*draft* GitHub release and adds the files without publishing the draft. There is no exe,
size or fingerprint to quote before the build has actually run on Windows.

`ArabicAAC.spec` keeps `mediapipe/modules` in place relative to the MediaPipe package,
including the `.binarypb` graph files and the `.tflite` models for the hand, the face and
the iris. It bundles the whole `assets` folder (two fonts and three sets of ten audio
files), and puts `windows_voice.ps1` inside the bundle. Bundled resources are read
through the module path, and the app saves `settings.json` next to the EXE rather than in
the temporary unpack folder.

After the build, run the EXE test that mirrors the automated step:

```powershell
$exe = (Resolve-Path 'dist/ArabicAAC.exe').Path
$smoke = Join-Path (Split-Path $exe) 'smoke.json'
$p = Start-Process -FilePath $exe -ArgumentList ('--verify-release "' + $smoke + '"') -PassThru -Wait
$p.ExitCode
Get-Content $smoke
Get-FileHash $exe -Algorithm SHA256
(Get-Item $exe).Length
```

The test checks that the interface starts, saves a picture, opens the hand and face models
with the iris mode, and exercises 30 different recordings inside the app. It does not test
a live camera, usability, or how clear the voice sounds on a real person's headphones.
Once it passes, move only the EXE to a separate folder on a machine without Python, try
the three voices and saving the mode, then try the camera and the tracking accuracy there.
