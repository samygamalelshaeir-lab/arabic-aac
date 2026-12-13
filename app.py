from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QFontDatabase, QFontMetrics, QImage, QLinearGradient, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QHBoxLayout, QLabel,
    QPushButton, QVBoxLayout, QWidget)

from board_logic import Confirmation, Pages
from gaze import GazeCalibration, TARGETS
from inputs import CameraInput, HeadPointer, Stabilizer, hand_point
from speech import play_async
from preferences import VOICE_NAMES, load as load_settings, save as save_settings

ROOT = Path(__file__).resolve().parent
RTL = Qt.LayoutDirection.RightToLeft
CENTER = Qt.AlignmentFlag.AlignCenter
RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter
LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter
MODES = {'mouse': 'الفأرة', 'hand': 'اليد', 'head': 'الرأس', 'gaze': 'العين'}
HELP = 'اثبت فوق أي اختيار، ثم اثبت فوق زر التأكيد.'
BASE = '#EFF3ED'
INK = '#172E2A'
MUTED = '#34534C'
LINE = '#768F86'
TEAL = '#006354'
BLUE = '#224D96'
CANCEL = '#902C45'
AMBER = '#6B4615'
WHITE = '#FFFFFF'


class Board(QWidget):
    played = Signal(str, str)
    preview_finished = Signal(str)

    def __init__(self, args, player=play_async):
        super().__init__()
        self.setWindowTitle('لوحة الكلام')
        self.setObjectName('ArabicAAC')
        self.setAccessibleName('لوحة الكلام')
        self.setAccessibleDescription(HELP)
        self.setMinimumSize(720, 490)
        self.resize(1120, 690)
        self.player = player
        self.preview_playing = False
        self.voice = load_settings()['voice']
        self.setup_dialog = None
        self.settings_warning = False
        self.setup_button = QPushButton('الإعدادات', self)
        self.setup_button.clicked.connect(self.show_settings)
        self.args = args
        self.mode = 'mouse'
        self.sim = args.simulate
        self.camera = None
        self.point = None
        self.camera_status = ''
        self.sim_head = HeadPointer()
        self.gaze = GazeCalibration()
        self.gaze_smooth = Stabilizer()
        self.gaze_raw = None
        self.preview = None
        self.pages = Pages()
        self.flow = Confirmation(args.select_seconds, args.confirm_seconds)
        self.speaking = None
        self.spoken = None
        self.audio_error = None
        self.played.connect(self.done)
        self.preview_finished.connect(self.preview_done)
        self.buttons = {}
        for mode in ('gaze', 'head', 'hand', 'mouse'):
            button = QPushButton(MODES[mode], self)
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _, chosen=mode: self.choose_mode(chosen))
            self.buttons[mode] = button
        self.center_btn = QPushButton('ضبط المركز', self)
        self.center_btn.clicked.connect(self.recenter)
        self.center_btn.hide()
        self.setStyleSheet('''QPushButton {background:#FAFCFA;color:#23433B;
            border:1px solid #768F86;border-radius:10px;font-weight:700;}
            QPushButton:checked {background:#17594E;color:#FFFFFF;border-color:#17594E;}
            QPushButton:focus {border:2px solid #224D96;}
            QPushButton:checked:focus {border:2px solid #75C4B0;}
            QPushButton:hover:!checked {background:#E3F1EA;}''')
        self.set_mode(args.simulate or args.mode or load_settings()['mode'])
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(25)

    def choose_mode(self, mode):
        self.set_mode(mode)
        try:
            save_settings(self.mode, self.voice)
        except OSError:
            self.settings_warning = True

    def show_settings(self):
        if self.speaking or self.preview_playing or self.setup_dialog:
            return
        self.flow.reset()
        dialog=QDialog(self)
        self.setup_dialog=dialog
        dialog.setWindowTitle('إعدادات لوحة الكلام')
        dialog.setMinimumWidth(460)
        dialog.setModal(True)
        layout=QVBoxLayout(dialog)
        layout.setContentsMargins(24,20,24,20)
        layout.setSpacing(12)
        label=QLabel('صوت العبارات الأساسية')
        label.setStyleSheet('font-size: 23px; font-weight: 700;')
        layout.addWidget(label)
        selected=QComboBox(dialog)
        selected.setAccessibleName('الصوت')
        for key,name in VOICE_NAMES.items(): selected.addItem(name,key)
        selected.setCurrentIndex(selected.findData(self.voice))
        selected.setMinimumHeight(39)
        layout.addWidget(selected)
        sample=QPushButton('اسمع «عايز مياه»')
        sample.setMinimumHeight(46)
        warning=QLabel('اختر صوتًا للاستماع إليه قبل الحفظ.')
        warning.setWordWrap(True)
        sample.clicked.connect(lambda: self.preview_voice(selected.currentData(), sample, warning))
        layout.addWidget(sample)
        label=QLabel('وضع التحكم عند فتح التطبيق')
        label.setStyleSheet('font-size: 20px; font-weight: 700;')
        layout.addWidget(label)
        access=QComboBox(dialog)
        access.setAccessibleName('وضع التحكم')
        for key,name in MODES.items(): access.addItem(name,key)
        access.setCurrentIndex(access.findData(self.mode))
        access.setMinimumHeight(39)
        layout.addWidget(access)
        layout.addWidget(warning)
        row=QHBoxLayout()
        save=QPushButton('حفظ')
        cancel=QPushButton('إغلاق')
        for b in (save,cancel): b.setMinimumHeight(43);row.addWidget(b)
        cancel.clicked.connect(dialog.close)
        def apply():
            try: save_settings(access.currentData(), selected.currentData())
            except OSError:
                warning.setText('تعذّر حفظ الإعدادات. انقل التطبيق إلى مجلد يمكن الكتابة فيه.')
                return
            self.voice=selected.currentData()
            if self.mode!=access.currentData(): self.set_mode(access.currentData())
            self.settings_warning=False
            dialog.accept()
        save.clicked.connect(apply)
        layout.addLayout(row)
        self.setup_preview_controls=(sample,warning,save,selected)
        dialog.finished.connect(lambda: self.close_settings())
        dialog.open()

    def close_settings(self):
        dialog=self.setup_dialog
        self.setup_dialog=None
        self.setup_preview_controls=None
        self.flow.reset()
        self.flow.rearm=True
        if dialog: dialog.deleteLater()

    def preview_voice(self, voice, button, warning):
        if self.preview_playing or self.speaking:
            return
        self.preview_playing=True
        for control in self.setup_preview_controls[::2]: control.setEnabled(False)
        self.setup_preview_controls[3].setEnabled(False)
        warning.setText('جارٍ تشغيل العينة: '+VOICE_NAMES[voice])
        play_async('water','عايز مياه',self.preview_finished.emit,voice=voice)

    def preview_done(self,status):
        self.preview_playing=False
        controls=getattr(self,'setup_preview_controls',None)
        if controls:
            for control in (controls[0],controls[2],controls[3]): control.setEnabled(True)
            controls[1].setText('انتهت العينة.' if status=='ok' else 'تعذّر تشغيل العينة. تحقّق من السماعات.')

    def set_mode(self, mode):
        old = self.camera
        if old:
            old.stop.set()
        self.camera = None
        self.point = None
        self.flow.reset()
        self.gaze.reset()
        self.gaze_smooth.apply(None)
        self.gaze_raw = self.preview = None
        self.mode = mode
        self.sim_head.center = (.5, .5)
        self.camera_status = 'opening'
        if mode != 'mouse' and self.sim != mode:
            self.camera = CameraInput(mode, self.args.camera)
        for key, button in self.buttons.items():
            button.setChecked(key == mode)
        if self.isVisible():
            self.setFocus(Qt.FocusReason.OtherFocusReason)
        self.center_btn.setVisible(mode in ('head', 'gaze') and self.sim != mode)
        self.center_btn.setText('معايرة' if mode == 'gaze' else 'ضبط المركز')
        self.update()

    def recenter(self):
        if self.camera and self.mode == 'gaze':
            self.flow.reset()
            self.gaze.reset()
            self.gaze_smooth.apply(None)
        if self.camera and self.mode == 'head':
            self.flow.reset()
            self.camera.recenter.set()

    def resizeEvent(self, event):
        s = self.width() / 1120
        for i, mode in enumerate(('mouse', 'hand', 'head', 'gaze')):
            button = self.buttons[mode]
            button.setGeometry(round((34 + 93 * i) * s), 43 if self.height() >= 600 else 25,
                               max(59, round(83 * s)), 39)
            button.setFont(QFont('Noto Sans Arabic UI', 12))
        self.center_btn.setGeometry(round(405 * s), 43 if self.height() >= 600 else 25,
                                    round(121 * s), 39)
        self.center_btn.setFont(QFont('Noto Sans Arabic UI', 12))
        self.setup_button.setGeometry(round(541 * s), 43 if self.height() >= 600 else 25,
                                      round(110 * s),39)
        self.setup_button.setFont(QFont('Noto Sans Arabic UI',12))
        super().resizeEvent(event)

    def geometry_for_board(self):
        w, h = self.width(), self.height()
        short = h < 600
        mx = 34 if w >= 900 else 22
        heading = 99 if short else 130
        grid_top = heading + (21 if short else 30)
        footer_h = 103 if short else 138
        footer_top = h - footer_h - (11 if short else 22)
        grid_bottom = footer_top - 15
        gap = 10 if w < 900 else 14
        cols = self.pages.columns
        cells = self.pages.cells()
        rows = math.ceil(len(cells) / cols)
        if self.pages.page == 'keyboard':
            gap = 8
        cw = (w - 2 * mx - (cols - 1) * gap) / cols
        ch = (grid_bottom - grid_top - (rows - 1) * gap) / rows
        grid = {}
        for i, cell in enumerate(cells):
            row, col = divmod(i, cols)
            grid[cell.key] = QRectF(w - mx - cw - col * (cw + gap),
                                    grid_top + row * (ch + gap), cw, ch)
        strip = QRectF(mx, footer_top, w - 2 * mx, footer_h)
        ah = 48 if short else 59
        aw = min(233, (w - 2 * mx) * .24)
        ay = strip.bottom() - ah - (10 if short else 17)
        # The confirm and cancel areas are stable, separate from every phrase.
        actions = {'confirm': QRectF(strip.right() - aw - 14, ay, aw, ah),
                   'cancel': QRectF(strip.left() + 14, ay, aw, ah)}
        return mx, heading, grid_top, grid_bottom, grid, strip, actions

    def normalized_pointer(self, point):
        mx, _, top, bottom, _, strip, _ = self.geometry_for_board()
        x, y = point
        mid = (top + bottom) / 2
        yr = top + 2 * y * (mid - top) if y < .5 else mid + 2 * (y - .5) * (strip.bottom() - 12 - mid)
        return QPointF(mx + 4 + x * (self.width() - 2 * mx - 8), yr)

    def sim_pointer(self, local):
        mx, _, top, bottom, _, strip, _ = self.geometry_for_board()
        mid = (top + bottom) / 2
        edge = strip.bottom() - 12
        sx = (local.x() - mx - 4) / (self.width() - 2 * mx - 8)
        sy = (.5 * (local.y() - top) / (mid - top) if local.y() < mid
              else .5 + .5 * (local.y() - mid) / (edge - mid))
        if not (0 <= sx <= 1 and 0 <= sy <= 1):
            return None
        if self.mode == 'hand':
            from tests.hand_geometry import landmarks
            # Build the 21 landmarks so their fingertip falls on the requested point.
            sx, sy = (.15 + .7 * sx) * 640, (.15 + .7 * sy) * 480
            size = 44
            demo = landmarks('index_up', size=size, center=(0, 0))
            tip = demo[8]
            shifted = landmarks('index_up', size=size,
                                center=(sx - tip.x * 640, sy - tip.y * 480))
            return hand_point(shifted, 640, 480)
        face = SimpleNamespace(landmark=[None, SimpleNamespace(
            x=.5 + (sx - .5) * .23, y=.5 + (sy - .5) * .21)])
        return self.sim_head(face)

    def tick(self):
        total = self.geometry_for_board()
        grid, actions = total[4], total[6]
        mouse = self.mapFromGlobal(QCursor.pos())
        point = None
        if self.mode == 'mouse':
            point = QPointF(mouse) if self.rect().contains(mouse) else None
        elif self.sim == self.mode:
            coords = self.sim_pointer(mouse)
            point = self.normalized_pointer(coords) if coords else None
        elif self.camera:
            sample = self.camera.get()
            self.camera_status = sample.status
            now = time.monotonic()
            fresh = sample.point is not None and now - sample.stamp < .25
            if self.mode == 'gaze':
                self.gaze_raw = sample.point if fresh else None
                self.preview = sample.preview
                if self.isActiveWindow() and not self.isMinimized():
                    self.gaze.feed(self.gaze_raw, sample.stamp, now)
                coords = self.gaze_smooth.apply(self.gaze.map(self.gaze_raw))
                if coords is not None:
                    point = self.normalized_pointer(coords)
            elif fresh:
                point = self.normalized_pointer(sample.point)
            if not fresh and self.camera_status == 'tracking':
                self.camera_status = 'lost'

        self.point = point if self.mode != 'mouse' else None
        if not self.isActiveWindow() or self.isMinimized():
            self.flow.reset()
        elif not self.speaking and not self.preview_playing and not self.setup_dialog and (self.mode != 'gaze' or self.gaze.ready):
            available = {cell.key: cell for cell in self.pages.cells() if self.pages.enabled(cell)}
            target = None
            for key, rect in (actions if self.flow.pending else grid).items():
                if point is not None and rect.contains(point):
                    target = key
                    break
            if self.flow.rearm:
                # Must leave all actionable surfaces, not just the new active set.
                target = next((k for k, r in (grid | actions).items()
                               if point is not None and r.contains(point)), None)
            key = self.flow.step(target, time.monotonic(), available)
            if key:
                self.spoken = None
                self.audio_error = None
                request = self.pages.commit(key)
                if request:
                    wav_key, text = request
                    self.speaking = text

                    def complete(status):
                        self.played.emit(text, status)

                    if self.player is play_async:
                        self.player(wav_key, text, complete, voice=self.voice)
                    else:
                        self.player(wav_key, text, complete)
        self.update()

    def done(self, text, status):
        self.speaking = None
        self.spoken = text if status == 'ok' else None
        self.audio_error = None if status == 'ok' else (status, text)

    def closeEvent(self, event):
        if self.camera:
            self.camera.stop.set()
            self.camera.thread.join(.25)
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.flow.reset()
            self.flow.rearm = True
        elif event.key() == Qt.Key.Key_F11:
            self.showNormal() if self.isFullScreen() else self.showFullScreen()
        else:
            super().keyPressEvent(event)

    @staticmethod
    def box(p, rect, bg, line=None, radius=13, thickness=1):
        p.setPen(QPen(QColor(line), thickness) if line else Qt.PenStyle.NoPen)
        p.setBrush(QColor(bg) if isinstance(bg, str) else (bg or Qt.BrushStyle.NoBrush))
        p.drawRoundedRect(rect, radius, radius)

    @staticmethod
    def text(p, rect, message, size, color=INK, bold=False, align=CENTER):
        font = QFont('Noto Sans Arabic UI')
        font.setPixelSize(size)
        font.setBold(bold)
        while font.pixelSize() > 15 and QFontMetrics(font).horizontalAdvance(message) > rect.width() - 4:
            font.setPixelSize(font.pixelSize() - 1)
        if QFontMetrics(font).horizontalAdvance(message) > rect.width() - 4:
            message = QFontMetrics(font).elidedText(message, Qt.TextElideMode.ElideLeft, int(rect.width() - 4))
        p.setFont(font)
        p.setPen(QColor(color))
        p.drawText(rect, align | Qt.TextFlag.TextSingleLine | Qt.TextFlag.TextForceRightToLeft,
                   message)

    @staticmethod
    def gradient(rect, top, bottom):
        tint = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        tint.setColorAt(0, QColor(top))
        tint.setColorAt(1, QColor(bottom))
        return tint

    def surface(self, p, rect, top, bottom, line, radius, border=1):
        # Faint layered shadow plus bottom edge, without overlapping hit areas.
        self.box(p, rect.translated(0, 4), '#15243A32', radius=radius)
        self.box(p, rect.translated(0, 2), '#1625332C', radius=radius)
        self.box(p, rect, self.gradient(rect, top, bottom), line, radius, border)

    def phrase_text(self, p, rect, message, size, color):
        font = QFont('Noto Sans Arabic UI')
        font.setBold(True)
        font.setPixelSize(size)
        bounds = rect.adjusted(9, 0, -9, 0)
        flags = int(CENTER | Qt.TextFlag.TextForceRightToLeft | Qt.TextFlag.TextWordWrap)
        while font.pixelSize() > 16:
            measured = QFontMetrics(font).boundingRect(bounds.toRect(), flags, message)
            if measured.height() < rect.height() - 8 and measured.width() < bounds.width():
                break
            font.setPixelSize(font.pixelSize() - 1)
        p.setFont(font)
        p.setPen(QColor(color))
        p.drawText(bounds, flags, message)

    def paintEvent(self, event):
        w, h = self.width(), self.height()
        short = h < 600
        mx, title_y, top, _, grid, strip, actions = self.geometry_for_board()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        outer = QRectF(self.rect())
        p.fillRect(outer, self.gradient(outer, '#F8F7F0', '#E6EFEA'))
        glow = QRadialGradient(QPointF(w * .97, 0), w * .67)
        glow.setColorAt(0, QColor('#D6EAE0'))
        glow.setColorAt(1, QColor('#00D6EAE0'))
        p.fillRect(outer, glow)
        right = w - mx
        # Small speech mark anchors the title without competing with labels.
        badge_size = 38 if short else 48
        badge = QRectF(right - badge_size, 19 if short else 26, badge_size, badge_size)
        self.box(p, badge, '#D8EAE1', '#83A99B', 11 if short else 13)
        bw = badge_size * .51
        bubble = QRectF(badge.center().x() - bw / 2, badge.center().y() - bw * .43, bw, bw * .68)
        self.box(p, bubble, None, TEAL, 4, 2)
        p.setPen(QPen(QColor(TEAL), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(bubble.bottomRight() - QPointF(6, 0), bubble.bottomRight() - QPointF(9, -4))
        for i in (-1, 0, 1):
            d = QPointF(bubble.center().x() + i * 4, bubble.center().y())
            p.drawPoint(d)
        self.text(p, QRectF(right - badge_size - 302, 10 if short else 13,
                           288, 56 if short else 68),
                  'لوحة الكلام', 39 if short else 50, bold=True, align=RIGHT)
        self.text(p, QRectF(mx, 60 if short else 83, w - mx * 2, 30 if short else 36),
                  HELP, 18 if short or w < 930 else 22, MUTED, align=RIGHT)
        if self.settings_warning:
            mode_note = 'تعذّر حفظ إعدادات التحكم في مجلد التطبيق'
        elif self.mode == self.sim:
            mode_note = 'وضع المحاكاة • حركة المؤشر بدل الكاميرا'
        elif self.mode == 'gaze' and not self.gaze.ready and self.camera_status not in ('unavailable', 'opening'):
            mode_note = 'معايرة العين • انظر إلى النقطة'
        elif self.mode == 'mouse':
            mode_note = 'التحكّم بالفأرة • الكاميرا متوقفة'
        else:
            note = {'opening':'جارٍ فتح الكاميرا', 'tracking':'التتبّع يعمل',
                    'lost':'لم يُرصد الهدف بوضوح', 'unavailable':'الكاميرا غير متاحة • جرّب الفأرة'}
            mode_note = note.get(self.camera_status, 'جارٍ فتح الكاميرا')
        self.text(p, QRectF(mx, title_y - 9, w - mx * 2 - 200, 25),
                  mode_note, 15 if short else 17, TEAL, align=LEFT)
        self.text(p, QRectF(right - 190, title_y - 9, 190, 25),
                  self.pages.title, 19 if short else 21, INK, bold=True, align=RIGHT)
        if self.pages.page == 'keyboard' and self.pages.typed and self.flow.pending:
            self.text(p, QRectF(mx + 235, title_y - 9, max(60, w - 2 * mx - 425), 25),
                      self.pages.typed, 19 if short else 23, INK, bold=True)
        font = max(24, min(44, int(w * (.039 if short else .041))))
        cells = {cell.key: cell for cell in self.pages.cells()}
        is_keyboard = self.pages.page == 'keyboard'
        for key, cell in cells.items():
            rect = grid[key]
            enabled = self.pages.enabled(cell)
            pending, hovered = self.flow.pending == key, self.flow.hover == key
            foreground = INK
            if not enabled:
                colors = ('#E6ECE7', '#E3EAE4', '#8D9D93')
                foreground = '#4F665D'
            elif pending:
                colors = ('#D9F1E7', '#C9EBDD', TEAL)
            elif hovered:
                colors = ('#EAF8F1', '#DFF3E8', TEAL)
            elif cell.action not in ('say', 'append'):
                colors = ('#EDF4F8', '#E3EDF2', '#7491A5')
                foreground = '#203D54'
            else:
                colors = ('#FFFFFF', '#F8FBF9', LINE)
            self.surface(p, rect, *colors, 12 if is_keyboard else 18,
                         3 if pending else 2 if hovered else 1)
            if pending:
                p.setPen(QPen(QColor(TEAL), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                x, y = rect.right() - 13, rect.top() + 13
                p.drawLine(QPointF(x - 11, y + 3), QPointF(x - 7, y + 7))
                p.drawLine(QPointF(x - 7, y + 7), QPointF(x, y))
            self.phrase_text(p, rect, cell.label, min(font, int(rect.height() * .74)), foreground)
            if hovered and self.flow.progress > 0:
                self.bar(p, rect, self.flow.progress, TEAL, '#C2DDD2')
        selected = cells.get(self.flow.pending)
        confirming = selected and self.flow.hover == 'confirm'
        if confirming:
            self.surface(p, strip, '#EDF3FC', '#E2ECFA', BLUE, 20, 2)
        elif selected:
            self.surface(p, strip, '#F4FBF7', '#E7F4EC', TEAL, 20, 2)
        else:
            self.surface(p, strip, '#F4F9F5', '#EEF5F0', LINE, 20)
        if selected:
            label = 'الاختيار: ' + (self.pages.typed.strip() if selected.action == 'typed' else selected.label)
            color = BLUE if confirming else TEAL
        elif self.speaking:
            label = 'جارٍ النطق: ' + self.speaking
            color = TEAL
        elif self.audio_error:
            reason, phrase = self.audio_error
            label = ('لا يوجد صوت عربي متاح في ويندوز' if reason == 'no-voice'
                     else 'تعذّر تشغيل الصوت • تحقّق من السماعات')
            color = AMBER
        elif self.spoken:
            label = 'تم تشغيل: ' + self.spoken
            color = TEAL
        elif self.pages.page == 'keyboard':
            label, color = self.pages.typed.strip() or 'النص فارغ', INK
        else:
            label, color = 'لن يُنطَق شيء قبل التأكيد', INK
        self.text(p, QRectF(mx + 12, strip.y() + 4, strip.width() - 24, 36 if short else 49),
                  label, 23 if short else 29, color, bold=True)
        if selected:
            confirm_label = 'انطق الآن' if selected.action in ('say', 'typed') else 'تأكيد'
            if confirming:
                self.surface(p, actions['confirm'], '#285BA7', '#1D427F', '#18396D', 12, 2)
                confirm_ink = WHITE
            else:
                self.surface(p, actions['confirm'], '#F1F6FE', '#E1EBFC', BLUE, 12, 2)
                confirm_ink = BLUE
            self.text(p, actions['confirm'], confirm_label, 25 if short else 31, confirm_ink, bold=True)
            canceling = self.flow.hover == 'cancel'
            self.surface(p, actions['cancel'], *(
                ('#A73A51', '#832339', CANCEL) if canceling else ('#FFF9FA', '#F7E7EB', CANCEL)), 12, 2)
            self.text(p, actions['cancel'], 'إلغاء', 24 if short else 29, WHITE if canceling else CANCEL, bold=True)
            if self.flow.hover in actions:
                c = '#DBEAFE' if confirming else '#FDD6DE'
                track = '#6485B7' if confirming else '#CA7288'
                self.bar(p, actions[self.flow.hover], self.flow.progress, c, track)
        else:
            note = None
            if self.audio_error:
                note = self.audio_error[1]
            elif self.flow.rearm:
                note = 'حرّك المؤشر إلى الفراغ للمتابعة'
            if self.pages.page == 'keyboard' and note is None:
                note = 'اختر حرفًا أو انطق النص عندما تنتهي'
            if self.pages.page != 'keyboard' and note is None and not self.speaking:
                note = 'مرّر المؤشر فوق أحد الاختيارات'
            if note:
                self.text(p, QRectF(mx + 12, strip.y() + 43, strip.width() - 24, 37),
                          note, 17 if short else 20, MUTED)
        if self.mode == 'gaze' and self.preview:
            data, pw, ph = self.preview
            image = QImage(data, pw, ph, pw * 3, QImage.Format.Format_RGB888)
            preview = QRectF(mx + 318, 70 if short else 80, 65 if short else 74, 41 if short else 46)
            p.drawImage(preview, image)
            if self.point and self.gaze_raw:
                x, y = self.gaze_raw[2:]
                origin = QPointF(preview.x() + x * preview.width(), preview.y() + y * preview.height())
                pen = QPen(QColor('#224D96'), 2, Qt.PenStyle.DashLine)
                p.setPen(pen)
                p.drawLine(origin, self.point)
                p.setBrush(QColor('#FFFFFF'))
                p.drawEllipse(origin, 4, 4)
        if self.mode == 'gaze' and not self.gaze.ready and self.camera_status != 'unavailable':
            target = self.normalized_pointer(TARGETS[len(self.gaze.points)])
            p.fillRect(QRectF(0, top - 5, w, h - top + 5), QColor('#DDEBF1EC'))
            p.setPen(QPen(QColor(WHITE), 3)); p.setBrush(QColor(BLUE))
            p.drawEllipse(target, 19, 19)
            self.text(p, QRectF(target.x()-18,target.y()-18,36,36), '١٢٣٤'[len(self.gaze.points)], 24, WHITE, True)
            message = ('لم تنجح المعايرة. حاول مرة أخرى.' if self.gaze.error else
                       'انظر إلى النقطة وثبّت رأسك حتى تنتقل تلقائيًا')
            self.text(p, QRectF(mx,h/2-25,w-2*mx,50), message, 23, BLUE, True)
        if self.point and self.isActiveWindow():
            p.setPen(QPen(QColor(INK), 2))
            p.setBrush(QColor(WHITE))
            p.drawEllipse(self.point, 9, 9)
            p.setBrush(QColor(INK))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(self.point, 3, 3)
        p.end()

    def bar(self, p, rect, progress, color, track):
        r = QRectF(rect.x() + 13, rect.bottom() - 12, rect.width() - 26, 5)
        self.box(p, r, track, radius=2)
        r.setLeft(r.right() - r.width() * progress)
        if r.width() > 0:
            self.box(p, r, color, radius=2)


def parse(argv=None):
    parser = argparse.ArgumentParser(description='لوحة كلام عربية')
    parser.add_argument('--mode', choices=MODES)
    parser.add_argument('--camera', type=int, default=0)
    parser.add_argument('--simulate', choices=('hand', 'head'))
    parser.add_argument('--select-seconds', type=float, default=.55)
    parser.add_argument('--confirm-seconds', type=float, default=.85)
    args = parser.parse_args(argv)
    if not (.25 <= args.select_seconds <= 4 and .4 <= args.confirm_seconds <= 5):
        parser.error('select-seconds: .25–4; confirm-seconds: .4–5')
    return args


def load_fonts():
    for file in (ROOT / 'assets').glob('*.ttf'):
        QFontDatabase.addApplicationFont(str(file))


def main():
    if len(sys.argv) == 3 and sys.argv[1] == '--verify-release':
        from release_check import verify
        destination = Path(sys.argv[2]).resolve()
        try:
            verify(destination)
        except Exception:
            import traceback
            destination.with_suffix('.error.txt').write_text(traceback.format_exc(), encoding='utf-8')
            return 1
        return 0
    args = parse()
    app = QApplication([sys.argv[0]])
    app.setApplicationName('لوحة الكلام')
    app.setLayoutDirection(RTL)
    load_fonts()
    board = Board(args)
    screen = app.primaryScreen().availableGeometry()
    if screen.width() < 1140 or screen.height() < 735:
        board.showMaximized()
    else:
        board.show()
    return app.exec()


if __name__ == '__main__':
    raise SystemExit(main())
