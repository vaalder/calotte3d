# Builds an ice-sheet simulation (NetCDF) as a 3D block diagram in Blender.
#   Interactive (ncview-like side panel, key N, tab "Calotte"):
#       blender -P render_frame.py -- --nc run.nc
#   Render one image:
#       blender -b -P render_frame.py -- --nc run.nc --year 0 --var Umag --out img.png
# Expected NetCDF variables: time, x, y, lat, lon, sealevel, H, S, B, Bsoc, Mk (+ any (time, y, x) field to plot)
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
ap.add_argument("--var", default="Umag", help="variable drawn on the ice surface")
ap.add_argument("--vmin", type=float, default=None, help="bottom of the colour bar (default: depends on --var)")
ap.add_argument("--vmax", type=float, default=None, help="top of the colour bar (default: depends on --var)")
ap.add_argument("--log", action=argparse.BooleanOptionalAction, default=None, help="log colour scale")
ap.add_argument("--cmap", default=None, help="colour map: default, viridis, plasma, magma, blues, RdBu")
ap.add_argument("--exag", type=float, default=50, help="vertical exaggeration")
ap.add_argument("--grounding-line", action=argparse.BooleanOptionalAction, default=True,
                help="draw the grounding line (Mk boundary) on the ice")
ap.add_argument("--out", default=None, help="image to write; omitted = interactive mode")
ap.add_argument("--res", type=int, nargs=2, default=[1280, 720])
ap.add_argument("--samples", type=int, default=128)
ap.add_argument("--stride", type=int, default=1, help="keep one grid point out of N")
ap.add_argument("--background", default="charcoal", choices=["charcoal", "grey", "white", "night", "sky"])
ap.add_argument("--view", default="oblique", choices=["oblique", "top"])
ap.add_argument("--zoom", action="store_true", help="block centred on Dumont d'Urville, out to Mertz Glacier")
ap.add_argument("--center", type=float, nargs=2, metavar=("LAT", "LON"), help="centre of a custom zoom")
ap.add_argument("--size", type=float, nargs="+", default=[500.0], metavar="KM",
                help="size of the --center zoom in km: one value (square) or two (width height)")
ap.add_argument("--xlim", type=float, nargs=2, metavar=("XMIN", "XMAX"), help="zoom in grid coordinates (km)")
ap.add_argument("--ylim", type=float, nargs=2, metavar=("YMIN", "YMAX"), help="zoom in grid coordinates (km)")
ap.add_argument("--margin", type=int, default=5, help="grid cells added beyond Mertz Glacier (--zoom)")
ap.add_argument("--crop", type=int, default=10,
                help="margin (cells) around the max ice extent from --start onwards; -1 = no crop")
ap.add_argument("--start", type=float, default=-25000, help="first year used by --crop")
ap.add_argument("--ocean-alpha", type=float, default=0.3, help="ocean opacity")
ap.add_argument("--rename", nargs="+", default=[], metavar="NAME=FILEVAR",
                help="variable names of the file, e.g. --rename H=lithk S=usurf Bsoc=topg time=t")
a = ap.parse_args(argv)

# names used by the script -> names in the NetCDF file (changed with --rename)
N = {k: k for k in ("time", "x", "y", "lat", "lon", "sealevel", "H", "S", "B", "Bsoc", "Mk")}
for r in a.rename:
    k, sep, v = r.partition("=")
    if not sep or k not in N:
        sys.exit(f"--rename: expected NAME=FILEVAR with NAME in {', '.join(N)}, got '{r}'")
    N[k] = v

SC = 1e-5     # 1 Blender unit = 100 km
HMIN = 1.0    # ice thickness threshold (m)
SITE = (-66.6628, 140.0014)    # Dumont d'Urville (lat, lon): centre of --zoom
MERTZ = (-67.67, 144.75)       # Mertz Glacier: edge of --zoom
GEOM = {N[k] for k in ("S", "B", "Bsoc", "lat", "lon")}   # used for the geometry, not offered as colours
LOG_VARS = {"Umag", "Uslmag"}                    # log scale by default
DIVERGING = {"Hdot", "Bm", "Uxbar_maj", "Uybar_maj"}   # symmetric range + RdBu by default

# =====================================================================================
# Data
# =====================================================================================
D = netCDF4.Dataset(a.nc)
missing = [f"{k} ('{v}')" for k, v in N.items()
           if v not in D.variables and k not in ("sealevel", "lat", "lon")]
