"""Lalaweave window: a simple path by default, full tools in advanced mode."""
from functools import lru_cache
import json, re, sys, time, traceback
from html import escape
from pathlib import Path
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile
import numpy as np
from PySide6.QtCore import QBuffer, QEvent, QFile, QLibraryInfo, QLocale, QObject, QSize, Qt, QThread, QTimer, QTranslator, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QPalette, QColor, QPixmap, QSurfaceFormat, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout, QGroupBox, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSlider, QSplitter, QStackedWidget, QTabWidget, QTextBrowser, QVBoxLayout, QWidget)
from . import help_text, config, bodies, geo, illustrations, language, tools, project, renderer, textures, toggles
from .texts import TEXTS
from .bodies import JEWELS, SHAPES, PLACES, menu_order
from .language import LANGUAGES, txt
from .pack import NAMES, Pack, archive_entries
from .viewer import Viewer
from .eta import Estimate, duration
COLOURS = [(.78, .40, .39), (.36, .56, .77), (.85, .70, .34), (.47, .68, .49), (.63, .49, .74), (.85, .57, .34), (.42, .68, .70), (.72, .55, .45)]; SKIN = (.89, .76, .68)
STYLE = Path(__file__).with_name('lalaweave.qss').read_text()

class Cancelled(Exception): pass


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
        except (ValueError, OSError) as e: self.failed.emit(str(e), traceback.format_exc())
        except Exception as e: self.failed.emit(txt('An unexpected problem occurred.'), traceback.format_exc())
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


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle('Lalaweave'); self.resize(1320, 860); self.setAcceptDrops(True); self.jobs = []; self.p = None; self.busy = False; self.token = 0; self.tmp = None; self.sel = None; self.problem_list = []; self.active = -1; self.tool = None; self.hidden_items = set(); self.closing = False
        self.pages = QStackedWidget(); self.setCentralWidget(self.pages); self.p_setup, self.p_home, self.p_choices, self.p_wait, self.p_outfit = [self._page(f) for f in (self._build_setup, self._build_home, self._build_choices, self._build_wait, self._build_outfit)]
        for k, f in ((QKeySequence.Undo, self.undo), (QKeySequence.Redo, self.redo)): QShortcut(k, self, f)
        self.show_home() if bodies.ready() else self.go_to(self.p_setup)
    def _page(self, f): w = QWidget(); self.pages.addWidget(w); f(w); return w
    def go_to(self, w): self.pages.setCurrentWidget(w)

    def language_menu(self):
        c = QComboBox(); [c.addItem(n, k) for k, n in LANGUAGES.items()]; c.setCurrentIndex(c.findData(language.code())); c.setAccessibleName('Language'); c.activated.connect(lambda _: self.change_language(c.currentData())); return c
    def change_language(self, l):
        if l == language.code(): return
        language.choose(l); translate_qt(QApplication.instance()); n = MainWindow(); n.setGeometry(self.geometry()); n.show(); QApplication.instance().main_window = n; self.close(); self.deleteLater()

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
                    try:
                        config.write_data(durations=self.history)
                    except OSError:
                        pass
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
        if self.closing: self.save_project(); self.close()
        return self.closing
    def cancel(self):
        self.b_cancel.setEnabled(False); self.l_det.setText(txt('Stopping…'))
        for t in self.jobs: t.cancelled = True
    def set_busy(self, v): self.busy = v; self.c_shape.setEnabled(not v); self.b_references.setEnabled(not v); self.b_textures.setEnabled(not v); self.toolbar.setVisible(v); self.zones.setEnabled(not v); self.footer.setEnabled(not v)
    def show_error(self, m, d=''):
        b = QMessageBox(QMessageBox.Warning, 'Lalaweave', m, parent=self)
        if d:
            b.setDetailedText(d)
        self.dialog = b
        b.exec()

    def closeEvent(self, e):
        if any(t.isRunning() for t in self.jobs):       # close by itself as soon as the work is finished or stopped
            self.closing = True; self.cancel(); self.l_info.setText(txt('Lalaweave will close as soon as this step is finished.')); self.l_det.setText(txt('Lalaweave will close as soon as this step is finished.')); e.ignore(); return
        e.accept()

    # ----- setup
    def _build_setup(self, w):
        m, j = config.guess_folders(); self.e_mods, self.e_game = QLineEdit(m), QLineEdit(j)
        def ch(e, t): return row(e, make_button('Browse…', lambda: (d := QFileDialog.getExistingDirectory(self, txt(t), e.text())) and e.setText(d)))
        w.setLayout(column(row(make_button(txt('‹  Library'), self.show_home) if bodies.ready() else None, None, self.language_menu()), None, label(txt('Lalaweave   /   Settings'), 't'), label('Lalaweave currently converts female Hyur outfits for female Lalafell using FluxHD2 only. Before you start, it has to read the bodies installed on your computer. This only happens once, and nothing is sent over the internet.', 's'), label('<b>Your Penumbra mod folder</b> (it must contain FluxHD2 and at least one of these bodies: Rue+, YAB+, Tre+, Bibo+)'), ch(self.e_mods, 'Penumbra mod folder'), label('<b>Game folder</b> (the one that contains “game”)'), ch(self.e_game, 'Final Fantasy XIV folder'), row(None, make_button('Prepare', self.run_setup, True)), None, margin=80, gap=14))
    def run_setup(self):
        m, j = self.e_mods.text().strip(), self.e_game.text().strip(); config.write_data(mods=m, game_dir=j); self.run_job(lambda d: bodies.run_setup(m, j, d), lambda r: self.show_home(), 'Reading the installed bodies')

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
        rail = page(column(row(icon,label('Lalaweave','brand',False),None), label('STUDIO  /  FLUXHD2','eyebrow'),
            launch, label(txt('Or drop a PMP or ZIP file into this window.'), 's'),
            *nav, None, make_button('Settings',lambda: self.go_to(self.p_setup)),
            row(make_button('Help',self.help_text),make_button('About',self.about)),
            self.language_menu(), margin=20,gap=14))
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
            config.write_data(last_folder=folder)
            self.list_files()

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
        self.recent.addStretch(1); self.go_to(self.p_home)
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
    def open_project(self, f): self.run_job(lambda d: project.Project.open_project(f, d), lambda p: self.show_outfit(p, 'Click the problem spot, then choose the sentence that describes it.' if p.exports else None), 'Reopening your outfit', can_cancel=True)
    def choose_mod(self):
        f, _ = QFileDialog.getOpenFileName(self, txt('Choose a mod'), config.read_data().get('last_folder', str(Path.home())), txt('Penumbra mods (*.pmp *.zip *.PMP *.ZIP)'))
        if f: self.load_mod(f)
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and self.pages.currentWidget() in (self.p_home, self.p_choices): e.acceptProposedAction()
    def dropEvent(self, e): self.load_mod(e.mimeData().urls()[0].toLocalFile())
    def load_mod(self, f, member=None):
        if self.busy or not f:
            return
        path = Path(f)
        config.write_data(last_folder=str(path.parent))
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
        self.t_choices = label('', 't'); self.g_choices = QVBoxLayout(); self.l_notice = label('', 's'); self.b_best = make_button('Find the best body', self.find_best, help_text='Converts the outfit from several bodies and sizes of this mod, then opens the result with the fewest problems.'); self.c_shapes = {f: QCheckBox(f) for f in menu_order(SHAPES)}; [c.setChecked(True) for c in self.c_shapes.values()]; g = QScrollArea(); g.setWidgetResizable(True); g.setWidget(page(self.g_choices))
        options = page(column(label(txt('01    /    MOD PARTS'),'eyebrow'),
            label('The recommended choices are already made. You can simply click Convert.', 's'),g,
            row(self.b_best,None),margin=22,gap=14))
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
        self.b_best.setEnabled(enabled)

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
        self.g_choices.addStretch(1); t = self.combos.get('top'); t and t.currentIndexChanged.connect(lambda _: self._top_changed()); self._can_compare(); self.go_to(self.p_choices)
    def _top_changed(self):
        i = self.combos['top'].currentData()
        for pl in JEWELS:       # a jacket worn as a jewel goes with its top
            c = self.combos.get(pl)
            if c and i >= 0 and c.currentData() >= 0 and (j := self.pack.with_top(pl, i)) is not None: c.setCurrentIndex(c.findData(j))
        self._can_compare()
    def _can_compare(self):
        i = self.combos['top'].currentData() if 'top' in self.combos else -1; self.b_best.setVisible(i >= 0 and len(self.pack.same_top(i)) > 1)
    def _chosen(self): return {k: c.currentData() for k, c in self.combos.items() if c.currentData() >= 0}, [f for f in SHAPES if self.c_shapes[f].isChecked()] or ['Middy']
    def find_best(self):
        ch, fo = self._chosen(); p = self.pack
        def completed(r):
            best, tried = r; name = lambda i: p.options['top'][i]['title']; self.show_outfit(best)
            self.l_info.setText(txt('Best body: <b>{name}</b>. Fewest problems first: {names}.', name=escape(name(tried[0][1])), names=escape(', '.join(name(i) for _, i in tried))) + ' ' + self.l_info.text())
        self.run_job(lambda d: project.best_top(p, ch, fo, d), completed, 'Comparing the bodies. This takes a few minutes.', can_cancel=True)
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
        self.cam = renderer.Camera((0, .40, 0), .95); self.v1, self.v2 = Viewer(txt('Original'), self.cam, 1.93), Viewer(txt('Your outfit'), self.cam); [v.moved.connect(lambda: (self.v1.update(), self.v2.update())) for v in (self.v1, self.v2)]; self.v2.spot_clicked.connect(self.on_click); self.v2.pulled.connect(self.drag_fabric)
        self.l_info = label('', 'ok'); self.toolbar = QProgressBar(); self.toolbar.setRange(0, 0); self.toolbar.setFixedHeight(6); self.toolbar.setTextVisible(False); self.c_shape = QComboBox(); self.l_shape = label('Shape shown', folded=False); self.c_shape.currentTextChanged.connect(lambda f: self.p and f and self.refresh())
        views = [make_button(n, lambda a=a: self.turn(a)) for n, a in (('Front', 0), ('Back', 180), ('Side', 90), ('Other side', -90))]
        self.pan = QVBoxLayout(); self.pan.setSpacing(10); self.panel = QScrollArea(); self.panel.setWidgetResizable(True); self.panel.setWidget(page(self.pan)); self.panel.setMinimumWidth(340); self.panel.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.b_undo, self.b_redo = make_button('Undo', self.undo), make_button('Redo', self.redo); self.b_adv = QPushButton(txt('Advanced mode')); self.b_adv.setCheckable(True); self.b_adv.clicked.connect(lambda: self.mode())
        self.b_references = make_button('Colour codes', lambda: self.show_textures(False), help_text='One plain colour per part, to tell them apart.'); self.b_textures = make_button('Textures', lambda: self.show_textures(True), help_text='The real colours of the mod. The skin stays plain, and dyes are not shown.'); [b.setCheckable(True) for b in (self.b_references, self.b_textures)]
        self.compare_box = QCheckBox(txt('Compare'))
        self.compare_box.setChecked(True)
        self.compare_box.toggled.connect(self.v1.setVisible)
        self.zones = QTabWidget()
        self.diag = page(column(self.panel))
        self.zones.addTab(self.diag, txt('Diagnostics'))
        self.zones.currentChanged.connect(self.change_zone)
        self.zones.setMinimumWidth(360)
        self.zones.setMaximumWidth(660)
        self.mod_filter = QLineEdit()
        self.mod_filter.setPlaceholderText(txt('Search parts…'))
        self.mod_filter.setClearButtonEnabled(True)
        self.mod_filter.textChanged.connect(self.filter_parts)
        self.mod_list = QVBoxLayout()
        self.mod_list.setSpacing(3)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(page(self.mod_list))
        self.mod_count = label('', 's')
        options = page(column(self.mod_filter, row(self.mod_count,None,make_button(txt('Reset'),self.reset_parts)),
            scroll,label(txt('Preview only. All options remain available in Penumbra.'), 's'),margin=12))
        self.zones.addTab(options,txt('Visibility'))
        self.b_adv.hide()
        self.advanced = page(column())
        self.zones.addTab(self.advanced,txt('Adjustments'))
        self.project_name = label('', 'eyebrow', False)
        self.project_name.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.footer = page(row(make_button(txt('‹  Library'), self.leave), self.b_undo, self.b_redo, self.project_name,
            self.l_shape,self.c_shape,make_button('Help',self.help_text),make_button(txt('Export PMP'),self.export_pack,True)))
        self.footer.layout().setStretch(3,1)
        self.footer.layout().setContentsMargins(0,0,0,0)
        canvas = QSplitter(Qt.Horizontal)
        canvas.setChildrenCollapsible(False)
        canvas.addWidget(self.v1)
        canvas.addWidget(self.v2)
        stage = page(column(row(*views, None, self.compare_box), canvas,
            row(self.b_references,self.b_textures,None,make_button(txt('Recenter'),lambda: self.turn(0))), gap=10))
        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        split.addWidget(stage)
        split.addWidget(self.zones)
        split.setStretchFactor(0,1)
        split.setStretchFactor(1,0)
        split.setSizes([845,430])
        w.setLayout(column(self.footer, split, self.toolbar, self.l_info, margin=14,gap=10))
        w.layout().setStretch(1,1)

    def change_zone(self,index):
        if index == 1:
            self.b_adv.setChecked(False)
            self.v2.brush = False
            self.tool = None
            return
        (self.advanced if index==2 else self.diag).layout().addWidget(self.panel)
        self.panel.show()
        self.b_adv.setChecked(index == 2)
        self.mode()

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
        self.zones.setTabEnabled(1,bool(self.switches))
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
        self.p = p; self.sel = None; self.problem_list = []; self.textured = False; self.b_references.setChecked(True); self.b_textures.setChecked(False); self.tool = None; self.tmp = None; self.hidden_items = set(); self.switches, self.start_masks = toggles.read(p.pack, p.choice); self.active = -1; self.v2.point = None; self.v2.brush = None; self.c_shape.blockSignals(True); self.c_shape.clear(); self.c_shape.addItems(menu_order(p.shape_list)); self.c_shape.setVisible(len(p.shape_list) > 1); self.l_shape.setVisible(len(p.shape_list) > 1); self.c_shape.blockSignals(False); self.b_adv.setChecked(False); self.setWindowTitle('Lalaweave · ' + p.pack.title)
        self.project_name.setText(self.fontMetrics().elidedText(p.pack.title, Qt.ElideRight, 230))
        self.project_name.setToolTip(p.pack.title)
        self.zones.blockSignals(True)
        self.build_visibility()
        self.zones.setCurrentIndex(1 if self.switches else 0)
        self.diag.layout().addWidget(self.panel)
        self.panel.show()
        self.zones.blockSignals(False)
        self.l_info.setText(txt(message) if message else ' '.join((txt('Conversion finished.'), *(p.auto or [txt('Some spots are doubtful: have a look at the list on the right.') if any(p.known(f) for f in p.shape_list) else txt('Nothing needed fixing.')]), txt('Compare the two pictures, then tell me if everything looks right.')))); self.turn(0); self.go_to(self.p_outfit); self.refresh(True); self.mode()
        try: p.save_project()
        except OSError as e: self.show_error(txt('The outfit could not be saved: {reason}', reason=e))
    def show_textures(self, on):
        p = self.p; self.b_references.setChecked(not on); self.b_textures.setChecked(on)
        def ready(r):
            if p is not self.p: return
            self.textured = on; self.b_references.setChecked(not on); self.b_textures.setChecked(on); self.draw(); lost = [p.part_names[q.id] for q in p.T.part_list if on and q.texture is None]
            if lost: self.l_info.setText(txt('Textures not found, shown in grey: {items_list}', items_list=', '.join(lost)))
        def load(d):
            for q in p.T.part_list:
                if not hasattr(q, 'texture'): q.texture = textures.dress(p.pack, p.choice, q)
        def failed(m, d): self.show_textures(False); self.show_error(m, d)
        if on and any(not hasattr(q, 'texture') for q in p.T.part_list): self.run_job(load, ready, failed=failed)
        else: ready(None)
    def shape_name(self): return self.c_shape.currentText() or self.p.shape_list[0]
    def turn(self, a): self.cam.yaw, self.cam.pitch, self.cam.cam_height = a, 0., .95; self.cam.centre = np.array([0, .40, 0]); self.v1.update(); self.v2.update()
    def leave(self):
        self.save_project()
        self.sections.button(0).setChecked(True)
        self.library.setCurrentIndex(0)
        self.show_home()
    def save_project(self):
        try: self.p and self.p.save_project()
        except OSError: pass

    def refresh(self, checks=True):
        """Recompute the displayed state in the background, then run the automatic check again."""
        p, f = self.p, self.shape_name(); self.token += 1; j = self.token
        def completed(r):
            if j != self.token or p is not self.p: return
            self.X, self.problem_list = r; self.active = -1; self.tmp = None; self.draw(); self.mode(keep=True); self.save_project()
        self.run_job(lambda d: (p.state(f), p.check(f)[0]), completed)
    def render_items(self, X, source=False, mark=None, selected=None):
        T = self.p.T; r = []; cl = []; c = T.src_view if source else T.target(self.shape_name())[0]
        for i, p in enumerate(T.part_list):
            P = p.Y if source else X[p.id]; t = p.texture if self.textured else None; r.append(renderer.RenderItem(P, p.T[toggles.visible(p, self.switches, self.start_masks)] if self.switches else p.T, geo.normals_of(P, p.T, p.fabric.w), (.62, .62, .62) if self.textured else COLOURS[i % len(COLOURS)], None if mark is None else mark.get(p.id), 0. if p.id in self.hidden_items else 1., p.id == selected, p.double, p.UV if t else None, t)); cl.append(p.id)
        r.append(renderer.RenderItem(c['P'], c['T'], geo.normals_of(c['P'], c['T'], geo.weld_vertices(c['P'])), SKIN)); return r, cl + ['skin']
    def draw(self):
        if not self.p: return
        X = self.tmp or self.X; m = {self.problem_list[self.active].component: self.problem_list[self.active].mark} if 0 <= self.active < len(self.problem_list) and not self.tmp else None; self.v1.display(*self.render_items(X, True, selected=self.sel and self.sel[0])); self.v2.display(*self.render_items(X, mark=m, selected=self.sel and self.sel[0])); self.v2.circles = [(d.point, d.reach, i == self.active) for i, d in enumerate(self.problem_list[:8])] if not self.tmp else []
        self.b_undo.setEnabled(self.p.pos > 0); self.b_redo.setEnabled(self.p.pos < len(self.p.edits)); self.v2.update()
    def on_click(self, id, v, P):
        if self.busy: return
        if self.zones.currentIndex()==1: self.zones.setCurrentIndex(0)
        if id == 'skin':         # on the skin: the nearest part is most likely the one the skin pokes through
            b = min(((np.linalg.norm(self.X[p.id] - P, axis=1).min(), p.id) for p in self.p.T.part_list if p.id not in self.hidden_items), default=None)
            if not b or b[0] > .03: return
            id = b[1]; v = int(np.linalg.norm(self.X[id] - P, axis=1).argmin())
        self.sel = (id, int(v)); self.v2.point = np.array(self.X[id][v]); self.draw(); self.mode(keep=True)

    # ----- side panel
    def mode(self, keep=False):
        if not keep: self.tool = None
        self.v2.brush = self.tool == 'brush'; empty(self.pan)
        if not self.p or not hasattr(self, 'X'): return
        self.card = None; pos = self.panel.verticalScrollBar().value() if keep else 0; self._build_advanced() if self.b_adv.isChecked() else self._simple(); self.pan.addStretch(1); w = self.panel.widget()
        [x.setVisible(True) for x in w.findChildren(QWidget, options=Qt.FindDirectChildrenOnly) if not x.testAttribute(Qt.WA_WState_ExplicitShowHide)]       # visible right away, otherwise the first picture is squashed
        def relayout():
            self.pan.invalidate(); self.pan.activate(); QApplication.sendPostedEvents(w, QEvent.LayoutRequest); w.updateGeometry(); QApplication.sendPostedEvents(self.panel, QEvent.LayoutRequest); b = self.panel.verticalScrollBar(); b.setValue(pos if self.card is None else self.card.y() - 12)
        relayout()
        QTimer.singleShot(0, relayout)
    def _simple(self):
        n = self.p.part_names
        if self.sel:
            id = self.sel[0]; self.pan.addWidget(label(txt('Selected spot: {component}', component=n[id]), 'q')); self.pan.addWidget(label('What is wrong?', 's'))
            for g, t in tools.PROBLEMS: self.pan.addWidget(make_button(t, lambda g=g: self.guide_fix(g)))
            self.pan.addWidget(label('Or change its width directly:', 's')); self.pan.addLayout(row(make_button('Tighter', lambda: self.do_edit(dict(tool='widen', ids=[id], amount=-3.))), make_button('Looser', lambda: self.do_edit(dict(tool='widen', ids=[id], amount=3.))))); self.pan.addWidget(make_button('Pick another spot', self.clear_selection)); return
        self.pan.addWidget(label('Check my outfit', 'q')); d = self.problem_list[:8]
        if d:
            self.pan.addWidget(label('I circled the doubtful spots. Click a line to look closer. If nothing bothers you, ignore it.', 's'))
            for i, x in enumerate(d):
                b = make_button(x.sentence(n), lambda i=i: self.view_from(i)); b.setCheckable(True); b.setChecked(i == self.active); b.setStyleSheet('text-align:left'); b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed); self.pan.addWidget(b)
                if i == self.active:
                    self.pan.addWidget(make_button('Fix this spot', lambda x=x: self.fix_spot(x), True))
                    self.pan.addWidget(make_button('False positive', lambda x=x: self.change_alert(x)))
        else: self.pan.addWidget(label('I found nothing wrong in the resting pose. Still, have a look from the front and the back.', 's'))
        if any(key[0] == self.shape_name() for key in self.p.dismissed):
            self.pan.addWidget(make_button('Restore hidden alerts for this shape', self.change_alert))
        self._shape_list()
        self.pan.addWidget(make_button('Something is wrong', lambda: self.l_info.setText(txt('Click the problem spot in the “Your outfit” picture.')))); self.pan.addWidget(label('Click: pick a spot. Drag: rotate. Wheel: zoom. Drag with the right button: move the view.', 's')); self.pan.addWidget(row_widget(make_button('Prepare a report…', self.report_problem)))
    def _shape_list(self):
        """One line per chest shape, so that a problem on a shape that is not displayed is not missed."""
        p = self.p
        if len(p.shape_list) < 2: return
        self.pan.addWidget(label('Chest shapes', 'q')); known = {f: p.known(f) for f in menu_order(p.shape_list)}
        for f, d in known.items():
            if d is None: continue
            b = make_button(f + ' · ' + (txt('nothing to report') if not d else txt('{n} doubtful spot' if len(d) < 2 else '{n} doubtful spots', n=len(d))), lambda f=f: self.c_shape.setCurrentText(f)); b.setCheckable(True); b.setChecked(f == self.shape_name()); b.setStyleSheet('text-align:left'); self.pan.addWidget(b)
        if None in known.values(): self.pan.addWidget(make_button('Check the other shapes', lambda: self.busy or self.run_job(lambda d: [p.check(f) for f in p.shape_list], lambda r: self.mode(keep=True))))
    def clear_selection(self): self.sel = None; self.v2.point = None; self.tmp = None; self.draw(); self.mode()
    def view_from(self, i):
        self.active = -1 if self.active == i else i
        if self.active >= 0: x = self.problem_list[i]; self.cam.centre = x.point.copy(); self.cam.cam_height = float(np.clip(x.reach * 5, .25, .6)); N = geo.normals_of(self.X[x.component], self.p.T.component(x.component).T, self.p.T.component(x.component).fabric.w)[x.vertex]; self.cam.yaw = float(np.degrees(np.arctan2(-N[0], N[2]))); self.cam.pitch = 0.; self.v1.update()
        self.draw(); self.mode(keep=True)
    def change_alert(self, problem=None):
        if self.busy:
            return
        shape = self.shape_name()
        try:
            self.p.set_dismissed(shape, problem)
        except OSError as error:
            self.show_error(txt('Could not save the alert settings.'), str(error))
            return
        self.problem_list = self.p.known(shape) or []
        self.active = -1
        self.clear_selection()
        self.l_info.setText(txt('Alert hidden for this shape in this project.' if problem else 'Alerts restored for this shape.'))

    def fix_spot(self, x): self.sel = (x.component, x.vertex); self.v2.point = x.point; self.guide_fix(x.problem_kind, x.other, x)

    # ----- guided fix: three pictures, pick the best one
    def guide_fix(self, problem_kind, other=None, alert=None):
        if not self.sel: self.l_info.setText(txt('First click the problem spot in the “Your outfit” picture.')); return
        id, v = self.sel; T, X, f, part_names = self.p.T, self.X, self.shape_name(), self.p.part_names
        if problem_kind == 'layer':
            P = X[id][v]; pr = sorted((float(np.linalg.norm(X[p.id] - P, axis=1).min()), p.id) for p in T.part_list if p.id != id); pr = [i for d, i in pr if d < .05]
            if other is None: other = pr[0] if pr else None
            if other is None: return self.show_error(txt('I cannot find another garment here. Click closer to where they cross.'))
            b = QMessageBox(QMessageBox.Question, txt('Which garment goes in front?'), txt('Which garment should be in front of the other?'), parent=self); b1 = b.addButton(part_names[id], QMessageBox.AcceptRole); b2 = b.addButton(part_names[other], QMessageBox.AcceptRole); b3 = b.addButton(txt('Change nothing'), QMessageBox.RejectRole); b.exec()
            if b.clickedButton() not in (b1, b2): return
            if b.clickedButton() is b2: x = self.X[other]; v = int(np.linalg.norm(x - P, axis=1).argmin()); id, other = other, id
        if alert is None:
            alert = next((x for x in self.problem_list
                          if x.problem_kind == problem_kind and x.component == id and x.other == other
                          and (x.vertex == v or x.mark[v] > .5)), None)
        E = tools.attempts(T, X, problem_kind, id, v, other)
        def calc(d):
            r = []
            for i, (n, ops) in enumerate(E):
                d(txt('Attempt {i} of {n}', i=i + 1, n=len(E))); Y = X
                for o in ops: Y = tools.apply_edit(T, f, Y, o)
                r.append((n, ops, Y))
            return r
        self.run_job(calc, lambda r: self.compare(r, id, v, alert), 'Preparing several versions', can_cancel=True)
    def compare(self, r, id, v, alert=None):
        self.go_to(self.p_outfit); D = QDialog(self); D.setWindowTitle(txt('Which one is best?')); P = np.array(self.X[id][v]); cam = self.cam.duplicate(); cam.centre = P; cam.cam_height = float(np.clip(cam.cam_height, .28, .5)); loin = renderer.Camera((0, .40, 0), .95, self.cam.yaw); D.setLayout(column(label('Which one is best?', 'q'), margin=16, gap=12)); l = QHBoxLayout(); D.choice = None; D.button_list = []; w = min(300, (self.screen().availableGeometry().width() - 160) // (len(r) + 1)) if self.screen() else 280
        for n, ops, X in [(txt('Now'), None, self.X)] + r:
            o = self.render_items(X)[0]; im = QLabel(); im.setPixmap(QPixmap.fromImage(renderer.Studio.shared().image(o, cam, w, w, background_render))); i2 = QLabel(); i2.setPixmap(QPixmap.fromImage(renderer.Studio.shared().image(o, loin, w, int(w * 1.05), background_render))); c = QFrame(); c.setObjectName('c'); t = label(f'<b>{n}</b>'); t.setAlignment(Qt.AlignCenter); b = make_button('Keep' if ops is None else 'Choose', lambda ops=ops: (setattr(D, 'choice', ops), D.accept()), ops is not None); D.button_list.append(b); c.setLayout(column(t, im, i2, b, margin=8)); l.addWidget(c)
        D.layout().addLayout(l)
        actions = row(label('None of them works? Keep the current version: advanced mode lets you go further.', 's'))
        if alert is not None:
            actions.addWidget(make_button('False positive', lambda: D.done(2),
                                          help_text='Hide this alert for this shape in this project.'))
        actions.addWidget(make_button('None', D.reject))
        D.layout().addLayout(actions)
        self.dialog = D
        if D.exec() == 2 and alert is not None:
            self.change_alert(alert)
            return
        if D.choice: self.do_edit(*D.choice)
        else: self.mode(keep=True)
    def do_edit(self, *ops):
        if self.busy: return
        self.p.add_edit(*ops); self.l_info.setText(txt('Done: {edits}. Undo takes you back.', edits='; '.join(tools.describe(o, self.p.part_names) for o in ops))); self.tmp = None; self.refresh()
    def undo(self):
        if self.p and not self.busy and self.p.undo(): self.l_info.setText(txt('Last correction undone.')); self.refresh()
    def redo(self):
        if self.p and not self.busy and self.p.redo(): self.l_info.setText(txt('Correction restored.')); self.refresh()

    # ----- advanced mode
    def _build_advanced(self):
        n = self.p.part_names; T = self.p.T; self.pan.addWidget(label('Parts', 'q')); g = QGridLayout(); self.pan.addLayout(g)
        for i, p in enumerate(T.part_list):
            v = QCheckBox(); v.setChecked(p.id not in self.hidden_items); v.setToolTip(txt('Show this part')); v.setAccessibleName(txt('Show {component}', component=n[p.id])); v.toggled.connect(lambda on, id=p.id: ((self.hidden_items.discard if on else self.hidden_items.add)(id), self.draw())); pm = QPixmap(16, 16); pm.fill(QColor.fromRgbF(*COLOURS[i % len(COLOURS)])); b = make_button(n[p.id], lambda id=p.id: self.choose_part(id)); b.setIcon(QIcon(self.thumbnail(p, i))); b.setIconSize(QSize(38, 38)); b.setCheckable(True); b.setChecked(bool(self.sel and self.sel[0] == p.id)); b.setStyleSheet('text-align:left'); b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed); g.addWidget(v, i, 0); g.addWidget(b, i, 1); g.setColumnStretch(1, 1)
        if self.sel: self.pan.addWidget(make_button(txt('Rename “{component}”', component=n[self.sel[0]]), lambda: self.relabel(self.sel[0])))
        self.pan.addWidget(label('Tools', 'q'))
        if not self.sel: self.pan.addWidget(label('First choose a part in the list above, or click it in the picture.', 's')); 
        g = QGridLayout(); self.pan.addLayout(g)
        for i, (o, (t, a)) in enumerate(tools.TOOLS.items()): b = make_button(t, lambda o=o: self.pick_tool(o), help_text=a); b.setCheckable(True); b.setChecked(o == self.tool); b.setEnabled(bool(self.sel)); b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed); b.setStyleSheet('padding:8px 4px'); g.addWidget(b, i // 2, i % 2)
        if self.tool and self.sel: self._settings()
        if self.p.pos:
            self.pan.addWidget(label('Corrections made', 'q')); self.pan.addWidget(label('<br>'.join(f'{i}. {tools.describe(o, n)}' + (txt(' (automatic)') if o.get('auto') else '') for i, o in enumerate(self.p.edits[:self.p.pos], 1)), 's'))
    def thumbnail(self, p, i):
        k = (self.p, p.id); self._thumb_cache = getattr(self, '_thumb_cache', {}); self._thumb_cache = {a: b for a, b in self._thumb_cache.items() if a[0] is self.p}
        if k not in self._thumb_cache: c = (p.Y.min(0) + p.Y.max(0)) / 2; h = max(np.ptp(p.Y[:, 1]), np.ptp(p.Y[:, 0])) * 1.1; self._thumb_cache[k] = QPixmap.fromImage(renderer.Studio.shared().image([renderer.RenderItem(p.Y, p.T, p.N, COLOURS[i % len(COLOURS)], double=p.double)], renderer.Camera(c, h, 25), 76, 76, (1, 1, 1)))
        return self._thumb_cache[k]
    def choose_part(self, id): X = self.X[id]; self.sel = (id, int(np.linalg.norm(X - np.median(X, 0) - [0, 0, .1], axis=1).argmin())); self.v2.point = None; self.tmp = None; self.draw(); self.mode(keep=True)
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
        if o == 'move_part': [slider(n, k, -60, 60, 0, 'mm', .5) for n, k in (('Left or right', 0), ('Down or up', 1), ('Back or front', 2))]; local_weight = True
        elif o == 'turn': [slider(n, k, -45, 45, 0, '°') for n, k in (('Tilt forward or back', 0), ('Turn around itself', 1), ('Tilt sideways', 2))]
        elif o == 'resize_part': slider('Size', 'v', -40, 40, 0, '%')
        elif o == 'widen': z = QComboBox(); z.addItem(txt('Whole part'), None); [z.addItem(txt(n), i) for i, (n, _) in enumerate(tools.AREAS)]; z.currentIndexChanged.connect(lambda *_: self.timer.start(100)); self.inputs['region'] = z; l.addLayout(row(label('Area', folded=False), z)); slider('Width', 'v', -30, 30, 0, '%'); local_weight = True
        elif o == 'lengthen': slider('Length', 'v', -40, 40, 0, '%')
        elif o == 'push_off': slider('Distance from the skin', 'v', .5, 8, 1.5, 'mm', .1); local_weight = True
        elif o == 'smooth_out': slider('Strength', 'v', 5, 200, 40, ''); local_weight = True
        elif o == 'hang': slider('Strength', 'v', 10, 100, 70, '%', 5)
        elif o == 'softness': slider('Softness (low: follows the body, high: hangs straight)', 'v', .2, 4, 1.6, '', .1)
        elif o == 'original_shape': slider('Size', 'v', 50, 160, 100, '%'); slider('Only treat items smaller than', 'dimension', 2, 60, 20, 'cm')
        elif o == 'on_top':
            z = QComboBox(); x = np.median(self.X[id], 0); [z.addItem(self.p.part_names[p.id], p.id) for p in sorted(self.p.T.part_list, key=lambda p: np.linalg.norm(self.X[p.id][::9] - self.X[id][self.sel[1]], axis=1).min()) if p.id != id]
            if not z.count(): l.addWidget(label('This outfit has only one part.')); return
            self.inputs['other'] = z; z.currentIndexChanged.connect(lambda *_: self.timer.start(100)); l.addWidget(label(txt('“{component}” goes in front of:', component=self.p.part_names[id]))); l.addWidget(z); slider('Gap between the two', 'v', .3, 8, 1, 'mm', .1); local_weight = True
        elif o == 'brush':
            q = QDoubleSpinBox(); q.setRange(.5, 15); q.setValue(4); q.setSuffix(' cm'); self.inputs['r'] = q; m = QCheckBox(txt('Do the same on the other side')); self.inputs['mirror'] = m; l.addLayout(row(label('Brush size', folded=False), q)); l.addWidget(m); l.addWidget(label('Press on the fabric in “Your outfit” and drag. Turn to the side view to pull forward or back.', 's')); return
        elif o == 'hide_skin': l.addWidget(label('Skin closely covered by this part is removed from the pack. If the fabric is see-through, you would see a hole.')); l.addWidget(make_button('Apply', lambda: self.do_edit(dict(tool='hide_skin', ids=[id])), True)); return
        if local_weight: k = QCheckBox(txt('Only around the clicked point')); k.setEnabled(self.v2.point is not None); k.toggled.connect(lambda *_: self.timer.start(100)); self.inputs['local_weight'] = k; r = QDoubleSpinBox(); r.setRange(2, 40); r.setValue(9); r.setSuffix(' cm'); r.valueChanged.connect(lambda *_: self.timer.start(350)); self.inputs['reach'] = r; l.addWidget(k); l.addLayout(row(label('Radius', folded=False), r))
        l.addLayout(row(make_button('Preview', self.preview), make_button('Apply', lambda: self.do_edit(self.edit()), True)))
    def _drawing(self, o):
        self._drawing_cache = getattr(self, '_drawing_cache', {})
        if o not in self._drawing_cache: self._drawing_cache[o] = illustrations.drawing(o)
        return self._drawing_cache[o]
    def edit(self):
        o = self.tool; c = self.inputs; g = dict(tool=o, ids=[self.sel[0]]); g['amount'] = [c[k].value() for k in range(3)] if o in ('move_part', 'turn') else c['v'].value()
        if o == 'original_shape': g['amount'] /= 100; g['dimension'] = c['dimension'].value() / 100
        if 'region' in c and c['region'].currentData() is not None: g['region'] = c['region'].currentData()
        if 'other' in c: g['other'] = c['other'].currentData()
        if 'local_weight' in c and c['local_weight'].isChecked(): g['centre'] = list(self.sel); g['reach'] = c['reach'].value() / 100
        return g
    def preview(self):
        if self.busy: self.timer.start(300); return
        if not self.tool or not self.sel: return
        g = self.edit(); T, f, X = self.p.T, self.shape_name(), self.X; o = self.tool
        def completed(Y):
            if self.tool == o: self.tmp = Y; self.draw(); self.l_info.setText(txt('Preview. Click Apply to keep this change.'))
        self.toolbar.setVisible(True); t = Job(lambda d: tools.apply_edit(T, f, X, g)); self.busy = True; self.jobs.append(t)
        t.completed.connect(lambda r: self._finished(t) or completed(r)); t.failed.connect(lambda m, d: self._finished(t) or self.show_error(m, d)); self._guard = getattr(self, '_guard', [])[-6:] + [t]; t.start()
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
        config.write_data(outputs=str(Path(f).parent)); p = self.p
        def completed(r): p.save_project(); self.go_to(self.p_outfit); b = QMessageBox(QMessageBox.Information, txt('Pack created'), txt('<b>{pack}</b> is ready.<br><br>1. Import it into Penumbra.<br>2. Choose the same chest shape as in FluxHD2.<br>3. Try the outfit while moving.<br><br>If you see a problem, go back to the home page and click “I saw a problem in game”.', pack=Path(r).name), parent=self); d = b.addButton(txt('Open the folder'), QMessageBox.ActionRole); b.addButton(txt('Close'), QMessageBox.AcceptRole); self.dialog = b; b.exec(); b.clickedButton() is d and QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(r).parent)))
        self.run_job(lambda d: p.export_pack(f), completed, 'Creating the pack')
    def report_problem(self):
        f, _ = QFileDialog.getSaveFileName(self, txt('Save the report'), str(Path.home() / txt('Lalaweave report.zip')), txt('Archive (*.zip)'))
        if f: self.save_report(f); self.l_info.setText(txt('Report saved. It contains pictures and measurements, not the mod files. You can send it yourself to whoever you like.'))
    def save_report(self, f):
        p = self.p; d = dict(program='Lalaweave ' + config.VERSION, outfit=p.pack.title, variants={k: p.pack.options[k][i]['title'] for k, i in p.choice.items()}, bodies={k: n for k, n, _ in p.T.recognised}, shape_list=p.shape_list, setting=p.setting, corrections=[tools.describe(o, p.part_names) for o in p.edits[:p.pos]], problem_list=[dict(sentence=x.sentence(p.part_names), measure=round(x.amount, 2), spot=[round(float(v), 3) for v in x.point]) for x in self.problem_list], chosen_spot=self.sel and [p.part_names[self.sel[0]], [round(float(v), 3) for v in self.X[self.sel[0]][self.sel[1]]]], part_list=[dict(title=p.part_names[q.id], points=len(q.Y)) for q in p.T.part_list])
        with ZipFile(f, 'w', ZIP_DEFLATED) as z:
            z.writestr('measures.json', json.dumps(d, ensure_ascii=False, indent=2))
            for n, src, k in (('original', True, 1.93), ('result', False, 1.)):
                for m, a in (('front', 0), ('back', 180), ('side', 90)): b = QBuffer(); b.open(QBuffer.WriteOnly); renderer.Studio.shared().image(self.render_items(self.X, src)[0], renderer.Camera((0, .4 * k, 0), .95 * k, a), 700, 1000).save(b, 'PNG'); z.writestr(f'{n}_{m}.png', bytes(b.data()))
    def about(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(txt('About') + ' · Lalaweave')
        dialog.setMinimumWidth(440)
        icon = QLabel()
        icon.setAlignment(Qt.AlignCenter)
        icon.setPixmap(self.windowIcon().pixmap(88, 88))
        name = label('Lalaweave', 't')
        version = label(txt('Version {number} · Beta {beta}', number=config.VERSION.split('-')[0],
                            beta=config.VERSION.rsplit('.',1)[-1]), 'eyebrow')
        description = label(help_text.about())
        description.setMaximumWidth(430)
        for item in (name,version,description):
            item.setAlignment(Qt.AlignCenter)
        dialog.setLayout(column(icon,name,version,description,
            make_button('Close',dialog.accept,True),margin=32,gap=15))
        self.dialog = dialog
        dialog.exec()

    def help_text(self):
        D = QDialog(self); D.setWindowTitle(txt('Help')); D.resize(820, 720); t = QTextBrowser(); t.setOpenLinks(False); t.setHtml(txt('<h2>Lalaweave</h2><p>Visibility filters and resets preview options. Diagnostics shows areas to check. Adjustments contains advanced tools. Uncheck Compare to enlarge the result.</p>')+help_text.guide())
        def url(u):
            k, v = u.toString().split(':', 1); D.accept()
            if self.pages.currentWidget() is not self.p_outfit: return self.show_error(txt('Open an outfit first to use this tool.'))
            if k == 'trouble': self.zones.setCurrentIndex(0); self.b_adv.setChecked(False); self.mode(); self.guide_fix(v)
            else: self.zones.setCurrentIndex(2); self.b_adv.setChecked(True); self.mode(); self.tool = v; self.mode(keep=True); self.sel or self.l_info.setText(txt('First choose a part, or click it in the picture.'))
        t.anchorClicked.connect(url); D.setLayout(column(t, row(None, make_button('Close', D.accept, True)), margin=14)); self.dialog = D; D.exec()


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
    QSurfaceFormat.setDefaultFormat(renderer.format_gl()); a = QApplication(sys.argv[:1]); a.setApplicationName('Lalaweave'); a.setApplicationVersion(config.VERSION); a.setDesktopFileName('local-lalaweave'); a.setWindowIcon(QIcon(str(Path(__file__).with_name('lalaweave.svg')))); language.choose(lang or language.system_language()); translate_qt(a); a.setStyle('Fusion'); a.styleHints().setColorScheme(Qt.ColorScheme.Dark); q = QPalette(QColor('#15161e'))
    for r, c in ((QPalette.Window, '#15161e'), (QPalette.WindowText, '#efeffa'), (QPalette.Base, '#222432'), (QPalette.Text, '#efeffa'), (QPalette.Button, '#222432'), (QPalette.ButtonText, '#efeffa'), (QPalette.ToolTipBase, '#222432'), (QPalette.ToolTipText, '#efeffa'), (QPalette.Highlight, '#7357ac')): q.setColor(r, QColor(c))
    a.setPalette(q); a.setStyleSheet(STYLE); return a


def main(file_path=None, lang=None):
    a = application(lang); a.main_window = f = MainWindow(); f.show()
    if file_path and Path(file_path).is_file() and bodies.ready():
        path = Path(file_path).resolve()
        if path.suffix == '.json' and path.parent == config.PROJECTS.resolve():
            f.open_project(path)
        else:
            f.load_mod(file_path)
    return a.exec()
