"""One-page guide, sorted by problem. The links open the right tool directly."""
from . import config
from .language import txt
from .tools import TOOLS
def L(o): return f'<a href="tool:{o}">{txt(TOOLS[o][0])}</a>'
def P(g): return f'<a href="trouble:{g}">{txt('Guided fix')}</a>'


def guide():
    return '\n'.join([
        '<p>' + txt('Lalaweave currently converts female Hyur outfits for female Lalafell using FluxHD2 only.') + '</p>',
        '<p>' + txt('A future version for male Lalafell based on TBSE bodies is possible. No plans or release date have been confirmed.') + '</p>',
        '<h2>' + txt('What to do if…') + '</h2>',
        '<p>' + txt('Always start with the <b>Something is wrong</b> button: click the spot, choose a sentence, then the picture you prefer. The <b>advanced mode</b> tools are there for when no picture is right.') + '</p>',
        '<table cellpadding="7" cellspacing="0" width="100%">',
        '<tr><td width="34%"><b>' + txt('Skin is showing') + '</b></td><td>' + txt('{skin}, then {push_off}. If skin only pokes out during movement: {hide_skin}.', skin=P('skin'), push_off=L('push_off'), hide_skin=L('hide_skin')) + '</td></tr>',
        '<tr><td><b>' + txt('One garment clips through another') + '</b></td><td>' + txt('{layer}, then {on_top}. Often it is enough to use {widen} by 3% on the top one.', layer=P('layer'), on_top=L('on_top'), widen=L('widen')) + '</td></tr>',
        '<tr><td><b>' + txt('There is a bump or a hole') + '</b></td><td>' + txt('{fold}, then {softness} or {smooth_out}.', fold=P('fold'), softness=L('softness'), smooth_out=L('smooth_out')) + '</td></tr>',
        '<tr><td><b>' + txt('A jacket sinks in below the chest') + '</b></td><td>' + txt('{clings}, then {hang}.', clings=P('clings'), hang=L('hang')) + '</td></tr>',
        '<tr><td><b>' + txt('It is crumpled') + '</b></td><td>' + txt('{crumpled}, then {smooth_out}.', crumpled=P('crumpled'), smooth_out=L('smooth_out')) + '</td></tr>',
        '<tr><td><b>' + txt('It is too tight or too loose') + '</b></td><td>' + txt('<b>Looser</b> and <b>Tighter</b> buttons, then {widen} to choose the area: waist, hips, knees…', widen=L('widen')) + '</td></tr>',
        '<tr><td><b>' + txt('The glove or sleeve is in the wrong place') + '</b></td><td>' + txt('{sleeve}, then {move_part}.', sleeve=P('sleeve'), move_part=L('move_part')) + '</td></tr>',
        '<tr><td><b>' + txt('A jewel is distorted') + '</b></td><td>' + txt('{jewel}, then {original_shape}.', jewel=P('jewel'), original_shape=L('original_shape')) + '</td></tr>',
        '<tr><td><b>' + txt('It touches the ground') + '</b></td><td>' + txt('{ground}, then {lengthen}.', ground=P('ground'), lengthen=L('lengthen')) + '</td></tr>',
        '<tr><td><b>' + txt('One tiny spot is wrong') + '</b></td><td>' + txt('{brush}: press on it and drag the mouse.', brush=L('brush')) + '</td></tr>',
        '<tr><td><b>' + txt('A part is too high, too low or crooked') + '</b></td><td>' + txt('{move_part}, {turn} or {resize_part}.', move_part=L('move_part'), turn=L('turn'), resize_part=L('resize_part')) + '</td></tr>',
        '</table>',
        '<h2>' + txt('Which body to choose for the top') + '</h2>',
        '<p>' + txt('The best body changes from one outfit to another. If the mod offers several, click <b>Find the best body</b> instead of Convert: Lalaweave tries up to four and opens the result with the fewest problems. This takes a few minutes, and you can cancel.') + '</p>',
        '<p>' + txt('No time to compare? Keep the recommended choice. If the mod offers only one body, use it.') + '</p>',
        '<h2>' + txt('After trying it in game') + '</h2>',
        '<p>' + txt('Did you see a problem in game? Go back to the home page and click <b>I saw a problem in game</b> next to your outfit. Everything resumes where you left off. The new pack gets another name: the old one is never replaced.') + '</p>',
        '<p>' + txt('In Penumbra, choose the same chest shape as in FluxHD2 (Vanilla, Middy or Shini).') + '</p>',
        '<h2>' + txt('Good to know') + '</h2>',
        '<p>' + txt('You can always <b>Undo</b>. Your corrections apply to all three chest shapes. Lalaweave never changes the original mod.') + '</p>',
        '<p>' + txt('The check uses a resting pose with the arms out. It does not show what happens when the character moves: you have to try it in game.') + '</p>',
        '<p>' + txt('If nothing works, <b>Prepare a report</b> creates a file with pictures and measurements, without the mod files.') + '</p>'])


def about():
    return ''.join('<p>' + txt(line) + '</p>' for line in ABOUT)


ABOUT = (
    'Lalaweave currently converts female Hyur outfits for female Lalafell using FluxHD2 only.',
    'A 3D studio for fitting, adjusting and exporting outfits.',
    'Compare the original and the fitted garment, adjust individual pieces and save your work as a project.',
    'This beta runs locally. Check the result in motion before using the exported outfit.',
    'Open source · MIT license',
)
