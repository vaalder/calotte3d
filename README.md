# calotte3d

3D visualisation of ice-sheet simulations (NetCDF output) with **Blender**:
a block diagram showing bedrock, ocean and ice, coloured by any field of the file.

Open a NetCDF file and **everything is driven from the "Calotte" side panel**, like ncview:
pick the variable, the time step, the colour range and colour map, then navigate with the mouse
and press `F12` to render what you see.

### Examples

<table>
  <tr>
    <th>Antarctica</th><th>Antarctica, other side</th>
  </tr>
  <tr>
    <td><img src="docs/ant_exemple.png" width="420" alt="Antarctic ice sheet, present day"></td>
    <td><img src="docs/ant2_exemple.png" width="420" alt="Antarctic ice sheet seen from the other side"></td>
  </tr>
  <tr>
    <th>Greenland</th><th>Close-up near Dumont d'Urville, 11 000 years ago</th>
  </tr>
  <tr>
    <td><img src="docs/gris.png" width="420" alt="Greenland ice sheet, present day"></td>
    <td><img src="docs/DDU_exemple.png" width="420" alt="Ice shelves near Dumont d'Urville, 11 000 years ago"></td>
  </tr>
</table>

![Deglaciation around Dumont d'Urville, 25 000 years ago to present](docs/demo.gif)

*Deglaciation around Dumont d'Urville, from 25 000 years ago to present
(oblique view, and top view with the grounding line in black).*

## Installation (Linux)

```bash
sudo snap install blender --classic     # or Blender from blender.org
git clone https://github.com/vaalder/calotte3d.git calotte3d && cd calotte3d
chmod +x *.sh
./install.sh                            # installs netCDF4 for Blender's Python (into ./pylibs)
```

If Blender is not on your `PATH`: `export BLENDER=/path/to/blender`.

## Usage

```bash
./explore.sh run.nc
```

To try it straight away, the repository includes a small example file
(Antarctica, 381 × 381 grid at 16 km, one time step, 5 MB):

```bash
./explore.sh antarctica_example.nc
```

### The "Calotte" panel

Blender opens with the **"Calotte" side panel** (key `N` to show / hide it).
Everything is set there, no need to restart Blender:

<img src="docs/panel.webp" width="800" alt="Blender window with the Calotte side panel">

| Panel | Meaning |
|---|---|
| **Time** | ◀ ▶ buttons, step number (year shown above), Play / Pause |
| **Variable** | any `(time, y, x)` field of the file, drawn on the ice surface — switching is instant |
| **Min / Max, Log scale, Auto** | colour-bar range; *Auto* takes the 2–98 % range of the values on the ice |
| **Colour map** | `default`, `viridis`, `plasma`, `magma`, `blues`, `RdBu` |
| **Display** | vertical exaggeration, ocean opacity, grounding line on/off |

Each variable gets a sensible default (log scale 1–3000 for velocities, symmetric `RdBu` for `Hdot`, …).
Changing the time step or the exaggeration rebuilds the geometry (a fraction of a second on a regional grid).

### Navigation

You look through the camera, and navigating moves it:

| Action | Control |
|---|---|
| orbit | middle-click drag |
| pan | Shift + middle-click drag |
| zoom | mouse wheel |
| final render of what you see | `F12` (then `Alt+S` to save) |
| real-time render in the viewport | `Z` → Rendered |

### Command-line options

The same settings can still be given at start-up, to open Blender directly on a given view:

```bash
./explore.sh run.nc --year -12000 --var Hdot
./explore.sh run.nc --zoom --var Umag --vmin 10 --vmax 1000 --cmap viridis
./explore.sh run.nc --center -66.66 140.0 --size 800 400      # 800 × 400 km block around a point
./explore.sh run.nc --xlim 1400 1700 --ylim 500 800           # same, in grid coordinates (km)
```

| Option | Meaning |
|---|---|
| `--year`, `--index` | time step, as a date in years or as a raw index |
| `--var` | variable drawn on the ice |
| `--vmin`, `--vmax` | colour-bar range |
| `--log`, `--no-log` | log or linear colour scale |
| `--cmap` | colour map |
| `--exag` | vertical exaggeration (default 50) |
| `--no-grounding-line` | hide the grounding line |
| `--center LAT LON` | zoom on a point (needs `lat` / `lon` in the file) … |
| `--size KM [KM]` | … with this size in km: one value = square, two = width × height (default 500) |
| `--xlim XMIN XMAX`, `--ylim YMIN YMAX` | zoom in grid coordinates (km), e.g. read from ncview |
| `--zoom` | preset: block centred on Dumont d'Urville, out to Mertz Glacier |
| `--rename NAME=FILEVAR …` | variable names of your file, if they differ (see below) |


## Expected data

Regular grid (x, y in metres) with the variables:

| Variable | Description |
|---|---|
| `time` | years |
| `x`, `y`, `lat`, `lon` | coordinates |
| `sealevel` | sea level (m), per time step |
| `H` | ice thickness (m) — ice where `H > 1 m` |
| `S`, `B` | ice surface and ice base elevation (m) |
| `Bsoc` | bedrock elevation (m) |
| `Mk` | mask: 0 = grounded ice, 1 = otherwise |
| any other `(time, y, x)` field | can be drawn on the ice surface (`Umag`, `Hdot`, `Tann`, `Bmelt`, …) |

These are the GRISLI names. If your file uses other names (e.g. ISMIP6 / CF conventions), map them with `--rename`:

```bash
./explore.sh run.nc --rename H=lithk S=usurf B=base Bsoc=topg Mk=mask sealevel=sl
```

Names that can be renamed: `time`, `x`, `y`, `lat`, `lon`, `sealevel`, `H`, `S`, `B`, `Bsoc`, `Mk`.
`sealevel` is optional (0 m if absent), `lat` / `lon` are only needed for `--zoom`.
If a variable is missing, the script stops and says which one.

## Rendering

- ice coloured by the selected variable, grounding line (`Mk` boundary) in black;
- transparent ocean between the bedrock and sea level (or the ice-shelf base);
- brown bedrock with a dark line along the cut faces.
