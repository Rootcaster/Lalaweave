"""Quick test of the installed program, without any game file: texts, computation, window and 3D."""
import sys, time, traceback


def self_check():
    n = 0
    def step(title, f, vital=True):
        nonlocal n; t = time.time()
        try: r = f(); print('OK ', title, r if r is not None else '', f'{time.time() - t:.1f}s')
        except Exception as e: print('FAIL' if vital else '-- ', title, type(e).__name__, e); vital and traceback.print_exc(file=sys.stdout); n += vital
    from . import help_text, config, geo, language
    def texts():
        av = language.code(); language.MISSING.clear()
        for c in language.LANGUAGES: language.choose(c); assert len(help_text.guide()) > 2000 and len(help_text.about()) > 150
        language.choose(av); assert not language.MISSING, language.MISSING; return len(language.TEXTS)
    def compute():
        import numpy as np
        from .illustrations import _body, tube
        P, T = tube(_body); S = geo.Surface(P, T, None, .03); N = geo.normals_of(P, T, geo.weld_vertices(P)); m = (P[:, 1] > .15) & (P[:, 1] < .55); e, _, j = S.signed_distance(P[m] + .004 * N[m]); assert (j >= 0).all() and abs(np.median(e) - .004) < .001; return f'{1000 * np.median(e):.2f} mm'
    def main_window():
        from PySide6.QtWidgets import QApplication
        from . import interface
        a = QApplication.instance() or interface.application(); a.main_window = f = interface.MainWindow(); f.show(); a.processEvents(); return a.platformName()
    def new_versions(): from . import updates; return f"{updates._context().cert_store_stats()['x509_ca']} certificates"
    def drawings():
        from . import illustrations, tools
        for o in tools.TOOLS:
            im = illustrations.drawing(o).toImage(); assert len({im.pixel(x, 75) for x in range(0, im.width(), 3)}) > 12, o
        from OpenGL import GL
        from . import renderer; return f'{len(tools.TOOLS)} drawings, OpenGL {GL.glGetString(GL.GL_VERSION).decode()}' + (', software' if renderer.SOFTWARE else '')
    print('Lalaweave', config.VERSION, sys.version.split()[0], sys.platform)
    step('texts', texts); step('computation', compute); step('main_window', main_window); step('updates', new_versions)
    if not n: step('3D', drawings)
    return 1 if n else 0
