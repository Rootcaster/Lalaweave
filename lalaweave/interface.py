"""Lalaweave window: a simple path by default, full tools in advanced mode."""
from functools import lru_cache
import errno, json, re, sys, threading, time, traceback, zlib
from html import escape
from pathlib import Path
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile
import numpy as np
from PySide6.QtCore import QBuffer, QEvent, QFile, QLibraryInfo, QLocale, QObject, QSize, QStandardPaths, Qt, QThread, QTimer, QTranslator, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QPalette, QColor, QPixmap, QSurfaceFormat, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout, QGroupBox, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSlider, QSplitter, QStackedWidget, QTextBrowser, QVBoxLayout, QWidget)
from . import help_text, config, bodies, geo, illustrations, language, tools, pictures, project, renderer, toggles, trims, updates
from .phrases import phrase
from .texts import TEXTS
from .bodies import JEWELS, SHAPES, PLACES, menu_order
from .language import LANGUAGES, txt
from .pack import NAMES, Pack, archive_entries
from .viewer import Viewer
from .eta import Estimate, duration
COLOURS = [(.78, .40, .39), (.36, .56, .77), (.85, .70, .34), (.47, .68, .49), (.63, .49, .74), (.85, .57, .34), (.42, .68, .70), (.72, .55, .45)]; SKIN = (.89, .76, .68)
STYLE = Path(__file__).with_name('lalaweave.qss').read_text(encoding='utf-8')

class Cancelled(Exception): pass


DAMAGED = BadZipFile, zlib.error, EOFError, NotImplementedError, json.JSONDecodeError, UnicodeDecodeError
def reason(e):
    """What to tell the user about an error, in the language of the interface."""
    if isinstance(e, DAMAGED): return txt('This file cannot be read: it is damaged, incomplete or not a mod. Download it again, then try once more.')
    if isinstance(e, FileNotFoundError) and e.filename: return txt('This file no longer exists: {file_path}', file_path=e.filename)
    if isinstance(e, OSError) and e.errno in (errno.ENOSPC, errno.EDQUOT): return txt('The disk is full. Free some space, then try again.')
    if isinstance(e, OSError) and e.filename and (isinstance(e, PermissionError) or e.errno == errno.EROFS): return txt('Access to this file or folder is denied: {file_path}', file_path=Path(e.filename).parent if str(e.filename).endswith('.tmp') else e.filename)       # .tmp: the name used while writing says nothing to the user
    return str(e) if isinstance(e, (ValueError, OSError)) else txt('An unexpected problem occurred.')


class Job(QThread):
    """Background work. The function receives the job itself: job(text) reports progress, job.tick() stops here if the user cancelled."""
    completed = Signal(object); failed = Signal(str, str); said = Signal(str); stopped = Signal()
    def __init__(self, f, can_cancel=False): super().__init__(); self.f = f; self.can_cancel = can_cancel; self.cancelled = False
    def __call__(self, t): self.tick(); self.said.emit(t)
    def tick(self):
        if self.can_cancel and self.cancelled: raise Cancelled
    def run(self):
        try: r = self.f(self)
        except Cancelled: self.stopped.emit()
        except Exception as e: self.failed.emit(reason(e), traceback.format_exc())
        else: self.completed.emit(r)


@lru_cache(maxsize=128)
def indexed_members(path, mtime_ns, size):
    return archive_entries(path)


def read_pack(f, member=None):
    p = Pack(f, member); [p.garments(k) for k in p.options]; return p       # compared here, in the background
def make_button(t, f=None, primary=False, help_text=''):
    b = QPushButton(txt(t) if t in TEXTS else t); b.setObjectName('p' if primary else ''); b.setToolTip(txt(help_text) if help_text else '')
    if f: b.clicked.connect(lambda *_: f())
    return b
def label(t, title='', folded=True): l = QLabel(txt(t) if t in TEXTS else t); l.setObjectName(title); l.setWordWrap(folded); return l
def column(*w, margin=0, gap=8):
    l = QVBoxLayout(); l.setContentsMargins(*(margin,) * 4); l.setSpacing(gap)
    for x in w: l.addLayout(x) if isinstance(x, (QVBoxLayout, QHBoxLayout, QGridLayout)) else l.addStretch(1) if x is None else l.addWidget(x)
    return l
def row(*w): l = QHBoxLayout(); [l.addStretch(1) if x is None else l.addLayout(x) if isinstance(x, (QVBoxLayout, QHBoxLayout)) else l.addWidget(x) for x in w]; return l
def row_widget(*w): x = page(row(*w)); x.layout().setContentsMargins(0, 0, 0, 0); return x
def page(l): w = QWidget(); w.setLayout(l); return w
def empty(l):
    while l.count():
        i = l.takeAt(0)
        if i.widget(): i.widget().hide(); i.widget().deleteLater()
        elif i.layout(): empty(i.layout())


def version_text(): return txt('Version {number} · Beta {beta}', number=config.VERSION.split('-')[0], beta=config.VERSION.rsplit('.', 1)[-1])


