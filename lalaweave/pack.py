"""Read a Penumbra pack (.pmp v3 or v4, or a .zip containing one) and write the converted pack."""
import copy, hashlib, io, json, os, re, shutil, tempfile, uuid
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import numpy as np
from . import bodies, mdl, men, ttmp
from .bodies import JEWELS, PLACES, menu_order
from .language import txt
from .ttmp import pack_members as pmp_members, packs_inside
archive_entries = packs_inside
NAMES = dict(top='Top', dwn='Legs', glv='Gloves', sho='Shoes', ear='Earrings', nek='Necklace', wrs='Bracelets', ril='Left ring', rir='Right ring'); SLOTS = dict(top='Body', glv='Hands', dwn='Legs', sho='Feet', ear='Ears', nek='Neck', wrs='Wrists', ril='LFinger', rir='RFinger'); BITS = dict(top=8, glv=32, dwn=128, sho=512, ear=2, nek=8, wrs=32, rir=128, ril=512)
KEY = re.compile(r'^chara/(?:equipment|accessory)/([ea]\d{4})/model/c0201\1_(top|glv|dwn|sho|ear|nek|wrs|ril|rir)\.mdl$', re.I); MATERIAL = re.compile(rb'(mt_c\d{4}[ea]\d{4}_[\w-]+\.mtrl)\0', re.I); norm = lambda n: n.replace('\\', '/').lower()


MAN_KEY = re.compile(KEY.pattern.replace('c0201', 'c0101'), re.I)
LALA_KEY = re.compile(KEY.pattern.replace('c0201', 'c(?:1101|1201)'), re.I)
LALA_SKIN = re.compile(rb'mt_c1[12]01b0001_(\w+)\.mtrl')       # g: Otopop, a: the body of the game


def own_id(option, name):
    """An option copied once per size: each copy needs its own identifier, or Penumbra refuses the whole mod. Always the same one for the same size, so that a new export keeps the choices made in Penumbra."""
    if option.get('Id'): option['Id'] = str(uuid.uuid5(uuid.NAMESPACE_OID, f"{option['Id']}/{name}"))
    return option


def carriers(g):
    """Objects of the group that carry files: options, or containers of a combining group."""
    return g.get('Containers') if g.get('Type') == 'Combining' and g.get('Containers') else g.get('Options') or []


def _words(o): return re.sub(r'non[- ]?buff', '', f"{o['group'].get('Name') or ''} {o['title']}".lower().replace("néolithe", "neolithe"))
def _style(o):
    """What is left of the name of a variant without the body and the size: two variants of one garment give the same text."""
    return re.sub(r'[\W_]+', '', re.sub(r'\b(tre|yab|rue|bibo|neolithe)\b|\b(x-?)?(small|medium|large)\b|\b(xs|s|m|l|xl)\b|\byiggles?\b', ' ', _words(o)))
def top_rank(o, families=()):
    """How promising a top is (lowest first), from full conversions of nine mods. families: installed bodies, if known."""
    n = _words(o); f = next((f for f in ('tre', 'yab', 'rue', 'bibo', 'neolithe') if re.search(rf'\b{f}\b', n)), ''); s = next((k for k, m in (('x', r'\b(x-?large|x-?small|xl|xs)\b'), ('m', r'\b(medium|m)\b'), ('s', r'\b(small|s)\b'), ('l', r'\b(large|l)\b')) if re.search(m, n)), '')
    r = {('tre', 's'): 0, ('yab', 'm'): 1, ('rue', 'm'): 2, ('tre', 'm'): 3}.get((f, s), dict(m=4, s=5, l=6).get(s, 7))
    return r + 20 * bool(re.search(r'buff|bimbo|lava|uranus|omoi', n)) + 10 * bool(families and f and f not in families) + .5 * ('yiggle' in n)



def _footprint(model, n=48):
    """Areas of the textures used by the fabric of a model, per material. They do not depend on the body the garment is made for."""
    k = 4; B = np.array([(i, j, k - i - j) for i in range(k + 1) for j in range(k + 1 - i)]) / k; r = {}
    for m in mdl.read(model)[0]:
        if m.vc and len(m.tris) and 'b0001_' not in m.mat.lower() and m.el(4): c = (np.einsum('sk,nkc->nsc', B, m.UV[m.tris]) % 1 * n).astype(int) % n; r.setdefault(m.mat, np.zeros((n, n), bool))[c[..., 1], c[..., 0]] = True
    return r