if missing:
    sys.exit(f"Variables not found in {a.nc}: {', '.join(missing)}. Use --rename NAME=FILEVAR.")
TIMES = np.ma.filled(D[N["time"]][:], 0).astype(float)
ny_, nx_ = D[N["H"]].shape[1:]
if N["lat"] in D.variables and N["lon"] in D.variables:
    lat = np.ma.filled(D[N["lat"]][:], 0); lon = np.ma.filled(D[N["lon"]][:], 0) % 360
elif a.zoom or a.center:
    sys.exit("--zoom / --center need lat and lon (use --rename lat=... lon=...)")
else:
    lat = np.zeros((ny_, nx_))
def nearest(p):
    dd = (lat - p[0]) ** 2 + ((lon - p[1] % 360) * np.cos(np.radians(p[0]))) ** 2
    return np.unravel_index(np.argmin(dd), dd.shape)
XF = np.asarray(D[N["x"]][:], float); YF = np.asarray(D[N["y"]][:], float)   # full grid (m)
j0, j1, i0, i1 = 0, ny_, 0, nx_
if a.center:      # custom zoom: centre (lat, lon) + size in km
    jc, ic = nearest(a.center)
    sx, sy = (a.size * 2)[:2]
    hx = int(round(sx * 500 / abs(XF[1] - XF[0]))); hy = int(round(sy * 500 / abs(YF[1] - YF[0])))
    j0, j1, i0, i1 = jc - hy, jc + hy + 1, ic - hx, ic + hx + 1
elif a.zoom:      # preset: Dumont d'Urville, out to Mertz Glacier
    js, iS = nearest(SITE); jm, im = nearest(MERTZ)
    h = int(np.ceil(np.hypot(jm - js, im - iS))) + a.margin
    j0, j1, i0, i1 = js - h, js + h + 1, iS - h, iS + h + 1
def to_index(axis, lim):   # grid coordinates (km) -> index range
    k = sorted(int(np.argmin(np.abs(axis - v * 1000))) for v in lim)
    return k[0], k[1] + 1
if a.xlim: i0, i1 = to_index(XF, a.xlim)
if a.ylim: j0, j1 = to_index(YF, a.ylim)
j0, j1, i0, i1 = max(j0, 0), min(j1, ny_), max(i0, 0), min(i1, nx_)
if j1 - j0 < 3 or i1 - i0 < 3:
    sys.exit("The zoom is outside the grid or too small.")
print(f"window: rows {j0}-{j1}, columns {i0}-{i1}")
if a.crop >= 0:   # drop strips far from the ice (max extent from --start onwards)
    sel = np.nonzero(TIMES >= a.start - 1)[0]
    ext = (np.ma.filled(D[N["H"]][sel[0]:, j0:j1, i0:i1], 0) > HMIN).any(0)
    jj, ii = np.nonzero(ext)
    if jj.size:
        r = a.crop
        j0, j1 = j0 + max(jj.min() - r, 0), j0 + min(jj.max() + r + 1, j1 - j0)
        i0, i1 = i0 + max(ii.min() - r, 0), i0 + min(ii.max() + r + 1, i1 - i0)
WIN = (slice(j0, j1, a.stride), slice(i0, i1, a.stride))
x = np.asarray(D[N["x"]][WIN[1]], float); x = (x - x[0]) * SC
y = np.asarray(D[N["y"]][WIN[0]], float); y = (y - y[0]) * SC
X, Y = np.meshgrid(x, y)
ny, nx = X.shape
IDX = np.arange(ny * nx).reshape(ny, nx)
W, L = x[-1], y[-1]

tdim, ydim, xdim = D[N["H"]].dimensions
VARS = [n for n, v in D.variables.items()
        if v.dimensions == (tdim, ydim, xdim) and n not in GEOM]
if a.var not in VARS:
    a.var = "Umag" if "Umag" in VARS else VARS[0]
def units(n):
    return getattr(D[n], "units", "")

def load(it):
    """Reads every field of one time step on the display window."""
    g = lambda n: np.ma.filled(D[n][(it,) + WIN], np.nan).astype(np.float64)
    f = {n: g(n) for n in VARS}
    for n in ("H", "S", "B", "Bsoc", "Mk"):   # geometry, under the script's own names
        f[n] = np.nan_to_num(f[N[n]] if N[n] in f else g(N[n]))
    sl = N["sealevel"]
    f["sl"] = float(np.ma.filled(D[sl][it], 0)) if sl in D.variables else 0.0
    return f

