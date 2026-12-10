import sys, os, argparse, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "pylibs"))
import numpy as np
import netCDF4
import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--nc", required=True, help="simulation NetCDF file")
ap.add_argument("--year", type=float, default=0, help="date in years (nearest time step is used)")
ap.add_argument("--index", type=int, default=None, help="raw time-step index (overrides --year)")
ap.add_argument("--var", default="Umag", help="variable drawn on the ice surface ('none' = plain ice)")
ap.add_argument("--vmin", type=float, default=None, help="bottom of the colour bar (default: depends on --var)")
ap.add_argument("--vmax", type=float, default=None, help="top of the colour bar (default: depends on --var)")
ap.add_argument("--log", action=argparse.BooleanOptionalAction, default=None, help="log colour scale")
ap.add_argument("--cmap", default=None, help="colour map: default, viridis, plasma, magma, blues, RdBu, Crameri maps (batlow, vik, ...), cmocean maps (cmo.thermal, ...)")
ap.add_argument("--reverse", action=argparse.BooleanOptionalAction, default=False, help="invert the colour map")
ap.add_argument("--cstep", type=float, default=0,
                help="width of the colour classes (decades in log scale); 0 = continuous colour bar")
ap.add_argument("--exag", type=float, default=50, help="vertical exaggeration")
ap.add_argument("--grounding-line", action=argparse.BooleanOptionalAction, default=True,
                help="draw the grounding line (Mk boundary) on the ice")
ap.add_argument("--ice", action=argparse.BooleanOptionalAction, default=True,
                help="show the ice (--no-ice: bedrock and sea level only)")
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
ap.add_argument("--window", type=int, nargs=4, metavar=("ROW0", "ROW1", "COL0", "COL1"),
                help="part of the grid drawn, as file indices (set by the Crop button of the panel)")
ap.add_argument("--margin", type=int, default=5, help="grid cells added beyond Mertz Glacier (--zoom)")
ap.add_argument("--crop", type=int, default=10,
                help="margin (cells) around the max ice extent from --start onwards; -1 = no crop")
ap.add_argument("--start", type=float, default=-25000, help="first year used by --crop")
ap.add_argument("--ocean-alpha", type=float, default=0.3, help="ocean opacity")
ap.add_argument("--rename", nargs="+", default=[], metavar="NAME=FILEVAR",
                help="variable names of the file, e.g. --rename H=lithk S=usurf Bsoc=topg time=t")
ap.add_argument("--grid", action=argparse.BooleanOptionalAction, default=False,
                help="draw the model grid (dx, dy) on the ice")
ap.add_argument("--contours", type=float, default=0, metavar="M",
                help="contour lines of the ice surface every M metres (0 = none)")
ap.add_argument("--bathymetry", action=argparse.BooleanOptionalAction, default=False,
                help="colour the bedrock below sea level by depth")
ap.add_argument("--scale-bar", action=argparse.BooleanOptionalAction, default=False,
                help="scale bar (km) and north arrow (north needs lat/lon)")
ap.add_argument("--sun-elev", type=float, default=10, help="sun height above the horizon (degrees)")
ap.add_argument("--sun-az", type=float, default=35, help="sun direction (degrees)")
ap.add_argument("--sun-energy", type=float, default=3, help="sun strength")
ap.add_argument("--nc2", default=None, help="second NetCDF file (same grid) for differences")
ap.add_argument("--year2", type=float, default=0, help="date in years used in the second file")
ap.add_argument("--index2", type=int, default=None, help="time-step index used in the second file")
ap.add_argument("--diff", action=argparse.BooleanOptionalAction, default=False,
                help="draw the difference between the two files (needs --nc2)")
ap.add_argument("--diff-surface", default="A", choices=["A", "B"], help="file whose geometry is drawn")
ap.add_argument("--diff-order", default="A-B", choices=["A-B", "B-A"], help="sign of the difference")
ap.add_argument("--video", default=None, metavar="DIR",
                help="render a video: one PNG per time step + video.mp4 in DIR (no window)")
ap.add_argument("--first", type=int, default=0, help="first time-step index of the video")
ap.add_argument("--last", type=int, default=-1, help="last time-step index of the video (-1 = last)")
ap.add_argument("--step", type=int, default=1, help="keep one time step out of N in the video")
ap.add_argument("--fps", type=int, default=10, help="frames per second of the video")
ap.add_argument("--view-file", default=None, help="camera and sun saved by the panel (JSON)")
ap.add_argument("--pin", nargs="+", action="append", default=[], metavar="NAME LAT LON [#RRGGBB]",
                help="marker at a point given by latitude / longitude (degrees, south / west negative), optional colour")
ap.add_argument("--pin-xy", nargs="+", action="append", default=[], metavar="NAME X Y [#RRGGBB]",
                help="marker at a point given in grid coordinates (km), optional colour")
ap.add_argument("--legend-pos", default="tr", choices=["tl", "tr", "bl", "br"],
                help="corner of the colour bar of the variable (t/b = top/bottom, l/r = left/right)")
ap.add_argument("--section", type=float, nargs="+", default=None, metavar="X Y",
                help="vertical cut along this line or broken line: X0 Y0 X1 Y1 [X2 Y2 ...] (grid coordinates, km)")
ap.add_argument("--face-view", action="store_true",
                help="orthographic camera facing the --section, framed on it")
ap.add_argument("--section-side", type=int, default=0, choices=[-1, 0, 1],
                help="side of the line removed by --section (0 = the side facing the camera)")
a = ap.parse_args(argv)
OPT = dict(grid=a.grid, contours=a.contours, bathymetry=a.bathymetry, scale_bar=a.scale_bar)
DIFF = dict(on=a.diff and bool(a.nc2), surface=a.diff_surface, order=a.diff_order, it2=0)

N = {k: k for k in ("time", "x", "y", "lat", "lon", "sealevel", "H", "S", "B", "Bsoc", "Mk")}
for r in a.rename:
    k, sep, v = r.partition("=")
    if not sep or k not in N:
        sys.exit(f"--rename: expected NAME=FILEVAR with NAME in {', '.join(N)}, got '{r}'")
    N[k] = v

SC = 1e-5
HMIN = 1.0
RHO_I, RHO_W = 917.0, 1028.0
SITE = (-66.6628, 140.0014)
MERTZ = (-67.67, 144.75)
GEOM = {N[k] for k in ("S", "B", "Bsoc", "lat", "lon")}
LOG_VARS = {"Umag", "Uslmag"}
DIVERGING = {"Hdot", "Bm", "Uxbar_maj", "Uybar_maj"}

D = netCDF4.Dataset(a.nc)
missing = [f"{k} ('{v}')" for k, v in N.items()
           if v not in D.variables and k not in ("time", "sealevel", "lat", "lon", "B", "Mk")]
if missing:
    sys.exit(f"Variables not found in {a.nc}: {', '.join(missing)}. Use --rename NAME=FILEVAR.")
HAS_T = D[N["H"]].ndim == 3

def times_of(ds):
    if ds[N["H"]].ndim != 3: return np.zeros(1)
    if N["time"] in ds.variables: return np.ma.filled(ds[N["time"]][:], 0).astype(float)
    return np.arange(ds[N["H"]].shape[0], dtype=float)
TIMES = times_of(D)

D2 = None
if a.nc2:
    D2 = netCDF4.Dataset(a.nc2)
    miss2 = [v for k, v in N.items() if v not in D2.variables and k in ("H", "S", "Bsoc")]
    if miss2:
        sys.exit(f"Variables not found in {a.nc2}: {', '.join(miss2)}.")
    if D2[N["H"]].shape[-2:] != D[N["H"]].shape[-2:]:
        sys.exit(f"--nc2: the two files must have the same grid ({D[N['H']].shape[-2:]} vs {D2[N['H']].shape[-2:]}).")
    TIMES2 = times_of(D2)

def read(n, it, win, ds=None):
    """Field n on the window, at time step it if the variable has a time dimension."""
    v = (ds or D)[n]
    f = v[(it,) + win] if v.ndim == 3 else v[win]
    return f[..., ::-1 if FLIP[0] else 1, ::-1 if FLIP[1] else 1]

ny_, nx_ = D[N["H"]].shape[-2:]
if N["lat"] in D.variables and N["lon"] in D.variables:
    lat = np.ma.filled(D[N["lat"]][:], 0); lon = np.ma.filled(D[N["lon"]][:], 0) % 360
elif a.zoom or a.center:
    sys.exit("--zoom / --center need lat and lon (use --rename lat=... lon=...)")
else:
    lat = np.zeros((ny_, nx_))
def nearest(p):
    dd = (lat - p[0]) ** 2 + ((lon - p[1] % 360) * np.cos(np.radians(p[0]))) ** 2
    return np.unravel_index(np.argmin(dd), dd.shape)
XF = np.asarray(D[N["x"]][:], float); YF = np.asarray(D[N["y"]][:], float)
j0, j1, i0, i1 = 0, ny_, 0, nx_
if a.center:
    jc, ic = nearest(a.center)
    sx, sy = (a.size * 2)[:2]
    hx = int(round(sx * 500 / abs(XF[1] - XF[0]))); hy = int(round(sy * 500 / abs(YF[1] - YF[0])))
    j0, j1, i0, i1 = jc - hy, jc + hy + 1, ic - hx, ic + hx + 1
elif a.zoom:
    js, iS = nearest(SITE); jm, im = nearest(MERTZ)
    h = int(np.ceil(np.hypot(jm - js, im - iS))) + a.margin
    j0, j1, i0, i1 = js - h, js + h + 1, iS - h, iS + h + 1
def to_index(axis, lim):
    k = sorted(int(np.argmin(np.abs(axis - v * 1000))) for v in lim)
    return k[0], k[1] + 1
if a.xlim: i0, i1 = to_index(XF, a.xlim)
if a.ylim: j0, j1 = to_index(YF, a.ylim)
if a.window: j0, j1, i0, i1 = a.window
j0, j1, i0, i1 = max(j0, 0), min(j1, ny_), max(i0, 0), min(i1, nx_)
if j1 - j0 < 3 or i1 - i0 < 3:
    sys.exit("The zoom is outside the grid or too small.")
print(f"window: rows {j0}-{j1}, columns {i0}-{i1}")
if a.crop >= 0 and not a.window:
    sel = np.nonzero(TIMES >= a.start - 1)[0]
    hw = D[N["H"]][sel[0]:, j0:j1, i0:i1] if HAS_T else D[N["H"]][j0:j1, i0:i1][None]
    ext = (np.ma.filled(hw, 0) > HMIN).any(0)
    jj, ii = np.nonzero(ext)
    if jj.size:
        r = a.crop
        j0, j1 = j0 + max(jj.min() - r, 0), j0 + min(jj.max() + r + 1, j1 - j0)
        i0, i1 = i0 + max(ii.min() - r, 0), i0 + min(ii.max() + r + 1, i1 - i0)
FLIP = (YF[1] < YF[0], XF[1] < XF[0])
HAS_LL = N["lat"] in D.variables and N["lon"] in D.variables
USER_STRIDE = a.stride

