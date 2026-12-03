# Builds (and renders) one time step of an ice-sheet simulation as a 3D block diagram in Blender.
#   Render an image : blender -b -P render_frame.py -- --nc run.nc --year 0 --out img.png
#   Interactive     : blender    -P render_frame.py -- --nc run.nc --year 0
# Expected NetCDF variables: time, x, y, lat, lon, sealevel, H, S, B, Bsoc, Mk, Umag
import sys, os, argparse, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "pylibs"))   # netCDF4 installed by install.sh
import numpy as np
import netCDF4
import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--nc", required=True, help="simulation NetCDF file")
ap.add_argument("--year", type=float, default=0, help="date in years (nearest time step is used)")
ap.add_argument("--index", type=int, default=None, help="raw time-step index (overrides --year)")
ap.add_argument("--exag", type=float, default=50, help="vertical exaggeration")
ap.add_argument("--out", default=None, help="image to write; omitted = interactive mode (no render)")
ap.add_argument("--res", type=int, nargs=2, default=[1280, 720])
ap.add_argument("--samples", type=int, default=128)
ap.add_argument("--stride", type=int, default=1, help="keep one grid point out of N")
ap.add_argument("--background", default="charcoal", choices=["charcoal", "grey", "white", "night", "sky"])
ap.add_argument("--view", default="oblique", choices=["oblique", "top"])
ap.add_argument("--zoom", action="store_true", help="block centred on Dumont d'Urville, out to Mertz Glacier")
ap.add_argument("--margin", type=int, default=5, help="grid cells added beyond Mertz Glacier (--zoom)")
ap.add_argument("--crop", type=int, default=10,
                help="margin (cells) around the max ice extent from --start onwards; -1 = no crop")
ap.add_argument("--start", type=float, default=-25000, help="first year of the movie (used by --crop)")
ap.add_argument("--ocean-alpha", type=float, default=0.3, help="ocean opacity")
ap.add_argument("--cmap", default="default", choices=["default", "viridis", "plasma", "magma", "blues"],
                help="colour map of the surface velocity")
ap.add_argument("--vmin", type=float, default=1.0, help="velocity at the bottom of the colour bar (m/yr, log scale)")
ap.add_argument("--vmax", type=float, default=3000.0, help="velocity at the top of the colour bar (m/yr, log scale)")
a = ap.parse_args(argv)

SC = 1e-5     # 1 Blender unit = 100 km
HMIN = 1.0    # ice thickness threshold (m)
SITE = (-66.6628, 140.0014)    # Dumont d'Urville (lat, lon): centre of --zoom
MERTZ = (-67.67, 144.75)       # Mertz Glacier: edge of --zoom

# ---------- data ----------
d = netCDF4.Dataset(a.nc)
times = np.ma.filled(d["time"][:], 0)
it = len(times) - 1 - int(np.argmin(np.abs(times[::-1] - a.year)))  # last index if duplicated
if a.index is not None:
    it = a.index % len(times)
year = float(times[it])
print(f"time step {it} / {len(times) - 1}  ->  year {year:.0f}")
lat = np.ma.filled(d["lat"][:], 0); lon = np.ma.filled(d["lon"][:], 0) % 360
def nearest(p):
    dd = (lat - p[0]) ** 2 + ((lon - p[1] % 360) * np.cos(np.radians(p[0]))) ** 2
    return np.unravel_index(np.argmin(dd), dd.shape)
js, iS = nearest(SITE)
if a.zoom:
    jm, im = nearest(MERTZ)
    h = int(np.ceil(np.hypot(jm - js, im - iS))) + a.margin
    j0, j1 = max(js - h, 0), min(js + h + 1, lat.shape[0])
    i0, i1 = max(iS - h, 0), min(iS + h + 1, lat.shape[1])
    print(f"zoom: site cell ({js},{iS}), Mertz ({jm},{im}), half-width {h} cells")
else:
    j0, j1, i0, i1 = 0, lat.shape[0], 0, lat.shape[1]
