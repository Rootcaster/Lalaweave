"""Lalaweave window: what is particular to this program. The rest is in window.py and from_mod.py."""
from .window import *
from .from_mod import *
from .by_size import *
from .bodies import SHAPES
from .pack import archive_entries


class MainWindow(BySize, FromMod, Window):
    def list_files(self):
        super().list_files()
        # Keep TexTools support local to Lalaweave, including the library sort.
        root = Path(self.folder.text())
        try:
            extra = [f for f in root.iterdir() if f.suffix.lower() == '.ttmp2' and f.is_file()]
        except OSError:
            return
        if not extra:
            return
        items = [self.files.takeItem(0) for _ in range(self.files.count())]
        for f in extra:
            item = QListWidgetItem(f.stem)
            item.setData(Qt.UserRole, str(f))
            item.setToolTip(f.name)
            items.append(item)

        def key(item):
            if self.order.currentIndex() == 1:
                return item.text().casefold()
            try:
                stat = Path(item.data(Qt.UserRole)).stat()
            except OSError:
                return 0
            return -stat.st_size if self.order.currentIndex() == 2 else -stat.st_mtime

        for item in sorted(items, key=key):
            self.files.addItem(item)
        self.filter_files(self.filter.text())

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            f = url.toLocalFile()
            if f.lower().endswith('.ttmp2'):
                event.acceptProposedAction()
                QTimer.singleShot(0, lambda: self.load_mod(f))
                return
        super().dropEvent(event)

    def choose_mod(self):
        f, _ = QFileDialog.getOpenFileName(self, txt('Choose a mod'),
            config.read_data().get('last_folder', str(Path.home())),
            'Penumbra / TexTools (*.pmp *.zip *.ttmp2 *.PMP *.ZIP *.TTMP2)')
        if f:
            self.load_mod(f)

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

    def _build_goal(self):
        self.c_shapes = {f: QCheckBox(f) for f in menu_order(SHAPES)}; [c.setChecked(True) for c in self.c_shapes.values()]
        self.destination = QComboBox()
        self.destination.addItems(['FluxHD2', 'Otopop'])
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
        self.destination.setCurrentIndex(0)
        self.destination.setEnabled(not getattr(self.pack, 'is_oto', False))
        self.check_shapes()

    def check_shapes(self):
        oto = self.destination.currentText() == 'Otopop'
        for check in self.c_shapes.values():
            check.setVisible(not oto)
        self.hint.setText(txt('Otopop source → FluxHD2') if getattr(getattr(self, 'pack', None), 'is_oto', False)
                          else txt('Uses the default Otopop shape.') if oto
                          else txt('Select the variants to include in your PMP.'))
        enabled = oto or any(check.isChecked() for check in self.c_shapes.values())
        self.convert_action.setEnabled(enabled)

    def goal(self):
        if self.destination.currentText() == 'Otopop':
            return ['Otopop']
        return [f for f in SHAPES if self.c_shapes[f].isChecked()] or ['Middy']
    def _build_sizes(self): self.c_shape = QComboBox(); self.l_shape = label('Shape shown', folded=False); return [(self.l_shape, self.c_shape)]
    def size_names(self, p): return [p.shape_list]
    def shape_name(self): return self.c_shape.currentText() or self.p.shape_list[0]
    def body_name(self): return 'Otopop' if 'Otopop' in self.p.shape_list else 'FluxHD2'

    def show_outfit(self, p, message=None):
        self.v1.k = 1. if p.pack.is_oto else own.VIEW[2]
        self.one_size = False
        return Window.show_outfit(self, p, message)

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
                self.tmp = result
                self.draw()
            self.run_job(lambda job: p.replay(shape, points, op), done)
        self.tool_actions.addLayout(row(make_button('Preview', preview_layer),
                                        make_button('Apply', lambda: self.do_edit(operation()), True)))

    def skeletons(self):
        return (own.BONES[1], own.BONES[1]) if self.p.pack.is_oto else own.BONES


def main(file_path=None, lang=None): return run(MainWindow, file_path, lang)
