"""Every input yields a target, and only Confirmation can commit that target."""
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class Cell:
    key: str
    label: str
    action: str = 'say'
    value: str = ''


PHRASES = (
    Cell('yes', 'أيوه'), Cell('no', 'لأ'), Cell('water', 'عايز مياه'),
    Cell('pain', 'عندي ألم'), Cell('help', 'محتاج مساعدة'), Cell('toilet', 'عايز الحمّام'),
    Cell('thanks', 'شكرًا'), Cell('fine', 'أنا بخير'), Cell('doctor', 'عايز دكتور'),
    Cell('call', 'نادي حد'),
)
BY_KEY = {p.key: p for p in PHRASES}
CATEGORIES = {
    'food': ('أكل وشرب', ('أنا جعان', 'أنا عطشان', 'عايز آكل', 'عايز أشرب',
             'عايز شاي', 'عايز عصير', 'مش عايز آكل', 'كفاية، شكرًا')),
    'body': ('جسم ووجع', ('راسي بتوجعني', 'بطني بتوجعني', 'ظهري بيوجعني', 'مش قادر أتنفس',
             'حاسس بدوخة', 'عايز الدوا', 'أنا بردان', 'أنا حرّان')),
    'people': ('ناس', ('نادي ماما', 'نادي بابا', 'نادي الممرّض', 'اتصل بأهلي',
                'خليك معايا', 'عايز أقعد لوحدي', 'اسمعني', 'استنّى شوية')),
    'places': ('مكان', ('عايز أروح البيت', 'عايز أطلع برّه', 'عايز أقعد هنا', 'عايز أغيّر مكاني',
               'فين الحمّام؟', 'افتح الباب', 'اقفل الباب', 'قرّب مني')),
    'feelings': ('مشاعر', ('أنا مبسوط', 'أنا زعلان', 'أنا خايف', 'أنا تعبان',
                 'أنا متوتر', 'أنا مرتاح', 'عايز أرتاح', 'في حاجة مضايقاني')),
}
LETTERS = tuple('ابتثجحخدذرزسشصضطظعغفقكلمنهويأةىإءؤئ')
NAV_MORE = Cell('more', 'حاجة تانية', 'open', 'menu')
NAV_WRITE = Cell('write', 'اكتب', 'write')
NAV_BACK = Cell('back', 'رجوع', 'back')


class Pages:
    def __init__(self):
        self.page = 'home'
        self.back_from_keyboard = 'menu'
        self.typed = ''

    @property
    def title(self):
        if self.page == 'home':
            return 'اختر عبارة'
        if self.page == 'menu':
            return 'حاجة تانية'
        if self.page == 'keyboard':
            return 'اكتب عبارتك'
        return CATEGORIES[self.page][0]

    @property
    def columns(self):
        return {'home': 6, 'menu': 4, 'keyboard': 8}.get(self.page, 5)

    def cells(self):
        if self.page == 'home':
            return (*PHRASES, NAV_MORE)
        if self.page == 'menu':
            return tuple(Cell(k, title, 'open', k) for k, (title, _) in CATEGORIES.items()) + (NAV_WRITE, NAV_BACK)
        if self.page == 'keyboard':
            return tuple(Cell('key-' + c, c, 'append', c) for c in LETTERS) + (
                Cell('space', 'مسافة', 'append', ' '),
                Cell('delete', 'حذف', 'delete'), Cell('say-typed', 'نطق النص', 'typed'), NAV_BACK)
        title, texts = CATEGORIES[self.page]
        return tuple(Cell(f'{self.page}-{i}', text, value=text) for i, text in enumerate(texts)) + (NAV_WRITE, NAV_BACK)

    def enabled(self, cell):
        if cell.action == 'typed':
            return bool(self.typed.strip())
        if cell.action == 'delete':
            return bool(self.typed)
        if cell.action == 'append':
            return len(self.typed) < 120 and (cell.value != ' ' or bool(self.typed and not self.typed.endswith(' ')))
        return True

    def commit(self, key):
        """Apply navigation/edit or return (bundled WAV key or None, exact text)."""
        cell = next((c for c in self.cells() if c.key == key and self.enabled(c)), None)
        if not cell:
            return None
        if cell.action == 'say':
            return (cell.key if cell.key in BY_KEY else None, cell.value or cell.label)
        if cell.action == 'typed':
            return (None, self.typed.strip())
        if cell.action == 'open':
            self.page = cell.value
        elif cell.action == 'write':
            self.back_from_keyboard = self.page
            self.page = 'keyboard'
        elif cell.action == 'back':
            self.page = {'menu': 'home', 'keyboard': self.back_from_keyboard}.get(self.page, 'menu')
        elif cell.action == 'append':
            self.typed += cell.value
        elif cell.action == 'delete':
            self.typed = self.typed[:-1]
        return None


class Confirmation:
    def __init__(self, select_delay=.55, confirm_delay=.85, timeout=12.):
        self.select_delay = select_delay
        self.confirm_delay = confirm_delay
        self.timeout = timeout
        self.reset()

    def reset(self):
        self.pending = None
        self.deadline = 0.
        self.rearm = False
        self._clear_hover()

    def _clear_hover(self):
        self.hover = None
        self.since = 0.
        self.progress = 0.

    def step(self, target, now, available: Iterable[str] = BY_KEY):
        """Return one confirmed cell key. Selection, cancel, and expiry emit nothing."""
        if self.pending and now >= self.deadline:
            self.reset()
            self.rearm = True
        if self.rearm:
            if target is None:
                self.rearm = False
            return None
        if self.pending:
            valid = target if target in ('confirm', 'cancel') else None
            delay = self.confirm_delay if target == 'confirm' else .32
        else:
            valid = target if target in available else None
            delay = self.select_delay
        if valid != self.hover:
            self.hover, self.since = valid, now
        self.progress = min(1., (now - self.since) / delay) if valid else 0.
        if self.progress < 1.:
            return None
        if self.pending:
            result = self.pending if valid == 'confirm' else None
            self.reset()
            self.rearm = True
            return result
        self.pending, self.deadline = valid, now + self.timeout
        self._clear_hover()
        return None
