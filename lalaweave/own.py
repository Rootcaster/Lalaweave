"""What is particular to this program in the tools: the measures of its bodies (m) and the tools that only it has."""
AREAS = [('Chest', .60), ('Waist', .51), ('Hips', .40), ('Knees', .19), ('Hem', .04)]       # height of each region
LEAN = -50, 50, 5, 'mm', .5; HEM = -50, 50, 5, 'mm', .5; TRAIN = -80, 80, 12, 'mm', .5       # range, first value, unit and step of these tools
LEG = .067, 0, -.01; SHOULDER = .069, .642, -.013; ARM = .146, -.212, .003       # left side: middle of the thigh, shoulder, direction of the arm
ARMPITS = .61; WAIST = .47; WAIST_BLEND = .05       # heights: no straight fall above the first; a garment is lengthened below the second, gradually over the third
SCALE = .6       # size of a part compared with the original, when nothing can be measured
TRIMS = .0004, .0010, .0035       # belts and straps: smallest and largest gap above the fabric, largest move
ZOOM = .06, 1.6       # height of the picture, closest and farthest
TOOLS = {}; GROUPS = {}; BRUSHES = ()       # tools that only this program has, their group, and those that rub the fabric
SHAPE_KEYS = False       # keep the spare vertices with which the game flattens a garment below another


def title(op): return ''       # another name for an edit in the history
