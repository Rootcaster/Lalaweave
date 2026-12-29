"""Lalaweave window: what is particular to this program. The rest is in window.py and from_mod.py."""
from .window import *
from .from_mod import *
from .by_size import *
from .bodies import SHAPES
from .pack import archive_entries, Pack
from .project import Shapes
from . import men, worn

FOR = {men.WOMAN: 'Women', men.MAN: 'Men'}; WOMEN, MEN, OTOPOP = 'women', 'men', 'Otopop'       # whose clothes these are, and the bodies to convert to


class MainWindow(BySize, FromMod, Window):
    def load_mod(self, f, member=None):
        if self.busy or not f:
            return
        path = Path(f)
        config.remember(last_folder=str(path.parent))
        if path.is_file() and path.suffix.lower() == '.zip' and member is None:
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

    def _build_goal(self):
        self.c_shapes = {f: QCheckBox(f) for f in menu_order(SHAPES)}; [c.setChecked(True) for c in self.c_shapes.values()]
        self.destination = QComboBox()
        for name, key in ((txt('FluxHD2, female Lalafell'), WOMEN), (txt('FluxHD2, male Lalafell'), MEN), ('Otopop', OTOPOP)): self.destination.addItem(name, key)
        self.hint = label(txt('Select the variants to include in your PMP.'), 's')
        shapes = page(column(label(txt('02    /    BODY SHAPES'),'eyebrow'),
            self.destination, *self.c_shapes.values(),
            self.hint, None,
            make_button('Convert',self.convert_all,True),margin=22,gap=12))
        shapes.setObjectName('card')
        shapes.setFixedWidth(280)
        self.convert_action = shapes.layout().itemAt(shapes.layout().count()-1).widget()
        for check in self.c_shapes.values():
            check.toggled.connect(self.check_shapes)
        self.destination.currentIndexChanged.connect(self.check_shapes)
        return shapes

    def fill_goal(self):
        self.destination.setCurrentIndex(self.destination.findData(MEN if self.made_for() == men.MAN else WOMEN))
        self.destination.setEnabled(not getattr(self.pack, 'is_oto', False))
        self.check_shapes()

    def check_shapes(self):
        to = self.destination.currentData(); single = to != WOMEN
        for check in self.c_shapes.values():
            check.setVisible(not single)
        self.hint.setText(txt('Otopop source → FluxHD2') if getattr(getattr(self, 'pack', None), 'is_oto', False)
                          else txt('Uses the default Otopop shape.') if to == OTOPOP
                          else txt('FluxHD2 has a single chest for men.') if to == MEN
                          else txt('Select the variants to include in your PMP.'))
        enabled = single or any(check.isChecked() for check in self.c_shapes.values())
        self.convert_action.setEnabled(enabled)

    def goal(self):
        to = self.destination.currentData()
        return Shapes(['Otopop'] if to == OTOPOP else [men.SHAPE] if to == MEN else [f for f in SHAPES if self.c_shapes[f].isChecked()] or ['Middy'], self.made_for())
    def made_for(self, pack=None): return getattr(pack or getattr(self, 'pack', None), 'race', men.WOMAN)       # women or men
    def show_bases(self):
        p = self.pack
        if len(getattr(p, 'races', ())) < 2: return
        c = QComboBox(); [c.addItem(txt(FOR[r]), r) for r in p.races]; c.setCurrentIndex(p.races.index(p.race)); c.setMinimumWidth(360); l = label('Clothes for', folded=False); l.setMinimumWidth(130); self.g_choices.insertLayout(0, row(l, c, None)); self.c_race = c
        c.activated.connect(lambda i: p.races[i] != self.pack.race and self.run_job(lambda d: self._for_race(p, p.races[i]), self.show_choices, 'Reading the mod', lambda m, d: (c.setCurrentIndex(p.races.index(p.race)), self.show_error(m, d))))
    def _for_race(self, p, race): q = Pack(p.pack_path, p.internal, race=race); [q.garments(k) for k in q.options]; return q
    def _build_sizes(self): self.c_shape = QComboBox(); self.l_shape = label('Shape shown', folded=False); return [(self.l_shape, self.c_shape)]
    def size_names(self, p): return [p.shape_list]
    def shape_name(self): return self.c_shape.currentText() or self.p.shape_list[0]
    def body_name(self): return 'Otopop' if 'Otopop' in self.p.shape_list else 'FluxHD2'

    def show_outfit(self, p, message=None):
        self.skins_shown = {}
        self.v1.k = 1. if p.pack.is_oto else own.VIEW_MEN if self.made_for(p.pack) == men.MAN else own.VIEW[2]
        self.one_size = False
        return Window.show_outfit(self, p, message)

    def _skin_line(self):
        self.l_skin = label('The skin is being adjusted…', 's', False); self.l_skin.hide(); self.skin_wait = QTimer(self); self.skin_wait.setSingleShot(True); self.skin_wait.setInterval(600); self.skin_wait.timeout.connect(self.follow_skin); self.skins_shown = {}
        return [self.l_skin]
    def _skin(self):
        r = self.skins_shown.get(self.shape_name())
        if r: return r[1]
        c = self.p.T.target(self.shape_name())[0]; return c['P'], c['T']
    def follow_skin(self):
        if not self.p or self.closing or self.pages.currentWidget() is not self.p_outfit or not self.computed or self.computed[0] is not self.p: self.l_skin.hide(); return
        f, X = self.shape_name(), self.X; r = self.skins_shown.get(f)
        if self.busy or self.skin_job or self.move_job or self.awaiting or self.stroke or self.computed[1] != f or self.skin_rests(): self.skin_wait.start(); return
        exact = bool(r) and r[0] is X
        if exact and (self.moving is None or self.exact or self.rough): self.l_skin.hide(); self.move_wait.start(); return
        p, s = self.p, self.p.frozen(); self.l_skin.show(); t = self.skin_job = Job(lambda d: geo.interruptible(d.tick, lambda: worn.worn_skin(s, f, X, False) if exact else project.skin_view(s, f, X)), True)
        def ended(skin=None):
            self.skin_job = None
            if self.closing: self.jobs or self.close(); return
            if skin is not None and exact: self.put_exact_skin(p, f, X, skin)
            elif skin and p is self.p: self.skins_shown[f] = X, skin; self.draw()
            self.follow_skin()
        def failed(m, d):
            if exact: self.exact = True
            elif p is self.p: self.skins_shown[f] = X, self._skin()
            ended(); self.show_error(m, d)
        t.completed.connect(ended); t.stopped.connect(ended); t.failed.connect(failed); self._guard = getattr(self, '_guard', [])[-6:] + [t]; t.start()
    def stop_skin(self):
        if self.skin_job: self.skin_job.cancelled = True; self.skin_wait.start()
        return self.skin_job or super().stop_skin()

    PIECE_TOOLS = 'layer_move', 'layer_fit'

    def _build_advanced(self):
        super()._build_advanced()
        if not self.sel or self.tool or not self.p.pack.is_oto or self.p.T.component(self.sel[0]).place != 'top':
            return
        title, grid = label('Layers', 'eyebrow'), QGridLayout()
        button = make_button('Restore overlapping layers', lambda: self.pick_tool('layer_fit'))
        button.setObjectName('catalogTool')
        button.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.pan.insertWidget(0, title)
        self.pan.insertLayout(1, grid)
        self.catalog.insert(0, (title, grid, [button]))
        self.filter_tools(self.search.text())

    def _settings(self):
        if self.tool != 'layer_fit':
            return super()._settings()
        self.pan.addWidget(label('Restore overlapping layers', 'q'))
        self.pan.addWidget(label('Click the outer panel. Restore the original spacing across the front of the top.', 's'))
        if self.v2.point is None or self.p.T.component(self.sel[0]).place != 'top':
            return
        box = QDoubleSpinBox()
        box.setRange(0, 30)
        box.setSingleStep(.5)
        box.setDecimals(1)
        box.setSuffix(' mm')
        box.setValue(15)
        for op in reversed(self.p.edits[:self.p.pos]):
            if op.get('only') != self.limited(dict(tool='layer_fit', ids=[self.sel[0]])).get('only'):
                continue
            if op.get('tool') == 'layer_fit' and op.get('ids') == [self.sel[0]] and op.get('vertex') == int(self.sel[1]):
                box.setValue(op['clearance'])
                self.pan.addWidget(label('Apply adds a new correction.', 's'))
                break
        self.pan.addLayout(row(label('Clearance'), box))
        key, vertex = self.sel
        def operation():
            return self.limited(dict(tool='layer_fit', ids=[key], vertex=int(vertex), clearance=box.value()))
        def preview_layer():
            if self.busy:
                return
            p, op, shape, points = self.p, operation(), self.shape_name(), self.X
            def done(result):
                if p is self.p and self.tool == 'layer_fit':
                    self.tmp = result
                    self.draw()
            self.run_job(lambda job: p.replay(shape, points, op), done)
        self.tool_actions.addLayout(row(make_button('Preview', preview_layer),
                                        make_button('Apply', lambda: self.do_edit(operation()), True)))

    def skeletons(self):
        return (own.BONES[1], own.BONES[1]) if self.p.pack.is_oto else (f'c{self.made_for(self.p.pack)}', own.BONES[1])


def main(file_path=None, lang=None): return run(MainWindow, file_path, lang)
