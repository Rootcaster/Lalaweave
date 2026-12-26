"""Check that every displayed text exists in French and German, with the same {…} fields. python check_texts.py"""
import ast, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from lalaweave import checks, bodies, tools, pack, outfit
from lalaweave.texts import TEXTS


def used_texts():
    r = {}
    for f in sorted((Path(__file__).parent / 'lalaweave').glob('*.py')):
        if f.name == 'texts.py': continue
        for n in ast.walk(ast.parse(f.read_text(encoding='utf-8'))):
            if not isinstance(n, ast.Call): continue
            title = getattr(n.func, 'id', getattr(n.func, 'attr', ''))
            if title in ('txt', 'label', 'make_button', 'slider', 'ch', 'run_job', 'show_outfit'):
                for a in [*n.args, *[k.value for k in n.keywords if k.arg == 'help_text']]:
                    for c in ([a.body, a.orelse] if isinstance(a, ast.IfExp) else [a]):
                        if isinstance(c, ast.Constant) and isinstance(c.value, str) and (title == 'txt' or len(c.value) > 2): r.setdefault(c.value, f.name)
    for l in ([x for v in tools.TOOLS.values() for x in v], [z for z, _ in tools.AREAS], [p for _, p in tools.PROBLEMS], checks.SENTENCES.values(), pack.NAMES.values(), outfit.DEFAULT_NAMES.values(), [n for _, n in outfit.KEYWORDS]): [r.setdefault(x, 'tables') for x in l]
    s = (Path(__file__).parent / 'lalaweave/outfit.py').read_text(encoding='utf-8'); [r.setdefault(x, 'outfit') for x in ('Small details', 'Lower body', 'top', 'legs', 'hands', 'feet', 'Dress', 'Skirt', 'Panties')]
    [r.setdefault(x, 'interface') for x in ('Front', 'Back', 'Side', 'Other side', 'Left or right', 'Down or up', 'Back or front', 'Tilt forward or back', 'Turn around itself', 'Tilt sideways')]
    [r.setdefault(x, 'project') for x in ('Skin was showing through', 'Two garments were clipping', 'The fabric was crumpled', 'The fabric had a fold', 'The hem went below the feet')]
    [r.setdefault(x, 'tools') for x in ('Light', 'Medium', 'Strong', 'Smaller', 'Normal size', 'Larger')]
    [r.pop(x, None) for x in ('beta', 'dimension', 'Lalaweave', 'brand', 'eyebrow', 'FluxHD2', 'STUDIO  /  FLUXHD2')]
    return r


if __name__ == '__main__':
    k = used_texts(); missing = [x for x in k if x not in TEXTS]; placeholders = lambda t: sorted(re.findall(r'\{(\w*)\}', t)); tags = lambda t: sorted(re.findall(r'</?\w+>', t))
    for x in missing: print('MISSING', k[x], repr(x))
    wrong = [x for x, v in TEXTS.items() if any(placeholders(x) != placeholders(t) or tags(x) != tags(t) or not t.strip() for t in v)]; too_much = [x for x in TEXTS if x not in k]
    for x in wrong: print('FIELDS', repr(x))
    for x in too_much: print('UNUSED', repr(x))
    print(len(k), 'texts,', len(missing), 'missing,', len(wrong), 'inconsistent'); sys.exit(bool(missing or wrong))