def time_index(year):
    return len(TIMES) - 1 - int(np.argmin(np.abs(TIMES[::-1] - year)))   # last index if duplicated

# =====================================================================================
# Colour maps
# =====================================================================================
def lin(stops):   # sRGB -> linear for Blender colour ramps
    return [(p, tuple(c ** 2.2 for c in col)) for p, col in stops]
CMAPS = {
    # original palette, softened: white -> blue -> purple -> red
    "default": [(p, tuple(0.7 * c + 0.27 for c in col)) for p, col in
                [(0.0, (0.97, 0.97, 0.98)), (0.35, (0.50, 0.72, 1.00)), (0.60, (0.08, 0.28, 0.95)),
                 (0.80, (0.60, 0.00, 0.75)), (1.0, (0.95, 0.05, 0.05))]],
    "viridis": lin([(0.0, (0.267, 0.005, 0.329)), (0.25, (0.229, 0.322, 0.546)), (0.5, (0.128, 0.567, 0.551)),
                    (0.75, (0.369, 0.789, 0.383)), (1.0, (0.993, 0.906, 0.144))]),
    "plasma": lin([(0.0, (0.050, 0.030, 0.528)), (0.25, (0.494, 0.012, 0.658)), (0.5, (0.798, 0.280, 0.470)),
                   (0.75, (0.973, 0.585, 0.254)), (1.0, (0.940, 0.975, 0.131))]),
    "magma": lin([(0.0, (0.001, 0.000, 0.014)), (0.25, (0.316, 0.071, 0.485)), (0.5, (0.716, 0.215, 0.475)),
                  (0.75, (0.987, 0.535, 0.382)), (1.0, (0.987, 0.991, 0.750))]),
    "blues": lin([(0.0, (0.969, 0.984, 1.000)), (0.5, (0.420, 0.682, 0.839)), (1.0, (0.031, 0.188, 0.420))]),
    "RdBu": lin([(0.0, (0.403, 0.000, 0.121)), (0.25, (0.839, 0.376, 0.302)), (0.5, (0.969, 0.969, 0.969)),
                 (0.75, (0.263, 0.576, 0.765)), (1.0, (0.020, 0.188, 0.380))]),
}

def set_ramp(ramp, stops):
    el = ramp.color_ramp.elements
    while len(el) > 2:
        el.remove(el[-1])
    el[0].position, el[0].color = stops[0][0], (*stops[0][1], 1)
    el[1].position, el[1].color = stops[-1][0], (*stops[-1][1], 1)
    for pos, col in stops[1:-1]:
        e = el.new(pos); e.color = (*col, 1)

def auto_range(f, var, log):
    v = f[var][f["H"] > HMIN] if (f["H"] > HMIN).any() else f[var].ravel()
    v = v[np.isfinite(v)]
    if log: v = v[v > 0]
    if v.size == 0: return (1.0, 10.0)
    lo, hi = np.percentile(v, [2, 98])
    if var in DIVERGING and not log:
        m = max(abs(lo), abs(hi)) or 1.0; return (-m, m)
    if hi <= lo: hi = lo + 1.0
    return (float(lo), float(hi))

def default_style(var, f):
    """(vmin, vmax, log, cmap) used when a variable is selected."""
    if var in LOG_VARS: return (1.0, 3000.0, True, "default")
    lo, hi = auto_range(f, var, False)
    return (lo, hi, False, "RdBu" if var in DIVERGING else "viridis")

# =====================================================================================
# Scene: materials, world, camera (built once)
# =====================================================================================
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
scene.view_settings.view_transform = "Standard"   # keeps colours from washing out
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

def math_node(nt, op, name, v1=None):
    n = nt.nodes.new("ShaderNodeMath"); n.operation = op; n.name = name
    if v1 is not None: n.inputs[1].default_value = v1
    return n