if a.crop >= 0:   # drop strips far from the ice (max extent over ALL frames of the movie)
    sel = np.nonzero(times >= a.start - 1)[0]
    ext = (np.ma.filled(d["H"][sel[0]:, j0:j1, i0:i1], 0) > HMIN).any(0)
    jj, ii = np.nonzero(ext)
    r = a.crop
    j0, j1 = j0 + max(jj.min() - r, 0), j0 + min(jj.max() + r + 1, j1 - j0)
    i0, i1 = i0 + max(ii.min() - r, 0), i0 + min(ii.max() + r + 1, i1 - i0)
    print(f"crop: rows {j0}-{j1}, columns {i0}-{i1}")
js, iS = (js - j0) // a.stride, (iS - i0) // a.stride
def get(n):
    return np.ma.filled(d[n][it, j0:j1:a.stride, i0:i1:a.stride], 0).astype(np.float64)
H, S, B, Bsoc, Mk, Umag = (get(n) for n in ("H", "S", "B", "Bsoc", "Mk", "Umag"))
VMIN, VMAX = a.vmin, a.vmax   # m/yr, log scale
vel = (np.log10(np.clip(Umag, VMIN, VMAX)) - np.log10(VMIN)) / (np.log10(VMAX) - np.log10(VMIN))
sl = float(np.ma.filled(d["sealevel"][it], 0))
x = np.asarray(d["x"][i0:i1:a.stride], float); x = (x - x[0]) * SC
y = np.asarray(d["y"][j0:j1:a.stride], float); y = (y - y[0]) * SC
d.close()

ice = H > HMIN
grounded = ice & (Mk == 0)
floating = ice & (Mk != 0)
free = np.maximum(Bsoc, sl)
ice_bot = np.where(ice, np.maximum(B, Bsoc), free)
ice_top = np.maximum(np.where(ice, S, free), ice_bot)
wat_top = np.where(floating, ice_bot - 10.0, np.where(grounded, Bsoc, np.maximum(sl, Bsoc)))
wat_bot = Bsoc
floor = Bsoc.min() - 500.0
print(f"year {year:.0f}  sea level {sl:.1f} m  grounded {grounded.sum()}  floating {floating.sum()} cells")

# ---------- scene ----------
if a.out:
    bpy.ops.wm.read_factory_settings(use_empty=True)
else:   # interactive: empty the default scene without touching the UI
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = a.samples
scene.cycles.use_denoising = True
scene.cycles.transparent_max_bounces = 64   # avoids black dots (transparent bounces exhausted)
scene.cycles.max_bounces = 16
scene.render.resolution_x, scene.render.resolution_y = a.res
scene.render.resolution_percentage = 100
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dt in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            prefs.compute_device_type = dt
            prefs.get_devices()
            devs = [v for v in prefs.devices if v.type == dt]
            if devs:
                for v in devs: v.use = True
                scene.cycles.device = "GPU"; print("GPU:", dt); break
        except TypeError:
            pass
except Exception as e:
    print("no GPU:", e)

def material(name, color, rough=0.5, alpha=1.0, emit=0.0):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Alpha"].default_value = alpha
    try: p.inputs["Specular IOR Level"].default_value = 0.2   # fewer reflections
    except KeyError: pass
    if emit:
        p.inputs["Emission Color"].default_value = (*color, 1)
        p.inputs["Emission Strength"].default_value = emit
    return m

def velocity_material(name, stops, rough, legend=False):
    """Colour driven by the 'velocity' attribute (0-1, log of Umag); legend=True: driven by X of the bar, emissive."""
    m = material(name, (1, 1, 1), rough)
    nt = m.node_tree
    if legend:
        tc = nt.nodes.new("ShaderNodeTexCoord"); src = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Generated"], src.inputs[0])
    else:
        src = nt.nodes.new("ShaderNodeAttribute"); src.attribute_name = "velocity"
    rp = nt.nodes.new("ShaderNodeValToRGB")
    el = rp.color_ramp.elements
    stops = [(p, tuple(0.7 * c + 0.3 * 0.9 for c in col)) for p, col in stops]  # softened colours
    el[0].position, el[0].color = stops[0][0], (*stops[0][1], 1)
    el[1].position, el[1].color = stops[-1][0], (*stops[-1][1], 1)
    for pos, col in stops[1:-1]:
        e = el.new(pos); e.color = (*col, 1)
    p = nt.nodes["Principled BSDF"]
    nt.links.new(src.outputs["X" if legend else "Fac"], rp.inputs["Fac"])
    nt.links.new(rp.outputs["Color"], p.inputs["Emission Color" if legend else "Base Color"])
    if legend:
        p.inputs["Base Color"].default_value = (0, 0, 0, 1)
        p.inputs["Emission Strength"].default_value = 1.0
    return m