def set_window(j0, j1, i0, i1):
    """Part of the grid that is drawn (file indices); sets the grid globals used everywhere."""
    global WIN, x, y, X, Y, ny, nx, IDX, W, L, LATW, X0F, Y0F, CUR
    s = USER_STRIDE
    if s == 1 and (j1 - j0) * (i1 - i0) > 1e6:
        s = int(np.ceil(np.sqrt((j1 - j0) * (i1 - i0) / 5e5)))
        print(f"large grid: keeping one point out of {s} (choose with --stride)")
    a.stride = s
    WIN = (slice(j0, j1, s), slice(i0, i1, s))
    xf = XF[WIN[1]][::-1 if FLIP[1] else 1]; yf = YF[WIN[0]][::-1 if FLIP[0] else 1]
    X0F, Y0F = xf[0], yf[0]
    x = (xf - X0F) * SC; y = (yf - Y0F) * SC
    LATW = lat[WIN][::-1 if FLIP[0] else 1, ::-1 if FLIP[1] else 1] if HAS_LL else None
    X, Y = np.meshgrid(x, y)
    ny, nx = X.shape
    IDX = np.arange(ny * nx).reshape(ny, nx)
    W, L = x[-1], y[-1]
    CUR = (j0, j1, i0, i1)

def scene_to_window(xa, xb, ya, yb):
    """Rectangle drawn in the scene (Blender units) -> file indices (j0, j1, i0, i1)."""
    ii = sorted(int(np.argmin(np.abs(XF - (X0F + v / SC)))) for v in (xa, xb))
    jj = sorted(int(np.argmin(np.abs(YF - (Y0F + v / SC)))) for v in (ya, yb))
    return jj[0], jj[1] + 1, ii[0], ii[1] + 1

set_window(j0, j1, i0, i1)

ydim, xdim = D[N["H"]].dimensions[-2:]
VARS = [n for n, v in D.variables.items()
        if v.dimensions[-2:] == (ydim, xdim) and v.ndim in (2, 3) and n not in GEOM
        and (v.ndim == 2 or v.dimensions[0] == D[N["H"]].dimensions[0])]
NONE = "none"
PLAIN_ICE = [(0.0, (0.82, 0.88, 0.95)), (1.0, (0.82, 0.88, 0.95))]
if a.var != NONE and a.var not in VARS:
    a.var = "Umag" if "Umag" in VARS else VARS[0]
def units(n):
    return getattr(D[n], "units", "")

def load(it, ds=None):
    """Reads every field of one time step on the display window (file ds, default: the main file)."""
    ds = ds or D
    g = lambda n: np.ma.filled(np.ma.asarray(read(n, it, WIN, ds)).astype(np.float64), np.nan)
    f = {n: g(n) for n in VARS if n in ds.variables}
    sl = N["sealevel"]
    if sl not in ds.variables: f["sl"] = 0.0
    else:
        v = ds[sl]
        f["sl"] = float(np.ma.filled(v[it] if v.ndim and v.shape[0] > it else v[...].ravel()[0], 0))
    for n in ("H", "S", "B", "Bsoc", "Mk"):
        if N[n] not in ds.variables:
            if n == "B": f[n] = f["S"] - f["H"]
            if n == "Mk": f[n] = (f["Bsoc"] + f["H"] * RHO_I / RHO_W < f["sl"]).astype(float)
            continue
        f[n] = np.nan_to_num(f[N[n]] if N[n] in f else g(N[n]))
    return f

def time_index(year, times=None):
    t = TIMES if times is None else times
    return len(t) - 1 - int(np.argmin(np.abs(t[::-1] - year)))
if D2 is not None:
    DIFF["it2"] = a.index2 % len(TIMES2) if a.index2 is not None else time_index(a.year2, TIMES2)
COMMON = [n for n in VARS if D2 is not None and n in D2.variables]

SEC_MAX = 10
SEC = dict(on=False, pts=[], side=a.section_side)
if a.section and all(np.isfinite(a.section)):
    if len(a.section) % 2 or not 4 <= len(a.section) <= 2 * SEC_MAX:
        sys.exit(f"--section: give 2 to {SEC_MAX} points as X Y pairs (km)")
    SEC.update(on=True, pts=[(a.section[k] * 1000, a.section[k + 1] * 1000) for k in range(0, len(a.section), 2)])

def lin(stops):
    return [(p, tuple(c ** 2.2 for c in col)) for p, col in stops]