def colour_material():
    """Ice material: attribute -> (log10) -> map range -> colour ramp. Everything is set by update_colour()."""
    m = material("ice", (1, 1, 1), 0.8)
    nt = m.node_tree
    at = nt.nodes.new("ShaderNodeAttribute"); at.name = "attr"
    mx = math_node(nt, "MAXIMUM", "pos", 1e-9)
    lg = math_node(nt, "LOGARITHM", "log", 10.0)
    k_lin = math_node(nt, "MULTIPLY", "k_lin"); k_log = math_node(nt, "MULTIPLY", "k_log")
    add = math_node(nt, "ADD", "sum")
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.name = "map"; mr.clamp = True
    rp = nt.nodes.new("ShaderNodeValToRGB"); rp.name = "ramp"
    nt.links.new(at.outputs["Fac"], mx.inputs[0]); nt.links.new(mx.outputs[0], lg.inputs[0])
    nt.links.new(at.outputs["Fac"], k_lin.inputs[0]); nt.links.new(lg.outputs[0], k_log.inputs[0])
    nt.links.new(k_lin.outputs[0], add.inputs[0]); nt.links.new(k_log.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], mr.inputs["Value"]); nt.links.new(mr.outputs["Result"], rp.inputs["Fac"])
    nt.links.new(rp.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m

def legend_material():
    m = material("legend", (0, 0, 0), 0.5)
    nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord"); sp = nt.nodes.new("ShaderNodeSeparateXYZ")
    rp = nt.nodes.new("ShaderNodeValToRGB"); rp.name = "ramp"
    nt.links.new(tc.outputs["Generated"], sp.inputs[0]); nt.links.new(sp.outputs["X"], rp.inputs["Fac"])
    p = nt.nodes["Principled BSDF"]
    nt.links.new(rp.outputs["Color"], p.inputs["Emission Color"]); p.inputs["Emission Strength"].default_value = 1.0
    return m

LIGHT_BG = a.background in ("grey", "white")
M_ICE = colour_material()
M_LEG = legend_material()
M_WATER = material("ocean", (0.20, 0.60, 0.72), 0.1, alpha=a.ocean_alpha)
M_ROCK = material("bedrock", (0.30, 0.22, 0.12), 0.9)
M_TEXT = material("text", (0.05, 0.07, 0.1) if LIGHT_BG else (1, 1, 1), emit=0.0 if LIGHT_BG else 1.0)
M_GL = material("grounding_line", (0.02, 0.02, 0.02), 0.6)
M_ROCKLINE = material("bedrock_line", (0.12, 0.07, 0.03), 0.9)
M_BOX = material("legend_box", (1, 1, 1) if LIGHT_BG else (0, 0, 0), 1.0, alpha=0.55)

def collection(name):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in scene.collection.children: scene.collection.children.link(c)
    return c
GEO = collection("calotte_geometry"); OVL = collection("calotte_overlay")

def clear(coll):
    for o in list(coll.objects):
        data = o.data; bpy.data.objects.remove(o, do_unlink=True)
        if data is not None and data.users == 0:
            (bpy.data.meshes if isinstance(data, bpy.types.Mesh) else bpy.data.curves).remove(data)

# camera
tgt = bpy.data.objects.new("target", None); scene.collection.objects.link(tgt)
tgt.location = (W / 2, L / 2, 0)
cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
scene.collection.objects.link(cam); scene.camera = cam
cam.data.lens = 40
M_ = max(W, L)
cam.location = (W / 2 + M_ * 1.05, L / 2 - M_ * 1.45, M_ * 1.15)
if a.view == "top":   # orthographic camera straight above the block
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = max(W, L * a.res[0] / a.res[1]) * 1.04
    cam.location = (W / 2, L / 2, 50.0)
    cam.data.clip_end = 200.0
else:
    c = cam.constraints.new("TRACK_TO"); c.target = tgt
    c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"

# light and world
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
scene.collection.objects.link(sun)
sun.data.energy = 3.0
sun.data.color = (1.0, 0.62, 0.38)                             # sunset light
sun.rotation_euler = (math.radians(80), 0, math.radians(35))  # sun 10 deg above the horizon
world = bpy.data.worlds.new("world"); scene.world = world
try: world.use_nodes = True
except Exception: pass
nt = world.node_tree
bg = nt.nodes["Background"]
sky = nt.nodes.new("ShaderNodeTexSky")
try: sky.sun_disc = False
except Exception: pass
for prop, val in (("sun_elevation", math.radians(10)), ("sun_rotation", math.radians(125))):
    try: setattr(sky, prop, val)
    except Exception: pass
nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 0.25
BACKGROUNDS = {"grey": ((0.50, 0.53, 0.57), (0.90, 0.91, 0.93)),
               "white": ((1.0, 1.0, 1.0), (1.0, 1.0, 1.0)),
               "night": ((0.01, 0.015, 0.03), (0.06, 0.09, 0.15)),
               "charcoal": ((0.035, 0.035, 0.04), (0.13, 0.13, 0.14))}
if a.background in BACKGROUNDS:   # background seen by the camera (the sky still lights the scene)
    lp = nt.nodes.new("ShaderNodeLightPath"); tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); ramp = nt.nodes.new("ShaderNodeValToRGB")
    bg2 = nt.nodes.new("ShaderNodeBackground"); mix = nt.nodes.new("ShaderNodeMixShader")
    lo, hi = BACKGROUNDS[a.background]
    ramp.color_ramp.elements[0].color = (*lo, 1); ramp.color_ramp.elements[1].color = (*hi, 1)
    bg2.inputs["Strength"].default_value = 1.3 if a.background == "white" else 1.0
    nt.links.new(tc.outputs["Window"], sep.inputs[0]); nt.links.new(sep.outputs["Y"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg2.inputs["Color"])
    nt.links.new(bg.outputs[0], mix.inputs[1]); nt.links.new(bg2.outputs[0], mix.inputs[2])
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(mix.outputs[0], nt.nodes["World Output"].inputs["Surface"])

# =====================================================================================
# Geometry (rebuilt when the time step or the exaggeration changes)
# =====================================================================================
def block(name, top, bot, mat, exag, bottom=True, cliff=False):
    """Closed volume between bot and top; zero-thickness cells are dropped.
    cliff=True: only cells thick at all 4 corners are kept, edges become vertical walls."""
    zt = top * exag * SC; zb = bot * exag * SC
    th = (zt - zb) > 1e-7
    n = ny * nx
    verts = np.concatenate([np.stack([X.ravel(), Y.ravel(), zt.ravel()], 1),
                            np.stack([X.ravel(), Y.ravel(), zb.ravel()], 1)])
    if cliff:
        keep = th[:-1, :-1] & th[:-1, 1:] & th[1:, 1:] & th[1:, :-1]
    else:
        keep = th[:-1, :-1] | th[:-1, 1:] | th[1:, 1:] | th[1:, :-1]
    q = np.stack([IDX[:-1, :-1], IDX[:-1, 1:], IDX[1:, 1:], IDX[1:, :-1]], -1)[keep]
    faces = [q, q[:, ::-1] + n] if bottom else [q]
    def wall(a0, a1):
        faces.append(np.stack([a0, a1, a1 + n, a0 + n], -1))
    if cliff:   # walls on every edge bordering the kept area
        kp = np.pad(keep, 1)
        j, i = np.nonzero(kp[:-1, 1:-1] ^ kp[1:, 1:-1]); wall(IDX[j, i], IDX[j, i + 1])
        j, i = np.nonzero(kp[1:-1, :-1] ^ kp[1:-1, 1:]); wall(IDX[j, i], IDX[j + 1, i])
    else:       # walls on the 4 sides of the domain only
        for line in (np.s_[0, :], np.s_[-1, :], np.s_[:, 0], np.s_[:, -1]):
            li, lt = IDX[line], th[line]
            k = lt[:-1] | lt[1:]
            wall(li[:-1][k], li[1:][k])
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts.tolist(), [], np.concatenate(faces).tolist())
    me.materials.append(mat)
    me.update()
    ob = bpy.data.objects.new(name, me); GEO.objects.link(ob)
    return ob