# log scale 1 -> 3000 m/yr: white -> blue -> purple -> red
STOPS_GROUNDED = [(0.0, (0.97, 0.97, 0.98)), (0.35, (0.50, 0.72, 1.00)), (0.60, (0.08, 0.28, 0.95)),
                  (0.80, (0.60, 0.00, 0.75)), (1.0, (0.95, 0.05, 0.05))]
STOPS_FLOATING = [(0.0, (0.80, 0.95, 0.97)), (0.35, (0.35, 0.85, 0.95)), (0.60, (0.00, 0.55, 0.80)),
                  (0.80, (0.45, 0.20, 0.75)), (1.0, (0.90, 0.15, 0.30))]
CMAPS = {   # sRGB stops of usual colour maps
    "viridis": [(0.0, (0.267, 0.005, 0.329)), (0.25, (0.229, 0.322, 0.546)), (0.5, (0.128, 0.567, 0.551)),
                (0.75, (0.369, 0.789, 0.383)), (1.0, (0.993, 0.906, 0.144))],
    "plasma": [(0.0, (0.050, 0.030, 0.528)), (0.25, (0.494, 0.012, 0.658)), (0.5, (0.798, 0.280, 0.470)),
               (0.75, (0.973, 0.585, 0.254)), (1.0, (0.940, 0.975, 0.131))],
    "magma": [(0.0, (0.001, 0.000, 0.014)), (0.25, (0.316, 0.071, 0.485)), (0.5, (0.716, 0.215, 0.475)),
              (0.75, (0.987, 0.535, 0.382)), (1.0, (0.987, 0.991, 0.750))],
    "blues": [(0.0, (0.969, 0.984, 1.000)), (0.5, (0.420, 0.682, 0.839)), (1.0, (0.031, 0.188, 0.420))],
}
if a.cmap in CMAPS:   # same map for grounded ice; floating ice slightly tinted cyan to stay distinct
    STOPS_GROUNDED = [(p, tuple(c ** 2.2 for c in col)) for p, col in CMAPS[a.cmap]]   # sRGB -> linear
    STOPS_FLOATING = [(p, tuple(0.75 * c + 0.25 * t for c, t in zip(col, (0.3, 0.8, 0.9))))
                      for p, col in STOPS_GROUNDED]
LIGHT_BG = a.background in ("grey", "white")
M_GROUND = velocity_material("grounded_ice", STOPS_GROUNDED, 0.8)
M_FLOAT = velocity_material("floating_ice", STOPS_FLOATING, 0.7)
M_LEG = velocity_material("legend", STOPS_GROUNDED, 0.5, legend=True)
M_WATER = material("ocean", (0.20, 0.60, 0.72), 0.1, alpha=a.ocean_alpha)
M_ROCK = material("bedrock", (0.30, 0.22, 0.12), 0.9)
M_TEXT = material("text", (0.05, 0.07, 0.1) if LIGHT_BG else (1, 1, 1), emit=0.0 if LIGHT_BG else 1.0)
M_GL = material("grounding_line", (0.02, 0.02, 0.02), 0.6)
M_ROCKLINE = material("bedrock_line", (0.12, 0.07, 0.03), 0.9)

X, Y = np.meshgrid(x, y)
ny, nx = X.shape
IDX = np.arange(ny * nx).reshape(ny, nx)

