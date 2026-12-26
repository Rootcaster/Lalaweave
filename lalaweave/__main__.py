"""python -m lalaweave [file.pmp] | --convert in.pmp --output out.pmp | --prepare | --self-test"""
import argparse, os, sys
from pathlib import Path


def _arguments():
    p = argparse.ArgumentParser(prog='lalaweave', description='Lalaweave currently converts female Hyur outfits for female Lalafell using FluxHD2 only.')
    p.add_argument('file', nargs='?', help='mod to open (.pmp or .zip)')
    p.add_argument('--convert', metavar='PMP', help='convert without opening the window'); p.add_argument('--output', metavar='PMP', help='new pack to create (never overwrites)')
    p.add_argument('--shapes', default='Middy,Vanilla,Shini', help='chest shapes, comma separated'); p.add_argument('--parts', help='only these parts: top,dwn,glv,sho')
    p.add_argument('--member', help='pack to read inside a .zip that contains several')
    p.add_argument('--best-body', action='store_true', help='compare the bodies and sizes offered for the top, and convert the best one')
    p.add_argument('--prepare', action='store_true', help='read the installed bodies'); p.add_argument('--mods', help='Penumbra mod folder'); p.add_argument('--game', help='game folder')
    p.add_argument('--lang', choices=('en', 'fr', 'de')); p.add_argument('--self-test', action='store_true', help='check that the program is complete'); p.add_argument('--log', help='write messages to this file')
    p.add_argument("--sans-lissage", action="store_true", help="Désactiver le lissage des hauts")
    return p.parse_args()


def main():
    for v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS'): os.environ.setdefault(v, '4')       # leave room for the computer (the game may be running)
    if getattr(sys, 'frozen', False) and sys.platform.startswith('linux'):                       # programs started from here must use the system libraries
        v = os.environ.pop('LD_LIBRARY_PATH_ORIG', None); os.environ.pop('LD_LIBRARY_PATH', None)
        if v: os.environ['LD_LIBRARY_PATH'] = v
    for n in ('stdout', 'stderr'):                                                              # Windows program without a console
        f = getattr(sys, n)
        if f is None: setattr(sys, n, open(os.devnull, 'w', encoding='utf-8'))
        elif hasattr(f, 'reconfigure'): f.reconfigure(encoding='utf-8', errors='replace')
    a = _arguments()
    if a.sans_lissage: os.environ["LALAWEAVE_LISSE"] = "0"
    if a.log: sys.stdout = sys.stderr = open(a.log, 'w', encoding='utf-8', buffering=1)
    if a.log: import faulthandler; faulthandler.enable(sys.stderr)                               # leave a trace after a hard crash
    if hasattr(os, 'nice'): os.nice(5)
    from lalaweave import config, language
    language.choose(a.lang or language.system_language())
    if a.self_test: from lalaweave.self_check import self_check; return self_check()
    if a.prepare or a.convert:
        from lalaweave import bodies
        try:
            if a.prepare or not bodies.ready():
                m, j = config.guess_folders(); m, j = a.mods or m, a.game or j; print(m, '|', j); bodies.run_setup(m, j, print); config.write_data(mods=m, game_dir=j)
            if a.convert:
                if not a.output: raise ValueError('--output ?')
                from lalaweave.project import Pack, Project, best_top
                P = Pack(a.convert, a.member); ch = {k: P.suggest(k) for k in P.options if not a.parts or k in a.parts.split(',')}
                if a.best_body and 'top' in ch:
                    p, r = best_top(P, ch, a.shapes.split(','), print); print(*(f'{P.options['top'][i]['title']}: {s:.2f}' for s, i in r), sep='\n')
                else: p = Project(a.convert, ch, a.shapes.split(','), print, P.internal).convert_all()
                print(*p.auto, sep='\n')
                for f in bodies.menu_order(p.shape_list):
                    for d in p.check(f)[0]: print('?', f, '·', d.sentence(p.part_names))
                print(p.export_pack(a.output))
        except (ValueError, OSError) as e: print(e, file=sys.stderr); return 1
        return 0
    from lalaweave.interface import main as open_project
    return open_project(a.file, a.lang)


if __name__ == '__main__': sys.exit(main())