def curve(name, polylines, radius, mat, coll):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"; cu.bevel_depth = radius; cu.use_fill_caps = True
    for pts in polylines:
        sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
        sp.points.foreach_set("co", np.c_[pts, np.ones(len(pts))].ravel().astype(np.float32))
    cu.materials.append(mat)
    ob = bpy.data.objects.new(name, cu); coll.objects.link(ob)
    return ob

def grounding_segments(Mk, top, exag):
    """Mk == 0 boundary (marching squares), slightly above the ice surface."""
    g = (Mk == 0).astype(int)
    case = g[:-1, :-1] + 2 * g[:-1, 1:] + 4 * g[1:, 1:] + 8 * g[1:, :-1]
    zc = np.maximum.reduce([top[:-1, :-1], top[:-1, 1:], top[1:, 1:], top[1:, :-1]]) * exag * SC + 0.01
    xm = (X[:-1, :-1] + X[:-1, 1:]) / 2; ym = (Y[:-1, :-1] + Y[1:, :-1]) / 2
    x0, x1, y0, y1 = X[:-1, :-1], X[:-1, 1:], Y[:-1, :-1], Y[1:, :-1]
    E = [(xm, y0), (x1, ym), (xm, y1), (x0, ym)]   # bottom, right, top, left edge midpoints
    TABLE = {1: [(3, 0)], 2: [(0, 1)], 3: [(3, 1)], 4: [(1, 2)], 5: [(3, 0), (1, 2)], 6: [(0, 2)],
             7: [(3, 2)], 8: [(2, 3)], 9: [(0, 2)], 10: [(0, 1), (2, 3)], 11: [(1, 2)], 12: [(1, 3)],
             13: [(0, 1)], 14: [(0, 3)]}
    segs = []
    for k, pairs in TABLE.items():
        j, i = np.nonzero(case == k)
        for ea, eb in pairs:
            pa = np.stack([E[ea][0][j, i], E[ea][1][j, i], zc[j, i]], -1)
            pb = np.stack([E[eb][0][j, i], E[eb][1][j, i], zc[j, i]], -1)
            segs += list(np.stack([pa, pb], 1))
    return segs

