"""python -m lalaweave [file.pmp] | --convert in.pmp --output out.pmp | --prepare | --self-test"""
import argparse, os, sys
from pathlib import Path
from zipfile import BadZipFile


def _arguments():
    p = argparse.ArgumentParser(prog='lalaweave', description='Convert Hyur outfits, for women or for men (TBSE), to FluxHD2 or Otopop, and Otopop outfits to FluxHD2.')
    p.add_argument('file', nargs='?', help='mod to open (.pmp, .zip or .ttmp2)')
    p.add_argument('--convert', metavar='PMP', help='convert without opening the window'); p.add_argument('--output', metavar='PMP', help='new pack to create (never overwrites)')
    p.add_argument('--shapes', help='FluxHD2 shapes for women, comma separated (Middy,Vanilla,Shini), Male or Otopop'); p.add_argument('--clothes-for', choices=('women', 'men'), help='whose clothes to convert, if the mod holds both'); p.add_argument('--parts', help='only these parts: top,dwn,glv,sho')
    p.add_argument('--member', help='pack to read inside a .zip that contains several')
    p.add_argument('--prepare', action='store_true', help='read the installed bodies'); p.add_argument('--mods', help='Penumbra mod folder'); p.add_argument('--game', help='game folder')
    p.add_argument('--lang', choices=('en', 'fr', 'de')); p.add_argument('--try-display', type=int, help=argparse.SUPPRESS); p.add_argument('--self-test', action='store_true', help='check that the program is complete'); p.add_argument('--log', help='write messages to this file')
    p.add_argument("--no-smoothing", action="store_true", help="disable smoothing for tops")
    p.add_argument("--sans-lissage", dest="no_smoothing", action="store_true", help=argparse.SUPPRESS)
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
    if a.no_smoothing: os.environ["LALAWEAVE_LISSE"] = "0"
    if a.log: sys.stdout = sys.stderr = open(a.log, 'w', encoding='utf-8', buffering=1)
    if a.log: import faulthandler; faulthandler.enable(sys.stderr)                               # leave a trace after a hard crash
    if a.try_display: from lalaweave import gl_linux; return gl_linux.try_display(a.try_display)
    if hasattr(os, 'nice'): os.nice(5)
    from lalaweave import config, language
    language.choose(a.lang or config.read_data().get('language') or language.system_language())
    if a.self_test:
        from lalaweave import gl_linux; from lalaweave.self_check import self_check
        gl_linux.choose(); return self_check()
    if a.prepare or a.convert:
        from lalaweave import bodies
        try:
            if a.prepare or not bodies.ready():
                m, j = config.guess_folders(); m, j = a.mods or m, a.game or j; print(m, '|', j); bodies.run_setup(m, j, print); config.write_data(mods=m, game_dir=j)
            if a.convert:
                if not a.output: raise ValueError('--output ?')
                from lalaweave.project import Pack, Project, Shapes
                P = Pack(a.convert, a.member, race=dict(women='0201', men='0101').get(a.clothes_for)); ch = {k: P.suggest(k) for k in P.options if not a.parts or k in a.parts.split(',')}
                p = Project(a.convert, ch, Shapes(a.shapes.split(',') if a.shapes else ['Male'] if P.race == '0101' else bodies.SHAPES, P.race), print, P.internal).convert_all()
                print(*p.auto, sep='\n')
                print(p.export_pack(a.output))
        except BadZipFile:
            print(language.txt('This file cannot be read: it is damaged, incomplete or not a mod. Download it again, then try once more.'), file=sys.stderr)
            return 1
        except (ValueError, OSError) as e: print(e, file=sys.stderr); return 1
        return 0
    if a.lang: config.remember(language=a.lang)
    from lalaweave import gl_linux
    if not gl_linux.choose(): return gl_linux.explain(a.lang)
    from lalaweave.interface import main as open_project
    return open_project(a.file, a.lang)


if __name__ == '__main__': sys.exit(main())
