"""Page of the outfit: edits limited to the size shown, and the connected piece that a tool moves. Used together with window.py."""
import copy
from .widgets import *
from . import sizes
MOVED = 1., .16, .72       # colour of the piece that will move: none of the parts has it


class BySize:
    one_size = False       # the edits only apply to the size shown
    PIECE_TOOLS = 'layer_move',       # tools that act on the connected piece under the click

    def show_outfit(self, p, message=None): self.one_size = False; super().show_outfit(p, message)
    def _build_advanced(self):
        super()._build_advanced()
        if not self.sel or len(self.p.shape_list) < 2: return
        if self.tool in own.TOOLS: self.head.addWidget(label('This tool applies to every size.', 's')); return
        only = self.p.scope(self.sel[0], self.shape_name())
        if not only: self.head.addWidget(label('Part shared by every size: an edit shows on all of them.', 's')); return
        c = self.size_box = QCheckBox(txt('Only {sizes}', sizes=sizes.names(only)).replace('&', '&&')); c.setChecked(self.one_size); c.setToolTip(txt('Ticked, the next edits leave the other sizes as they are. Unticked, they apply to every size.')); c.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed); c.toggled.connect(self._limit); self.head.addWidget(c)
    def _limit(self, on): self.one_size = on
    def limited(self, op):
        """The same edit, for the size shown alone if the user asked for it."""
        if not self.one_size or not self.sel or 'only' in op or op['tool'] in own.TOOLS or op['ids'][0] != self.sel[0]: return op
        only = self.p.scope(self.sel[0], self.shape_name()); return dict(op, only=only) if only else op
    def edit(self): return self.limited(super().edit())
    def do_edit(self, *ops): super().do_edit(*map(self.limited, ops))

    def piece_card(self, l):
        """What the click has found, in the settings. False: nothing clicked yet."""
        if self.v2.point is None: l.addWidget(label('Click the piece to move in “Your outfit”.', 's')); return False
        l.addWidget(label('In pink: what will move.', 's') if not tools.connected(self.p.T.component(self.sel[0]), self.sel[1]).all() else label('Everything is sewn together here: the whole part moves.', 's')); return True

    def render_items(self, X, source=False, selected=None): return self.mark_piece(*super().render_items(X, source, selected), source)
    def mark_piece(self, r, parts, source):
        """In the view of the result, the connected piece under the click gets its own colour."""
        if source or self.tool not in self.PIECE_TOOLS or not self.sel or self.v2.point is None: return r, parts
        mine = tools.connected(self.p.T.component(self.sel[0]), self.sel[1])
        for o in [o for o, i in zip(r, parts) if i == self.sel[0]]:
            on = mine[o.T[:, 0]]
            if on.any(): q = copy.copy(o); q.T, q.colour, q.UV, q.texture = o.T[on], MOVED, None, None; o.T = o.T[~on]; r.insert(-1, q); parts.insert(-1, self.sel[0])       # the skin stays the last one
        return r, parts