STATE = {}

def build_geometry(it, exag, show_gl):
    f = load(it)
    STATE.update(it=it, f=f)
    clear(GEO)
    H, S, B, Bsoc, Mk, sl = f["H"], f["S"], f["B"], f["Bsoc"], f["Mk"], f["sl"]
    ice = H > HMIN
    grounded = ice & (Mk == 0); floating = ice & (Mk != 0)
    free = np.maximum(Bsoc, sl)
    ice_bot = np.where(ice, np.maximum(B, Bsoc), free)
    ice_top = np.maximum(np.where(ice, S, free), ice_bot)
    wat_top = np.where(floating, ice_bot - 10.0, np.where(grounded, Bsoc, np.maximum(sl, Bsoc)))
    floor = np.nanmin(Bsoc) - 500.0
    block("bedrock", Bsoc, np.full_like(Bsoc, floor), M_ROCK, exag)
    block("ocean", wat_top, Bsoc, M_WATER, exag, bottom=False)          # no bottom face: less milky
    og = block("ice", ice_top, ice_bot, M_ICE, exag, cliff=True)
    for n in VARS:   # every plottable field stored on the ice: switching variable is instantaneous
        v = np.nan_to_num(f[n]).ravel().astype(np.float32)
        og.data.attributes.new("v_" + n, "FLOAT", "POINT").data.foreach_set("value", np.concatenate([v, v]))
    zb = Bsoc * exag * SC; o = 0.004
    curve("bedrock_line", [np.c_[X[0], Y[0] - o, zb[0]], np.c_[X[-1], Y[-1] + o, zb[-1]],
                           np.c_[X[:, 0] - o, Y[:, 0], zb[:, 0]], np.c_[X[:, -1] + o, Y[:, -1], zb[:, -1]]],
          0.01, M_ROCKLINE, GEO)
    segs = grounding_segments(Mk, np.maximum(ice_top, sl), exag)
    if segs:
        gl = curve("grounding_line", segs, W * 0.0012, M_GL, GEO)
        gl.hide_viewport = gl.hide_render = not show_gl
    print(f"year {TIMES[it]:.0f}  sea level {sl:.1f} m  grounded {grounded.sum()}  floating {floating.sum()} cells")

# =====================================================================================
# Colours and overlay (year, colour bar) — cheap, updated on every change
# =====================================================================================
DIST = 5.0
HW = DIST * 18 / cam.data.lens; HH = HW * a.res[1] / a.res[0]

def label(txt, xpos, ypos, size, align="CENTER"):
    c = bpy.data.curves.new("label", "FONT"); c.body = txt; c.size = size; c.align_x = align
    o = bpy.data.objects.new("label", c); OVL.objects.link(o)
    o.data.materials.append(M_TEXT); o.parent = cam; o.location = (xpos, ypos, -DIST)

def quad(name, x0, x1, y0, y1, z, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me); OVL.objects.link(o); o.parent = cam

def fmt(v):
    return f"{v:.3g}" if abs(v) < 1e4 else f"{v:.2e}"

