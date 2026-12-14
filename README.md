# Arabic AAC Board (v0.2.0, experimental)

An Arabic augmentative and alternative communication (AAC) board for a person who cannot speak. The person selects a phrase in Egyptian Arabic, confirms the selection, and the app speaks it aloud. Selection can be controlled with a mouse, hand movement, head movement, or eye gaze.

This is an experimental build for trying with the intended person under the supervision of someone who understands their needs. It is not a replacement for another way to communicate, and it does not call anyone or request help. Keep another communication method available, especially in emergencies.

## No executable or published release

There is no `ArabicAAC.exe` or other built executable in this repository, and no release or tag has been published. The repository contains the v0.2.0 source and a Windows build workflow. `ArabicAAC.exe` would be produced by running that workflow on Windows x64; it has not been produced. There is no executable size or SHA-256 hash to report.

## What v0.2.0 includes

- Ten base phrases in Egyptian Arabic, with three selectable recorded voices (Lida, Sharon, and Ouidi).
- Five phrase categories (food and drink, body and pain, people, places, and feelings), each with eight phrases.
- An Arabic typing board for composing and speaking free text.
- Four control methods: mouse, hand, head, and eye gaze.
- The selected voice and control method are saved in `settings.json` beside the app.

## Run on Windows

1. Install **64-bit Python 3.11**, extract the entire project folder, and open PowerShell in that folder.
2. Run these commands. The first package installation needs internet access; after that, the app does not need internet access.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Run the app from a folder where it can write `settings.json`.

- **Mouse:** This is the starting mode. Move the pointer without clicking and dwell over a phrase for about half a second. Then move it to **Speak now** and dwell for less than a second. **Cancel** or `Esc` clears the selection before speech. An unconfirmed selection expires after 12 seconds.
- **Hand:** Choose Hand, or start with `app.py --mode hand`. Face the camera and point with your index finger or move an open palm.
- **Head:** Choose Head, or start with `app.py --mode head`. Sit comfortably in front of the camera and move your head slightly to guide the point. **Recenter** recenters the pointer using the position of your nose.
- **Eye:** Choose Eye, sit in good lighting, keep your head still, and look at the four calibration points in sequence. Selection is unavailable until calibration succeeds.
- If the camera does not open, check desktop-app camera permission and close other apps that may be using it. If you have two cameras, try `app.py --mode head --camera 1`. You can try movement **without a camera** with `app.py --simulate hand` or `app.py --simulate head`. Press `F11` for full screen.

### More phrases and typing

Dwell over **Something else**, then **Confirm**, to open the five categories. Each category has eight phrases, plus **Type** and **Back**. In the keyboard board, choose a letter, space, or delete, then dwell over **Confirm**. When finished, choose **Speak text**, then **Speak now**. Navigation and letters do not speak. This version has no automatic suggestions or learning from use.

## Speech

- The ten base phrases have natural Egyptian Arabic audio files in `assets/voices/`. Windows plays them locally with `winsound`, without installing another speech engine.
- For category phrases and typed text, the app looks for an available local Arabic voice for Windows `System.Speech`, preferring Egyptian Arabic if available. An Arabic voice listed in Narrator is not necessarily available to this app. If there is no compatible voice, the text remains visible and a clear message appears; the app does not substitute a voice in another language. To add an Arabic speech package, check Windows Settings under Time & language, then Speech.
- The voice selection affects only the ten base phrases. Open Settings, choose a voice, then select **Listen: I want water** to hear a sample before saving.

## Experimental camera modes

The **hand**, **head**, and **eye** modes are all experimental.

- **Eye gaze** is an estimate from an ordinary camera, not a dedicated eye tracker. Lighting, glasses, and head movement can affect it. Its accuracy has not been measured with a person using a live laptop camera. If it is unstable, use head, hand, or mouse control.
- Eye calibration is session-specific and must be repeated when starting Eye mode.

## What has and has not been verified

**Verified:**

- The board, confirm/cancel flow, navigation, and typing were exercised in a real Linux desktop interface with a mouse and simulated hand and head input. The screenshots in `evidence/` are from that run.
- Hand and nose detection with MediaPipe was checked on test images, not a live camera.
- Iris positions were extracted from an image, and calibration was tested with simulated data.
- The ten audio files played on the test machine.
- Logic tests: `python -m unittest discover -v`. GUI smoke test: `python -m tests.gui_smoke --out evidence-test`.

**Not verified:**

- The app has not been run on Windows or with a laptop camera.
- Category phrases and free text have not been tested with Windows speech in this environment.
- Eye-tracking accuracy and tracking quality with a real person have not been measured.
- `ArabicAAC.exe` has not been built or tested on a computer without Python.

These tests do not replace a live camera test on the intended device or checking the audio through speakers with the intended person. Try it before relying on the board, and adjust movement range and dwell time for the user's abilities.

## Windows build

See `BUILD-WINDOWS.md`. The build workflow is in `.github/workflows/build-exe.yml` and is started manually (`workflow_dispatch`). **It has not been run and there is no build output.** Do not publish a release before reviewing the output and testing it on a real device.

## Project files

- `app.py`: Arabic Qt interface.
- `board_logic.py`: phrases, navigation, and confirmation logic.
- `inputs.py`: mouse, hand, and head pointer adapters.
- `gaze.py`: eye calibration.
- `speech.py`: speech-source selection.
- `preferences.py`: saves settings.
- `release_check.py`: checks build output.
- `assets/`: two Arabic fonts and three sets of ten audio files.
- `evidence/`: screenshots from running and testing the app.
- `tests/`: logic and interface tests.

Hand-coordinate logic and gesture classification are from [HandControl](https://github.com/samygamalelshaeir-lab/hand-control), commit `d7107bd931ede9a95f1665336ac067efc8f03725`, with its MIT license included in `third_party/`. The app does not move the system pointer using camera gestures. Camera processing happens on-device; the app does not save or send camera images.
