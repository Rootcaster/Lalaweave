"""Otopop references from the local Penumbra installation."""
import json
import re
from functools import lru_cache
from pathlib import Path
from . import config
from .language import txt

SKIN = r'b0001_g\.mtrl$'


@lru_cache(maxsize=4)
def references(meta, stamp):
    root = meta.parent.resolve()
    data = json.loads(meta.read_text(encoding='utf-8-sig'))
    entries = [data.get('DefaultData') or {}]
    for group in data.get('Groups', []):
        options = group.get('Options', [])
        idx = group.get('DefaultSettings') or 0
        if group.get('Type') == 'Multi':
            entries.extend(o for i, o in enumerate(options) if idx & (1 << i))
        elif 0 <= idx < len(options):
            entries.append(options[idx])
    found = {}
    for entry in entries:
        for key, value in (entry.get('Files') or {}).items():
            match = re.search(r'/c(1201|1101)e0000_(top|glv|dwn|sho)\.mdl$', key.lower())
            if not match:
                continue
            race, slot = match.groups()
            if race == '1101' and slot != 'sho':
                continue
            path = (root / value.replace(chr(92), '/')).resolve()
            if path.is_relative_to(root) and path.is_file():
                found[slot] = path
    return found


def part(slot, mods=None):
    if mods is None:
        mods = config.guess_folders()[0]
    if mods:
        for meta in sorted(Path(mods).glob('*[Oo]topop*/meta.json')):
            try:
                files = references(meta, meta.stat().st_mtime_ns)
            except (OSError, ValueError):
                continue
            if len(files) == 4:
                return files[slot]
    raise ValueError(txt('Install Otopop in Penumbra first.'))