def update_colour(var, vmin, vmax, log, cmap):
    nt = M_ICE.node_tree; n = nt.nodes
    n["attr"].attribute_name = "v_" + var
    n["k_lin"].inputs[1].default_value = 0.0 if log else 1.0
    n["k_log"].inputs[1].default_value = 1.0 if log else 0.0
    lo, hi = (np.log10(max(vmin, 1e-9)), np.log10(max(vmax, 1e-9))) if log else (vmin, vmax)
    if hi == lo: hi = lo + 1e-6
    n["map"].inputs["From Min"].default_value = lo; n["map"].inputs["From Max"].default_value = hi
    stops = CMAPS.get(cmap, CMAPS["default"])
    set_ramp(n["ramp"], stops); set_ramp(M_LEG.node_tree.nodes["ramp"], stops)

    clear(OVL)
    if a.view == "top": return
    label(f"{TIMES[STATE['it']]:+.0f} yr", -HW * 0.92, HH * 0.78, HH * 0.12, align="LEFT")
    lx0, lx1, ly, lh = HW * 0.30, HW * 0.88, HH * 0.80, HH * 0.05
    quad("legend_bar", lx0, lx1, ly, ly + lh, -DIST, M_LEG)
    if log:
        ticks = [10.0 ** k for k in range(int(np.ceil(lo)), int(np.floor(hi)) + 1)]
        pos = [(np.log10(t) - lo) / (hi - lo) for t in ticks]
    else:
        ticks = list(np.linspace(vmin, vmax, 5)); pos = list(np.linspace(0, 1, 5))
    for t, p_ in zip(ticks, pos):
        label(fmt(t), lx0 + p_ * (lx1 - lx0), ly - lh * 1.4, HH * 0.05)
    u = units(var)
    label(f"{var} ({u})" if u else var, (lx0 + lx1) / 2, ly + lh * 1.5, HH * 0.055)
    p = HH * 0.04
    quad("legend_box", lx0 - 2 * p, lx1 + 2 * p, ly - lh * 1.4 - p * 1.2, ly + lh * 1.5 + HH * 0.055 + p,
         -DIST - 0.01, M_BOX)

# =====================================================================================
# First build
# =====================================================================================
it0 = a.index % len(TIMES) if a.index is not None else time_index(a.year)
build_geometry(it0, a.exag, a.grounding_line)
d_vmin, d_vmax, d_log, d_cmap = default_style(a.var, STATE["f"])
START = dict(var=a.var,
             vmin=a.vmin if a.vmin is not None else d_vmin,
             vmax=a.vmax if a.vmax is not None else d_vmax,
             log=a.log if a.log is not None else d_log,
             cmap=a.cmap if a.cmap in CMAPS else d_cmap)
update_colour(**START)

if a.out:   # ---------------- render one image and stop ----------------
    scene.render.filepath = a.out
    bpy.ops.render.render(write_still=True)
    print("written:", a.out)

