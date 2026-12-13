"""Play bundled Egyptian Arabic clips or use an installed Windows Arabic voice."""
from pathlib import Path
import shutil
import subprocess
import sys
from threading import Thread
from preferences import VOICES

ROOT = Path(__file__).resolve().parent
AUDIO = ROOT / 'assets' / 'voices'


def clip_path(key, voice='leda'):
    if voice not in VOICES:
        raise ValueError('Unknown voice')
    return AUDIO / ('' if voice == 'leda' else voice) / f'{key}.wav'


def play(key, text, voice='leda'):
    if key is not None:
        path = clip_path(key, voice)
        if sys.platform == 'win32':
            import winsound
            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_NODEFAULT)
            return 'ok'
        player = shutil.which('paplay') or shutil.which('aplay')
        if not player:
            return 'audio-error'
        subprocess.run([player, str(path)], check=True, timeout=12, capture_output=True)
        return 'ok'

    if sys.platform != 'win32':
        return 'no-voice'
    # Text is UTF-8 data over stdin only. It never becomes PowerShell syntax.
    script = (ROOT / 'windows_voice.ps1').read_text(encoding='ascii')
    result = subprocess.run(['powershell.exe', '-NoLogo', '-NoProfile', '-NonInteractive',
                             '-Command', script], input=text.encode('utf-8'),
                            capture_output=True, timeout=40, creationflags=subprocess.CREATE_NO_WINDOW)
    return {0: 'ok', 3: 'no-voice'}.get(result.returncode, 'audio-error')


def play_async(key, text, complete, *, voice='leda'):
    def run():
        try:
            status = play(key, text, voice)
        except Exception as exc:
            print(f'Audio: {exc}', flush=True)
            status = 'audio-error'
        complete(status)
    Thread(target=run, daemon=True).start()
