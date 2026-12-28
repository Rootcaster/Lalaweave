"""Edits limited to some sizes, and what it changes in the saved outfits.

An edit may hold only={'chest': [names], 'legs': [names]}: the sizes that use the model it was made on. It is replayed on them alone. Without it, an edit is for every size, as in the outfits saved before.
The project tells which sizes a part has models for: project.scope(part, size), {} when there is a single one."""
import json, shutil
from pathlib import Path
from . import tools
from .language import txt
FORMAT = 2       # of the saved outfits. 1: before the limited edits and the tools below
NEW_TOOLS = 'layer_move', 'layer_fit'


def fits(only, shape_name):
    """Is this size among them? A size is a chest, with legs in the programs that have several."""
    return all(getattr(shape_name, k, shape_name if k == 'chest' else None) in names for k, names in only.items())
def reaches(s, op, id, shape_name):
    """Does an edit count for this part (or this place), on this size? One made for a single chest leaves alone what every chest shares."""
    only = op.get('only'); return not only or fits(only, shape_name) and set(only) <= set(s.scope(id, shape_name))
def apply(s, shape_name, X, op, change=None):
    """Positions after an edit. change: what replaces tools.apply_edit in a program that has more tools."""
    only = op.get('only')
    if only and not fits(only, shape_name): return X
    Y = (change or tools.apply_edit)(s.T, shape_name, X, op); return {i: y if reaches(s, op, i, shape_name) else X[i] for i, y in Y.items()} if only else Y
def hiding(s, place, shape_name):
    """Parts chosen with “Hide the skin below”, for the model of this place and size."""
    return {i for o in s.edits[:s.pos] if o['tool'] == 'hide_skin' and reaches(s, o, place, shape_name) for i in o['ids']}
def names(only): return ' / '.join(', '.join(l) for l in only.values())


def format_of(edits): return FORMAT if any('only' in o or o['tool'] in NEW_TOOLS for o in edits) else 1
def check_format(d):
    if d.get('format', 1) > FORMAT: raise ValueError(txt('This outfit was saved by a newer version of the program. Update it, then open the outfit again.'))
def keep_former(file_path, edits):
    """Before the first edit that the former versions do not know, a copy of the saved outfit goes to the folder “before”: they can still open that one."""
    f = Path(file_path)
    if format_of(edits) == 1: return
    try:
        if json.loads(f.read_text(encoding='utf-8')).get('format', 1) > 1: return
        d = f.parent / 'before'; d.mkdir(exist_ok=True); t = d / f.name; n = 2
        while t.exists(): t = d / f'{f.stem} {n}.json'; n += 1
        shutil.copy2(f, t)
    except (OSError, ValueError, AttributeError): pass       # nothing saved yet, or no room: the outfit itself comes first