def block(name, top, bot, mats, vmat=None, bottom=True, cliff=False):
    """Closed volume between bot and top; zero-thickness cells are dropped.
    cliff=True: only cells thick at all 4 corners are kept, edges become vertical walls."""
    zt = top * a.exag * SC; zb = bot * a.exag * SC
    th = (zt - zb) > 1e-7
    n = ny * nx
    if vmat is None: vmat = np.zeros((ny, nx), int)
    verts = np.concatenate([np.stack([X.ravel(), Y.ravel(), zt.ravel()], 1),
                            np.stack([X.ravel(), Y.ravel(), zb.ravel()], 1)])
    if cliff:
        keep = th[:-1, :-1] & th[:-1, 1:] & th[1:, 1:] & th[1:, :-1]
    else:
        keep = th[:-1, :-1] | th[:-1, 1:] | th[1:, 1:] | th[1:, :-1]
    q = np.stack([IDX[:-1, :-1], IDX[:-1, 1:], IDX[1:, 1:], IDX[1:, :-1]], -1)[keep]
    fmq = (vmat[:-1, :-1] + vmat[:-1, 1:] + vmat[1:, 1:] + vmat[1:, :-1] >= 2)[keep].astype(int)
    faces, fm = ([q, q[:, ::-1] + n], [fmq, fmq]) if bottom else ([q], [fmq])
    def wall(a0, a1):
        faces.append(np.stack([a0, a1, a1 + n, a0 + n], -1))
        fm.append(np.maximum(vmat.ravel()[a0], vmat.ravel()[a1]))
    if cliff:   # walls on every edge bordering the kept area
        kp = np.pad(keep, 1)
        j, i = np.nonzero(kp[:-1, 1:-1] ^ kp[1:, 1:-1]); wall(IDX[j, i], IDX[j, i + 1])
        j, i = np.nonzero(kp[1:-1, :-1] ^ kp[1:-1, 1:]); wall(IDX[j, i], IDX[j + 1, i])
    else:       # walls on the 4 sides of the domain only
        for line in (np.s_[0, :], np.s_[-1, :], np.s_[:, 0], np.s_[:, -1]):
            li, lt = IDX[line], th[line]
            k = lt[:-1] | lt[1:]
            wall(li[:-1][k], li[1:][k])
    F = np.concatenate(faces); FM = np.concatenate(fm).astype(np.int32)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts.tolist(), [], F.tolist())
    for m in mats: me.materials.append(m)
    me.polygons.foreach_set("material_index", FM)
    me.update()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    return ob

block("bedrock", Bsoc, np.full_like(Bsoc, floor), [M_ROCK])
block("ocean", wat_top, wat_bot, [M_WATER], bottom=False)  # no bottom face: less milky
og = block("ice", ice_top, ice_bot, [M_GROUND, M_FLOAT], vmat=floating.astype(int), cliff=True)
att = og.data.attributes.new("velocity", "FLOAT", "POINT")
att.data.foreach_set("value", np.concatenate([vel.ravel(), vel.ravel()]).astype(np.float32))

def curve(name, polylines, radius, mat):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"; cu.bevel_depth = radius; cu.use_fill_caps = True
    for pts in polylines:
        sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
        sp.points.foreach_set("co", np.c_[pts, np.ones(len(pts))].ravel().astype(np.float32))
    cu.materials.append(mat)
    ob = bpy.data.objects.new(name, cu); scene.collection.objects.link(ob)

# dark line along the top of the bedrock on the 4 cut faces
zb = Bsoc * a.exag * SC; o = 0.004
curve("bedrock_line", [
    np.c_[X[0], Y[0] - o, zb[0]], np.c_[X[-1], Y[-1] + o, zb[-1]],
    np.c_[X[:, 0] - o, Y[:, 0], zb[:, 0]], np.c_[X[:, -1] + o, Y[:, -1], zb[:, -1]]],
    0.01, M_ROCKLINE)

# ---------- camera, light, world ----------
W, L = x[-1], y[-1]
tgt = bpy.data.objects.new("target", None); scene.collection.objects.link(tgt)
tgt.location = (W / 2, L / 2, 0)
cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
scene.collection.objects.link(cam); scene.camera = cam
cam.data.lens = 40
cam.location = (W * 1.5, -L * 1.1, W * 0.95)
if a.zoom:   # whole block, distance from the largest dimension
    M = max(W, L)
    cam.location = (W / 2 + M * 1.05, L / 2 - M * 1.45, M * 1.15)
