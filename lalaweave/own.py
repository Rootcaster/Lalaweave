"""What is particular to this program: the measures of its bodies (m), the tools that only it has, its colours and its sentences."""
AREAS = [('Chest', .60), ('Waist', .51), ('Hips', .40), ('Knees', .19), ('Hem', .04)]       # height of each region
LEAN = -50, 50, 5, 'mm', .5; HEM = -50, 50, 5, 'mm', .5; TRAIN = -80, 80, 12, 'mm', .5       # range, first value, unit and step of these tools
LEG = .067, 0, -.01; SHOULDER = .069, .642, -.013; ARM = .146, -.212, .003       # left side: middle of the thigh, shoulder, direction of the arm
ARMPITS = .61; WAIST = .47; WAIST_BLEND = .05       # heights: no straight fall above the first; a garment is lengthened below the second, gradually over the third
SCALE = .6       # size of a part compared with the original, when nothing can be measured
TRIMS = .0004, .0010, .0035       # belts and straps: smallest and largest gap above the fabric, largest move
ZOOM = .06, 1.6       # height of the picture, closest and farthest
TOOLS = {}; GROUPS = {}; BRUSHES = ()       # tools that only this program has, their group, and those that rub the fabric
SHAPE_KEYS = False       # keep the spare vertices with which the game flattens a garment below another
VIEW = .40, .95, 1.93       # 3D views: height of the centre, height of the picture, size of the original body compared with the new one
VIEW_MEN = 2.08       # the same size, for the clothes made for men
BRUSH = 2.       # Smooth Brush, first size in cm
TIME = 20, 20       # seconds of a conversion, before any is known: always, and per size
PALETTE = ('#15161e', '#222432', '#7357ac', None)       # window, fields, selection, outline of the boxes
BONES = 'c0201', 'c1101'       # races whose skeletons carry the original and the new outfit, in the animations
SAY = dict(       # sentences of the window that are not the same in every program
    setup='Convert Hyur outfits, for women or for men (TBSE), to FluxHD2 or Otopop, and Otopop outfits to FluxHD2. Before you start, it has to read the bodies installed on your computer. This only happens once, and none of your files leave your computer.',
    mods_folder='<b>Your Penumbra mod folder</b> (it must contain FluxHD2 and at least one of these bodies: Rue+, YAB+, Tre+, Bibo+, Neolithe, TBSE, Otopop)',
    read_bodies='Prepare',
    home='‹  Library',
    delete_pack='Delete the converted pack…',
    delete_hint='Only the pack created by Lalaweave. The original mod is never touched.',
    removed='The original mod and the packs already created stay on your computer. To correct this outfit again, you will have to convert it again.',
    trash='They go to the trash. The original mod, the outfit in this list and what is already installed in Penumbra are not touched.',
    textures='The real colours of the mod. The skin stays plain, and dyes are not shown.',
    start='Choose a part in the picture or the list, then select a tool.',
    created='<b>{pack}</b> is ready.<br><br>1. Import it into Penumbra.<br>2. Activate the matching body and shape.<br>3. Try the outfit while moving.<br><br>If you see a problem, go back to the home page and click “I saw a problem in game”.',
)


def title(op):       # another name for an edit in the history
    from .language import txt
    return txt('Restore overlapping layers') + f" · {op['clearance']:g} mm" if op['tool'] == 'layer_fit' else ''