CMAPS = {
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

def extra_cmaps():
    """Crameri (Scientific colour maps) and cmocean palettes, stored as 32 sRGB stops each."""
    import json
    path = os.path.join(HERE, "colormaps.json")
    if not os.path.exists(path): return {}
    data = json.load(open(path))
    return {k: lin([(i / (len(v) - 1), tuple(c)) for i, c in enumerate(v)]) for k, v in data.items()}
CMAPS.update(extra_cmaps())

def set_ramp(ramp, stops):
    el = ramp.color_ramp.elements
    while len(el) > 2:
        el.remove(el[-1])
    el[0].position, el[0].color = stops[0][0], (*stops[0][1], 1)
    el[1].position, el[1].color = stops[-1][0], (*stops[-1][1], 1)
    for pos, col in stops[1:-1]:
        e = el.new(pos); e.color = (*col, 1)

def is_diff(var):
    return DIFF["on"] and var in COMMON

def auto_range(f, var, log):
    if var == NONE: return (0.0, 1.0)
    k = "d_" + var if is_diff(var) else var
    v = f[k][f["H"] > HMIN] if (f["H"] > HMIN).any() else f[k].ravel()
    v = v[np.isfinite(v)]
    if log: v = v[v > 0]
    if v.size == 0: return (1.0, 10.0)
    lo, hi = np.percentile(v, [2, 98])
    if (var in DIVERGING or is_diff(var)) and not log:
        m = max(abs(lo), abs(hi)) or 1.0; return (-m, m)
    if hi <= lo: hi = lo + 1.0
    return (float(lo), float(hi))

def default_style(var, f):
    """(vmin, vmax, log, cmap) used when a variable is selected."""
    if var == NONE: return (0.0, 1.0, False, "default")
    if is_diff(var):
        lo, hi = auto_range(f, var, False)
        return (lo, hi, False, "vik" if "vik" in CMAPS else "RdBu")
    if var in LOG_VARS: return (1.0, 3000.0, True, "default")
    lo, hi = auto_range(f, var, False)
    return (lo, hi, False, "RdBu" if var in DIVERGING else "viridis")

if a.out or a.video:
    bpy.ops.wm.read_factory_settings(use_empty=True)
else:
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = a.samples
scene.cycles.use_denoising = True
scene.cycles.transparent_max_bounces = 64
scene.cycles.max_bounces = 16
scene.render.resolution_x, scene.render.resolution_y = a.res
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "Standard"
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
    try: p.inputs["Specular IOR Level"].default_value = 0.2
    except KeyError: pass
    if emit:
        p.inputs["Emission Color"].default_value = (*color, 1)
        p.inputs["Emission Strength"].default_value = emit
    return m

def math_node(nt, op, name, v1=None):
    n = nt.nodes.new("ShaderNodeMath"); n.operation = op; n.name = name
    if v1 is not None: n.inputs[1].default_value = v1
    return n

def sock(socks, ident):
    return next(s for s in socks if s.identifier == ident)

def mix_rgb(nt, fac, a_, b_, name=""):
    """Colour mix node; fac, a_, b_ are sockets or constants. Returns the output socket."""
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.name = name or mx.name
    for ident, v in (("Factor_Float", fac), ("A_Color", a_), ("B_Color", b_)):
        if isinstance(v, bpy.types.NodeSocket): nt.links.new(v, sock(mx.inputs, ident))
        else: sock(mx.inputs, ident).default_value = v
    return sock(mx.outputs, "Result_Color")

def stepped(nt, src, dst):
    """0-1 value -> (optionally) constant by bins, centred on each bin. Bins are set by set_steps()."""
    q = nt.nodes.new("ShaderNodeMapRange"); q.name = "steps"; q.clamp = True
    h = math_node(nt, "ADD", "half_bin", 0.0)
    nt.links.new(src, q.inputs["Value"]); nt.links.new(q.outputs["Result"], h.inputs[0])
    nt.links.new(h.outputs[0], dst)

def set_steps(nt, n):
    """n bins over the colour bar; 0 = continuous."""
    q = nt.nodes["steps"]
    q.interpolation_type = "STEPPED" if n > 0 else "LINEAR"
    if n > 0: q.inputs["Steps"].default_value = n
    nt.nodes["half_bin"].inputs[1].default_value = 0.5 / n if n > 0 else 0.0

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
    nt.links.new(add.outputs[0], mr.inputs["Value"])
    stepped(nt, mr.outputs["Result"], rp.inputs["Fac"])
    tc = nt.nodes.new("ShaderNodeTexCoord"); sp = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sp.inputs[0])
    near = []
    for ax, d in (("X", x[1] - x[0]), ("Y", y[1] - y[0])):
        dv = math_node(nt, "DIVIDE", "grid_" + ax, abs(d)); a5 = math_node(nt, "ADD", "", 0.5)
        fr = nt.nodes.new("ShaderNodeMath"); fr.operation = "FRACT"
        s5 = math_node(nt, "SUBTRACT", "", 0.5); ab = nt.nodes.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"
        lt = math_node(nt, "LESS_THAN", "grid_width", 0.06)
        for p, q in ((sp.outputs[ax], dv.inputs[0]), (dv.outputs[0], a5.inputs[0]), (a5.outputs[0], fr.inputs[0]),
                     (fr.outputs[0], s5.inputs[0]), (s5.outputs[0], ab.inputs[0]), (ab.outputs[0], lt.inputs[0])):
            nt.links.new(p, q)
        near.append(lt)
    both = math_node(nt, "MAXIMUM", ""); on = math_node(nt, "MULTIPLY", "grid_on", 0.0)
    nt.links.new(near[0].outputs[0], both.inputs[0]); nt.links.new(near[1].outputs[0], both.inputs[1])
    nt.links.new(both.outputs[0], on.inputs[0])
    mx = mix_rgb(nt, on.outputs[0], rp.outputs["Color"], (0.12, 0.14, 0.18, 1))
    nt.links.new(mx, nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m

def legend_material():
    m = material("legend", (0, 0, 0), 0.5)
    nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord"); sp = nt.nodes.new("ShaderNodeSeparateXYZ")
    rp = nt.nodes.new("ShaderNodeValToRGB"); rp.name = "ramp"
    nt.links.new(tc.outputs["Generated"], sp.inputs[0]); stepped(nt, sp.outputs["X"], rp.inputs["Fac"])
    p = nt.nodes["Principled BSDF"]
    nt.links.new(rp.outputs["Color"], p.inputs["Emission Color"]); p.inputs["Emission Strength"].default_value = 1.0
    return m

M_ICE = colour_material()
M_LEG = legend_material()
M_WATER = material("ocean", (0.20, 0.60, 0.72), 0.1, alpha=a.ocean_alpha)
LAND = lin([(0.0, (0.42, 0.52, 0.30)), (0.15, (0.62, 0.60, 0.38)), (0.40, (0.55, 0.42, 0.28)),
            (0.75, (0.50, 0.46, 0.43)), (1.0, (0.92, 0.92, 0.92))])
LAND_TOP = 3000.0

BATHY = lin([(0.0, (0.03, 0.10, 0.28)), (0.5, (0.16, 0.36, 0.62)), (0.85, (0.45, 0.68, 0.84)),
             (1.0, (0.70, 0.85, 0.90))])
BATHY_DEEP = -4000.0

def ramp_of(nt, attr, lo, hi, stops):
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.clamp = True
    mr.inputs["From Min"].default_value = lo; mr.inputs["From Max"].default_value = hi
    rp = nt.nodes.new("ShaderNodeValToRGB"); set_ramp(rp, stops)
    nt.links.new(attr, mr.inputs["Value"]); nt.links.new(mr.outputs["Result"], rp.inputs["Fac"])
    return rp.outputs["Color"]

def rock_material():
    """Bedrock: colour by height (0 to LAND_TOP m) above sea level; below it brown,
    or by depth when the bathymetry option is on. Cut faces stay brown."""
    m = material("bedrock", (0.30, 0.22, 0.12), 0.9)
    nt = m.node_tree
    el = nt.nodes.new("ShaderNodeAttribute"); el.attribute_name = "elev"
    wl = nt.nodes.new("ShaderNodeAttribute"); wl.attribute_name = "wall"
    top = math_node(nt, "LESS_THAN", "", 0.02); nt.links.new(wl.outputs["Fac"], top.inputs[0])
    on = math_node(nt, "MULTIPLY", "bathy_on", 0.0); nt.links.new(top.outputs[0], on.inputs[0])
    sea = mix_rgb(nt, on.outputs[0], (0.30, 0.22, 0.12, 1), ramp_of(nt, el.outputs["Fac"], BATHY_DEEP, 0.0, BATHY))
    gt = math_node(nt, "GREATER_THAN", "above", 0.0); nt.links.new(el.outputs["Fac"], gt.inputs[0])
    col = mix_rgb(nt, gt.outputs[0], sea, ramp_of(nt, el.outputs["Fac"], 0.0, LAND_TOP, LAND))
    nt.links.new(col, nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m

M_ROCK = rock_material()
M_TEXT = material("text", (0.01, 0.012, 0.015), 1.0)
M_TEXT.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.0
M_GL = material("grounding_line", (0.02, 0.02, 0.02), 0.6)
M_ROCKLINE = material("bedrock_line", (0.12, 0.07, 0.03), 0.9)
M_CONT = material("contours", (0.10, 0.13, 0.18), 0.8)
M_BOX = material("legend_box", (1, 1, 1), 1.0, alpha=0.55)
M_ICECUT = material("ice_cut", (0.62, 0.72, 0.82), 0.6)

CLIP_EDGES = SEC_MAX + 8

def clip_group():
    """Shared node group: 1 inside the polygon removed by the section (even-odd ray test in x), else 0.
    Edge e goes from (xa, ya) to (xb, yb); values set by set_clip()."""
    g = bpy.data.node_groups.new("section_clip", "ShaderNodeTree")
    g.interface.new_socket("Cut", in_out="OUTPUT", socket_type="NodeSocketFloat")
    nd = g.nodes; out = nd.new("NodeGroupOutput")
    geo = nd.new("ShaderNodeNewGeometry"); sep = nd.new("ShaderNodeSeparateXYZ")
    g.links.new(geo.outputs["Position"], sep.inputs[0])
    px, py = sep.outputs["X"], sep.outputs["Y"]
    total = None
    for e in range(CLIP_EDGES):
        c1 = math_node(g, "GREATER_THAN", f"ya{e}"); g.links.new(py, c1.inputs[1])
        c2 = math_node(g, "GREATER_THAN", f"yb{e}"); g.links.new(py, c2.inputs[1])
        df = math_node(g, "SUBTRACT", ""); ab = nd.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"
        g.links.new(c1.outputs[0], df.inputs[0]); g.links.new(c2.outputs[0], df.inputs[1])
        g.links.new(df.outputs[0], ab.inputs[0])
        s = math_node(g, "SUBTRACT", f"dy{e}"); g.links.new(py, s.inputs[0])
        k = math_node(g, "MULTIPLY", f"k{e}"); g.links.new(s.outputs[0], k.inputs[0])
        xi = math_node(g, "ADD", f"xa{e}"); g.links.new(k.outputs[0], xi.inputs[0])
        lt = math_node(g, "LESS_THAN", ""); g.links.new(px, lt.inputs[0]); g.links.new(xi.outputs[0], lt.inputs[1])
        cr = math_node(g, "MULTIPLY", ""); g.links.new(ab.outputs[0], cr.inputs[0]); g.links.new(lt.outputs[0], cr.inputs[1])
        if total is None: total = cr
        else:
            t2 = math_node(g, "ADD", ""); g.links.new(total.outputs[0], t2.inputs[0])
            g.links.new(cr.outputs[0], t2.inputs[1]); total = t2
    md = math_node(g, "MODULO", "", 2.0); g.links.new(total.outputs[0], md.inputs[0])
    on = math_node(g, "MULTIPLY", "clip_on", 0.0); g.links.new(md.outputs[0], on.inputs[0])
    g.links.new(on.outputs[0], out.inputs[0])
    return g

CLIP = clip_group()

def set_clip(poly):
    """Polygon removed by the section (None = no section)."""
    nd = CLIP.nodes
    nd["clip_on"].inputs[1].default_value = 0.0 if poly is None else 1.0
    for e in range(CLIP_EDGES):
        if poly is not None and e < len(poly):
            (xa, ya), (xb, yb) = poly[e], poly[(e + 1) % len(poly)]
            k = (xb - xa) / (yb - ya) if yb != ya else 0.0
        else:
            xa, ya, yb, k = 0.0, 1e9, 1e9, 0.0
        nd[f"ya{e}"].inputs[0].default_value = ya; nd[f"yb{e}"].inputs[0].default_value = yb
        nd[f"dy{e}"].inputs[1].default_value = ya; nd[f"k{e}"].inputs[1].default_value = k
        nd[f"xa{e}"].inputs[1].default_value = xa

def add_clip(m):
    """Section switch: points inside the region removed by the section become transparent."""
    nt = m.node_tree; nd = nt.nodes
    out = next(n for n in nd if n.type == "OUTPUT_MATERIAL")
    grp = nd.new("ShaderNodeGroup"); grp.node_tree = CLIP
    tr = nd.new("ShaderNodeBsdfTransparent"); ms = nd.new("ShaderNodeMixShader")
    nt.links.new(grp.outputs[0], ms.inputs[0]); nt.links.new(nd["Principled BSDF"].outputs[0], ms.inputs[1])
    nt.links.new(tr.outputs[0], ms.inputs[2]); nt.links.new(ms.outputs[0], out.inputs["Surface"])

def clipped():
    return [M_ICE, M_ROCK, M_WATER, M_GL, M_ROCKLINE, M_CONT, M_ICECUT]
for _m in clipped(): add_clip(_m)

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

tgt = bpy.data.objects.new("target", None); scene.collection.objects.link(tgt)
tgt.location = (W / 2, L / 2, 0)
cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
scene.collection.objects.link(cam); scene.camera = cam
cam.data.lens = 40
M_ = max(W, L)
cam.location = (W / 2 + M_ * 1.05, L / 2 - M_ * 1.45, M_ * 1.15)
if a.view == "top":
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = max(W, L * a.res[0] / a.res[1]) * 1.04
    cam.location = (W / 2, L / 2, 50.0)
    cam.data.clip_end = 200.0
else:
    c = cam.constraints.new("TRACK_TO"); c.target = tgt
    c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"

sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
scene.collection.objects.link(sun)
sun.data.energy = 3.0
sun.data.color = (1.0, 0.62, 0.38)
sun.rotation_euler = (math.radians(80), 0, math.radians(35))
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
if a.background in BACKGROUNDS:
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
    if cliff:
        kp = np.pad(keep, 1)
        j, i = np.nonzero(kp[:-1, 1:-1] ^ kp[1:, 1:-1]); wall(IDX[j, i], IDX[j, i + 1])
        j, i = np.nonzero(kp[1:-1, :-1] ^ kp[1:-1, 1:]); wall(IDX[j, i], IDX[j + 1, i])
    else:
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

MS_TABLE = {1: [(3, 0)], 2: [(0, 1)], 3: [(3, 1)], 4: [(1, 2)], 5: [(3, 0), (1, 2)], 6: [(0, 2)],
            7: [(3, 2)], 8: [(2, 3)], 9: [(0, 2)], 10: [(0, 1), (2, 3)], 11: [(1, 2)], 12: [(1, 3)],
            13: [(0, 1)], 14: [(0, 3)]}

def isolines(F, level, top, exag, lift, cells=None):
    """Level line of F (marching squares) chained into continuous polylines, lying on the surface top.
    cells: optional mask of the grid cells where lines are kept."""
    g = F > level
    case = g[:-1, :-1] + 2 * g[:-1, 1:] + 4 * g[1:, 1:] + 8 * g[1:, :-1]
    if cells is not None: case = np.where(cells, case, 0)
    z = top * exag * SC
    def edge(sa, sb):
        fa, fb = F[sa], F[sb]
        d = np.where(fb != fa, fb - fa, 1.0)
        t = np.clip((level - fa) / d, 0, 1)
        return np.stack([X[sa] + t * (X[sb] - X[sa]), Y[sa] + t * (Y[sb] - Y[sa]),
                         np.maximum(z[sa], z[sb]) + lift], -1)
    PH = edge(np.s_[:, :-1], np.s_[:, 1:]).reshape(-1, 3)
    PV = edge(np.s_[:-1, :], np.s_[1:, :]).reshape(-1, 3)
    P = np.concatenate([PH, PV]); nh = len(PH)
    ids = []
    for k, pairs in MS_TABLE.items():
        j, i = np.nonzero(case == k)
        if not j.size: continue
        E = [j * (nx - 1) + i, nh + j * nx + i + 1, (j + 1) * (nx - 1) + i, nh + j * nx + i]
        for ea, eb in pairs:
            ids.append(np.stack([E[ea], E[eb]], -1))
    if not ids: return []
    adj = {}
    for s, (p, q) in enumerate(np.concatenate(ids).tolist()):
        adj.setdefault(p, []).append((q, s)); adj.setdefault(q, []).append((p, s))
    used, lines = set(), []
    for start in [n for n, v in adj.items() if len(v) == 1] + list(adj):
        for _ in range(2):
            line, cur = [start], start
            while True:
                nxt = next(((q, s) for q, s in adj[cur] if s not in used), None)
                if nxt is None: break
                used.add(nxt[1]); cur = nxt[0]; line.append(cur)
            if len(line) > 1: lines.append(P[line])
    return lines

def grounding_segments(Mk, top, exag):
    """Mk == 0 boundary, as continuous lines slightly above the ice surface."""
    return isolines((Mk == 0).astype(float), 0.5, top, exag, 0.01)

STATE = {}

def flat_mesh(name, verts, faces, mat):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.materials.append(mat)
    o = bpy.data.objects.new(name, me); GEO.objects.link(o)
    return o

def text3d(txt, pos, size, rot=0.0):
    c = bpy.data.curves.new("label3d", "FONT"); c.body = txt; c.size = size
    c.align_x = "CENTER"; c.align_y = "CENTER"
    o = bpy.data.objects.new("label3d", c); GEO.objects.link(o)
    o.data.materials.append(M_TEXT); o.location = pos; o.rotation_euler = (0, 0, rot)

def scale_bar(z):
    """Scale bar in km in front of the block, and north arrow if lat / lon are known."""
    M = max(W, L)
    width_km = W / SC / 1000
    nice = [k * 10 ** e for e in range(0, 5) for k in (1, 2, 5)]
    km = max([v for v in nice if v <= 0.25 * width_km] or [nice[0]])
    ln = km * 1000 * SC; x0, yb, th = 0.04 * W, -0.08 * M, 0.008 * M
    flat_mesh("scale_bar", [(x0, yb, z), (x0 + ln, yb, z), (x0 + ln, yb + th, z), (x0, yb + th, z)],
              [(0, 1, 2, 3)], M_TEXT)
    for xt in (x0, x0 + ln / 2, x0 + ln):
        flat_mesh("scale_tick", [(xt - th / 4, yb - th, z), (xt + th / 4, yb - th, z),
                                 (xt + th / 4, yb + 2 * th, z), (xt - th / 4, yb + 2 * th, z)], [(0, 1, 2, 3)], M_TEXT)
    text3d(f"{km:g} km", (x0 + ln / 2, yb - 0.045 * M, z), 0.045 * M)
    if not HAS_LL: return
    xa = x0 + ln + 0.10 * M
    i = int(np.clip(np.searchsorted(x, xa), 1, nx - 2))
    gy, gx = np.gradient(LATW[:3, :].astype(float), y[:3], x)
    d = np.array([gx[0, i], gy[0, i]]); n = np.linalg.norm(d)
    if not np.isfinite(n) or n == 0: return
    d /= n; p = np.array([-d[1], d[0]]); c0 = np.array([xa, yb]); s = 0.035 * M
    tip, l, r = c0 + d * s, c0 - d * s * 0.6 + p * s * 0.5, c0 - d * s * 0.6 - p * s * 0.5
    flat_mesh("north_arrow", [(*tip, z), (*l, z), (*c0, z), (*r, z)], [(0, 1, 2, 3)], M_TEXT)
    text3d("N", (*(c0 + d * s * 1.9), z), 0.045 * M, math.atan2(d[1], d[0]) - math.pi / 2)

PIN_HEX = ["#e41a1c", "#377eb8", "#4daf4a", "#ff7f00", "#984ea3", "#ffd92f", "#a65628", "#f781bf"]

def hex_lin(h):
    h = h.lstrip("#")
    return tuple((int(h[k:k + 2], 16) / 255) ** 2.2 for k in (0, 2, 4))

def lin_hex(c):
    return "#" + "".join(f"{int(round(min(max(v, 0), 1) ** (1 / 2.2) * 255)):02x}" for v in c[:3])

def parse_pins():
    out = []
    for mode, items in (("ll", a.pin), ("xy", a.pin_xy)):
        for it_ in items:
            if len(it_) not in (3, 4):
                sys.exit(f"--pin{'-xy' if mode == 'xy' else ''}: expected NAME A B [#RRGGBB], got {it_}")
            col = hex_lin(it_[3]) if len(it_) == 4 else hex_lin(PIN_HEX[len(out) % len(PIN_HEX)])
            out.append(dict(name=it_[0], mode=mode, a=float(it_[1]), b=float(it_[2]), color=col))
    return out
PINS = parse_pins()
PIN_COLL = collection("calotte_pins")

def pin_material():
    """Pin head and legend dot: colour of the object (Object Info), slightly glowing."""
    m = material("pin", (1, 1, 1), 0.3)
    nt = m.node_tree; oi = nt.nodes.new("ShaderNodeObjectInfo"); pr = nt.nodes["Principled BSDF"]
    nt.links.new(oi.outputs["Color"], pr.inputs["Base Color"])
    nt.links.new(oi.outputs["Color"], pr.inputs["Emission Color"]); pr.inputs["Emission Strength"].default_value = 0.25
    return m
M_PIN = pin_material()
M_METAL = material("pin_metal", (0.75, 0.76, 0.78), 0.22)
M_METAL.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 1.0

def pin_location(p):
    """Scene (x, y) of a marker, None if outside the block or not computable."""
    if p["mode"] == "ll":
        if not HAS_LL: return None
        j, i = nearest((p["a"], p["b"]))
        sx, sy = (XF[i] - X0F) * SC, (YF[j] - Y0F) * SC
    else:
        sx, sy = (p["a"] * 1000 - X0F) * SC, (p["b"] * 1000 - Y0F) * SC
    if not (0 <= sx <= W and 0 <= sy <= L): return None
    return sx, sy

def build_pins():
    """Markers: a metal needle standing on the surface with a coloured ball (names are in the legend)."""
    clear(PIN_COLL)
    if "top" not in STATE: return
    surf = np.maximum(STATE["top"], STATE["f"]["sl"]) * STATE["exag"] * SC
    M = max(W, L); h, rb = 0.05 * M, 0.008 * M
    for p in PINS:
        loc = pin_location(p)
        if loc is None:
            print(f"pin '{p['name']}' is outside the block" if p["mode"] == "xy" or HAS_LL
                  else f"pin '{p['name']}': the file has no lat / lon"); continue
        fi = min(max(loc[0] / (x[1] - x[0]), 0), nx - 1); fj = min(max(loc[1] / (y[1] - y[0]), 0), ny - 1)
        z0 = float(surf[int(round(fj)), int(round(fi))])
        cu = bpy.data.curves.new("pin", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = rb * 0.2
        sp = cu.splines.new("POLY"); sp.points.add(1)
        sp.points[0].co = (loc[0], loc[1], z0, 1); sp.points[1].co = (loc[0], loc[1], z0 + h, 1)
        cu.materials.append(M_METAL)
        PIN_COLL.objects.link(bpy.data.objects.new("pin", cu))
        bm = bpy.data.meshes.new("pin_head")
        u, v = np.meshgrid(np.linspace(0, np.pi, 9), np.linspace(0, 2 * np.pi, 17))
        V = np.stack([np.sin(u) * np.cos(v), np.sin(u) * np.sin(v), np.cos(u)], -1).reshape(-1, 3) * rb
        V += (loc[0], loc[1], z0 + h)
        F = [(k * 9 + m, k * 9 + m + 1, (k + 1) * 9 + m + 1, (k + 1) * 9 + m) for k in range(16) for m in range(8)]
        bm.from_pydata(V.tolist(), [], F); bm.materials.append(M_PIN)
        for poly in bm.polygons: poly.use_smooth = True
        ho = bpy.data.objects.new("pin_head", bm); ho.color = (*p["color"], 1.0)
        PIN_COLL.objects.link(ho)

def apply_options():
    """Grid and bathymetry switches in the materials."""
    M_ICE.node_tree.nodes["grid_on"].inputs[1].default_value = 1.0 if OPT["grid"] else 0.0
    M_ROCK.node_tree.nodes["bathy_on"].inputs[1].default_value = 1.0 if OPT["bathymetry"] else 0.0

def apply_sun(elev, az, energy):
    sun.rotation_euler = (math.radians(90 - elev), 0, math.radians(az))
    sun.data.energy = energy
    for nd in bpy.context.scene.world.node_tree.nodes:
        if nd.type == "TEX_SKY":
            for prop, val in (("sun_elevation", math.radians(elev)), ("sun_rotation", math.radians(az + 90))):
                try: setattr(nd, prop, val)
                except Exception: pass

def new_mesh(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(verts).tolist(), [], np.asarray(faces).tolist())
    me.materials.append(mat)
    me.update()
    o = bpy.data.objects.new(name, me); GEO.objects.link(o)
    return o

def curtain(name, P, lo, hi, mat, exag):
    """Vertical wall along the points P (n, 2) between the heights lo and hi (metres)."""
    n = len(P)
    th = hi - lo > 0.01
    k = np.nonzero(th[:-1] | th[1:])[0]
    if not k.size: return None
    V = np.concatenate([np.c_[P, lo * exag * SC], np.c_[P, hi * exag * SC]])
    return new_mesh(name, V, np.stack([k, k + 1, k + 1 + n, k + n], -1), mat)

def line_sampler(p, d, lo=-1e30, hi=1e30):
    """Points every half cell along the line p + t d (lo < t < hi) inside the block, and a bilinear interpolator."""
    for k, lim in ((0, W), (1, L)):
        if abs(d[k]) < 1e-12:
            if not 0 <= p[k] <= lim: return None
            continue
        t1, t2 = sorted(((0 - p[k]) / d[k], (lim - p[k]) / d[k])); lo, hi = max(lo, t1), min(hi, t2)
    if hi - lo <= 0: return None
    dx, dy = x[1] - x[0], y[1] - y[0]
    t = np.linspace(lo, hi, int((hi - lo) / (0.5 * min(dx, dy))) + 2)
    P = p + t[:, None] * d
    fi = np.clip(P[:, 0] / dx, 0, nx - 1 - 1e-6); fj = np.clip(P[:, 1] / dy, 0, ny - 1 - 1e-6)
    i0, j0 = fi.astype(int), fj.astype(int); wx, wy = fi - i0, fj - j0
    def interp(F):
        w = (lambda v: v) if F.ndim == 2 else (lambda v: v[:, None])
        return (F[j0, i0] * w((1 - wx) * (1 - wy)) + F[j0, i0 + 1] * w(wx * (1 - wy))
                + F[j0 + 1, i0 + 1] * w(wx * wy) + F[j0 + 1, i0] * w((1 - wx) * wy))
    return P, interp

def sec_points():
    """Section vertices in scene units (repeated points dropped)."""
    Q = np.array([((g[0] - X0F) * SC, (g[1] - Y0F) * SC) for g in SEC["pts"]], float)
    keep = np.r_[True, np.linalg.norm(np.diff(Q, axis=0), axis=1) > 1e-9]
    return Q[keep]

def sec_polygon(Q, side):
    """Region removed by the section: the broken line extended to a large circle, closed by an arc on the
    left (side 1) or right (side -1) of the line."""
    c = Q.mean(0); R = 3 * max(W, L) + np.max(np.linalg.norm(Q - c, axis=1))
    def out(q, u):
        v = q - c; b = np.dot(v, u)
        return q + u * (-b + np.sqrt(max(b * b - np.dot(v, v) + R * R, 0.0)))
    d0 = (Q[1] - Q[0]) / np.linalg.norm(Q[1] - Q[0]); d1 = (Q[-1] - Q[-2]) / np.linalg.norm(Q[-1] - Q[-2])
    E0, E1 = out(Q[0], -d0), out(Q[-1], d1)
    a0, a1 = math.atan2(*(E0 - c)[::-1]), math.atan2(*(E1 - c)[::-1])
    delta = (a0 - a1) % (2 * math.pi) if side > 0 else -((a1 - a0) % (2 * math.pi))
    arc = [c + R * np.array([math.cos(a1 + delta * j / 7), math.sin(a1 + delta * j / 7)]) for j in range(1, 7)]
    return np.array([E0, *Q[1:-1], E1, *arc])

def inside(poly, pt):
    """Even-odd test of the point pt in the polygon (same rule as the section shader)."""
    n = 0
    for (xa, ya), (xb, yb) in zip(poly, np.roll(poly, -1, 0)):
        if (ya > pt[1]) != (yb > pt[1]) and pt[0] < xa + (pt[1] - ya) * (xb - xa) / (yb - ya): n += 1
    return n % 2 == 1

def sec_side(Q):
    """Removed side: as set, or the side where the camera is."""
    if SEC["side"]: return SEC["side"]
    return 1 if inside(sec_polygon(Q, 1), np.array(cam.matrix_world.translation[:2])) else -1

def sec_segments():
    """Section pieces inside the block: [(points P, interpolator, normal towards the removed side)]."""
    Q = sec_points()
    if len(Q) < 2: return []
    side = sec_side(Q); out = []
    for k in range(len(Q) - 1):
        d = Q[k + 1] - Q[k]; ln = np.linalg.norm(d); d = d / ln
        r = line_sampler(Q[k], d, -1e30 if k == 0 else 0.0, 1e30 if k == len(Q) - 2 else ln)
        if r is not None: out.append((r[0], r[1], np.array([-d[1], d[0]]) * side))
    return out

def apply_section():
    """Section polygon in the materials."""
    Q = sec_points() if SEC["on"] else []
    set_clip(sec_polygon(Q, sec_side(Q)) if len(Q) >= 2 else None)

def build_section(exag, top, ice_bot, wat_top, Bsoc, floor):
    """Cut faces of the vertical section: bedrock, ocean and ice."""
    M = max(W, L)
    for P, f, n in (sec_segments() if SEC["on"] else []):
        P = P - n * 1e-3 * M
        rock = curtain("section_rock", P, np.full(len(P), floor), f(Bsoc), M_ROCK, exag)
        if rock:
            nv = len(rock.data.vertices)
            rock.data.attributes.new("elev", "FLOAT", "POINT").data.foreach_set("value", np.full(nv, -1e4, np.float32))
            rock.data.attributes.new("wall", "FLOAT", "POINT").data.foreach_set("value", np.ones(nv, np.float32))
        curtain("section_water", P, f(Bsoc), f(wat_top), M_WATER, exag)
        curtain("section_ice", P, f(ice_bot), f(top), M_ICECUT, exag)
    apply_section()
def build_geometry(it, exag, show_gl, show_ice=True):
    f = load(it)
    if DIFF["on"]:
        fa, fb = f, load(DIFF["it2"], D2)
        f = dict(fa if DIFF["surface"] == "A" else fb)
        for n in COMMON:
            f["d_" + n] = fa[n] - fb[n] if DIFF["order"] == "A-B" else fb[n] - fa[n]
    STATE.update(it=it, f=f, ice=show_ice)
    clear(GEO)
    H, S, B, Bsoc, Mk, sl = f["H"], f["S"], f["B"], f["Bsoc"], f["Mk"], f["sl"]
    ice = (H > HMIN) & show_ice
    grounded = ice & (Mk == 0); floating = ice & (Mk != 0)
    free = np.maximum(Bsoc, sl)
    ice_bot = np.where(ice, np.maximum(B, Bsoc), free)
    ice_top = np.maximum(np.where(ice, S, free), ice_bot)
    wat_top = np.where(floating, ice_bot - 10.0, np.where(grounded, Bsoc, np.maximum(sl, Bsoc)))
    floor = np.nanmin(Bsoc) - 500.0
    ob = block("bedrock", Bsoc, np.full_like(Bsoc, floor), M_ROCK, exag)
    el = (Bsoc - sl).ravel().astype(np.float32)
    ob.data.attributes.new("elev", "FLOAT", "POINT").data.foreach_set(
        "value", np.concatenate([el, np.full_like(el, -1e4)]))
    ob.data.attributes.new("wall", "FLOAT", "POINT").data.foreach_set(
        "value", np.concatenate([np.zeros_like(el), np.ones_like(el)]))
    block("ocean", wat_top, Bsoc, M_WATER, exag, bottom=False)
    if show_ice:
        og = block("ice", ice_top, ice_bot, M_ICE, exag, cliff=True)
        for n in VARS + ["d_" + c for c in COMMON]:
            if n not in f: continue
            v = np.nan_to_num(f[n]).ravel().astype(np.float32)
            nm = n if n.startswith("d_") else "v_" + n
            og.data.attributes.new(nm, "FLOAT", "POINT").data.foreach_set("value", np.concatenate([v, v]))
    zb = Bsoc * exag * SC; o = 0.004
    curve("bedrock_line", [np.c_[X[0], Y[0] - o, zb[0]], np.c_[X[-1], Y[-1] + o, zb[-1]],
                           np.c_[X[:, 0] - o, Y[:, 0], zb[:, 0]], np.c_[X[:, -1] + o, Y[:, -1], zb[:, -1]]],
          0.01, M_ROCKLINE, GEO)
    segs = grounding_segments(Mk, np.maximum(ice_top, sl), exag) if show_ice else None
    if segs:
        gl = curve("grounding_line", segs, W * 0.0012, M_GL, GEO)
        gl.hide_viewport = gl.hide_render = not show_gl
    if show_ice and OPT["contours"] > 0:
        cells = ice[:-1, :-1] & ice[:-1, 1:] & ice[1:, 1:] & ice[1:, :-1]
        lines = []
        for lev in np.arange(OPT["contours"], np.nanmax(np.where(ice, S, 0)), OPT["contours"]):
            lines += isolines(S, lev, ice_top, exag, 0.006, cells)
        if lines: curve("contours", lines, W * 0.0005, M_CONT, GEO)
    if OPT["scale_bar"]:
        scale_bar(np.max(np.maximum(ice_top[0], sl)) * exag * SC + 0.01)
    STATE.update(top=ice_top, bed=Bsoc, exag=exag)
    build_section(exag, np.where(ice, ice_top, ice_bot), ice_bot, wat_top, Bsoc, floor)
    build_pins()
    print(f"year {TIMES[it]:.0f}  sea level {sl:.1f} m  grounded {grounded.sum()}  floating {floating.sum()} cells")

DIST = 5.0
HW = DIST * 18 / cam.data.lens; HH = HW * a.res[1] / a.res[0]
OVL_ROOT = bpy.data.objects.new("overlay_root", None); scene.collection.objects.link(OVL_ROOT)
OVL_ROOT.parent = cam

def overlay_scale():
    """Legends are laid out for the perspective lens; an orthographic camera sees a wider field."""
    s = cam.data.ortho_scale / 2 / HW if cam.data.type == "ORTHO" and a.view != "top" else 1.0
    OVL_ROOT.scale = (s, s, 1.0)

def face_camera():
    """Orthographic camera facing the section, framed on it. Returns False without a section."""
    from mathutils import Vector
    segs = sec_segments() if SEC["on"] else []
    if not segs: return False
    P, f, n = max(segs, key=lambda s: np.linalg.norm(s[0][-1] - s[0][0])); ex = STATE["exag"]
    zt = float(np.max(f(STATE["top"]))) * ex * SC; zb = float(np.min(f(STATE["bed"]))) * ex * SC
    length = float(np.linalg.norm(P[-1] - P[0])); c = (P[0] + P[-1]) / 2
    dist = 2 * max(W, L)
    cam.constraints.clear()
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = max(length, (zt - zb) * scene.render.resolution_x / scene.render.resolution_y) * 1.08
    cam.data.clip_start, cam.data.clip_end = 0.01, dist * 4
    cam.location = (c[0] + n[0] * dist, c[1] + n[1] * dist, (zt + zb) / 2)
    cam.rotation_mode = "XYZ"
    cam.rotation_euler = Vector((-n[0], -n[1], 0.0)).to_track_quat("-Z", "Y").to_euler()
    overlay_scale()
    return True

def label(txt, xpos, ypos, size, align="CENTER"):
    c = bpy.data.curves.new("label", "FONT"); c.body = txt; c.size = size; c.align_x = align
    o = bpy.data.objects.new("label", c); OVL.objects.link(o)
    o.data.materials.append(M_TEXT); o.parent = OVL_ROOT; o.location = (xpos, ypos, -DIST)

def quad(name, x0, x1, y0, y1, z, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me); OVL.objects.link(o); o.parent = OVL_ROOT

def fmt(v):
    return f"{v:.4g}" if abs(v) < 1e5 else f"{v:.2e}"

LEG = dict(var=a.legend_pos, var_shown=False)

def legend_place(which):
    """Left end, right end and height of a colour bar in its corner (tl, tr, bl, br) of the image.
    Top-left legends go below the date."""
    c = LEG[which]
    lx0, lx1 = (-HW * 0.88, -HW * 0.30) if c[1] == "l" else (HW * 0.30, HW * 0.88)
    ly = (HH * 0.55 if c[1] == "l" else HH * 0.80) if c[0] == "t" else -HH * 0.80
    return lx0, lx1, ly

def pin_legend():
    """Markers listed under the colour bar of the variable (above it in a bottom corner): coloured dot + name."""
    shown = [p for p in PINS if pin_location(p) is not None]
    if not shown: return
    lx0, lx1, ly = legend_place("var")
    row = HH * 0.065; r = HH * 0.022; size = HH * 0.05
    down = LEG["var"][0] == "t"
    if LEG["var_shown"]:
        y0 = ly - HH * 0.14 - row * 0.6 if down else ly + HH * 0.20 + row * (len(shown) - 0.4)
    else:
        y0 = ly + HH * 0.05 if down else ly + row * (len(shown) - 1)
    for k, p in enumerate(shown):
        yc = y0 - k * row
        V = [(lx0 + r * math.cos(t), yc + r * math.sin(t), -DIST) for t in np.linspace(0, 2 * np.pi, 20, endpoint=False)]
        me = bpy.data.meshes.new("pin_dot"); me.from_pydata(V, [], [tuple(range(20))]); me.materials.append(M_PIN)
        o = bpy.data.objects.new("pin_dot", me); OVL.objects.link(o); o.parent = OVL_ROOT
        o.color = (*p["color"], 1.0)
        label(p["name"], lx0 + r * 2.2, yc - size * 0.35, size, align="LEFT")
    pad = HH * 0.03
    width = max(lx1 - lx0, r * 2.2 + size * 0.55 * max(len(p["name"]) for p in shown))
    quad("pin_box", lx0 - r - pad, lx0 + width + pad, y0 - (len(shown) - 1) * row - row / 2 - pad / 2,
         y0 + row / 2 + pad / 2, -DIST - 0.01, M_BOX)

def update_colour(var, vmin, vmax, log, cmap, step=0.0, reverse=False):
    nt = M_ICE.node_tree; n = nt.nodes
    n["attr"].attribute_name = ("d_" if is_diff(var) else "v_") + var
    n["k_lin"].inputs[1].default_value = 0.0 if log else 1.0
    n["k_log"].inputs[1].default_value = 1.0 if log else 0.0
    lo, hi = (np.log10(max(vmin, 1e-9)), np.log10(max(vmax, 1e-9))) if log else (vmin, vmax)
    if hi == lo: hi = lo + 1e-6
    n["map"].inputs["From Min"].default_value = lo; n["map"].inputs["From Max"].default_value = hi
    stops = PLAIN_ICE if var == NONE else CMAPS.get(cmap, CMAPS["default"])
    if reverse: stops = [(1 - pos, col) for pos, col in reversed(stops)]
    set_ramp(n["ramp"], stops); set_ramp(M_LEG.node_tree.nodes["ramp"], stops)
    nbins = (hi - lo) / step if step > 0 and var != NONE else 0
    if nbins > 200: nbins = 0
    set_steps(nt, nbins); set_steps(M_LEG.node_tree, nbins)

    clear(OVL)
    apply_section()
    if a.view == "top": return
    LEG["var_shown"] = var != NONE and STATE["ice"]
    pin_legend()
    if DIFF["on"]:
        ta, tb = f"{TIMES[STATE['it']]:+.0f}", f"{TIMES2[DIFF['it2']]:+.0f}"
        first, second = (ta, tb) if DIFF["order"] == "A-B" else (tb, ta)
        label(f"{first} yr  -  {second} yr", -HW * 0.92, HH * 0.80, HH * 0.075, align="LEFT")
    elif HAS_T and N["time"] in D.variables:
        label(f"{TIMES[STATE['it']]:+.0f} yr", -HW * 0.92, HH * 0.78, HH * 0.12, align="LEFT")
    if var == NONE or not STATE["ice"]: return
    lx0, lx1, ly = legend_place("var"); lh = HH * 0.05
    quad("legend_bar", lx0, lx1, ly, ly + lh, -DIST, M_LEG)
    if log:
        ticks = [10.0 ** k for k in range(int(np.ceil(lo)), int(np.floor(hi)) + 1)]
        pos = [(np.log10(t) - lo) / (hi - lo) for t in ticks]
    else:
        ticks = list(np.linspace(vmin, vmax, 5)); pos = list(np.linspace(0, 1, 5))
        if 0 < nbins <= 10:
            ticks = [vmin + k * step for k in range(int(nbins) + 1)] + ([vmax] if nbins % 1 > 1e-6 else [])
            pos = [(t - vmin) / (vmax - vmin) for t in ticks]
    every = max(1, math.ceil(len(ticks) / 6))
    for k, (t, p_) in enumerate(zip(ticks, pos)):
        if k % every == 0 or k == len(ticks) - 1 and (len(ticks) - 1) % every == 0:
            label(fmt(t), lx0 + p_ * (lx1 - lx0), ly - lh * 1.4, HH * 0.05)
    u = units(var)
    name = ("Î” " if is_diff(var) else "") + var
    label(f"{name} ({u})" if u else name, (lx0 + lx1) / 2, ly + lh * 1.5, HH * 0.055)
    p = HH * 0.04
    quad("legend_box", lx0 - 2 * p, lx1 + 2 * p, ly - lh * 1.4 - p * 1.2, ly + lh * 1.5 + HH * 0.055 + p,
         -DIST - 0.01, M_BOX)

apply_options()
apply_sun(a.sun_elev, a.sun_az, a.sun_energy)
it0 = a.index % len(TIMES) if a.index is not None else time_index(a.year)
build_geometry(it0, a.exag, a.grounding_line, a.ice)
d_vmin, d_vmax, d_log, d_cmap = default_style(a.var, STATE["f"])
START = dict(var=a.var,
             vmin=a.vmin if a.vmin is not None else d_vmin,
             vmax=a.vmax if a.vmax is not None else d_vmax,
             log=a.log if a.log is not None else d_log,
             cmap=a.cmap if a.cmap in CMAPS else d_cmap,
             step=a.cstep, reverse=a.reverse)
update_colour(**START)

def apply_view(path):
    """Camera and sun saved by the panel."""
    import json
    from mathutils import Matrix
    v = json.load(open(path))
    cam.constraints.clear()
    cam.matrix_world = Matrix(v["camera"])
    for k in ("type", "lens", "ortho_scale", "clip_start", "clip_end", "shift_x", "shift_y"):
        setattr(cam.data, k, v[k])
    sun.rotation_euler = v["sun"]
    overlay_scale()

def encode_video(frames, path, fps):
    """Assembles the PNG frames on a white background into an MP4 with Blender's own video encoder."""
    vs = bpy.data.scenes.new("video")
    vs.render.resolution_x, vs.render.resolution_y = scene.render.resolution_x, scene.render.resolution_y
    vs.render.resolution_percentage = 100
    vs.render.fps = fps
    vs.view_settings.view_transform = "Standard"
    vs.frame_start, vs.frame_end = 1, len(frames)
    se = vs.sequence_editor_create()
    strips = se.strips if hasattr(se, "strips") else se.sequences
    bg = strips.new_effect("white", "COLOR", 1, frame_start=1, length=len(frames))
    bg.color = (1, 1, 1)
    im = strips.new_image("frames", frames[0], 2, 1)
    for fpath in frames[1:]:
        im.elements.append(os.path.basename(fpath))
    im.blend_type = "ALPHA_OVER"
    ims = vs.render.image_settings
    if hasattr(ims, "media_type"): ims.media_type = "VIDEO"
    ims.file_format = "FFMPEG"
    vs.render.ffmpeg.format = "MPEG4"; vs.render.ffmpeg.codec = "H264"
    vs.render.ffmpeg.constant_rate_factor = "HIGH"
    vs.render.filepath = path
    bpy.ops.render.render(animation=True, scene=vs.name)

if a.face_view and not face_camera():
    print("--face-view needs --section")

if a.out:
    scene.render.filepath = a.out
    bpy.ops.render.render(write_still=True)
    print("written:", a.out)

elif a.video:
    if a.view_file: apply_view(a.view_file)
    os.makedirs(a.video, exist_ok=True)
    for old in os.listdir(a.video):
        if old.startswith("frame_") and old.endswith(".png"): os.remove(os.path.join(a.video, old))
    last = a.last % len(TIMES)
    steps = list(range(max(a.first, 0), last + 1, max(a.step, 1)))
    frames = []
    for k, it in enumerate(steps):
        build_geometry(it, a.exag, a.grounding_line, a.ice)
        update_colour(**START)
        scene.render.filepath = os.path.join(a.video, f"frame_{k:04d}.png")
        bpy.ops.render.render(write_still=True)
        frames.append(scene.render.filepath)
        print(f"VIDEO frame {k + 1}/{len(steps)}  (step {it}, {TIMES[it]:+.0f} yr)", flush=True)
    mp4 = os.path.join(a.video, "video.mp4")
    encode_video(frames, mp4, a.fps)
    print("VIDEO written:", mp4, flush=True)

else:
    BUSY = [False]

    NAMES = dict(cam=(bpy.data.objects, cam.name), sun=(bpy.data.objects, sun.name),
                 OVL_ROOT=(bpy.data.objects, OVL_ROOT.name), tgt=(bpy.data.objects, tgt.name),
                 PIN_COLL=(bpy.data.collections, PIN_COLL.name), M_PIN=(bpy.data.materials, M_PIN.name),
                 M_METAL=(bpy.data.materials, M_METAL.name),
                 GEO=(bpy.data.collections, GEO.name), OVL=(bpy.data.collections, OVL.name),
                 **{k: (bpy.data.materials, globals()[k].name) for k in
                    ("M_ICE", "M_LEG", "M_WATER", "M_ROCK", "M_TEXT", "M_GL", "M_ROCKLINE", "M_BOX", "M_CONT",
                     "M_ICECUT")})

    def refresh():
        """Undo (Ctrl+Z) reloads Blender's data: fetch the objects again by name."""
        global scene
        try:
            cam.name; M_ICE.name; GEO.name
            return
        except ReferenceError:
            pass
        scene = bpy.context.scene
        for k, (coll, name) in NAMES.items():
            globals()[k] = coll[name]

    def props(ctx=None):
        refresh()
        return (ctx or bpy.context).scene.calotte

    def on_colour(self, ctx):
        refresh()
        if not BUSY[0]: update_colour(self.var, self.vmin, self.vmax, self.log, self.cmap, self.cstep,
                                      self.reverse)

    def on_var(self, ctx):
        if BUSY[0]: return
        BUSY[0] = True
        self.vmin, self.vmax, self.log, self.cmap = default_style(self.var, STATE["f"]); self.cstep = 0.0
        BUSY[0] = False
        on_colour(self, ctx)

    def on_geometry(self, ctx):
        if BUSY[0]: return
        refresh()
        build_geometry(self.time_index, self.exag, self.grounding_line, self.ice)
        on_colour(self, ctx)

    def on_gl(self, ctx):
        refresh()
        o =GEO.objects.get("grounding_line")
        if o: o.hide_viewport = o.hide_render = not self.grounding_line

    def on_options(self, ctx):
        if BUSY[0]: return
        refresh()
        geo = (OPT["contours"], OPT["scale_bar"])
        OPT.update(grid=self.grid, bathymetry=self.bathymetry, scale_bar=self.scale_bar,
                   contours=self.contour_step if self.contours else 0.0)
        apply_options()
        if (OPT["contours"], OPT["scale_bar"]) != geo: on_geometry(self, ctx)

    def on_diff(self, ctx):
        if BUSY[0]: return
        refresh()
        switched = DIFF["on"] != self.diff
        DIFF.update(on=self.diff, surface=self.diff_surface, order=self.diff_order, it2=self.time_index2)
        build_geometry(self.time_index, self.exag, self.grounding_line, self.ice)
        if switched:
            BUSY[0] = True
            self.vmin, self.vmax, self.log, self.cmap = default_style(self.var, STATE["f"]); self.cstep = 0.0
            BUSY[0] = False
        on_colour(self, ctx)

    def on_sun(self, ctx):
        if BUSY[0]: return
        refresh(); apply_sun(self.sun_elev, self.sun_az, self.sun_energy)

    def on_ocean(self, ctx):
        refresh()
        M_WATER.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = self.ocean_alpha

    def on_legend(self, ctx):
        if BUSY[0]: return
        LEG.update(var=self.legend_pos)
        on_colour(self, ctx)

    def on_pins(self, ctx):
        if BUSY[0]: return
        refresh()
        p = ctx.scene.calotte
        PINS[:] = [dict(name=q.name or "?", mode=q.mode, a=q.a, b=q.b, color=tuple(q.color)) for q in p.pins]
        build_pins(); on_colour(p, ctx)

    class PinItem(bpy.types.PropertyGroup):
        name: bpy.props.StringProperty(name="Name", default="Pin", update=on_pins)
        mode: bpy.props.EnumProperty(name="Coordinates", update=on_pins,
                                     items=[("ll", "lat/lon", "latitude / longitude in degrees (south, west < 0)"),
                                            ("xy", "x/y km", "grid coordinates in km")])
        a: bpy.props.FloatProperty(name="A", update=on_pins, precision=3)
        b: bpy.props.FloatProperty(name="B", update=on_pins, precision=3)
        color: bpy.props.FloatVectorProperty(name="Colour", subtype="COLOR", size=3, min=0, max=1,
                                             default=hex_lin(PIN_HEX[0]), update=on_pins)

    class CALOTTE_OT_pin(bpy.types.Operator):
        """Add a marker, or remove this one"""
        bl_idname = "calotte.pin"; bl_label = "Marker"
        index: bpy.props.IntProperty(default=-1)
        def execute(self, ctx):
            p = props(ctx)
            if self.index < 0:
                q = p.pins.add(); BUSY[0] = True
                q.name = f"Pin {len(p.pins)}"; q.mode = "ll" if HAS_LL else "xy"
                q.color = hex_lin(PIN_HEX[(len(p.pins) - 1) % len(PIN_HEX)])
                if HAS_LL:
                    jc, ic = (CUR[0] + CUR[1]) // 2, (CUR[2] + CUR[3]) // 2
                    q.a, q.b = float(lat[jc, ic]), float((lon[jc, ic] + 180) % 360 - 180)
                else:
                    q.a, q.b = float((X0F + W / 2 / SC) / 1000), float((Y0F + L / 2 / SC) / 1000)
                BUSY[0] = False
            else:
                p.pins.remove(self.index)
            on_pins(p, ctx); return {"FINISHED"}

    CORNERS = [("tl", "Top left", ""), ("tr", "Top right", ""), ("bl", "Bottom left", ""), ("br", "Bottom right", "")]

    class CalotteProps(bpy.types.PropertyGroup):
        var: bpy.props.EnumProperty(name="Variable", items=[(NONE, NONE, "plain ice, no colour")] + [(n, n, units(n)) for n in VARS], update=on_var)
        time_index: bpy.props.IntProperty(name="Step", min=0, max=len(TIMES) - 1, update=on_geometry)
        vmin: bpy.props.FloatProperty(name="Min", update=on_colour)
        reverse: bpy.props.BoolProperty(name="Reverse", description="invert the colour map", update=on_colour)
        cstep: bpy.props.FloatProperty(name="Step", min=0, update=on_colour,
                                       description="width of the colour classes (decades in log scale); 0 = continuous")
        vmax: bpy.props.FloatProperty(name="Max", update=on_colour)
        log: bpy.props.BoolProperty(name="Log scale", update=on_colour)
        cmap: bpy.props.EnumProperty(name="Colour map", items=[(k, k, "") for k in CMAPS], update=on_colour)
        exag: bpy.props.FloatProperty(name="Vertical exaggeration", min=1, max=500, update=on_geometry)
        ocean_alpha: bpy.props.FloatProperty(name="Ocean opacity", min=0, max=1, update=on_ocean)
        grounding_line: bpy.props.BoolProperty(name="Grounding line", update=on_gl)
        ice: bpy.props.BoolProperty(name="Ice", description="show the ice (off: bedrock and sea level only)",
                                    update=on_geometry)
        show_options: bpy.props.BoolProperty(name="Options", default=False)
        diff: bpy.props.BoolProperty(name="Show difference", update=on_diff)
        diff_surface: bpy.props.EnumProperty(name="Surface", update=on_diff,
                                             items=[("A", "A", "geometry of file A"), ("B", "B", "geometry of file B")])
        diff_order: bpy.props.EnumProperty(name="Difference", update=on_diff,
                                           items=[("A-B", "A − B", ""), ("B-A", "B − A", "")])
        time_index2: bpy.props.IntProperty(name="Step B", min=0, max=len(TIMES2) - 1 if D2 else 0, update=on_diff)
        grid: bpy.props.BoolProperty(name="Model grid", description="grid of the simulation (dx, dy) on the ice",
                                     update=on_options)
        contours: bpy.props.BoolProperty(name="Contour lines", description="ice-surface contour lines",
                                         update=on_options)
        contour_step: bpy.props.FloatProperty(name="Every (m)", min=10, default=500, update=on_options)
        bathymetry: bpy.props.BoolProperty(name="Bathymetry", description="bedrock below sea level coloured by depth",
                                           update=on_options)
        scale_bar: bpy.props.BoolProperty(name="Scale bar + north", update=on_options)
        sun_elev: bpy.props.FloatProperty(name="Sun height", min=-5, max=90, subtype="FACTOR", update=on_sun)
        sun_az: bpy.props.FloatProperty(name="Sun direction", min=-180, max=360, update=on_sun)
        sun_energy: bpy.props.FloatProperty(name="Sun strength", min=0, max=20, update=on_sun)
        v_first: bpy.props.IntProperty(name="From", min=0, max=len(TIMES) - 1, description="first time step")
        v_last: bpy.props.IntProperty(name="To", min=0, max=len(TIMES) - 1, default=len(TIMES) - 1,
                                      description="last time step")
        v_step: bpy.props.IntProperty(name="Every", min=1, default=1, description="keep one time step out of N")
        v_fps: bpy.props.IntProperty(name="FPS", min=1, max=60, default=10, description="frames per second")
        v_res: bpy.props.IntVectorProperty(name="Size", size=2, min=16, default=tuple(a.res))
        v_samples: bpy.props.IntProperty(name="Samples", min=1, default=a.samples,
                                         description="render quality (higher = slower)")
        v_dir: bpy.props.StringProperty(name="Folder", subtype="DIR_PATH",
                                        default=os.path.splitext(os.path.abspath(a.nc))[0] + "_video")
        pins: bpy.props.CollectionProperty(type=PinItem)
        legend_pos: bpy.props.EnumProperty(name="Legend", items=CORNERS, default="tr", update=on_legend,
                                           description="corner of the colour bar")

    VIDEO = [None]

    class CALOTTE_OT_video(bpy.types.Operator):
        """Save the camera and the settings, then render every chosen time step in a separate Blender"""
        bl_idname = "calotte.video"; bl_label = "Render video"
        def execute(self, ctx):
            import json, subprocess
            p = props(ctx)
            if VIDEO[0] and VIDEO[0].poll() is None:
                self.report({"WARNING"}, "a video is already being rendered"); return {"CANCELLED"}
            out = bpy.path.abspath(p.v_dir).rstrip("/\\")
            os.makedirs(out, exist_ok=True)
            cd = cam.data
            view = dict(camera=[list(r) for r in cam.matrix_world], sun=list(sun.rotation_euler),
                        type=cd.type, lens=cd.lens, ortho_scale=cd.ortho_scale, clip_start=cd.clip_start,
                        clip_end=cd.clip_end, shift_x=cd.shift_x, shift_y=cd.shift_y)
            vf = os.path.join(out, "view.json")
            json.dump(view, open(vf, "w"), indent=1)
            flag = lambda name, on: f"--{name}" if on else f"--no-{name}"
            num = lambda v: repr(float(v))
            base, k = [], 0
            while k < len(argv):
                if argv[k] in ("--pin", "--pin-xy"):
                    k += 4
                    if k < len(argv) and argv[k].startswith("#"): k += 1
                    continue
                base.append(argv[k]); k += 1
            for q in PINS:
                base += ["--pin" if q["mode"] == "ll" else "--pin-xy", q["name"], num(q["a"]), num(q["b"]),
                         lin_hex(q["color"])]
            args = base + ["--var", p.var, "--vmin", num(p.vmin), "--vmax", num(p.vmax), flag("log", p.log),
                           "--cmap", p.cmap, "--cstep", num(p.cstep), flag("reverse", p.reverse), "--exag", num(p.exag), "--ocean-alpha", num(p.ocean_alpha),
                           flag("grounding-line", p.grounding_line), flag("ice", p.ice),
                           flag("grid", p.grid), flag("bathymetry", p.bathymetry), flag("scale-bar", p.scale_bar),
                           "--contours", num(p.contour_step if p.contours else 0.0),
                           "--sun-elev", num(p.sun_elev), "--sun-az", num(p.sun_az),
                           "--sun-energy", num(p.sun_energy),
                           flag("diff", p.diff), "--diff-surface", p.diff_surface, "--diff-order", p.diff_order,
                           "--index2", str(p.time_index2), "--window", *map(str, CUR),
                           "--res", str(p.v_res[0]), str(p.v_res[1]), "--samples", str(p.v_samples),
                           "--first", str(p.v_first), "--last", str(p.v_last), "--step", str(p.v_step),
                           "--fps", str(p.v_fps), "--video", out, "--view-file", vf,
                           "--legend-pos", LEG["var"]]
            if SEC["on"]:
                args += ["--section", *(num(v / 1000) for q in SEC["pts"] for v in q),
                         "--section-side", str(sec_side(sec_points()))]
            else:
                args += ["--section", "nan", "nan", "nan", "nan"]
            paths = [q for q in sys.path if "pylibs" in q]
            expr = (f"import sys, runpy; sys.path[:0] = {paths!r}; "
                    f"runpy.run_path({os.path.abspath(__file__)!r}, run_name='__main__')")
            VIDEO[0] = subprocess.Popen([bpy.app.binary_path, "-b", "--python-expr", expr, "--"] + args)
            n = len(range(p.v_first, p.v_last + 1, p.v_step))
            self.report({"INFO"}, f"video started: {n} images -> {out}")
            print(f"Video started in the background: {n} images -> {out}")
            return {"FINISHED"}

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

    def frame_camera():
        """Default oblique view of the current block."""
        from mathutils import Vector
        M = max(W, L)
        tgt.location = (W / 2, L / 2, 0)
        cam.location = (W / 2 + M * 1.05, L / 2 - M * 1.45, M * 1.15)
        d = Vector(tgt.location) - Vector(cam.location)
        cam.rotation_mode = "XYZ"
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        cam.data.type = "PERSP"; cam.data.clip_end = 1000.0
        overlay_scale()

    class CALOTTE_OT_face_view(bpy.types.Operator):
        """Face view: orthographic camera perpendicular to the section. 3D view: back to the oblique view"""
        bl_idname = "calotte.face_view"; bl_label = "Face view"
        face: bpy.props.BoolProperty(default=True)
        def execute(self, ctx):
            p = props(ctx)
            if self.face:
                if not face_camera():
                    self.report({"WARNING"}, "draw a section first"); return {"CANCELLED"}
            else:
                frame_camera()
            on_colour(p, ctx)
            area, rv3d = view3d(ctx)
            if rv3d: rv3d.view_perspective = "CAMERA"; area.tag_redraw()
            return {"FINISHED"}

    def apply_window(ctx, win):
        """Rebuilds everything on a new part of the grid."""
        p = props(ctx)
        old_dx = x[1] - x[0]
        set_window(*win)
        for ax, d in (("X", x[1] - x[0]), ("Y", y[1] - y[0])):
            M_ICE.node_tree.nodes["grid_" + ax].inputs[1].default_value = abs(d)
        build_geometry(p.time_index, p.exag, p.grounding_line, p.ice)
        on_colour(p, ctx)
        frame_camera()
        print(f"window: rows {CUR[0]}-{CUR[1]}, columns {CUR[2]}-{CUR[3]}, one point out of {a.stride}")

    def view3d(ctx):
        area = ctx.area if ctx.area and ctx.area.type == "VIEW_3D" else next(
            (ar for ar in ctx.screen.areas if ar.type == "VIEW_3D"), None)
        return area, area.spaces.active.region_3d if area else None

    class CropTool:
        """Shared mouse tool of the crop and the section (not registered itself)."""
        status = "Crop: drag a rectangle with the left button   |   Esc / right click: cancel"

        def shape(self):
            (x0, y0), (x1, y1) = self.p0, self.p1
            return [(x0, y0), (x1, y0), (x1, y0), (x1, y1), (x1, y1), (x0, y1), (x0, y1), (x0, y0)]

        def done(self, ctx, a0, a1):
            win = scene_to_window(a0.x, a1.x, a0.y, a1.y)
            if win[1] - win[0] < 3 * a.stride or win[3] - win[2] < 3 * a.stride:
                self.report({"WARNING"}, "rectangle too small"); return {"CANCELLED"}
            apply_window(ctx, win)
            return {"FINISHED"}

        def draw_rect(self, ctx):
            import gpu
            from gpu_extras.batch import batch_for_shader
            if self.p0 is None: return
            pts = self.shape()
            sh = gpu.shader.from_builtin("UNIFORM_COLOR")
            gpu.state.line_width_set(2.0)
            b = batch_for_shader(sh, "LINES", {"pos": pts}); sh.uniform_float("color", (1, 0.4, 0.1, 1)); b.draw(sh)

        def to_scene(self, ctx, co):
            from bpy_extras.view3d_utils import region_2d_to_location_3d
            return region_2d_to_location_3d(ctx.region, ctx.region_data, co, (0, 0, 0))

        def finish(self, ctx):
            bpy.types.SpaceView3D.draw_handler_remove(self.handle, "WINDOW")
            ctx.workspace.status_text_set(None)
            self.rv3d.view_perspective = "CAMERA"
            ctx.area.tag_redraw()

        def invoke(self, ctx, event):
            area, rv3d = view3d(ctx)
            if rv3d is None or ctx.area is None or ctx.area.type != "VIEW_3D":
                self.report({"WARNING"}, "use the button from the 3D view side panel"); return {"CANCELLED"}
            from mathutils import Quaternion
            self.rv3d = rv3d; self.p0 = self.p1 = None
            rv3d.view_perspective = "ORTHO"
            rv3d.view_rotation = Quaternion((1, 0, 0, 0))
            rv3d.view_location = (W / 2, L / 2, 0)
            rv3d.view_distance = max(W, L) * 0.75
            self.handle = bpy.types.SpaceView3D.draw_handler_add(self.draw_rect, (ctx,), "WINDOW", "POST_PIXEL")
            ctx.workspace.status_text_set(self.status)
            ctx.window_manager.modal_handler_add(self)
            return {"RUNNING_MODAL"}

        def modal(self, ctx, event):
            ctx.area.tag_redraw()
            if event.type in {"MIDDLEMOUSE", "WHEELUPMOUSE", "WHEELDOWNMOUSE"}:
                return {"PASS_THROUGH"}
            if event.type in {"ESC", "RIGHTMOUSE"}:
                self.finish(ctx); return {"CANCELLED"}
            co = (event.mouse_region_x, event.mouse_region_y)
            if event.type == "LEFTMOUSE" and event.value == "PRESS":
                self.p0 = self.p1 = co
            elif event.type == "MOUSEMOVE" and self.p0 is not None:
                self.p1 = co
            elif event.type == "LEFTMOUSE" and event.value == "RELEASE" and self.p0 is not None:
                a0, a1 = self.to_scene(ctx, self.p0), self.to_scene(ctx, co)
                self.finish(ctx)
                return self.done(ctx, a0, a1)
            return {"RUNNING_MODAL"}

    class CALOTTE_OT_crop(CropTool, bpy.types.Operator):
        """Top view of the block: draw a rectangle with the left mouse button to keep only that part"""
        bl_idname = "calotte.crop"; bl_label = "Crop"

    class CALOTTE_OT_section(CropTool, bpy.types.Operator):
        """Top view of the block: click the points of a line (two or more, for an angle); the block is cut
        vertically along it and the side facing the camera is removed"""
        bl_idname = "calotte.section"; bl_label = "Section"
        status = ("Section: left click = add a point   |   Enter / right click = finish   |   "
                  "Backspace = remove last point   |   Esc = cancel")

        def invoke(self, ctx, event):
            self.pts = []
            return super().invoke(ctx, event)

        def shape(self):
            pts = self.pts + [self.p1]
            return [q for a_, b_ in zip(pts[:-1], pts[1:]) for q in (a_, b_)]

        def modal(self, ctx, event):
            ctx.area.tag_redraw()
            if event.type in {"MIDDLEMOUSE", "WHEELUPMOUSE", "WHEELDOWNMOUSE"}:
                return {"PASS_THROUGH"}
            if event.type == "ESC":
                self.finish(ctx); return {"CANCELLED"}
            if not hasattr(self, "pts"): self.pts = []
            co = (event.mouse_region_x, event.mouse_region_y)
            if event.type == "MOUSEMOVE":
                self.p1 = co
            elif event.type == "LEFTMOUSE" and event.value == "PRESS":
                self.pts.append(co); self.p0 = self.pts[0]; self.p1 = co
                if len(self.pts) == SEC_MAX: return self.close(ctx)
            elif event.type == "BACK_SPACE" and event.value == "PRESS" and self.pts:
                self.pts.pop()
                if not self.pts: self.p0 = None
            elif event.type in {"RET", "NUMPAD_ENTER", "RIGHTMOUSE"} and event.value == "PRESS":
                return self.close(ctx)
            return {"RUNNING_MODAL"}

        def close(self, ctx):
            self.finish(ctx)
            Q = [self.to_scene(ctx, co) for co in self.pts]
            Q = [q for k, q in enumerate(Q) if k == 0 or math.hypot(q.x - Q[k - 1].x, q.y - Q[k - 1].y) > 1e-6]
            if len(Q) < 2 or max(math.hypot(q.x - Q[0].x, q.y - Q[0].y) for q in Q) < 2 * abs(x[1] - x[0]):
                self.report({"WARNING"}, "click at least two points"); return {"CANCELLED"}
            SEC.update(on=True, pts=[(X0F + q.x / SC, Y0F + q.y / SC) for q in Q], side=0)
            SEC["side"] = sec_side(sec_points())
            on_geometry(props(ctx), ctx)
            return {"FINISHED"}

    class CALOTTE_OT_section_edit(bpy.types.Operator):
        """Flip the removed side of the section, or remove the section"""
        bl_idname = "calotte.section_edit"; bl_label = "Section"
        action: bpy.props.StringProperty(default="flip")
        def execute(self, ctx):
            p = props(ctx)
            if self.action == "flip":
                SEC["side"] = -sec_side(sec_points())
            else:
                SEC["on"] = False
            on_geometry(p, ctx); return {"FINISHED"}

    class CALOTTE_OT_full(bpy.types.Operator):
        """Back to the whole grid of the file"""
        bl_idname = "calotte.full"; bl_label = "Whole grid"
        def execute(self, ctx):
            apply_window(ctx, (0, ny_, 0, nx_)); return {"FINISHED"}

    class CALOTTE_PT_panel(bpy.types.Panel):
        bl_label = "Calotte"; bl_space_type = "VIEW_3D"; bl_region_type = "UI"; bl_category = "Calotte"
        def draw(self, ctx):
            l = self.layout
            l.label(text=os.path.basename(a.nc), icon="FILE")
            l.label(text="F12: render the camera view")

    def sub_panel(idname, label, icon, draw, closed=False, poll=None):
        """Collapsible section of the Calotte panel."""
        attrs = dict(bl_label=label, bl_space_type="VIEW_3D", bl_region_type="UI", bl_category="Calotte",
                     bl_parent_id="CALOTTE_PT_panel", bl_options={"DEFAULT_CLOSED"} if closed else set(),
                     draw=lambda self, ctx: draw(self.layout, props(ctx)),
                     draw_header=lambda self, ctx: self.layout.label(icon=icon))
        if poll: attrs["poll"] = classmethod(lambda cls, ctx: poll())
        return type(idname, (bpy.types.Panel,), attrs)

    def draw_time(l, p):
        l.label(text=f"{TIMES[p.time_index]:+.0f} yr")
        r = l.row(align=True)
        r.operator("calotte.step", text="", icon="TRIA_LEFT").delta = -1
        r.prop(p, "time_index", text="")
        r.operator("calotte.step", text="", icon="TRIA_RIGHT").delta = 1

    def draw_colour(l, p):
        l.prop(p, "var")
        if p.var != NONE:
            r = l.row(align=True); r.prop(p, "vmin"); r.prop(p, "vmax"); r.prop(p, "cstep")
            r = l.row(); r.prop(p, "log"); r.operator("calotte.auto_range", text="Auto")
            r = l.row(); r.prop(p, "cmap"); r.prop(p, "reverse")
            l.prop(p, "legend_pos")

    def draw_display(l, p):
        l.prop(p, "exag"); l.prop(p, "ocean_alpha")
        r = l.row(align=True)
        r.operator("calotte.crop", text="Crop (draw rectangle)", icon="SELECT_SET")
        r.operator("calotte.full", text="Whole grid", icon="FULLSCREEN_EXIT")

    def draw_diff(l, p):
        l.label(text=f"A: {os.path.basename(a.nc)}   (Time above)")
        l.label(text=f"B: {os.path.basename(a.nc2)}")
        l.prop(p, "diff")
        c = l.column(); c.enabled = p.diff
        c.label(text=f"B time   {TIMES2[p.time_index2]:+.0f} yr")
        c.prop(p, "time_index2")
        c.row().prop(p, "diff_order", expand=True)
        r = c.row(); r.label(text="Surface of"); r.prop(p, "diff_surface", expand=True)
        if p.diff and p.var not in COMMON and p.var != NONE:
            c.label(text=f"'{p.var}' is not in file B", icon="ERROR")

    def draw_options(l, p):
        r = l.row(); r.prop(p, "ice"); r.prop(p, "grounding_line")
        r = l.row(); r.prop(p, "grid"); r.prop(p, "bathymetry")
        r = l.row(); r.prop(p, "contours")
        s = r.row(); s.enabled = p.contours; s.prop(p, "contour_step")
        l.prop(p, "scale_bar")
        r = l.row(); r.label(text="Markers", icon="PINNED")
        r.operator("calotte.pin", text="Add", icon="ADD").index = -1
        for k, q in enumerate(p.pins):
            b = l.box(); r = b.row(align=True)
            r.prop(q, "color", text=""); r.prop(q, "name", text="")
            r.operator("calotte.pin", text="", icon="X").index = k
            r = b.row(align=True); r.prop(q, "mode", text="")
            r.prop(q, "a", text="Lat" if q.mode == "ll" else "X"); r.prop(q, "b", text="Lon" if q.mode == "ll" else "Y")
        l.label(text="Sun", icon="LIGHT_SUN")
        c = l.column(align=True); c.prop(p, "sun_elev"); c.prop(p, "sun_az"); c.prop(p, "sun_energy")

    def draw_section(l, p):
        r = l.row(align=True)
        r.operator("calotte.section", text="Draw line", icon="SELECT_SET")
        s = r.row(align=True); s.enabled = SEC["on"]
        s.operator("calotte.section_edit", text="Flip", icon="ARROW_LEFTRIGHT").action = "flip"
        s.operator("calotte.section_edit", text="", icon="X").action = "clear"
        r = l.row(align=True); r.enabled = SEC["on"]
        r.operator("calotte.face_view", text="Face view", icon="VIEW_ORTHO").face = True
        r.operator("calotte.face_view", text="3D view", icon="VIEW_PERSPECTIVE").face = False

    def draw_video(l, p):
        r = l.row(align=True); r.prop(p, "v_first"); r.prop(p, "v_last"); r.prop(p, "v_step")
        r = l.row(align=True); r.prop(p, "v_res", text=""); r.prop(p, "v_fps")
        l.prop(p, "v_samples"); l.prop(p, "v_dir", text="")
        running = VIDEO[0] is not None and VIDEO[0].poll() is None
        l.operator("calotte.video", text="Rendering… (see terminal)" if running else "Render video",
                   icon="RENDER_ANIMATION")

    SUB_PANELS = [
        sub_panel("CALOTTE_PT_time", "Time", "TIME", draw_time, closed=True),
        sub_panel("CALOTTE_PT_colour", "Variable", "COLOR", draw_colour, closed=True),
        sub_panel("CALOTTE_PT_display", "Display", "SCENE_DATA", draw_display, closed=True),
        sub_panel("CALOTTE_PT_diff", "Difference", "ARROW_LEFTRIGHT", draw_diff, closed=True, poll=lambda: D2 is not None),
        sub_panel("CALOTTE_PT_options", "Options", "PREFERENCES", draw_options, closed=True),
        sub_panel("CALOTTE_PT_section", "Section", "MOD_BOOLEAN", draw_section, closed=True),
        sub_panel("CALOTTE_PT_video", "Video", "RENDER_ANIMATION", draw_video, closed=True),
    ]

    for c in (PinItem, CALOTTE_OT_pin, CalotteProps, CALOTTE_OT_step, CALOTTE_OT_auto, CALOTTE_OT_video, CALOTTE_OT_crop, CALOTTE_OT_section,
              CALOTTE_OT_section_edit, CALOTTE_OT_face_view, CALOTTE_OT_full, CALOTTE_PT_panel, *SUB_PANELS):
        bpy.utils.register_class(c)
    bpy.types.Scene.calotte = bpy.props.PointerProperty(type=CalotteProps)
    BUSY[0] = True
    p = scene.calotte
    p.var = START["var"]; p.vmin, p.vmax = START["vmin"], START["vmax"]
    p.log, p.cmap, p.cstep, p.reverse = START["log"], START["cmap"], START["step"], START["reverse"]
    p.time_index, p.exag = it0, a.exag
    p.ocean_alpha, p.grounding_line, p.ice = a.ocean_alpha, a.grounding_line, a.ice
    p.grid, p.bathymetry, p.scale_bar = a.grid, a.bathymetry, a.scale_bar
    p.contours, p.contour_step = a.contours > 0, a.contours if a.contours > 0 else 500.0
    p.sun_elev, p.sun_az, p.sun_energy = a.sun_elev, a.sun_az, a.sun_energy
    p.diff, p.diff_surface, p.diff_order, p.time_index2 = DIFF["on"], DIFF["surface"], DIFF["order"], DIFF["it2"]
    p.legend_pos = LEG["var"]
    p.pins.clear()
    for d_ in PINS:
        q = p.pins.add(); q.name, q.mode, q.a, q.b = d_["name"], d_["mode"], d_["a"], d_["b"]
        q.color = d_["color"]
    BUSY[0] = False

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
            sp.show_region_ui = True
    def select_tab():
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
    view_prefs = bpy.context.preferences.view
    if view_prefs.show_splash:
        view_prefs.show_splash = False
        def restore_splash():
            bpy.context.preferences.view.show_splash = True
            return None
        bpy.app.timers.register(restore_splash, first_interval=3.0)
    print("Ready: side panel 'Calotte' (key N). Wheel = zoom, middle-click = orbit, F12 = render")