if a.view == "top":   # orthographic camera straight above the block
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = max(W, L * a.res[0] / a.res[1]) * 1.04
    cam.location = (W / 2, L / 2, 50.0)
    cam.data.clip_end = 200.0
else:
    c = cam.constraints.new("TRACK_TO"); c.target = tgt
    c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"

if a.view == "top":   # grounding line = Mk boundary (marching squares on Mk == 0)
    g = (Mk == 0).astype(int)
    case = g[:-1, :-1] + 2 * g[:-1, 1:] + 4 * g[1:, 1:] + 8 * g[1:, :-1]
    zc = np.maximum.reduce([ice_top[:-1, :-1], ice_top[:-1, 1:], ice_top[1:, 1:], ice_top[1:, :-1],
                            np.full(case.shape, sl)]) * a.exag * SC + 0.01
    xm = (X[:-1, :-1] + X[:-1, 1:]) / 2; ym = (Y[:-1, :-1] + Y[1:, :-1]) / 2
    x0, x1, y0, y1 = X[:-1, :-1], X[:-1, 1:], Y[:-1, :-1], Y[1:, :-1]
    E = [lambda: (xm, y0), lambda: (x1, ym), lambda: (xm, y1), lambda: (x0, ym)]  # bottom, right, top, left
    TABLE = {1: [(3, 0)], 2: [(0, 1)], 3: [(3, 1)], 4: [(1, 2)], 5: [(3, 0), (1, 2)], 6: [(0, 2)],
             7: [(3, 2)], 8: [(2, 3)], 9: [(0, 2)], 10: [(0, 1), (2, 3)], 11: [(1, 2)], 12: [(1, 3)],
             13: [(0, 1)], 14: [(0, 3)]}
    segs = []
    for k, pairs in TABLE.items():
        j, i = np.nonzero(case == k)
        for ea, eb in pairs:
            (pxa, pya), (pxb, pyb) = E[ea](), E[eb]()
            pa = np.stack([pxa[j, i], pya[j, i], zc[j, i]], -1); pb = np.stack([pxb[j, i], pyb[j, i], zc[j, i]], -1)
            segs += list(np.stack([pa, pb], 1))
    if segs: curve("grounding_line", segs, W * 0.0025, M_GL)

sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
scene.collection.objects.link(sun)
sun.data.energy = 3.0
sun.data.color = (1.0, 0.62, 0.38)                             # sunset light
sun.rotation_euler = (math.radians(80), 0, math.radians(35))  # sun 10 deg above the horizon

world = bpy.data.worlds.new("world"); scene.world = world
try: world.use_nodes = True
except Exception: pass
bg = world.node_tree.nodes["Background"]
sky = world.node_tree.nodes.new("ShaderNodeTexSky")
try: sky.sun_disc = False
except Exception: pass
for prop, val in (("sun_elevation", math.radians(10)), ("sun_rotation", math.radians(125))):
    try: setattr(sky, prop, val)
    except Exception: pass