else:       # ---------------- interactive: ncview-like side panel ----------------
    BUSY = [False]   # blocks update callbacks while several properties are set at once
    PLAY = [False]

    def props(ctx=None):
        return (ctx or bpy.context).scene.calotte

    def on_colour(self, ctx):
        if not BUSY[0]: update_colour(self.var, self.vmin, self.vmax, self.log, self.cmap)

    def on_var(self, ctx):
        if BUSY[0]: return
        BUSY[0] = True
        self.vmin, self.vmax, self.log, self.cmap = default_style(self.var, STATE["f"])
        BUSY[0] = False
        on_colour(self, ctx)

    def on_geometry(self, ctx):
        if BUSY[0]: return
        build_geometry(self.time_index, self.exag, self.grounding_line)
        on_colour(self, ctx)

    def on_gl(self, ctx):
        o = GEO.objects.get("grounding_line")
        if o: o.hide_viewport = o.hide_render = not self.grounding_line

    def on_ocean(self, ctx):
        M_WATER.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = self.ocean_alpha

    class CalotteProps(bpy.types.PropertyGroup):
        var: bpy.props.EnumProperty(name="Variable", items=[(n, n, units(n)) for n in VARS], update=on_var)
        time_index: bpy.props.IntProperty(name="Step", min=0, max=len(TIMES) - 1, update=on_geometry)
        vmin: bpy.props.FloatProperty(name="Min", update=on_colour)
        vmax: bpy.props.FloatProperty(name="Max", update=on_colour)
        log: bpy.props.BoolProperty(name="Log scale", update=on_colour)
        cmap: bpy.props.EnumProperty(name="Colour map", items=[(k, k, "") for k in CMAPS], update=on_colour)
        exag: bpy.props.FloatProperty(name="Vertical exaggeration", min=1, max=500, update=on_geometry)
        ocean_alpha: bpy.props.FloatProperty(name="Ocean opacity", min=0, max=1, update=on_ocean)
        grounding_line: bpy.props.BoolProperty(name="Grounding line", update=on_gl)

    class CALOTTE_OT_step(bpy.types.Operator):
        """Previous / next time step"""
        bl_idname = "calotte.step"; bl_label = "Step"
        delta: bpy.props.IntProperty(default=1)
        def execute(self, ctx):
            p = props(ctx); p.time_index = (p.time_index + self.delta) % len(TIMES)
            return {"FINISHED"}

    class CALOTTE_OT_auto(bpy.types.Operator):
        """Set min / max from the values on the ice at this time step"""
        bl_idname = "calotte.auto_range"; bl_label = "Auto range"
        def execute(self, ctx):
            p = props(ctx); lo, hi = auto_range(STATE["f"], p.var, p.log)
            BUSY[0] = True; p.vmin, p.vmax = lo, hi; BUSY[0] = False
            on_colour(p, ctx); return {"FINISHED"}

    def tick():
        if not PLAY[0]: return None
        p = props(); p.time_index = (p.time_index + 1) % len(TIMES)
        return 0.3

    class CALOTTE_OT_play(bpy.types.Operator):
        """Play / pause through the time steps"""
        bl_idname = "calotte.play"; bl_label = "Play"
        def execute(self, ctx):
            PLAY[0] = not PLAY[0]
            if PLAY[0]: bpy.app.timers.register(tick, first_interval=0.1)
            return {"FINISHED"}

    class CALOTTE_PT_panel(bpy.types.Panel):
        bl_label = "Calotte"; bl_space_type = "VIEW_3D"; bl_region_type = "UI"; bl_category = "Calotte"
        def draw(self, ctx):
            p = props(ctx); l = self.layout
            l.label(text=os.path.basename(a.nc), icon="FILE")
            b = l.box(); b.label(text=f"Time   {TIMES[p.time_index]:+.0f} yr", icon="TIME")
            r = b.row(align=True)
            r.operator("calotte.step", text="", icon="TRIA_LEFT").delta = -1
            r.prop(p, "time_index", text="")
            r.operator("calotte.step", text="", icon="TRIA_RIGHT").delta = 1
            b.operator("calotte.play", text="Pause" if PLAY[0] else "Play", icon="PAUSE" if PLAY[0] else "PLAY")
            b = l.box(); b.label(text="Colour", icon="COLOR")
            b.prop(p, "var")
            r = b.row(align=True); r.prop(p, "vmin"); r.prop(p, "vmax")
            r = b.row(); r.prop(p, "log"); r.operator("calotte.auto_range", text="Auto")
            b.prop(p, "cmap")
            b = l.box(); b.label(text="Display", icon="SCENE_DATA")
            b.prop(p, "exag"); b.prop(p, "ocean_alpha"); b.prop(p, "grounding_line")
            l.label(text="F12: render the camera view")

    for c in (CalotteProps, CALOTTE_OT_step, CALOTTE_OT_auto, CALOTTE_OT_play, CALOTTE_PT_panel):
        bpy.utils.register_class(c)
    bpy.types.Scene.calotte = bpy.props.PointerProperty(type=CalotteProps)
    BUSY[0] = True
    p = scene.calotte
    p.var = START["var"]; p.vmin, p.vmax = START["vmin"], START["vmax"]
    p.log, p.cmap = START["log"], START["cmap"]
    p.time_index, p.exag = it0, a.exag
    p.ocean_alpha, p.grounding_line = a.ocean_alpha, a.grounding_line
    BUSY[0] = False

    # navigable view through the camera: F12 renders exactly what you see
    bpy.context.view_layer.update()
    mw = cam.matrix_world.copy()
    cam.constraints.clear()
    cam.matrix_world = mw
    for area in (bpy.context.screen.areas if bpy.context.screen else []):
        if area.type == "VIEW_3D":
            sp = area.spaces.active
            sp.shading.type = "MATERIAL"
            sp.clip_start, sp.clip_end = 0.01, 1000.0
            sp.region_3d.view_perspective = "CAMERA"
            sp.lock_camera = True
            sp.show_region_ui = True      # open the side panel
    def select_tab():                     # select the "Calotte" tab once the UI is drawn
        for win in bpy.context.window_manager.windows:
            for area in win.screen.areas:
                if area.type == "VIEW_3D":
                    for reg in area.regions:
                        if reg.type == "UI":
                            try: reg.active_panel_category = "Calotte"
                            except Exception: pass
                    area.tag_redraw()
        return None
    bpy.app.timers.register(select_tab, first_interval=1.0)
    print("Ready: side panel 'Calotte' (key N). Wheel = zoom, middle-click = orbit, F12 = render")
