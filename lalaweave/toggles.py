"""Optional pieces that the mod can switch on and off (chest panel, collar, cape…), for the preview. The created pack keeps them all: the player chooses in Penumbra."""
import re
import numpy as np
from .pack import SLOTS, carriers

PREFIX = dict(top='tv', dwn='dv', glv='gv', sho='sv', ear='ev', nek='nv', wrs='wv', ril='rv', rir='rv')


class Toggle:
    """One option: its group, its name, whether the mod switches it on by default, and what it does: masks {place: bits}, attributes {(place, name): bool}."""
    def __init__(self, group, title, on): self.group, self.title, self.on = group, title, on; self.masks = {}; self.attributes = {}


def _mask(entry): return int((entry.get('AttributeMask') or 0) if isinstance(entry, dict) else entry or 0) & 1023


def read(pack, choice):
    """The switches of this pack that act on the chosen parts, and the starting mask of each part ({place: bits})."""
    eq = {pl: int(pack.options[pl][i]['eq'][1:]) for pl, i in choice.items()}; r = []; start = {}
    place = lambda d, number, slot: next((pl for pl in eq if d.get(slot) == SLOTS[pl] and int(d.get(number) or 0) in (0, eq[pl])), None)
    for o in [pack.problem] + [o for g in pack.groups if g.get('Type') == 'Single' for o in carriers(g)]:       # mask set by the mod itself
        for m in o.get('Manipulations') or []:
            d = m.get('Manipulation') or {}; pl = place(d, 'PrimaryId', 'EquipSlot')
            if m.get('Type') == 'Imc' and pl: start.setdefault(pl, _mask(d.get('Entry')))
    # Required Single groups can hide pieces until a Multi option enables them.
    defaults = [pack.problem]
    for group in sorted(pack.groups, key=lambda g: g.get('Priority') or 0):
        if group.get('Type') == 'Single':
            options = carriers(group)
            index = int(group.get('DefaultSettings') or 0)
            if 0 <= index < len(options):
                defaults.append(options[index])
    for option in defaults:
        for m in option.get('Manipulations') or []:
            d = m.get('Manipulation') or {}
            if m.get('Type') == 'Atr' and d.get('Attribute') and (pl := place(d, 'Id', 'Slot')):
                start.setdefault(('Atr', pl), {})[d['Attribute']] = bool(d.get('Entry'))
    for g in pack.groups:
        default = int(g.get('DefaultSettings') or 0); name = g.get('Name') or ''
        if g.get('Type') == 'Imc':
            pl = place(g.get('Identifier') or {}, 'PrimaryId', 'EquipSlot')
            if not pl: continue
            start[pl] = _mask(g.get('DefaultEntry'))
            for i, o in enumerate(g.get('Options') or []):
                if o.get('IsDisableSubMod') or not o.get('AttributeMask'): continue
                t = Toggle(name, o.get('Name') or '', bool(default >> i & 1)); t.masks[pl] = int(o['AttributeMask']) & 1023; r.append(t)
        elif g.get('Type') == 'Multi':
            for i, o in enumerate(g.get('Options') or []):
                t = Toggle(name, o.get('Name') or '', bool(default >> i & 1))
                for m in o.get('Manipulations') or []:
                    d = m.get('Manipulation') or {}
                    if m.get('Type') == 'Atr' and d.get('Attribute') and (pl := place(d, 'Id', 'Slot')): t.attributes[pl, d['Attribute']] = bool(d.get('Entry'))
                if t.attributes: r.append(t)
    return r, start


def visible(part, switches, start):
    """One boolean per triangle of the part: what the game shows with these switches. As in Penumbra, each active option flips its bits of the mask."""
    r = np.ones(len(part.T), bool); mask = start.get(part.place); forced = start.get(('Atr', part.place), {}).copy()
    for t in switches:
        if t.on:
            if mask is not None: mask ^= t.masks.get(part.place, 0)
            forced.update({a: v for (pl, a), v in t.attributes.items() if pl == part.place})
    i = 0
    for m in part.ms:
        for a, c, names in m.subs:
            for n in names:
                k = re.fullmatch(f'atr_{PREFIX[part.place]}_([a-j])', n); on = forced.get(n, True if mask is None or not k else bool(mask >> ord(k[1]) - 97 & 1))
                if not on: r[i + a:i + a + c] = False
        i += len(m.tris)
    return r