world.node_tree.links.new(sky.outputs["Color"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 0.25
# background seen by the camera (the sky still lights the scene)
BACKGROUNDS = {"grey": ((0.50, 0.53, 0.57), (0.90, 0.91, 0.93)),
               "white": ((1.0, 1.0, 1.0), (1.0, 1.0, 1.0)),
               "night": ((0.01, 0.015, 0.03), (0.06, 0.09, 0.15)),
               "charcoal": ((0.035, 0.035, 0.04), (0.13, 0.13, 0.14))}
if a.background in BACKGROUNDS:
    nt = world.node_tree
    lp = nt.nodes.new("ShaderNodeLightPath"); tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); ramp = nt.nodes.new("ShaderNodeValToRGB")
    bg2 = nt.nodes.new("ShaderNodeBackground"); mix = nt.nodes.new("ShaderNodeMixShader")
    lo, hi = BACKGROUNDS[a.background]
    ramp.color_ramp.elements[0].color = (*lo, 1); ramp.color_ramp.elements[1].color = (*hi, 1)
    bg2.inputs["Strength"].default_value = 1.3 if a.background == "white" else 1.0
    nt.links.new(tc.outputs["Window"], sep.inputs[0])
    nt.links.new(sep.outputs["Y"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg2.inputs["Color"])
    nt.links.new(bg.outputs[0], mix.inputs[1]); nt.links.new(bg2.outputs[0], mix.inputs[2])
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(mix.outputs[0], nt.nodes["World Output"].inputs["Surface"])

# ---------- overlay (attached to the camera): year, velocity legend, site ----------
dist = 5.0
hw = dist * 18 / cam.data.lens; hh = hw * a.res[1] / a.res[0]
def label(txt, xpos, ypos, size, align="CENTER"):
    c = bpy.data.curves.new("label", "FONT"); c.body = txt; c.size = size; c.align_x = align
    o = bpy.data.objects.new("label", c); scene.collection.objects.link(o)
    o.data.materials.append(M_TEXT); o.parent = cam; o.location = (xpos, ypos, -dist)
label(f"{year:+.0f} yr", -hw * 0.92, hh * 0.78, hh * 0.12, align="LEFT")

lx0, lx1, ly, lh = hw * 0.30, hw * 0.88, hh * 0.80, hh * 0.05
me = bpy.data.meshes.new("legend_bar")
me.from_pydata([(lx0, ly, -dist), (lx1, ly, -dist), (lx1, ly + lh, -dist), (lx0, ly + lh, -dist)], [], [(0, 1, 2, 3)])
me.materials.append(M_LEG)
bar = bpy.data.objects.new("legend_bar", me); scene.collection.objects.link(bar); bar.parent = cam
for k in range(int(np.ceil(np.log10(VMIN))), int(np.floor(np.log10(VMAX))) + 1):   # one tick per decade
    v = 10.0 ** k
    f = np.log10(v / VMIN) / np.log10(VMAX / VMIN)
    label(f"{v:g}", lx0 + f * (lx1 - lx0), ly - lh * 1.4, hh * 0.05)
label("Surface velocity (m/yr)", (lx0 + lx1) / 2, ly + lh * 1.5, hh * 0.055)
# semi-transparent dark box behind the legend
p = hh * 0.04
bx0, bx1, by0, by1 = lx0 - 2 * p, lx1 + 2 * p, ly - lh * 1.4 - p * 1.2, ly + lh * 1.5 + hh * 0.055 + p
me = bpy.data.meshes.new("legend_box")
me.from_pydata([(bx0, by0, -dist - 0.01), (bx1, by0, -dist - 0.01), (bx1, by1, -dist - 0.01),
                (bx0, by1, -dist - 0.01)], [], [(0, 1, 2, 3)])
me.materials.append(material("legend_box", (0.0, 0.0, 0.0) if not LIGHT_BG else (1, 1, 1), 1.0, alpha=0.55))
box = bpy.data.objects.new("legend_box", me); scene.collection.objects.link(box); box.parent = cam

if a.view == "top":   # no text or legend on the top view
    for o in [o for o in scene.objects if o.parent == cam]:
        bpy.data.objects.remove(o, do_unlink=True)

scene.view_settings.view_transform = "Standard"   # keeps colours from washing out
if a.out:
    scene.render.filepath = a.out
    bpy.ops.render.render(write_still=True)
    print("written:", a.out)
else:   # navigable 3D view through the camera: F12 renders exactly what you see
    bpy.context.view_layer.update()
    mw = cam.matrix_world.copy()
    cam.constraints.clear()            # free camera, keeping its current framing
    cam.matrix_world = mw
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            sp = area.spaces.active
            sp.shading.type = "MATERIAL"
            sp.clip_start, sp.clip_end = 0.01, 1000.0
            sp.region_3d.view_perspective = "CAMERA"
            sp.lock_camera = True      # navigating moves the camera
    print("Ready: wheel = zoom, middle-click = orbit, Shift + middle-click = pan, F12 = Cycles render")
