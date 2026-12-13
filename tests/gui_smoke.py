"""Run inside a desktop (or Xvfb): python -m tests.gui_smoke --out folder."""
import argparse
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import app as app_module
from app import Board, RTL, load_fonts, parse
import preferences
from board_logic import BY_KEY
from speech import play_async


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--out', type=Path, required=True)
    cli.add_argument('--size', default='1120x690')
    cli.add_argument('--mute', action='store_true', help='use a spy instead of real playback')
    options = cli.parse_args()
    options.out.mkdir(parents=True, exist_ok=True)
    width, height = map(int, options.size.split('x'))
    app = QApplication([])
    app.setLayoutDirection(RTL)
    load_fonts()
    temp = TemporaryDirectory()
    cfg = Path(temp.name) / 'settings.json'
    app_module.load_settings = lambda: preferences.load(cfg)
    app_module.save_settings = lambda mode, voice: preferences.save(mode, voice, cfg)
    launched = time.monotonic()
    calls = []
    completed = []

    def player(key, text, done):
        calls.append((key, time.monotonic() - launched))
        def callback(status):
            completed.append((key, status))
            done(status)
        if options.mute:
            callback('ok')
        else:
            play_async(key, text, callback)

    board = Board(parse([]), player)
    board.resize(width, height)
    board.show()
    board.activateWindow()
    board.raise_()
    QTest.qWait(260)
    assert board.isActiveWindow()
    assert QApplication.layoutDirection() == Qt.LayoutDirection.RightToLeft
    _, _, _, _, grid, strip, actions = board.geometry_for_board()
    assert grid['yes'].center().x() > grid['help'].center().x()
    assert all(board.rect().contains(r.toRect()) for r in (grid | actions).values())
    neutral = QPoint(board.width() // 2, int(strip.center().y()))

    def move(point):
        QCursor.setPos(board.mapToGlobal(point.toPoint() if hasattr(point, 'toPoint') else point))

    def snap(name):
        # Capture real desktop pixels, including the app's native frame if present.
        pix = app.primaryScreen().grabWindow(0)
        assert pix.save(str(options.out / (name + '.png')))

    move(neutral)
    QTest.qWait(220)
    snap('01-grid')
    for mode, key in [('mouse', 'yes'), ('hand', 'water'), ('head', 'doctor')]:
        board.sim = mode if mode != 'mouse' else None
        QTest.mouseClick(board.buttons[mode], Qt.MouseButton.LeftButton)
        assert board.mode == mode
        move(grid[key].center())
        QTest.qWait(175)
        assert board.flow.pending is None
        assert len(calls) == len(completed)
        QTest.qWait(515)
        assert board.flow.pending == key
        n = len(calls)
        QTest.qWait(250)
        assert len(calls) == n
        if mode == 'hand':
            snap('02-hand-selected')
        move(actions['confirm'].center())
        QTest.qWait(300)
        assert not board.speaking and len(calls) == n
        if mode == 'head':
            snap('03-head-confirming')
        QTest.qWait(690)
        assert len(calls) == n + 1 and calls[-1][0] == key
        for _ in range(50):
            if len(completed) > n and board.spoken == BY_KEY[key].label:
                break
            QTest.qWait(100)
        assert completed[-1] == (key, 'ok'), completed
        assert board.spoken == BY_KEY[key].label
        QTest.qWait(975)
        assert len(calls) == n + 1, 'Holding confirmation repeated speech'
        if mode == 'head':
            snap('04-audio-played')
        move(neutral)
        QTest.qWait(165)
        assert not board.flow.rearm
        print(f'{mode}: selection, separate confirmation, one playback, rearmed', flush=True)

    move(grid['help'].center())
    QTest.qWait(705)
    assert board.flow.pending == 'help'
    move(actions['cancel'].center())
    QTest.qWait(600)
    assert not board.flow.pending and len(calls) == 3
    print('cancel: no playback', flush=True)
    def pick(key):
        geometry = board.geometry_for_board()
        move(neutral)
        QTest.qWait(80)
        move(geometry[4][key].center())
        QTest.qWait(665)
        assert board.flow.pending == key, (key, board.flow.pending)
        move(geometry[6]['confirm'].center())
        QTest.qWait(920)
        assert board.flow.pending is None
        move(neutral)
        QTest.qWait(115)

    board.sim = None
    board.set_mode('mouse')
    pick('more')
    assert board.pages.page == 'menu'
    snap('05-categories')
    pick('food')
    assert board.pages.page == 'food'
    snap('06-food')
    pick('food-0')
    for _ in range(20):
        if not board.speaking:
            break
        QTest.qWait(50)
    assert calls[-1][0] is None
    if sys.platform != 'win32' and not options.mute:
        assert board.audio_error == ('no-voice', 'أنا جعان')
        snap('07-no-voice')
    pick('write')
    pick('key-ن')
    pick('key-ع')
    pick('space')
    pick('delete')
    pick('key-م')
    assert board.pages.typed == 'نعم'
    snap('08-keyboard')
    pick('say-typed')
    for _ in range(20):
        if not board.speaking:
            break
        QTest.qWait(50)
    if sys.platform != 'win32' and not options.mute:
        assert board.audio_error == ('no-voice', 'نعم')
    pick('back')
    assert board.pages.page == 'food'
    print('category navigation, unavailable voice, keyboard edit, exact typed text and back passed', flush=True)
    board.close()
    temp.cleanup()


if __name__ == '__main__':
    main()