class MainWindow(QMainWindow):
    update_read = Signal(object, bool)
    def __init__(self):
        super().__init__(); self.setWindowTitle('Lalaweave'); self.resize(1320, 860); self.setAcceptDrops(True); self.jobs = []; self.new_version = None; self.update_read.connect(self._update_read); self.p = None; self.busy = False; self.token = 0; self.tmp = None; self.sel = None; self.tool = None; self.hidden_items = set(); self.closing = False
        self.pages = QStackedWidget(); self.setCentralWidget(self.pages); self.p_setup, self.p_home, self.p_choices, self.p_wait, self.p_outfit = [self._page(f) for f in (self._build_setup, self._build_home, self._build_choices, self._build_wait, self._build_outfit)]
        for k, f in ((QKeySequence.Undo, self.undo), (QKeySequence.Redo, self.redo)): QShortcut(k, self, f)
        self.show_home() if bodies.ready() else self.go_to(self.p_setup)
    def _page(self, f): w = QWidget(); self.pages.addWidget(w); f(w); return w
    def go_to(self, w): self.pages.setCurrentWidget(w)

    def language_menu(self):
        c = QComboBox(); [c.addItem(n, k) for k, n in LANGUAGES.items()]; c.setCurrentIndex(c.findData(language.code())); c.setAccessibleName('Language'); c.activated.connect(lambda _: self.change_language(c.currentData())); return c
    def change_language(self, l):
        if l == language.code(): return
        config.remember(language=l)
        language.choose(l); translate_qt(QApplication.instance()); n = MainWindow(); n.new_version = self.new_version; n.setGeometry(self.geometry()); n.show(); QApplication.instance().main_window = n; self.close(); self.deleteLater()

    # ----- background work
    def run_job(self, f, completed, wait_page=None, failed=None, can_cancel=False, estimate=None):
        if wait_page: self.before = self.pages.currentWidget(); self.l_wait.setText(txt('Converting') if estimate else txt(wait_page)); self.l_det.setText(''); self.go_to(self.p_wait)
        if wait_page:
            self.wait_start = time.monotonic()
            self.time_key, initial = estimate or (wait_page, None)
            self.history = config.read_data().get('durations', {})
            self.forecast = Estimate(self.history.get(self.time_key, []), initial)
            self.wait_bar.setRange(0, 0)
            self.wait_timer.start()
        self.set_busy(True); t = Job(f, can_cancel); self.jobs.append(t); t.said.connect(self.l_det.setText); self.b_cancel.setVisible(can_cancel); self.b_cancel.setEnabled(True)
        if wait_page:
            self.wait_job = t
            t.fraction = 0.
            self.update_time()
        def ok(r):
            if self._finished(t): return
            if t.can_cancel and t.cancelled:
                if wait_page: self.go_to(self.before)
                return
            try:
                if wait_page:
                    samples = self.history.setdefault(self.time_key, [])
                    samples.append(round(time.monotonic() - self.wait_start, 2))
                    del samples[:-7]
                    config.remember(durations=self.history)
                completed(r)
            except Exception:
                if wait_page: self.go_to(self.before)
                self.show_error(txt('An unexpected problem occurred.'), traceback.format_exc())
        def halted():
            if not self._finished(t): self.go_to(self.before)
        def ko(m, d):
            if self._finished(t): return
            if wait_page: self.go_to(self.before)
            (failed or self.show_error)(m, d)
        t.completed.connect(ok); t.failed.connect(ko); t.stopped.connect(halted); self._guard = getattr(self, '_guard', [])[-6:] + [t]; t.start()
    def _finished(self, t):
        """Common end of a job. True if the window was waiting for it to close."""
        self.wait_timer.stop()
        self.set_busy(False); self.jobs.remove(t) if t in self.jobs else None
        if self.closing: self.save_project(quiet=True); self.close()
        return self.closing
    def cancel(self):
        self.b_cancel.setEnabled(False); self.l_det.setText(txt('Stopping…'))
        for t in self.jobs: t.cancelled = True
    def set_busy(self, v): self.busy = v; self.c_shape.setEnabled(not v); self.b_references.setEnabled(not v); self.b_textures.setEnabled(not v); self.toolbar.setVisible(v); self.options.setEnabled(not v); self.advanced.setEnabled(not v); self.footer.setEnabled(not v)
    def show_error(self, m, d=''):
        b = QMessageBox(QMessageBox.Warning, 'Lalaweave', m, parent=self)
        if d:
            b.setDetailedText(d)
        self.dialog = b
        b.exec()

    def keep_settings(self, **kw):
        """Settings chosen by the user. True if they were written."""
        try: config.write_data(**kw); return True
        except OSError as e: self.show_error(txt('Your settings could not be saved.') + '\n\n' + reason(e)); return False

    def closeEvent(self, e):
        if any(t.isRunning() for t in self.jobs):       # close by itself as soon as the work is finished or stopped
            self.closing = True; self.cancel(); self.l_info.setText(txt('Lalaweave will close as soon as this step is finished.')); self.l_det.setText(txt('Lalaweave will close as soon as this step is finished.')); e.ignore(); return
        if not self.save_or_leave(): self.closing = False; self.l_info.setText(''); e.ignore(); return
        e.accept()

    # ----- setup
    def _build_setup(self, w):
        m, j = config.guess_folders(); self.e_mods, self.e_game = QLineEdit(m), QLineEdit(j)
        def ch(e, t): return row(e, make_button('Browse…', lambda: (d := QFileDialog.getExistingDirectory(self, txt(t), e.text())) and e.setText(d)))
        w.setLayout(column(row(make_button(txt('‹  Library'), self.show_home) if bodies.ready() else None, None, self.language_menu()), None, label(txt('Lalaweave   /   Settings'), 't'), label('Lalaweave currently converts female Hyur outfits for female Lalafell using FluxHD2 only. Before you start, it has to read the bodies installed on your computer. This only happens once, and none of your files leave your computer.', 's'), label('<b>Your Penumbra mod folder</b> (it must contain FluxHD2 and at least one of these bodies: Rue+, YAB+, Tre+, Bibo+, Neolithe)'), ch(self.e_mods, 'Penumbra mod folder'), label('<b>Game folder</b> (the one that contains “game”)'), ch(self.e_game, 'Final Fantasy XIV folder'), self._build_updates(), row(None, make_button('Prepare', self.run_setup, True)), None, margin=80, gap=14))
    def run_setup(self):
        m, j = self.e_mods.text().strip(), self.e_game.text().strip()
        if self.keep_settings(mods=m, game_dir=j): self.run_job(lambda d: bodies.run_setup(m, j, d), lambda r: self.show_home(), 'Reading the installed bodies')

    # ----- home
    def _build_home(self, w):
        self.library = QStackedWidget()
        self.files = QListWidget()
        self.order = QComboBox()
        self.order.addItems([txt('Newest first'),txt('Mod name'),txt('File size')])
        self.order.activated.connect(lambda _: self.list_files())
        self.files.itemActivated.connect(self.open_library_item)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText(txt('Search mods…'))
        self.filter.setClearButtonEnabled(True)
        self.filter.textChanged.connect(self.filter_files)
        self.filter.returnPressed.connect(self.open_selected)
        self.folder = label('', 's')
        self.counter = label('', 's', False)
        self.open_item = make_button(txt('Set up conversion  →'), self.open_selected, True)
        self.files.currentRowChanged.connect(lambda i: self.open_item.setEnabled(i >= 0))
        body = page(column(label(txt('Library'), 't'), self.folder,
            row(self.filter,self.order, make_button(txt('Change folder'), self.choose_folder)),
            self.files, row(self.counter, None, self.open_item), margin=24, gap=15))
        body.setObjectName('card')
        self.library.addWidget(body)
        self.recent = QVBoxLayout()
        self.t_rec = label('Your outfits', 'q')
        g = QScrollArea()
        g.setWidgetResizable(True)
        g.setWidget(page(self.recent))
        self.library.addWidget(page(column(label(txt('Saved projects'), 't'), self.t_rec, g, margin=20)))
        icon = QLabel()
        icon.setPixmap(QIcon(str(Path(__file__).with_name('lalaweave.svg'))).pixmap(46,46))
        self.sections = QButtonGroup(self)
        nav = []
        for i, name in enumerate((txt('Library'), txt('My projects'))):
            b = make_button(name, lambda i=i: self.library.setCurrentIndex(i))
            b.setObjectName('nav')
            self.sections.addButton(b, i)
            b.setCheckable(True)
            nav.append(b)
        nav[0].setChecked(True)
        launch = make_button(txt('＋  Open a mod'), self.choose_mod, True)
        launch.setMinimumHeight(44)
        motto = label(txt(phrase()), 'phrase')
        motto.setMinimumHeight(2 * motto.fontMetrics().lineSpacing())       # one or two lines: the buttons below stay in place
        motto.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        rail = page(column(row(icon,label('Lalaweave','brand',False),None), motto,
            launch, label(txt('Or drop a PMP or ZIP file into this window.'), 's'),
            *nav, None, make_button('Settings',lambda: self.go_to(self.p_setup)),
            row(make_button('Help',self.help_text),make_button('About',self.about)),
            self.language_menu(), label(version_text(), 's', False), margin=20,gap=14))
        rail.setObjectName('rail')
        rail.setFixedWidth(266)
        layout = QHBoxLayout(w)
        layout.setContentsMargins(18,18,18,18)
        layout.setSpacing(16)
        layout.addWidget(rail)
        layout.addWidget(self.library,1)
        QShortcut(QKeySequence.Open,w,self.choose_mod).setContext(Qt.WidgetWithChildrenShortcut)

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self,txt('Mods folder'),self.folder.text())
        if folder:
            if self.keep_settings(last_folder=folder): self.list_files()

    def list_files(self):
        root = Path(config.read_data().get('last_folder') or Path.home())
        self.folder.setText(str(root))
        self.files.clear()
        entries = []
        try:
            files = list(root.iterdir())
        except OSError:
            files = []
        for f in files:
            suffix = f.suffix.lower()
            if suffix not in ('.pmp', '.zip'):
                continue
            try:
                if not f.is_file():
                    continue
                stat = f.stat()
                members = indexed_members(f, stat.st_mtime_ns, stat.st_size) if suffix == '.zip' else [None]
            except (OSError, BadZipFile, ValueError, NotImplementedError, EOFError):
                continue
            for member in members:
                title = f'{member}   ·   {f.name}' if member else (f.name if suffix == '.zip' else f.stem)
                entries.append((stat, f, member, title))
        key = (lambda e: -e[0].st_mtime,lambda e: e[3].casefold(),lambda e: -e[0].st_size)[self.order.currentIndex()]
        for stat,f,member,title in sorted(entries,key=key):
            item = QListWidgetItem(title)
            item.setData(Qt.UserRole,str(f))
            item.setData(Qt.UserRole + 1, member)
            item.setToolTip(f"{title}   ·   {stat.st_size / 1048576:.1f} {txt('MB')}   ·   {time.strftime('%d/%m/%Y',time.localtime(stat.st_mtime))}")
            self.files.addItem(item)
        self.filter_files(self.filter.text())

    def filter_files(self,text):
        found = []
        for i in range(self.files.count()):
            item = self.files.item(i)
            item.setHidden(text.casefold() not in item.text().casefold())
            if not item.isHidden(): found.append(i)
        self.files.setCurrentRow(found[0] if found else -1)
        self.open_item.setEnabled(bool(found))
        self.counter.setText(txt('Mods found: {n}', n=len(found)) if found else txt('No mods found in PMP or ZIP files.'))

    def open_selected(self):
        item = self.files.currentItem()
        if item and not item.isHidden() and not self.busy:
            self.open_library_item(item)

    def open_library_item(self, item):
        self.load_mod(item.data(Qt.UserRole), item.data(Qt.UserRole + 1))

    def show_home(self):
        self.list_files()
        self.setWindowTitle("Lalaweave")
        empty(self.recent); fs = sorted(config.PROJECTS.glob('*.json'), key=lambda f: -f.stat().st_mtime)[:30] if config.PROJECTS.exists() else []; self.t_rec.setText(txt('Your projects will appear here after your first conversion.') if not fs else txt('Resume a conversion'))
        for f in fs:
            try: d = json.loads(f.read_text(encoding='utf-8'))
            except ValueError: continue
            c = QFrame(); c.setObjectName('c'); n = len(d['edits']); packs = project.created_packs(d); c.setLayout(row(column(label(f'<b>{d['title']}</b>', folded=False), label(' · '.join((d['date'], txt('{n} correction' if n < 2 else '{n} corrections', n=n), txt('{n} pack created' if len(d['exports']) < 2 else '{n} packs created', n=len(d['exports'])) if d.get('exports') else txt('no pack yet'))), 's', False), gap=2), None, make_button('Remove from the list', lambda f=f, t=d['title']: self.remove_outfit(f, t), help_text='Your files are not touched.'), *([make_button('Delete the FluxHD2 pack…', lambda f=f, l=packs: self.delete_packs(f, l), help_text='Only the pack created by Lalaweave. The original mod is never touched.')] if packs else []), make_button('I saw a problem in game' if d.get('exports') else 'Continue', lambda f=f: self.open_project(f)))); self.recent.addWidget(c)
        self.recent.addStretch(1); self.go_to(self.p_home); QTimer.singleShot(0, self.offer_update)
    def remove_outfit(self, f, title):
        b = QMessageBox(QMessageBox.Question, 'Lalaweave', txt('Remove <b>{title}</b> from the list?', title=escape(title)), parent=self); b.setInformativeText(txt('The original mod and the packs already created stay on your computer. To correct this outfit again, you will have to convert it again.')); ok = b.addButton(txt('Remove'), QMessageBox.AcceptRole); b.addButton(txt('Cancel'), QMessageBox.RejectRole); self.dialog = b; b.exec()
        if b.clickedButton() is not ok: return
        try: project.forget(f)
        except OSError as e: return self.show_error(txt('This outfit could not be removed: {reason}', reason=e))
        if self.p and self.p.file_path == f: self.p = None       # otherwise it would be saved again
        self.show_home()
    def delete_packs(self, f, packs):
        """Move created packs to the trash, after the user has seen their names."""
        D = QDialog(self); D.setWindowTitle('Lalaweave'); D.setMinimumWidth(560); boxes = {g: QCheckBox(g.name.replace('&', '&&')) for g in packs}; go = make_button('Move to the trash', D.accept, True)
        for g, c in boxes.items(): c.setChecked(len(packs) == 1); c.setToolTip(str(g)); c.toggled.connect(lambda _: go.setEnabled(any(c.isChecked() for c in boxes.values())))
        go.setEnabled(len(packs) == 1); D.setLayout(column(label('<b>Delete these packs created by Lalaweave?</b>'), *boxes.values(), label('They go to the trash. The original mod, the outfit in this list and what is already installed in Penumbra are not touched.', 's'), row(None, make_button('Cancel', D.reject), go), margin=20, gap=12)); self.dialog = D
        if D.exec() != QDialog.Accepted: return
        gone = []; kept = []
        for g, c in boxes.items():
            if c.isChecked(): (gone if QFile(str(g)).moveToTrash() else kept).append(g)
        if gone:
            try: project.forget_packs(f, gone)
            except (OSError, ValueError): pass
            if self.p and self.p.file_path == f: self.p.exports = [e for e in self.p.exports if Path(e) not in gone]
        self.show_home()
        if kept: self.show_error(txt('These packs could not be moved to the trash, so they are still there: {items_list}', items_list=', '.join(str(g) for g in kept)))
    def open_project(self, f): self.run_job(lambda d: project.Project.open_project(f, d), self.show_outfit, 'Reopening your outfit', can_cancel=True)
    def choose_mod(self):
        f, _ = QFileDialog.getOpenFileName(self, txt('Choose a mod'), config.read_data().get('last_folder', str(Path.home())), txt('Penumbra mods (*.pmp *.zip *.PMP *.ZIP)'))
        if f: self.load_mod(f)
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and self.pages.currentWidget() in (self.p_home, self.p_choices): e.acceptProposedAction()
    def dropEvent(self, e):
        f = next((u.toLocalFile() for u in e.mimeData().urls() if u.toLocalFile().lower().endswith(('.pmp', '.zip'))), None)
        QTimer.singleShot(0, lambda: self.load_mod(f) if f else self.show_error(txt('Drop a .pmp or .zip file saved on your computer.')))       # after the drop: the other program is waiting
    def load_mod(self, f, member=None):
        if self.busy or not f:
            return
        path = Path(f)
        config.remember(last_folder=str(path.parent))
        if path.suffix.lower() == '.zip' and member is None:
            try:
                members = archive_entries(path)
            except (OSError, BadZipFile, ValueError, NotImplementedError, EOFError) as exc:
                self.show_error(txt('Cannot read this ZIP archive.'), str(exc))
                return
            if not members:
                self.show_error(txt('This file is not a Penumbra pack (.pmp).'))
                return
            if len(members) > 1:
                member, accepted = QInputDialog.getItem(self, path.name, txt('Choose a PMP in this ZIP'), members, 0, False)
                if not accepted:
                    return
            else:
                member = members[0]
        self.run_job(lambda d: read_pack(f, member), self.show_choices, 'Reading the mod')

    # ----- choosing the variants
    def _build_choices(self, w):
        self.t_choices = label('', 't'); self.g_choices = QVBoxLayout(); self.l_notice = label('', 's'); self.c_shapes = {f: QCheckBox(f) for f in menu_order(SHAPES)}; [c.setChecked(True) for c in self.c_shapes.values()]; g = QScrollArea(); g.setWidgetResizable(True); g.setWidget(page(self.g_choices))
        options = page(column(label(txt('01    /    MOD PARTS'),'eyebrow'),
            label('The recommended choices are already made. You can simply click Convert.', 's'),g,
            margin=22,gap=14))
        options.setObjectName('card')
        self.g_choices.setSpacing(14)
        shapes = page(column(label(txt('02    /    BODY SHAPES'),'eyebrow'),
            label('FluxHD2','q'), *self.c_shapes.values(),
            label(txt('Select the variants to include in your PMP.'), 's'),None,
            make_button('Convert',self.convert_all,True),margin=22,gap=12))
        shapes.setObjectName('card')
        shapes.setFixedWidth(280)
        self.convert_action = shapes.layout().itemAt(shapes.layout().count()-1).widget()
        for check in self.c_shapes.values():
            check.toggled.connect(self.check_shapes)
        w.setLayout(column(row(make_button(txt('‹  Library'), self.show_home),None,label(txt('LALAWEAVE    /    SETUP'),'eyebrow',False)),
            self.t_choices,row(options,shapes),self.l_notice,margin=26,gap=18))
        w.layout().setStretch(2,1)

    def check_shapes(self):
        enabled = any(check.isChecked() for check in self.c_shapes.values())
        self.convert_action.setEnabled(enabled)

    def show_choices(self, p):
        self.pack = p; self.t_choices.setText(p.title); empty(self.g_choices); self.combos = {}; self.l_notice.setText('\n'.join(p.notice))
        if len(p.inside) > 1:       # a .zip with one pack per body
            z = QComboBox(); [z.addItem(n, n) for n in p.inside]; z.setCurrentIndex(p.inside.index(p.internal)); z.setMinimumWidth(360); l = label('Version of the mod', folded=False); l.setMinimumWidth(130); self.g_choices.addLayout(row(l, z, None)); self.c_inside = z
            z.activated.connect(lambda i: p.inside[i] != self.pack.internal and self.run_job(lambda d: read_pack(p.pack_path, p.inside[i]), self.show_choices, 'Reading the mod', lambda m, d: (z.setCurrentIndex(p.inside.index(p.internal)), self.show_error(m, d))))
        for pl in PLACES + JEWELS:
            if pl not in p.options: continue
            c = QComboBox(); r = p.suggest(pl); all_titles = [o['title'] for o in p.options[pl]]
            for i, o in enumerate(p.options[pl]): c.addItem(o['title'] + (f' ({o['group']["Name"]})' if all_titles.count(o['title']) > 1 and o['group'].get('Name') else '') + (txt(' (recommended)') if i == r else ''), i)
            c.addItem(txt('Do not convert'), -1); c.setCurrentIndex(r); c.setMinimumWidth(360); self.combos[pl] = c; l = label(f'<b>{txt(NAMES[pl])}</b>', folded=False); l.setMinimumWidth(130); self.g_choices.addLayout(row(l, c, None)); G = p.garments(pl)
            if max(G) > 0:
                mixed = len(set(G)) < len(G); h = label('These choices are different garments, some of them for several bodies. Take the garment you like, then the body.' if mixed else 'These choices are different garments, not different bodies. Take the one you like.', 's'); h.setContentsMargins(142, 0, 0, 6); self.g_choices.addWidget(h)
        self.g_choices.addStretch(1); t = self.combos.get('top'); t and t.currentIndexChanged.connect(lambda _: self._top_changed()); self.go_to(self.p_choices)
    def _top_changed(self):
        i = self.combos['top'].currentData()
        for pl in JEWELS:       # a jacket worn as a jewel goes with its top
            c = self.combos.get(pl)
            if c and i >= 0 and c.currentData() >= 0 and (j := self.pack.with_top(pl, i)) is not None: c.setCurrentIndex(c.findData(j))
    def _chosen(self): return {k: c.currentData() for k, c in self.combos.items() if c.currentData() >= 0}, [f for f in SHAPES if self.c_shapes[f].isChecked()] or ['Middy']
    def convert_all(self):
        ch, fo = self._chosen()
        if not ch: return self.show_error(txt('Keep at least one part of the outfit.'))
        path, member = self.pack.pack_path, self.pack.internal
        def convert(job):
            p = project.Project(path, ch, fo, job, member)
            return p.convert_all(progress=lambda fraction: setattr(job, 'fraction', fraction))
        self.run_job(convert, self.show_outfit, 'Converting. The first time with a given body takes about a minute.',
                     can_cancel=True, estimate=(f'conversion-{len(fo)}', 20 + 20*len(fo)))

    def update_time(self):
        elapsed = time.monotonic() - self.wait_start
        fraction = self.wait_job.fraction
        self.elapsed.setText(txt('Elapsed time  ') + duration(elapsed))
        self.eta.setText(self.forecast.update(elapsed, fraction, time.time()))
        if fraction:
            self.wait_bar.setRange(0, 100)
            self.wait_bar.setValue(min(99, round(fraction * 100)))

    def _build_wait(self, w):
        self.elapsed = label('', 's')
        self.elapsed.setAlignment(Qt.AlignCenter)
        self.eta = label('', 'q')
        self.eta.setAlignment(Qt.AlignCenter)
        self.wait_timer = QTimer(self)
        self.wait_timer.setInterval(1000)
        self.wait_timer.timeout.connect(self.update_time)
        self.b_cancel = make_button('Cancel', self.cancel); self.wait_bar = b = QProgressBar(); b.setRange(0, 0); b.setFixedSize(400,10); b.setTextVisible(False); self.l_wait, self.l_det = label('', 'q'), label('', 's'); [x.setAlignment(Qt.AlignCenter) for x in (self.l_wait, self.l_det)]; w.setLayout(column(None, self.l_wait, row(None, b, None), self.l_det, self.eta, self.elapsed, row(None, self.b_cancel, None), None, margin=60, gap=18))

    # ----- outfit
    def _build_outfit(self, w):
        self.cam = renderer.Camera((0, .40, 0), .95); self.v1, self.v2 = Viewer(txt('Original'), self.cam, 1.93), Viewer(txt('Your outfit'), self.cam); [v.moved.connect(lambda: (self.v1.update(), self.v2.update())) for v in (self.v1, self.v2)]; self.v2.spot_clicked.connect(self.on_click); self.v2.pulled.connect(self.drag_fabric); self.v2.rubbed.connect(self.rub_fabric)
        self.l_info = label('', 'ok'); self.toolbar = QProgressBar(); self.toolbar.setRange(0, 0); self.toolbar.setFixedHeight(6); self.toolbar.setTextVisible(False); self.c_shape = QComboBox(); self.l_shape = label('Shape shown', folded=False); self.c_shape.currentTextChanged.connect(lambda f: self.p and f and self.refresh())
        views = [make_button(n, lambda a=a: self.turn(a)) for n, a in (('Front', 0), ('Back', 180), ('Side', 90), ('Other side', -90))]
        self.pan = QVBoxLayout(); self.pan.setSpacing(10); self.panel = QScrollArea(); self.panel.setWidgetResizable(True); self.panel.setWidget(page(self.pan)); self.panel.setMinimumWidth(340); self.panel.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.b_undo, self.b_redo = make_button('Undo', self.undo), make_button('Redo', self.redo)
        self.b_references = make_button('Colour codes', lambda: self.show_textures(False), help_text='One plain colour per part, to tell them apart.'); self.b_textures = make_button('Textures', lambda: self.show_textures(True), help_text='The real colours of the mod. The skin stays plain, and dyes are not shown.'); [b.setCheckable(True) for b in (self.b_references, self.b_textures)]
        self.compare_box = QCheckBox(txt('Compare'))
        self.compare_box.setChecked(True)
        self.compare_box.toggled.connect(self.v1.setVisible)
        self.mod_toggle = make_button('Mod options')
        self.mod_toggle.setCheckable(True)
        self.mod_filter = QLineEdit()
        self.mod_filter.setPlaceholderText(txt('Search options…'))
        self.mod_filter.setClearButtonEnabled(True)
        self.mod_filter.textChanged.connect(self.filter_parts)
        self.mod_list = QVBoxLayout()
        self.mod_list.setSpacing(3)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(page(self.mod_list))
        self.mod_count = label('', 's')
        self.mod_reset = make_button('Reset', self.reset_parts)
        self.mod_hint = label('', 's')
        self.options = page(column(label("Mod options", "q"), self.mod_hint, self.mod_filter, row(self.mod_count,None,self.mod_reset),
            scroll,label(txt('Preview only. All options remain available in Penumbra.'), 's'),margin=12))
        self.options.setMinimumWidth(230)
        self.options.setMaximumWidth(440)
        self.mod_toggle.toggled.connect(self.options.setVisible)
        self.head = column()
        self.tool_actions = column()
        self.search = QLineEdit()
        self.search.setPlaceholderText(txt('Find a tool…'))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter_tools)
        self.advanced = page(column(page(self.head), self.search, self.panel, page(self.tool_actions), margin=8))
        self.advanced.layout().setStretch(2, 1)
        self.panel.setMinimumWidth(300)
        self.pan.setContentsMargins(0, 0, 4, 0)
        self.advanced.setMinimumWidth(360)
        self.advanced.setMaximumWidth(660)
        self.advanced.layout().insertWidget(0,label('Workshop','q'))
        self.project_name = label('', 'eyebrow', False)
        self.project_name.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.footer = page(row(make_button(txt('‹  Library'), self.leave), self.mod_toggle, self.b_undo, self.b_redo, self.project_name,
            self.l_shape,self.c_shape,make_button('Help',self.help_text),make_button(txt('Export PMP'),self.export_pack,True)))
        self.footer.layout().setStretch(4,1)
        self.footer.layout().setContentsMargins(0,0,0,0)
        canvas = QSplitter(Qt.Horizontal)
        canvas.setChildrenCollapsible(False)
        canvas.addWidget(self.v1)
        canvas.addWidget(self.v2)
        stage = page(column(row(*views, None, self.compare_box), canvas,
            row(self.b_references,self.b_textures,None,make_button(txt('Recenter'),lambda: self.turn(0))), gap=10))
        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        split.addWidget(self.options)
        split.addWidget(stage)
        split.addWidget(self.advanced)
        split.setStretchFactor(1,1)
        split.setSizes([265,845,410])
        self.editor_split = split
        self.mod_toggle.setChecked(True)
        self.l_unsaved = label('', 'warn'); self.unsaved_bar = page(row(self.l_unsaved, make_button('Save again', self.save_project))); self.unsaved_bar.layout().setStretch(0, 1); self.unsaved_bar.layout().setContentsMargins(0, 0, 0, 0); self.unsaved_bar.hide()
        w.setLayout(column(self.footer, self.unsaved_bar, split, self.toolbar, self.l_info, margin=14,gap=10))
        w.layout().setStretch(2,1)

    def filter_parts(self,term):
        shown = 0
        for header, buttons in self.group_widgets:
            visible = False
            for b,t in buttons:
                match = term.casefold() in (t.group+' '+t.title).casefold()
                b.setVisible(match)
                visible |= match
                shown += int(match)
            header.setVisible(visible)
        self.mod_count.setText(txt('{n} options', n=shown))

    def reset_parts(self):
        for header,buttons in self.group_widgets:
            for b,t in buttons:
                b.blockSignals(True)
                t.on = b.property('initial')
                b.setChecked(t.on)
                b.blockSignals(False)
        self.mod_filter.clear()
        self.draw()

    def build_visibility(self):
        empty(self.mod_list)
        self.group_widgets = []
        self.mod_filter.clear()
        self.mod_toggle.setChecked(bool(self.switches) and self.width() >= 1250)
        self.mod_hint.setText(txt('Check or uncheck the options built into this outfit.') if self.switches else txt('This outfit has no built-in switches.'))
        self.mod_filter.setVisible(bool(self.switches))
        self.mod_reset.setEnabled(bool(self.switches))
        present = {(p.place,name) for p in self.p.T.part_list for mesh in p.ms
                   for _,count,names in mesh.subs if count for name in names}
        for t in self.switches:
            if not self.group_widgets or self.group_widgets[-1][0].text()!=t.group:
                header = label(t.group,'eyebrow')
                header.setContentsMargins(0,12,0,5)
                self.mod_list.addWidget(header)
                self.group_widgets.append((header,[]))
            b = QCheckBox(t.title)
            b.setProperty('initial',t.on)
            b.setChecked(t.on)
            b.toggled.connect(lambda on,t=t: (setattr(t,'on',on),self.draw()))
            if t.attributes and present.isdisjoint(t.attributes):
                b.setEnabled(False)
                b.setToolTip(txt('Absent from this model'))
            self.group_widgets[-1][1].append((b,t))
            self.mod_list.addWidget(b)
        self.mod_list.addStretch()
        self.filter_parts('')

    def show_outfit(self, p, message=None):
        self.search.clear()
        self.panel.verticalScrollBar().setValue(0)
        self.p = p; self.sel = None; self.textured = False; self.b_references.setChecked(True); self.b_textures.setChecked(False); self.tool = None; self.tmp = None; self.hidden_items = set(); self.switches, self.start_masks = toggles.read(p.pack, p.choice); self.v2.point = None; self.v2.brush = None; self.c_shape.blockSignals(True); self.c_shape.clear(); self.c_shape.addItems(menu_order(p.shape_list)); self.c_shape.setVisible(len(p.shape_list) > 1); self.l_shape.setVisible(len(p.shape_list) > 1); self.c_shape.blockSignals(False); self.setWindowTitle('Lalaweave · ' + p.pack.title)
        self.project_name.setText(self.fontMetrics().elidedText(p.pack.title, Qt.ElideRight, 230))
        self.project_name.setToolTip(p.pack.title)
        self.build_visibility()
        self.panel.show()
        self.l_info.setText(txt('Choose a part in the picture or the list, then select a tool.'))
        self.turn(0)
        self.go_to(self.p_outfit)
        self.refresh()
        self.save_project()
    def show_textures(self, on):
        p = self.p; self.b_references.setChecked(not on); self.b_textures.setChecked(on)
        def ready(r):
            if p is not self.p: return
            self.textured = on; self.b_references.setChecked(not on); self.b_textures.setChecked(on); self.draw(); lost = [p.part_names[q.id] for q in p.T.part_list if on and q.texture is None]
            if lost: self.l_info.setText(txt('Textures not found, shown in grey: {items_list}', items_list=', '.join(lost)))
        def load(d):
            for q in p.T.part_list:
                if not hasattr(q, 'texture'): q.texture = pictures.dress(p.pack, p.choice, q)
        def failed(m, d): self.show_textures(False); self.show_error(m, d)
        if on and any(not hasattr(q, 'texture') for q in p.T.part_list): self.run_job(load, ready, failed=failed)
        else: ready(None)
    def shape_name(self): return self.c_shape.currentText() or self.p.shape_list[0]
    def turn(self, a): self.cam.yaw, self.cam.pitch, self.cam.cam_height = a, 0., .95; self.cam.centre = np.array([0, .40, 0]); self.v1.update(); self.v2.update()
    def leave(self):
        if not self.save_or_leave(True): return
        if hasattr(self, "timer"): self.timer.stop()
        self.tmp = self.tool = None
        self.sections.button(0).setChecked(True)
        self.library.setCurrentIndex(0)
        self.show_home()
    unsaved = ''       # why the last changes are not on the disk
    def save_project(self, quiet=False):
        """Write the project. True if it is on the disk. Otherwise the outfit page says so until it is; the first time, a message too, unless quiet."""
        why = ''
        try: self.p and self.p.save_project()
        except (OSError, ValueError) as e: why = reason(e)
        first = why and not self.unsaved; self.unsaved = why; self.l_unsaved.setText(why and txt('Your changes are not saved.') + ' ' + why); self.unsaved_bar.setVisible(bool(why))
        if first and not quiet: QTimer.singleShot(0, lambda: self.unsaved and self.show_error(txt('Your changes could not be saved.') + '\n\n' + self.unsaved + '\n\n' + txt('Nothing is lost as long as this window stays open. Once the problem is solved, click “Save again”.')))       # once the outfit is drawn
        return not why
    def save_or_leave(self, again=False):
        """Before leaving an outfit. False: the user stays. again: write it even if the last time went well."""
        while self.p and (again or self.unsaved) and not self.save_project(quiet=True):
            b = QMessageBox(QMessageBox.Warning, self.windowTitle(), txt('Your changes could not be saved.') + '\n\n' + self.unsaved, parent=self); b.setInformativeText(txt('If you leave now, the changes made since the last save are lost.')); retry = b.addButton(txt('Save again'), QMessageBox.AcceptRole); out = b.addButton(txt('Leave without saving'), QMessageBox.DestructiveRole); stay = b.addButton(txt('Stay here'), QMessageBox.RejectRole); b.setDefaultButton(retry); b.setEscapeButton(stay); self.dialog = b; b.exec()
            if b.clickedButton() is out: self.p = None; self.unsaved = ''; self.unsaved_bar.hide()
            elif b.clickedButton() is not retry: return False
        return True

    def refresh(self):
        """Replay the current edits without running the retired diagnostic panel."""
        p, f = self.p, self.shape_name(); self.token += 1; j = self.token
        def completed(r):
            if j != self.token or p is not self.p: return
            self.X = r
            if self.sel and self.v2.point is not None:
                self.v2.point = self.X[self.sel[0]][self.sel[1]]
            self.tmp = None
            self.draw()
            self.mode(keep=True)
            self.save_project()
        self.run_job(lambda d: p.state(f), completed)
    def render_items(self, X, source=False, selected=None):
        T = self.p.T; r = []; cl = []; c = T.src_view if source else T.target(self.shape_name())[0]
        for i, p in enumerate(T.part_list):
            P = p.Y if source else X[p.id]; t = p.texture if self.textured else None; r.append(renderer.RenderItem(P, p.T[toggles.visible(p, self.switches, self.start_masks)] if self.switches else p.T, geo.normals_of(P, p.T, p.fabric.w), (.62, .62, .62) if self.textured else COLOURS[i % len(COLOURS)], None, 0. if p.id in self.hidden_items else 1., p.id == selected, p.double, p.UV if t else None, t)); cl.append(p.id)
        r.append(renderer.RenderItem(c['P'], c['T'], geo.normals_of(c['P'], c['T'], geo.weld_vertices(c['P'])), SKIN)); return r, cl + ['skin']
    def draw(self):
        if not self.p: return
        X = self.tmp or self.X
        self.v1.display(*self.render_items(X, True, selected=self.sel and self.sel[0]))
        self.v2.display(*self.render_items(X, selected=self.sel and self.sel[0]))
        self.b_undo.setEnabled(self.p.pos > 0); self.b_redo.setEnabled(self.p.pos < len(self.p.edits)); self.v2.update()
    def on_click(self, id, v, P):
        if self.busy: return
        if id == 'skin':         # on the skin: the nearest part is most likely the one the skin pokes through
            b = min(((np.linalg.norm(self.X[p.id] - P, axis=1).min(), p.id) for p in self.p.T.part_list if p.id not in self.hidden_items), default=None)
            if not b or b[0] > .03: return
            id = b[1]; v = int(np.linalg.norm(self.X[id] - P, axis=1).argmin())
        self.tmp = None
        self.sel = (id, int(v)); self.v2.point = np.array(self.X[id][v]); self.draw(); self.mode(keep=True)

    # ----- side panel
    def mode(self, keep=False):
        if not keep: self.tool = None
        if hasattr(self, 'timer'):
            self.timer.stop()
            self.timer.deleteLater()
            del self.timer
        self.v2.brush = self.tool if self.sel and self.tool in ('brush', 'smooth_brush') else None; self.stroke = None
        empty(self.head)
        empty(self.tool_actions)
        self.search.hide()
        self.catalog = []
        empty(self.pan)
        if not self.p or not hasattr(self, 'X'): return
        self.card = None
        self.panel_generation = generation = getattr(self, "panel_generation", 0) + 1
        self._build_advanced()
        self.pan.addStretch(1)
        w = self.panel.widget()
        card = self.card
        [x.setVisible(True) for x in w.findChildren(QWidget, options=Qt.FindDirectChildrenOnly) if not x.testAttribute(Qt.WA_WState_ExplicitShowHide)]       # visible right away, otherwise the first picture is squashed
        def relayout():
            if generation != self.panel_generation: return
            self.pan.invalidate()
            self.pan.activate()
            w.adjustSize()
            self.panel.verticalScrollBar().setValue(0)
        relayout()
        QTimer.singleShot(0, self.panel, relayout)
    def do_edit(self, *ops):
        if self.busy: return
        if hasattr(self, "timer"): self.timer.stop()
        self.p.add_edit(*ops); self.l_info.setText(txt('Done: {edits}. Undo takes you back.', edits='; '.join(tools.describe(o, self.p.part_names) for o in ops))); self.tmp = None; self.refresh()
    def undo(self):
        if self.p and not self.busy and self.p.undo(): self.l_info.setText(txt('Last correction undone.')); self.refresh()
    def redo(self):
        if self.p and not self.busy and self.p.redo(): self.l_info.setText(txt('Correction restored.')); self.refresh()

    # ----- advanced mode
    def _build_advanced(self):
        n = self.p.part_names
        T = self.p.T
        if not self.sel:
            self.head.addWidget(label('Choose a part', 'q'))
            self.head.addWidget(label('Click the outfit or select a part below.', 's'))
            g = QGridLayout()
            self.pan.addLayout(g)
            for i, p in enumerate(T.part_list):
                v = QCheckBox(); v.setChecked(p.id not in self.hidden_items); v.setToolTip(txt('Show this part')); v.setAccessibleName(txt('Show {component}', component=n[p.id])); v.toggled.connect(lambda on, id=p.id: ((self.hidden_items.discard if on else self.hidden_items.add)(id), self.draw())); pm = QPixmap(16, 16); pm.fill(QColor.fromRgbF(*COLOURS[i % len(COLOURS)])); b = make_button(n[p.id], lambda id=p.id: self.choose_part(id)); b.setIcon(QIcon(self.thumbnail(p, i))); b.setIconSize(QSize(38, 38)); b.setCheckable(True); b.setChecked(bool(self.sel and self.sel[0] == p.id)); b.setStyleSheet('text-align:left'); b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed); g.addWidget(v, i, 0); g.addWidget(b, i, 1); g.setColumnStretch(1, 1)
            self.tool_actions.addLayout(row(make_button('Show all', self.show_all), self.history_button()))
            return

        parts = QComboBox()
        parts.setAccessibleName(txt('Parts'))
        parts.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        parts.setIconSize(QSize(28,28))
        for i, part in enumerate(T.part_list):
            parts.addItem(QIcon(self.thumbnail(part,i)), n[part.id], part.id)
            if part.id == self.sel[0]:
                parts.setCurrentIndex(i)
        parts.activated.connect(lambda i: self.choose_part(parts.itemData(i)))
        self.head.addLayout(row(parts, make_button('Parts', self.list_parts)))
        self.head.addLayout(row(make_button('Isolate part', self.isolate),
                                make_button('Show all', self.show_all),
                                make_button('Rename', lambda: self.relabel(self.sel[0]))))
        if self.tool:
            self.head.addWidget(make_button('‹ All tools', lambda: self.pick_tool(None), help_text='Discard preview'))
            self._settings()
            return

        self.search.show()
        for group, keys in tools.GROUPS.items():
            title = label(group, 'eyebrow')
            title.setContentsMargins(2, 6, 0, 0)
            grid = QGridLayout()
            grid.setSpacing(5)
            grid.setColumnStretch(0,1)
            grid.setColumnStretch(1,1)
            self.pan.addWidget(title)
            self.pan.addLayout(grid)
            buttons = []
            for key in keys:
                name, hint = tools.TOOLS[key]
                button = make_button(name, lambda key=key: self.pick_tool(key), help_text=hint)
                button.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
                button.setObjectName('catalogTool')
                buttons.append(button)
            self.catalog.append((title,grid,buttons))
        self.no_tools = label('No matching tools.', 's')
        self.pan.addWidget(self.no_tools)
        self.filter_tools(self.search.text())
        self.tool_actions.addWidget(self.history_button())

    def filter_tools(self, query):
        if not getattr(self, 'catalog', None): return
        import unicodedata
        def normalized(text):
            return unicodedata.normalize('NFKD', text.casefold()).encode('ascii','ignore')
        term = normalized(query.strip())
        total = 0
        for title, grid, buttons in self.catalog:
            count = 0
            for button in buttons:
                grid.removeWidget(button)
                match = term in normalized(title.text() + ' ' + button.text())
                if match:
                    grid.addWidget(button, count//2, count%2)
                    count += 1
                button.setVisible(match)
            title.setVisible(bool(count))
            total += count
        self.no_tools.setVisible(not total)
        self.panel.verticalScrollBar().setValue(0)

    def list_parts(self):
        self.sel = self.tmp = self.v2.point = None
        self.search.clear()
        self.draw()
        self.mode()

    def history_button(self):
        button = make_button(txt('Corrections made') + f' ({self.p.pos})', self.history)
        button.setEnabled(bool(self.p.pos))
        return button

    def history(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(txt('Corrections made'))
        items = QListWidget()
        for i, op in enumerate(self.p.edits[:self.p.pos], 1):
            suffix = txt(' (automatic)') if op.get('auto') else ''
            items.addItem(f'{i}. {tools.describe(op, self.p.part_names)}{suffix}')
        dialog.setLayout(column(items,make_button('Close',dialog.accept),margin=12))
        dialog.resize(480,380)
        dialog.exec()

    def isolate(self):
        self.tmp = None
        self.hidden_items = {p.id for p in self.p.T.part_list if p.id != self.sel[0]}
        self.draw()
        self.mode(keep=True)

    def show_all(self):
        self.tmp = None
        self.hidden_items.clear()
        self.draw()
        self.mode(keep=True)

    def thumbnail(self, p, i):
        k = (self.p, p.id); self._thumb_cache = getattr(self, '_thumb_cache', {}); self._thumb_cache = {a: b for a, b in self._thumb_cache.items() if a[0] is self.p}
        if k not in self._thumb_cache: c = (p.Y.min(0) + p.Y.max(0)) / 2; h = max(np.ptp(p.Y[:, 1]), np.ptp(p.Y[:, 0])) * 1.1; self._thumb_cache[k] = QPixmap.fromImage(renderer.Studio.shared().image([renderer.RenderItem(p.Y, p.T, p.N, COLOURS[i % len(COLOURS)], double=p.double)], renderer.Camera(c, h, 25), 76, 76, (1, 1, 1)))
        return self._thumb_cache[k]
    def choose_part(self, id): self.hidden_items.discard(id); X = self.X[id]; self.sel = (id, int(np.linalg.norm(X - np.median(X, 0) - [0, 0, .1], axis=1).argmin())); self.v2.point = None; self.tmp = None; self.draw(); self.mode(keep=True)
    def relabel(self, id):
        t, ok = QInputDialog.getText(self, txt('Rename'), txt('Name of the part:'), text=self.p.part_names[id])
        if ok and t.strip(): self.p.part_names[id] = t.strip()[:40]; self.save_project(); self.mode(keep=True)
    def pick_tool(self, o): self.tool = None if self.tool == o else o; self.tmp = None; self.draw(); self.mode(keep=True)
    def _settings(self):
        o = self.tool; t, a = tools.TOOLS[o]; c = QFrame(); c.setObjectName('c'); l = column(label(t, 'q'), label(a, 's'), margin=12); c.setLayout(l); self.pan.addWidget(c); self.card = c; im = QLabel(); im.setPixmap(self._drawing(o)); im.setAlignment(Qt.AlignCenter); l.addWidget(im); self.inputs = {}; id = self.sel[0]
        def slider(title, key, smallest, largest, val, unit_label, step=1.):
            # Count increments from the minimum, including steps larger than one.
            q = QSlider(Qt.Horizontal)
            q.setRange(0, round((largest - smallest) / step))
            q.setAccessibleName(txt(title))
            b = QDoubleSpinBox()
            b.setDecimals(0 if step >= 1 else 1)
            b.setRange(smallest, largest)
            b.setSingleStep(step)
            b.setSuffix(' ' + unit_label)
            b.setValue(val)
            q.setValue(round((val - smallest) / step))

            def sync(value):
                previous = q.blockSignals(True)
                q.setValue(round((value - smallest) / step))
                q.blockSignals(previous)
                self.timer.start(350)

            q.valueChanged.connect(lambda index: b.setValue(smallest + index * step))
            b.valueChanged.connect(sync)
            self.inputs[key] = b
            l.addWidget(label(title))
            l.addLayout(row(q, b))
        self.timer = QTimer(self); self.timer.setSingleShot(True); self.timer.timeout.connect(self.preview); local_weight = False
        if (o in tools.POINT_TOOLS or o == 'lay') and self.v2.point is None:
            l.addWidget(label('Click the fabric in the 3D view to set the centre.', 's'))
            return
        if o == 'lay' and trims.nearest(self.p.T, self.X, *self.sel) is None:
            l.addWidget(label('I cannot find a belt or a braid here. Click closer to it.', 's'))
            return
        if o in tools.SCULPT:
            slider('Strength', 'v', *tools.SCULPT[o])
            local_weight = True
        elif o == 'axis_scale':
            for axis, title in enumerate(('Width', 'Height', 'Depth')):
                slider(title, axis, -50, 60, 0, '%')
            local_weight = True
        elif o == 'move_part': [slider(n, k, -60, 60, 0, 'mm', .5) for n, k in (('Left or right', 0), ('Down or up', 1), ('Back or front', 2))]; local_weight = True
        elif o == 'turn': [slider(n, k, -45, 45, 0, '°') for n, k in (('Tilt forward or back', 0), ('Turn around itself', 1), ('Tilt sideways', 2))]
        elif o == 'resize_part': slider('Size', 'v', -40, 40, 0, '%')
        elif o == 'widen': z = QComboBox(); z.addItem(txt('Whole part'), None); [z.addItem(txt(n), i) for i, (n, _) in enumerate(tools.AREAS)]; z.currentIndexChanged.connect(lambda *_: self.timer.start(100)); self.inputs['region'] = z; l.addLayout(row(label('Area', folded=False), z)); slider('Width', 'v', -30, 30, 0, '%'); local_weight = True
        elif o == 'lengthen': slider('Length', 'v', -40, 40, 0, '%')
        elif o == 'push_off': slider('Distance from the skin', 'v', .5, 8, 1.5, 'mm', .1); local_weight = True
        elif o == 'smooth_out': slider('Strength', 'v', 5, 200, 40, ''); local_weight = True
        elif o == 'hang': slider('Strength', 'v', 10, 100, 70, '%', 5)
        elif o == 'softness': slider('Softness (low: follows the body, high: hangs straight)', 'v', .2, 4, 1.6, '', .1)
        elif o == 'original_shape': slider('Size', 'v', 50, 160, 100, '%'); slider('Only treat items smaller than', 'dimension', 2, 60, 20, 'cm')
        elif o == 'lay': slider('Extra gap', 'v', 0, 5, 0, 'mm', .1)
        elif o == 'on_top':
            z = QComboBox(); x = np.median(self.X[id], 0); [z.addItem(self.p.part_names[p.id], p.id) for p in sorted(self.p.T.part_list, key=lambda p: np.linalg.norm(self.X[p.id][::9] - self.X[id][self.sel[1]], axis=1).min()) if p.id != id]
            if not z.count(): l.addWidget(label('This outfit has only one part.')); return
            self.inputs['other'] = z; z.currentIndexChanged.connect(lambda *_: self.timer.start(100)); l.addWidget(label(txt('“{component}” goes in front of:', component=self.p.part_names[id]))); l.addWidget(z); slider('Gap between the two', 'v', .3, 8, 1, 'mm', .1); local_weight = True
        elif o == 'brush':
            q = QDoubleSpinBox(); q.setRange(.5, 15); q.setValue(4); q.setSuffix(' cm'); self.inputs['r'] = q; m = QCheckBox(txt('Do the same on the other side')); self.inputs['mirror'] = m; l.addLayout(row(label('Brush size', folded=False), q)); l.addWidget(m); l.addWidget(label('Press on the fabric in “Your outfit” and drag. Turn to the side view to pull forward or back.', 's')); return
        elif o == 'smooth_brush':
            q = QDoubleSpinBox(); q.setRange(.5, 15); q.setValue(self.brush_size); q.setSuffix(' cm'); q.valueChanged.connect(lambda v: setattr(self, 'brush_size', v)); self.inputs['r'] = q; l.addLayout(row(label('Brush size', folded=False), q)); slider('Strength', 'v', 10, 100, self.brush_strength, '%', 5); self.timer.timeout.disconnect(); self.inputs['v'].valueChanged.connect(lambda v: setattr(self, 'brush_strength', v))
            m = QCheckBox(txt('Do the same on the other side')); m.setChecked(self.brush_mirror); m.toggled.connect(lambda v: setattr(self, 'brush_mirror', v)); self.inputs['mirror'] = m; l.addWidget(m); l.addWidget(label('Rub the fabric in “Your outfit” with the left button held down. Rub again to smooth more. To turn the view, start next to the outfit.', 's')); return
        elif o == 'hide_skin': l.addWidget(label('Skin closely covered by this part is removed from the pack. If the fabric is see-through, you would see a hole.')); self.tool_actions.addWidget(make_button('Apply', lambda: self.do_edit(dict(tool='hide_skin', ids=[id])), True)); return
        if local_weight: k = QCheckBox(txt('Only around the clicked point')); k.setChecked(o in tools.POINT_TOOLS); k.setEnabled(self.v2.point is not None and o not in tools.POINT_TOOLS); k.toggled.connect(lambda *_: self.timer.start(100)); self.inputs['local_weight'] = k; r = QDoubleSpinBox(); r.setRange(2, 40); r.setValue(9); r.setSuffix(' cm'); r.valueChanged.connect(lambda *_: self.timer.start(350)); self.inputs['reach'] = r; l.addWidget(k); l.addLayout(row(label('Radius', folded=False), r))
        self.tool_actions.addLayout(row(make_button('Preview', self.preview), make_button('Apply', lambda: self.do_edit(self.edit()), True)))
    def _drawing(self, o):
        self._drawing_cache = getattr(self, '_drawing_cache', {})
        if o not in self._drawing_cache: self._drawing_cache[o] = illustrations.drawing(o)
        return self._drawing_cache[o]
    def edit(self):
        o = self.tool; c = self.inputs; g = dict(tool=o, ids=[self.sel[0]]); g['amount'] = [c[k].value() for k in range(3)] if o in ('move_part', 'turn', 'axis_scale') else c['v'].value()
        if o == 'original_shape': g['amount'] /= 100; g['dimension'] = c['dimension'].value() / 100
        if 'region' in c and c['region'].currentData() is not None: g['region'] = c['region'].currentData()
        if 'other' in c: g['other'] = c['other'].currentData()
        if 'local_weight' in c and c['local_weight'].isChecked(): g['centre'] = list(self.sel); g['reach'] = c['reach'].value() / 100
        if o == 'lay': g['centre'] = list(self.sel)
        return g
    def preview(self):
        if self.pages.currentWidget() is not self.p_outfit: return
        if self.busy: self.timer.start(300); return
        if not self.tool or not self.sel: return
        g = self.edit(); T, f, X = self.p.T, self.shape_name(), self.X; o = self.tool
        card = self.card
        def completed(Y):
            if self.card is card and self.tool == o: self.tmp = Y; self.draw(); self.l_info.setText(txt('Preview. Click Apply to keep this change.'))
        self.set_busy(True)
        t = Job(lambda d: tools.apply_edit(T, f, X, g))
        self.jobs.append(t)
        t.completed.connect(lambda r: self._finished(t) or completed(r)); t.failed.connect(lambda m, d: self._finished(t) or self.show_error(m, d)); self._guard = getattr(self, '_guard', [])[-6:] + [t]; t.start()
    brush_size, brush_strength, brush_mirror = 2., 50., False       # kept from one stroke to the next
    def rub_fabric(self, spot, is_last):
        """Smooth Brush: the fabric follows the mouse at once; the skin and the belts are checked when the button is released."""
        if self.busy or self.tool != 'smooth_brush' or 'r' not in self.inputs: self.stroke = None; return
        if not is_last:
            id, v, P = spot; p = self.p.T.component(id); X = self.X[id]; r = self.inputs['r'].value() / 100
            if self.stroke is None: self.stroke = dict(id=id, vertex=v, last=P, left=np.ones(len(X)), rounds=tools.rub_rounds(p, X, r), seams=tools.seam_points(self.p.T, id), limit=round(.15 * r, 5)); amount = 1.
            else: amount = float(np.linalg.norm(P - self.stroke['last'])) / (.5 * r)
            s = self.stroke
            if amount < .1: return
            for m in ([1, -1] if self.inputs['mirror'].isChecked() else [1]):
                a, b = s['last'] * [m, 1, 1], P * [m, 1, 1]; near = v if m == 1 else int(np.linalg.norm(X - b, axis=1).argmin())
                if m == 1 or np.linalg.norm(X[near] - b) < r: s['left'] *= (1 - tools.rub_weight(p, X, a, b, r, .01 * self.inputs['v'].value(), near)) ** min(amount, 4.)
            s['last'] = P; seen = np.zeros(len(X), bool); t = p.T[toggles.visible(p, self.switches, self.start_masks)] if self.switches or self.start_masks.get('attributes') else p.T; seen[t] = True; s['weight'] = np.where(seen, 1 - s['left'], 0)       # not the pieces that are switched off
            self.tmp = dict(self.X); self.tmp[id] = tools.rub(p, X, s['weight'], s['rounds'], s['seams'], s['limit']); self.draw(); return
        s, self.stroke = self.stroke, None
        if s is None: return
        k = np.flatnonzero(s['weight'] > .005)
        if len(k): self.sel = (s['id'], s['vertex']); self.do_edit(dict(tool='smooth_brush', ids=[s['id']], where_at=k.tolist(), weight=np.round(s['weight'][k], 3).tolist(), rounds=s['rounds'], limit=s['limit']))
    def drag_fabric(self, grabbing, dep, is_last):
        if self.busy or 'r' not in self.inputs: return
        id, v, P = grabbing; r = self.inputs['r'].value() / 100; X = self.X[id]; dep = np.asarray(dep); ds = np.zeros_like(X)
        for m in ([1, -1] if self.inputs['mirror'].isChecked() else [1]): u = np.clip(np.linalg.norm(X - P * [m, 1, 1], axis=1) / r, 0, 1); ds += ((1 - u * u) ** 2)[:, None] * dep * [m, 1, 1]
        if not is_last: self.tmp = dict(self.X); self.tmp[id] = X + ds; self.draw(); return
        k = np.flatnonzero(np.abs(ds).max(1) > 1e-5)
        if len(k): self.sel = (id, v); self.do_edit(dict(tool='brush', ids=[id], where_at=k.tolist(), vec=np.round(ds[k], 5).ravel().tolist()))

    # ----- end
    def unused_name(self):
        b = re.sub(r'[\\/:*?"<>|]+', ' ', self.p.pack.title).strip(); d = Path(config.read_data().get('outputs') or Path(self.p.pack_path).parent); i = 1
        while (d / f'{b} FluxHD2 v{i}.pmp').exists(): i += 1
        return d / f'{b} FluxHD2 v{i}.pmp'
    def export_pack(self):
        f, _ = QFileDialog.getSaveFileName(self, txt('Create the pack'), str(self.unused_name()), txt('Penumbra pack (*.pmp)'), options=QFileDialog.DontConfirmOverwrite)
        if f: self.write_data(f if f.lower().endswith('.pmp') else f + '.pmp')
    def write_data(self, f):
        config.remember(outputs=str(Path(f).parent)); p = self.p
        def completed(r): saved = self.save_project(quiet=True); self.go_to(self.p_outfit); b = QMessageBox(QMessageBox.Information, txt('Pack created'), txt('<b>{pack}</b> is ready.<br><br>1. Import it into Penumbra.<br>2. Choose the same chest shape as in FluxHD2.<br>3. Try the outfit while moving.<br><br>If you see a problem, go back to the home page and click “I saw a problem in game”.', pack=Path(r).name), parent=self); saved or b.setInformativeText(txt('The pack is complete, but your project could not be saved.') + '\n\n' + self.unsaved); d = b.addButton(txt('Open the folder'), QMessageBox.ActionRole); b.addButton(txt('Close'), QMessageBox.AcceptRole); self.dialog = b; b.exec(); b.clickedButton() is d and QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(r).parent)))
        self.run_job(lambda d: p.export_pack(f), completed, 'Creating the pack')
    def about(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(txt('About') + ' · Lalaweave')
        dialog.setMinimumWidth(440)
        icon = QLabel()
        icon.setAlignment(Qt.AlignCenter)
        icon.setPixmap(self.windowIcon().pixmap(88, 88))
        name = label('Lalaweave', 't')
        version = label(version_text(), 'eyebrow')
        description = label(help_text.about())
        description.setMaximumWidth(430)
        for item in (name,version,description):
            item.setAlignment(Qt.AlignCenter)
        dialog.setLayout(column(icon,name,version,description,
            make_button('Close',dialog.accept,True),margin=32,gap=15))
        self.dialog = dialog
        dialog.exec()

    def help_text(self):
        D = QDialog(self); D.setWindowTitle(txt('Help')); D.resize(820, 720); t = QTextBrowser(); t.setOpenLinks(False); t.setHtml(help_text.guide())
        def url(u):
            k, v = u.toString().split(':', 1); D.accept()
            if self.pages.currentWidget() is not self.p_outfit: return self.show_error(txt('Open an outfit first to use this tool.'))
            if k != 'tool' or v not in tools.TOOLS: return
            self.tmp = None
            self.tool = v
            self.draw()
            self.mode(keep=True)
        t.anchorClicked.connect(url); D.setLayout(column(t, row(None, make_button('Close', D.accept, True)), margin=14)); self.dialog = D; D.exec()

    # ----- new versions
    def _build_updates(self):
        """Settings: look for a new version now, or once a day when the program opens."""
        self.b_update = make_button('Look for an update', self.look_for_update)
        if updates.in_flatpak(): self.b_update.setText(txt('Open the download page')); return row(self.b_update, None)
        c = QCheckBox(txt('Look for a new version once a day, when the program opens')); c.setToolTip(txt('Only the list of versions on GitHub is read.')); c.setChecked(config.read_data().get('updates', True) is not False); c.toggled.connect(lambda v: self.keep_settings(updates=v)); return row(c, None, self.b_update)
    def look_for_update(self, manual=True):
        if manual and updates.in_flatpak(): QDesktopServices.openUrl(QUrl(updates.PAGE)); return
        if manual: self.b_update.setEnabled(False); self.b_update.setText(txt('Looking…'))
        def work():
            try: r = updates.look()
            except Exception as e: r = e
            try: self.update_read.emit(r, manual)
            except RuntimeError: pass       # window closed in the meantime
        threading.Thread(target=work, daemon=True).start()       # never holds back the window, even without internet
    def _update_read(self, r, manual):
        if manual: self.b_update.setEnabled(True); self.b_update.setText(txt('Look for an update'))
        if isinstance(r, Exception):
            if manual: self.show_error(str(r))
            return
        try: d = config.write_data(update_check=time.time())
        except OSError: d = config.read_data()
        if manual and not r: b = QMessageBox(QMessageBox.Information, self.windowTitle(), txt('You already have the latest version: {version}.', version=config.VERSION), parent=self); self.dialog = b; b.exec()
        elif r and (manual or r['version'] != d.get('skipped_version')): self.new_version = r; self.offer_update(manual)
    def offer_update(self, manual=False):
        """Show the new version, once. By itself, only on the home page: never over a conversion or an outfit."""
        d = self.new_version
        if not d or self.busy or self.closing or not (manual or self.pages.currentWidget() is self.p_home): return
        if QApplication.activeModalWidget() or QApplication.activePopupWidget(): QTimer.singleShot(1000, lambda: self.offer_update(manual)); return
        self.new_version = None; D = QDialog(self); D.setWindowTitle(txt('New version')); D.resize(620, 520); t = QTextBrowser(); t.setOpenExternalLinks(True); t.setMarkdown(d['notes']); size = d['file'] and round(d['file']['size'] / 1000000)
        def skip(): config.remember(skipped_version=d['version']); D.reject()
        D.setLayout(column(label(txt('{name} {version} is available', name=updates.NAME, version=d['version']), 't'), label(txt('You have version {version}.', version=config.VERSION), 's'), t, label(txt('The file ({size} MB) goes to your downloads folder. The version you are using stays where it is.', size=size) if size else txt('The download page opens in your browser.'), 's'), row(make_button('Skip this version', skip), None, make_button('Later', D.reject), make_button('Download', D.accept, True)), margin=20, gap=12)); self.dialog = D
        if D.exec() != QDialog.Accepted: return
        if not d['file']: QDesktopServices.openUrl(QUrl(d['page'])); return
        folder = QStandardPaths.writableLocation(QStandardPaths.DownloadLocation) or str(Path.home()); self.run_job(lambda j: updates.download(d, folder, j), self._update_ready, 'Downloading the new version', can_cancel=True)
    def _update_ready(self, f):
        self.go_to(self.before); b = QMessageBox(QMessageBox.Information, txt('New version'), txt('<b>{file}</b> is in your downloads folder.', file=escape(f.name)), parent=self); b.setInformativeText(txt('Close this window, then open the new file. Your projects, your bodies and your settings are kept.')); o = b.addButton(txt('Open the folder'), QMessageBox.AcceptRole); b.addButton(txt('Close'), QMessageBox.RejectRole); self.dialog = b; b.exec()
        if b.clickedButton() is o: QDesktopServices.openUrl(QUrl.fromLocalFile(str(f.parent)))


background_render = (.945, .937, .918)


class EnglishTexts(QTranslator):
    def translate(self, tr_context, source, precision=None, n=-1): return source.replace('%n', str(n)) if source else ''
    def isEmpty(self): return False


def translate_qt(a):
    """Standard Qt buttons (Save, Cancel...) and number format in the chosen language."""
    l = QLocale(language.code()); QLocale.setDefault(l)
    if getattr(a, 'translation', None): a.removeTranslator(a.translation)
    a.translation = t = (EnglishTexts if language.code() == 'en' else QTranslator)(a)       # in English, hide the system translation
    if language.code() == 'en' or t.load(l, 'qtbase', '_', QLibraryInfo.path(QLibraryInfo.TranslationsPath)): a.installTranslator(t)


def application(lang=None):
    QSurfaceFormat.setDefaultFormat(renderer.format_gl()); a = QApplication(sys.argv[:1]); a.setApplicationName('Lalaweave'); a.setApplicationVersion(config.VERSION); a.setDesktopFileName('io.github.rootcaster.Lalaweave' if getattr(sys, 'frozen', False) else 'local-lalaweave'); a.setWindowIcon(QIcon(str(Path(__file__).with_name('lalaweave.svg')))); language.choose(lang or config.read_data().get('language') or language.system_language()); translate_qt(a); a.setStyle('Fusion'); a.styleHints().setColorScheme(Qt.ColorScheme.Dark); q = QPalette(QColor('#15161e'))
    for r, c in ((QPalette.Window, '#15161e'), (QPalette.WindowText, '#efeffa'), (QPalette.Base, '#222432'), (QPalette.Text, '#efeffa'), (QPalette.Button, '#222432'), (QPalette.ButtonText, '#efeffa'), (QPalette.ToolTipBase, '#222432'), (QPalette.ToolTipText, '#efeffa'), (QPalette.Highlight, '#7357ac')): q.setColor(r, QColor(c))
    a.setPalette(q); a.setStyleSheet(STYLE); return a


def main(file_path=None, lang=None):
    a = application(lang); a.main_window = f = MainWindow(); f.show()
    if bodies.ready() and updates.is_due(): f.look_for_update(manual=False)
    if file_path and Path(file_path).is_file() and bodies.ready():
        path = Path(file_path).resolve()
        if path.suffix == '.json' and path.parent == config.PROJECTS.resolve():
            f.open_project(path)
        else:
            f.load_mod(file_path)
    return a.exec()
