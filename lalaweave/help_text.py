"""One-page guide, sorted by problem. The links open the right tool directly."""
from . import config
from .language import txt
from .tools import TOOLS, GROUPS
def L(o): return f'<a href="tool:{o}">{txt(TOOLS[o][0])}</a>'


def guide():
    lines = ['<h2>Lalaweave</h2>', '<p>' + txt('Choose a part in the picture or the list, then select a tool.') + '</p>',
             '<p>' + txt('Click a tool below to open it. Preview the change, then apply it or discard the preview.') + '</p>']
    lines.append('<h3>' + txt('Mod options') + '</h3><p>' + txt('Check or uncheck the options built into this outfit.') + ' ' + txt('Preview only. All options remain available in Penumbra.') + '</p>')
    lines.append('<h3>' + txt('Animation') + '</h3><p>' + ' '.join(txt(t) for t in ('Choose an animation below the 3D views: the outfit walks, sits or dances beside the original. The slider stops it at any moment.', 'If something comes through, click on it: the part is selected. Then choose a tool.', 'Animations of the game, read on your computer. The game also makes long fabric, hair and chest sway: this is not shown.')) + '</p>')
    for group, keys in GROUPS.items():
        lines.append('<h3>' + txt(group) + '</h3>')
        for key in keys:
            lines.append('<p><b>' + L(key) + '</b> · ' + txt(TOOLS[key][1]) + '</p>')
    return ''.join(lines) + ''.join([
        '<h2>' + txt('Which body to choose for the top') + '</h2>',
        '<p>' + txt('The recommended choices are already made. You can simply click Convert.') + '</p>',
        '<h2>' + txt('After trying it in game') + '</h2>',
        '<p>' + txt('Did you see a problem in game? Go back to the home page and click <b>I saw a problem in game</b> next to your outfit. Everything resumes where you left off. The new pack gets another name: the old one is never replaced.') + '</p>',
        '<p>' + txt('In Penumbra, choose the same chest shape as in FluxHD2 (Vanilla, Middy or Shini).') + ' ' + txt('FluxHD2 has a single chest for men.') + '</p>',
        '<h2>' + txt('Outfits for men') + '</h2>',
        '<p>' + txt('Outfits made for TBSE or a body derived from it (TBSE-X, TBSE-Q…) are read too. Before converting, choose a female or a male Lalafell: an outfit for women can go to a man, and the reverse.') + '</p>',
        '<h2>' + txt('Good to know') + '</h2>',
        '<p>' + txt('You can always <b>Undo</b>. Your corrections apply to all three chest shapes. Lalaweave never changes the original mod.') + '</p>',
    ])


def about():
    return ''.join('<p>' + txt(line) + '</p>' for line in ABOUT)


ABOUT = (
    'Convert Hyur outfits, for women or for men (TBSE), to FluxHD2 or Otopop, and Otopop outfits to FluxHD2.',
    'A 3D studio for fitting, adjusting and exporting outfits.',
    'Compare the original and the fitted garment, adjust individual pieces and save your work as a project.',
    'The program runs on your computer. Check the result in motion before using the exported outfit.',
    'Open source · MIT license',
)
