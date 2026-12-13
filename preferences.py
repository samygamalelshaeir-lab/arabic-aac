"""Small per-install preferences, beside the source entry point or frozen EXE."""
import json
import sys
from pathlib import Path

MODES = ('mouse','hand','head','gaze')
VOICES = ('leda','charon','aoede')
VOICE_NAMES = dict(zip(VOICES, ('ليدا', 'شارون', 'أويدي')))
DEFAULTS = {'mode':'mouse', 'voice':'leda'}


def settings_path():
    binary = Path(sys.executable if getattr(sys,'frozen',False) else __file__)
    return binary.resolve().with_name('settings.json')


def load(path=None):
    path = path or settings_path()
    out = DEFAULTS.copy()
    try:
        cfg=json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(cfg,dict): return out
    except (OSError, ValueError):
        return out
    if cfg.get('mode') in MODES: out['mode']=cfg['mode']
    if cfg.get('voice') in VOICES: out['voice']=cfg['voice']
    return out


def save(mode,voice,path=None):
    if mode not in MODES or voice not in VOICES:
        raise ValueError('Unknown option')
    path=path or settings_path()
    temp=path.with_name(path.name+'.tmp')
    temp.write_text(json.dumps({'mode':mode,'voice':voice},indent=2)+'\n',encoding='utf-8')
    temp.replace(path)