def _extra(a, b):
    """Share of footprint a that is missing from b, give or take one cell."""
    lost = 0
    for k, g in a.items():
        w = b.get(k)
        if w is not None: w = np.any([np.roll(w, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)], 0)
        lost += g.sum() if w is None else (g & ~w).sum()
    return lost / max(sum(g.sum() for g in a.values()), 1)


class Pack:
    race = men.WOMAN; races = ()       # whose clothes are read, and whose clothes the mod holds
    def __init__(self, pack_path, member=None, title=None, race=None):
        """race: whose clothes to convert when the mod holds some for women ('0201') and for men ('0101'). member: exact name of the pack to read inside a .zip that contains several. title: only for a pack already in memory."""
        f = pack_path if title else Path(pack_path); self.pack_path = Path(title) if title else f; self.inside = []; self.internal = None; self.borrowed = {}; self._garments = {}
        z = ttmp.open_archive(f)
        if 'meta.json' not in {norm(n) for n in z.namelist()}:
            pm = pmp_members(z)
            if not pm: raise ValueError(txt('This file is not a Penumbra pack (.pmp).'))
            if member is not None and member not in pm: raise ValueError(txt('This file no longer contains “{name}”.', name=member))
            self.inside = pm
            preference = ('rue', 'yab', 'tre', 'bibo', 'neolithe')
            if member is None and bodies.installed() == {'neolithe'}:
                preference = ('neolithe',) + preference[:-1]
            def priority(name):
                stem = Path(name).name.casefold().replace('é', 'e')
                return next((i for i, family in enumerate(preference)
                             if family in stem and 'lava' not in stem), len(preference))
            n = min(pm, key=priority) if member is None else member
            self.internal = n
            with z: z = ttmp.open_member(z, n)
        self.z = z; self.part_names = {norm(n): n for n in z.namelist()}; js = lambda n: json.loads(z.read(self.part_names[n]).decode('utf-8-sig')); self.meta = js('meta.json')
        if self.meta.get('FileVersion') == 4: self.problem = self.meta.get('DefaultData') or {}; self.groups = self.meta.get('Groups') or []
        else: self.problem = js('default_mod.json') if 'default_mod.json' in self.part_names else {}; self.groups = [js(n) for n in sorted(self.part_names) if re.fullmatch(r'group_[^/]+\.json', n)]
        self.title = self.meta.get('Name') or self.pack_path.stem; self.options = {}; self.notice = []; for_men = {}
        for g in [dict(Name='', Options=[self.problem])] + self.groups:
            for i, o in enumerate(carriers(g)):
                for k, v in (o.get('Files') or {}).items():
                    m = KEY.match(norm(k)) or LALA_KEY.match(norm(k)); found = self.options
                    if not m: m = MAN_KEY.match(norm(k)); found = for_men
                    if m and norm(v) in self.part_names:
                        title = o.get('Name') or (g['Name'] and f"{g['Name']} {i + 1}") or txt('Single model'); found.setdefault(m[2].lower(), []).append(dict(title=title, group=g, option=o, entry_path=norm(k), file_path=self.part_names[norm(v)], eq=m[1].lower()))
        # Penumbra may map the same garment to both Lalafell races.
        def race_of(o):
            return o['entry_path'].split('/model/c')[1][:4]
        lala = [o for opts in self.options.values() for o in opts if race_of(o) != '0201']
        self.is_oto = bool(lala) and ('otopop' in self.title.lower() or any(
            b'b0001_g.mtrl' in self.raw_model(o) for o in lala))
        women = any(race_of(o) == men.WOMAN for l in self.options.values() for o in l) and not self.is_oto; self.races = [r for r, k in ((men.WOMAN, women), (men.MAN, for_men)) if k]
        self.race = race if race in self.races else men.MAN if not self.is_oto and for_men and (not women or self._made_for_men()) else men.WOMAN
        if self.race == men.MAN: self.is_oto = False; lala = []; self.options = for_men
        if lala and not self.is_oto and self.pack_path.suffix.lower() == '.ttmp2' and not any(
                b'b0001_bibo.mtrl' in self.raw_model(o) for opts in self.options.values()
                for o in opts if race_of(o) == '0201'):
            raise ValueError(txt('No compatible Hyur or Otopop outfit found.'))
        selected = {}
        for slot, opts in self.options.items():
            for o in opts:
                if self.is_oto != (race_of(o) != self.race):
                    continue
                if race_of(o) == '1101' and any(race_of(q) == '1201' and q['option'] is o['option']
                                            and q['eq'] == o['eq'] for q in opts):
                    continue
                selected.setdefault(slot, []).append(o)
        if self.is_oto:       # the same garment for the body of the game or for another Lalafell body would be fitted as if it were made for Otopop
            skins = {}
            for l in selected.values():
                for o in l: skins.setdefault(id(o['option']), set()).update(LALA_SKIN.findall(self.raw_model(o)))
            selected = {slot: [o for o in l if not skins[id(o['option'])] or b'g' in skins[id(o['option'])]] or l for slot, l in selected.items()}
        self.options = selected
        if 'ear' in self.options and any(self._on_the_head(o) for o in self.options['ear']): del self.options['ear']; self.notice.append(txt('The earrings in this pack are not converted.'))       # the bodies have no head to follow
        if not self.options: raise ValueError(txt('No compatible Hyur or Otopop outfit found.'))

        self._complete()

    def _made_for_men(self):
        """Do the names speak of a body for men only? Some of these mods also bring a single part for women."""
        n = [self.title, self.pack_path.name, self.internal or '']; return any(map(men.family_of, n)) and not re.search(r'\b(rue|yab|tre|bibo|neolithe)\b', re.sub(r'[_+]', ' ', ' '.join(n).lower().replace('é', 'e')))

    def _complete(self):
        """Some packs only contain 3D models and rely on the textures of another pack. Without its materials a garment is invisible in game:
        take them from a pack of the same .zip, otherwise tell the user."""
        wanted = {m.decode().lower() for l in self.options.values() for n in {o['file_path'] for o in l} for m in MATERIAL.findall(self.read(n))}; own = {n.split('/')[-1] for n in self.provided_paths('.mtrl')}
        if own: wanted = {m for m in wanted if not re.search(r'_[a-z]\.mtrl$', m)}       # one-letter names exist in the game
        wanted -= own; best = None; self.helper = None
        if not wanted: return
        for n in [n for n in self.inside if n != self.internal]:
            try:
                with ZipFile(self.pack_path) as z: p = Pack(io.BytesIO(z.read(n)), title=Path(n).stem)
            except Exception: continue
            k = (len(wanted & {x.split('/')[-1] for x in p.provided_paths('.mtrl')}), -len(p.title))
            if k[0] and (best is None or k > best[0]): best = k, p
        if best:
            p = best[1]; self.helper = p; self.notice.append(txt('This pack lacks some of its textures: I take them from “{name}”, in the same file.', name=p.title)); done = set(); chosen = []; places = {(SLOTS[k], int(o['eq'][1:])) for k, l in self.options.items() for o in l}
            for g in [dict(Options=[p.problem])] + p.groups:
                for o in carriers(g):
                    m = {norm(k).split('/')[-1] for k in o.get('Files') or {}} & wanted
                    if m - done: done |= m; chosen.append(o)
            F = self.problem.setdefault('Files', {}) if self.problem.get('Files') is not None else self.problem.__setitem__('Files', {}) or self.problem['Files']; M = self.problem['Manipulations'] = list(self.problem.get('Manipulations') or []); taken = {norm(k) for k in self.provided_paths('')}
            for o in chosen:
                for k, v in (o.get('Files') or {}).items():
                    if norm(k).endswith('.mdl') or norm(k) in taken or norm(v) not in p.part_names: continue
                    a = 'textures/' + norm(v); self.part_names[a] = a; self.borrowed[a] = p, p.part_names[norm(v)]; F[k] = a
                M += [m for m in o.get('Manipulations') or [] if m.get('Type') in ('Imc', 'Eqp')]
            if not any(g.get('Type') == 'Imc' for g in self.groups): self.groups = self.groups + [g for g in p.groups if g.get('Type') == 'Imc' and ((g.get('Identifier') or {}).get('EquipSlot'), int((g.get('Identifier') or {}).get('PrimaryId') or 0)) in places]
            wanted -= done
        needs_base = not own and not best and re.search(
            r'original mod is (?:needed|required) for (?:the )?materials and textures',
            self.meta.get('Description') or '', re.I)
        if needs_base or any(not re.search(r'_[a-z]\.mtrl$', m) for m in wanted): self.notice.append(txt('Textures are missing from this pack: the outfit would be invisible in game. Also install and enable the original mod it is based on.'))

    def provided_paths(self, end): return {norm(k) for o in [self.problem] + [o for g in self.groups for o in carriers(g)] for k in (o.get('Files') or {}) if norm(k).endswith(end)}
    def read(self, n):
        """Content of a file of the pack, or of a texture borrowed from its companion."""
        p, m = self.borrowed.get(n, (self, n)); return p.z.read(m)
    def _on_the_head(self, o):
        try: ms, _ = mdl.read(self.raw_model(o))
        except Exception: return True
        ms = [m for m in ms if m.vc]; return not ms or sum(m.weights([b for b in m.bones if re.match(r'j_(kao|mimi|f_|kami)|n_ear|j_ex_h', b)]).sum() for m in ms) > .5 * sum(m.vc for m in ms)
    def with_top(self, place, i):
        """The jewel shipped in the same option as top i (a jacket made for that body), if any."""
        return next((j for j, o in enumerate(self.options[place]) if o['option'] is self.options['top'][i]['option']), None)
    def provided(self, wanted):
        """Files of this pack, in any option, that replace the game paths accepted by wanted."""
        r = {norm(v) for o in [self.problem] + [o for g in self.groups for o in carriers(g)] for k, v in (o.get('Files') or {}).items() if wanted(norm(k).lower())}; return [self.part_names[n] for n in r if n in self.part_names]
    def always_shown(self, place, eq):
        """Letters of the optional pieces (atr_dv_a -> a) that this pack always displays: never switched off by one of its options."""
        same = lambda d: int(d.get('PrimaryId') or 0) == int(eq[1:]) and d.get('EquipSlot') == SLOTS[place]; masks = []
        if any(g.get('Type') == 'Imc' and same(g.get('Identifier') or {}) for g in self.groups): return ''
        for o in [self.problem] + [o for g in self.groups for o in carriers(g)]:
            for m in o.get('Manipulations') or []:
                d = m.get('Manipulation') or {}
                if m.get('Type') == 'Atr': return ''
                if m.get('Type') == 'Imc' and same(d): e = d.get('Entry'); masks.append(int((e.get('AttributeMask') or 0) if isinstance(e, dict) else e or 0) & 1023)
        return ''.join(c for i, c in enumerate('abcdefghij') if masks and all(k >> i & 1 for k in masks))
    def raw_model(self, o): return self.read(o['file_path'])
    def fingerprint(self, place, i): return hashlib.md5(self.raw_model(self.options[place][i])).hexdigest()
    def empty_option(self, o):
        """The "None" choice next to option o, if the author provided one: an empty option that really removes the garment."""
        g = o['group']; same = [x for l in self.options.values() for x in l if x['option'] is o['option']]
        if g.get('Type') != 'Single' or len(same) != 1 or any(norm(k) == o['entry_path'] for k in (self.problem.get('Files') or {})): return None
        return next((x for x in g['Options'] if not any(x.get(k) for k in ('Files', 'FileSwaps', 'Manipulations'))), None)
    def combined_hips(self, choice):
        """Some one-piece outfits encode both sizes on the top slot."""
        if 'top' not in choice or 'dwn' in choice: return None
        words = _words(self.options['top'][choice['top']])
        match = re.search(r'\bhips\s+(s|small|m|medium|l|large)\b', words)
        if not match: return None
        size = {'s': 'small', 'm': 'medium', 'l': 'large'}[match[1][0]]
        return size, 'neobelly' in words

    def variant_family(self, slot, index):
        words = _words(self.options[slot][index])
        if re.search(r'\b(neolithe|neobelly)\b', words):
            return 'Neolithe'
        for name in ('Rue+', 'YAB+', 'Tre+', 'Bibo+'):
            if re.search(rf'\b{name[:-1].lower()}\b', words):
                return name
        return None

    def region_of(self, choice=None):
        if self.race == men.MAN:
            chosen = [' '.join((self.options[s][i]['group'].get('Name') or '', self.options[s][i]['title'])) for s, i in (choice or {}).items()]
            return next((f for t in (*chosen, self.internal or '', self.title, self.pack_path.stem) if (f := men.family_of(t))), 'TBSE')
        for slot, index in (choice or {}).items():
            variant = self.variant_family(slot, index)
            if variant == 'Neolithe':
                return variant
        if 'neolithe' in (self.internal or self.pack_path.name).lower().replace('é','e'):
            return 'Neolithe'
        # Body-only conversions often label their standard meshes by size alone.
        # A credit by itself is insufficient, especially in multi-body packs.
        description = (getattr(self, 'meta', {}).get('Description') or '').casefold().replace('é', 'e')
        if 'neolithe' in description:
            families = {self.variant_family(slot, i) for slot, options in self.options.items()
                        for i in range(len(options))}
            declared = re.search(r'(?m)^[ \t]*port for neolithe[+.]?[ \t]*\r?$', description)
            if families - {None} == {'Neolithe'} or (declared and not families - {None}):
                return 'Neolithe'
        t = (self.title + ' ' + self.pack_path.name + ' ' + (self.internal or '')).lower().replace('é','e'); return next((f for f, m in (('Neolithe', 'neolithe'), ('Rue+', 'rue'), ('YAB+', 'yab'), ('Tre+', 'tre+'), ('Bibo+', 'bibo')) if m in t), None)
    def garments(self, place):
        """One number per variant: the same number is the same garment made for another body, another number is a different garment
        (jacket only, jacket and top...). The most complete garment is number 0."""
        if place not in self._garments:
            c = self.options[place]; known = []; r = []
            try:
                for o in c:
                    f = _footprint(self.raw_model(o)); i = next((i for i, k in enumerate(known) if max(_extra(f, k), _extra(k, f)) < .03 and bool(f) == bool(k)), len(known)); r.append(i)
                    if i == len(known): known.append(f)
                rank = sorted(range(len(known)), key=lambda i: -sum(g.sum() for g in known[i].values())); self._garments[place] = [rank.index(i) for i in r]
            except Exception: self._garments[place] = [0] * len(c)       # unreadable model: nothing can be said
        return self._garments[place]
    def suggest(self, place):
        """Suggested variant: the most complete garment, then the most promising top, then medium size, short nails, no muscles, preferably the body of the pack."""
        c = self.options[place]; full = [i for i, g in enumerate(self.garments(place)) if g == 0]
        if self.race == men.MAN:
            if place in JEWELS and 'top' in self.options and (j := self.with_top(place, self.suggest('top'))) is not None: return j
            return min(full, key=lambda i: men.rank(c[i]))
        if place == 'top':
            k = bodies.installed()
            def rank(i):
                score = top_rank(c[i], k)
                # Combined models may specify both hip and chest sizes.
                words = _words(c[i])
                hips_m = re.search(r'\bhips (?:m|medium)\b', words)
                chest_m = re.search(r'-\s*(?:chest )?(?:m|medium)\b', words)
                return score, not (hips_m and chest_m)
            return min(full, key=rank)
        if place in JEWELS and 'top' in self.options and (j := self.with_top(place, self.suggest('top'))) is not None: return j
        family = (self.region_of() or 'rue').rstrip('+').lower()
        def score(o):
            n = ' ' + o['title'].lower() + ' '; v = 0
            if place == 'dwn': v -= 3 * bool(re.search(r'w\.?c|medium|\bm\b', n)); v += 2 * ('small butt' in n)
            if place == 'glv': v -= 3 * ('short' in n)
            return v + 4 * ('buff' in n) + 3 * ('yiggle' in n or 'lava' in n or 'bimbo' in n) - 2 * (family in n)
        return min(full, key=lambda i: score(c[i]))
    def same_top(self, i, most=4):
        """The same top made for other bodies or sizes, most promising first. Variant i is always included."""
        c = self.options['top']; G = self.garments('top'); k = bodies.installed(); seen = {self.fingerprint('top', i)}; r = [i]
        for j in sorted(range(len(c)), key=lambda j: top_rank(c[j], k)):
            if len(r) < most and c[j]['eq'] == c[i]['eq'] and G[j] == G[i] and _style(c[j]) == _style(c[i]) and (h := self.fingerprint('top', j)) not in seen: seen.add(h); r.append(j)
        return sorted(r, key=lambda j: top_rank(c[j], k))

    def write_data(self, dest, choice, models, version, details='', name_suffix=''):
        """models: {place: {shape: bytes}}. choice: {place: index}. Never replaces an existing file."""
        dest = Path(dest)
        if dest.exists(): raise FileExistsError(txt('This file already exists. Choose another name: Lalaweave never overwrites a pack.'))
        grabbed = [self.options[p][i] for p, i in choice.items()]; resources = {}; male = any(men.SHAPE in v for v in models.values())
        def clean(o):
            o = copy.deepcopy(o); fi = {}
            for k, v in (o.get('Files') or {}).items():
                if k.lower().endswith('.mdl'): continue
                n = norm(v)
                if n in self.part_names and '..' not in n.split('/'):
                    name = self.part_names[n]
                    resources[name] = 1
                    fi[k] = name.replace('/', chr(92)) if self.is_oto else v
            o['Files'] = fi; o['FileSwaps'] = {k: v for k, v in (o.get('FileSwaps') or {}).items() if not k.lower().endswith('.mdl')}
            o['Manipulations'] = [m for m in o.get('Manipulations') or [] if m.get('Type') not in ('Eqdp', 'Est')]
            for m in o['Manipulations']:       # hidden pieces and shapes that were only for the race of the source follow the outfit, unless the mod already says something for the Lalafell
                d = m.get('Manipulation')
                if m.get('Type') in ('Atr', 'Shp') and isinstance(d, dict) and d.get('GenderRaceCondition') == int(self.race):
                    same = lambda x: {k: v for k, v in x.items() if k not in ('Entry', 'GenderRaceCondition')}; there = 1101 if male else 1201
                    if not any(x.get('Type') == m['Type'] and (y := x.get('Manipulation') or {}).get('GenderRaceCondition') == there and same(y) == same(d) for x in o['Manipulations']): d['GenderRaceCondition'] = there
            return o
        base = clean(self.problem); groups = []; merge_into = lambda a, b: (a['Files'].update(b['Files']), a['FileSwaps'].update(b['FileSwaps']), a['Manipulations'].extend(b['Manipulations']))
        optional = {}; taken = [o['group'] for o in grabbed]       # garments that can still be switched off in Penumbra, as in the original
        for p, o in zip(choice, grabbed):
            off = self.empty_option(o)
            if off is not None and sum(g is o['group'] for g in taken) == 1: optional[p] = (o['group'], clean(off), clean(o['option']))
        for g in self.groups:
            t = g.get('Type'); port = carriers(g); has_model = [any((LALA_KEY if self.is_oto else MAN_KEY if self.race == men.MAN else KEY).match(norm(k)) for k in (o.get('Files') or {})) for o in port]
            if any(g is x[0] for x in optional.values()): continue
            if any(has_model) and t in ('Single', 'Combining'):
                for o in port:
                    if any(o is x['option'] for x in grabbed): merge_into(base, clean(o))
                continue
            g = dict(g)
            if t == 'Multi' and (kept := [i for i, o in enumerate(port) if not any(o is x['option'] for x in grabbed)]) != list(range(len(port))):       # a ticked box that brings a converted garment: its textures always come with it
                for o in port:
                    if any(o is x['option'] for x in grabbed): merge_into(base, clean(o))
                on = int(g.get('DefaultSettings') or 0); g['DefaultSettings'] = sum((on >> i & 1) << n for n, i in enumerate(kept)); port = [port[i] for i in kept]; g['Options'] = port
            if t == 'Imc': groups.append(g); continue
            cleaned = [clean(o) for o in port]; g['Containers' if port is g.get('Containers') else 'Options'] = cleaned
            if any(o['Files'] or o['FileSwaps'] or o['Manipulations'] for o in cleaned): groups.append(g)       # choices that no longer do anything are dropped
        dest.parent.mkdir(parents=True, exist_ok=True); fd, tmp = tempfile.mkstemp(dir=dest.parent, suffix='.partial'); os.close(fd)
        try:
            with ZipFile(tmp, 'w', ZIP_DEFLATED, compresslevel=2) as z:
                shape_list = []; switched = []
                for place, var in models.items():
                    o = self.options[place][choice[place]]; group, off, on = optional.get(place, (None, None, None)); variants = []
                    for shape_name in menu_order(var):
                        b = var[shape_name]; n = f'lalaweave/{place}_{shape_name}.mdl'; z.writestr(n, b); fi = {re.sub(r'/model/c\d{4}', '/model/c' + r, o['entry_path']): n.replace('/', '\\') for r in (('1101',) if male else ('1101', '1201'))}
                        if group is not None: v = own_id(copy.deepcopy(on), shape_name); v['Name'] = shape_name if len(var) > 1 else o['title']; v['Files'].update(fi); variants.append(v)
                        elif len(var) == 1: base['Files'].update(fi)
                        else:
                            s = next((x for x in shape_list if x['Name'] == shape_name), None)       # the top and a jacket worn as a jewel follow the same choice
                            if s is None: s = dict(Name=shape_name, Description='', Files={}, FileSwaps={}, Manipulations=[]); shape_list.append(s)
                            s['Files'].update(fi)
                    eqdp = dict(Type='Eqdp', Manipulation=dict(Entry=BITS[place], Gender='Male' if male else 'Female', Race='Lalafell', SetId=str(int(o['eq'][1:])), Slot=SLOTS[place]))
                    for v in variants or [base]: v['Manipulations'].append(eqdp)
                    if variants: switched.append(dict(group, Name=group.get('Name') or txt(NAMES[place]), Description=txt('Choose the same shape as in FluxHD2.') if len(var) > 1 else '', Options=[off] + variants, DefaultSettings=1))
                if shape_list: groups.insert(0, dict(Version=0, Name=txt('FluxHD2 chest'), Description=txt('Choose the same shape as in FluxHD2.'), Type='Single', Priority=100, DefaultSettings=0, Options=shape_list))
                groups[:0] = switched
                for n in sorted(resources):
                    p, m = self.borrowed.get(n, (self, n))
                    with p.z.open(m) as a, z.open(n, 'w') as b:
                        while (d := a.read(1 << 20)): b.write(d)
                put = lambda n, x: z.writestr(n, json.dumps(x, ensure_ascii=False, indent=2))
                body = 'Otopop' if any('Otopop' in v for v in models.values()) else 'FluxHD2'
                put('meta.json', dict(FileVersion=3, Name=f'{self.title} ({body}{" male" if male else ""}){name_suffix}', Author=self.meta.get('Author') or '', Description=(txt('Converted for male Lalafell using FluxHD2 by Lalaweave {version}. For private use.', version=version) if male else txt('Converted for female Lalafell using FluxHD2 by Lalaweave {version}. For private use.', version=version)).replace('FluxHD2', body) + '\n' + details, Version=version, Website=self.meta.get('Website') or '', ModTags=[]))
                base.setdefault('Version', 0); [base.pop(k, None) for k in ('Name', 'Description')]; put('default_mod.json', base)
                for i, g in enumerate(groups, 1): g.setdefault('Version', 0); g.setdefault('Priority', 0); g.setdefault('DefaultSettings', 0); put(f'group_{i:03}_{re.sub(r"[^a-z0-9]+", "_", (g.get("Name") or "g").lower())[:40]}.json', g)
            if os.name != 'nt': os.chmod(tmp, 0o644)
            try: os.link(tmp, dest)       # fails if the file appeared in the meantime: nothing is ever overwritten
            except FileExistsError: raise
            except OSError:               # drive without links (USB stick, network share)
                with open(dest, 'xb') as b, open(tmp, 'rb') as a: shutil.copyfileobj(a, b)
        finally: os.unlink(tmp)
        return dest
