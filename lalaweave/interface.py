"""Lalaweave window: what is particular to this program. The rest is in window.py and from_mod.py."""
from .window import *
from .from_mod import *
from .bodies import SHAPES
from .pack import archive_entries


class MainWindow(FromMod, Window):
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
        shapes = page(column(label(txt('02    /    BODY SHAPES'),'eyebrow'),
            label('FluxHD2','q'), *self.c_shapes.values(),
            label(txt('Select the variants to include in your PMP.'), 's'),None,
            make_button('Convert',self.convert_all,True),margin=22,gap=12))
        shapes.setObjectName('card')
        shapes.setFixedWidth(280)
        self.convert_action = shapes.layout().itemAt(shapes.layout().count()-1).widget()
        for check in self.c_shapes.values():
            check.toggled.connect(self.check_shapes)
        return shapes

    def check_shapes(self):
        enabled = any(check.isChecked() for check in self.c_shapes.values())
        self.convert_action.setEnabled(enabled)

    def goal(self): return [f for f in SHAPES if self.c_shapes[f].isChecked()] or ['Middy']
    def _build_sizes(self): self.c_shape = QComboBox(); self.l_shape = label('Shape shown', folded=False); return [(self.l_shape, self.c_shape)]
    def size_names(self, p): return [p.shape_list]
    def shape_name(self): return self.c_shape.currentText() or self.p.shape_list[0]
    def body_name(self): return 'FluxHD2'


def main(file_path=None, lang=None): return run(MainWindow, file_path, lang)
