# calotte3d

3D visualisation of ice-sheet simulations (NetCDF output) with **Blender**:
a block diagram showing bedrock, ocean and ice, coloured by any field of the file.

Open a NetCDF file and **everything is driven from the "Calotte" side panel**, like ncview:
pick the variable, the time step, the colour range and colour map, then navigate with the mouse
and press `F12` to render what you see.

<p align="center">
  <img src="docs/ant_exemple_2_bedmachinev3.png" width="760" alt="Antarctic ice sheet from BedMachine Antarctica v3"><br>
  <sub>Antarctic ice sheet from BedMachine Antarctica v3</sub>
</p>

### Examples

<table>
  <tr>
    <td align="center"><img src="docs/ant_exemple.png" width="205" alt="Antarctic ice sheet"><br><sub>Antarctica</sub></td>
    <td align="center"><img src="docs/ant2_exemple.png" width="205" alt="Antarctic ice sheet, other side"><br><sub>Antarctica, other side</sub></td>
    <td align="center"><img src="docs/gris.png" width="205" alt="Greenland ice sheet"><br><sub>Greenland</sub></td>
    <td align="center"><img src="docs/DDU_exemple.png" width="205" alt="Ice shelves near Dumont d'Urville"><br><sub>Dumont d'Urville, 11 000 years ago</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/ant2_exemple_bedmachinev3.png" width="205" alt="BedMachine Antarctica v3 without ice"><br><sub>BedMachine v3, without ice</sub></td>
    <td align="center"><img src="docs/isoligne.png" width="205" alt="Ice-surface contour lines"><br><sub>Contour lines (Options)</sub></td>
    <td align="center"><img src="docs/diff.png" width="205" alt="Thickness change between two dates"><br><sub>Thickness change (Difference)</sub></td>
  </tr>
</table>

<p align="center">
  <img src="docs/demo.gif" width="560" alt="Deglaciation around Dumont d'Urville, 25 000 years ago to present"><br>
  <sub>Deglaciation around Dumont d'Urville, 25 000 years ago to present (oblique view, and top view with the grounding line)</sub>
</p>

<p align="center">
  <img src="docs/wmip2.gif" width="560" alt="Ice thickness change relative to present, video in Difference mode"><br>
  <sub>Thickness change relative to present (Difference mode, video from the panel)</sub>
</p>

<sub>Click an image to see it full size.</sub>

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
Everything is set there, no need to restart Blender. Each section starts folded and unfolds by clicking its title:

<img src="docs/panel.webp" width="800" alt="Blender window with the Calotte side panel">

| Panel | Meaning |
|---|---|
| **Time** | ◀ ▶ buttons, step number (year shown above) |
| **Variable** | any `(time, y, x)` field of the file, drawn on the ice surface — switching is instant; `none` = plain ice, no colour bar |
| **Min / Max, Log scale, Auto** | colour-bar range; *Auto* takes the 2–98 % range of the values on the ice |
| **Step** | width of the colour classes (e.g. 500 m; in decades with log scale, e.g. 0.5); 0 = continuous colour bar |
| **Colour map**, **Reverse** | `default`, `viridis`, `plasma`, `magma`, `blues`, `RdBu`, all the [Scientific colour maps](https://www.fabiocrameri.ch/colourmaps/) of F. Crameri (`batlow`, `vik`, `roma`, …) and all [cmocean](https://matplotlib.org/cmocean/) maps (`cmo.thermal`, `cmo.ice`, `cmo.balance`, …) |
| **Difference** (with `--nc2`) | difference of the selected variable between two files or two dates, see below |
| **Display** | vertical exaggeration, ocean opacity; **Crop**: the view switches to the top, drag a rectangle with the left mouse button and only that part is kept (finer grid on large files); **Whole grid** goes back |
| **Options** (click to open) | ice on/off (off: bedrock and sea level only), grounding line on/off, model grid (dx, dy) on the ice, ice-surface contour lines every N m, bathymetry colours below sea level, scale bar + north arrow (north needs `lat` / `lon`), **Markers** (pins with a metal needle and a coloured head, at a latitude / longitude or at grid coordinates in km; colour and name are listed under the colour bar; **Add** / ✕), sun height / direction / strength |
| **Section** | vertical cut through the block along a drawn line, face view, see below |
| **Video** | render all (or some) time steps with the current view, see below |

Each variable gets a sensible default (log scale 1–3000 for velocities, symmetric `RdBu` for `Hdot`, …).
Changing the time step or the exaggeration rebuilds the geometry (a fraction of a second on a regional grid).

### Difference between two files (or two dates)

Give a second file with the same grid:

```bash
./explore.sh runA.nc --nc2 runB.nc
./explore.sh run.nc --nc2 run.nc          # same file: change between two dates
```

A **Difference** box then appears in the panel:

| Setting | Meaning |
|---|---|
| **Show difference** | draws `A − B` of the selected variable on the ice (otherwise file A only) |
| time step (Time box) / **Step B** | date used in A / date used in B (B stays fixed when A changes, also in videos) |
| **A − B / B − A** | sign of the difference |
| **Surface of A / B** | which file gives the geometry (ice, bedrock, sea level) |

The colour range is symmetric around 0 (`vik` colour map), the legend shows `Δ variable` and the two dates.
Command line: `--nc2`, `--diff`, `--year2` / `--index2`, `--diff-order A-B|B-A`, `--diff-surface A|B`.

### Vertical section

In the **Section** box:

| Setting | Meaning |
|---|---|
| **Draw line** | the view switches to the top; click the points of the line with the left button (two points: straight cut; three or more, up to 10: broken line, e.g. an angle to cut out a corner of the block), then Enter or right click (Backspace removes the last point). The block is cut vertically along the line (extended to the block edges), the side facing the camera is removed and the cut faces show the ice, bedrock and ocean. **Flip** removes the other side, **✕** removes the section |
| **Face view / 3D view** | orthographic camera perpendicular to the section (its longest piece), framed on it / back to the oblique view |

The section is kept in videos.
Command line: `--section X0 Y0 X1 Y1 [X2 Y2 …]` (km, grid coordinates), `--section-side -1|1`, `--face-view`.

```bash
./explore.sh RESULTATS/run_class01_01.nc --exag 150 --section 0 300 2400 -300
```
### Making a video

Set up the view in Blender (camera, variable, colour range, exaggeration, sun…), then in the **Video** box:

| Setting | Meaning |
|---|---|
| **From / To / Every** | first and last time-step index, and keep one step out of N (default: every step of the file) |
| **Size, FPS** | image size in pixels, frames per second |
| **Samples** | render quality (higher = slower) |
| **Folder** | where the images and the video are written (default: next to the NetCDF file) |

**Render video** saves the camera and the settings, then renders in a separate Blender in the background:
the window stays usable and progress is printed in the terminal.
The folder then contains one transparent PNG per time step (`frame_0000.png`, …) and `video.mp4` (white background).

Without opening the window:

```bash
blender -b -P render_frame.py -- --nc run.nc --video out_dir --first 0 --last -1 --step 1 --fps 10
```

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
| `--var` | variable drawn on the ice (`none` = plain ice) |
| `--vmin`, `--vmax` | colour-bar range |
| `--log`, `--no-log` | log or linear colour scale |
| `--cmap` | colour map |
| `--reverse` | invert the colour map |
| `--legend-pos` | corner of the colour bar: `tl`, `tr`, `bl`, `br` (**Legend** in the Variable box) |
| `--cstep` | width of the colour classes (0 = continuous) |
| `--exag` | vertical exaggeration (default 50) |
| `--no-grounding-line` | hide the grounding line |
| `--no-ice` | hide the ice: bedrock and sea level only |
| `--center LAT LON` | zoom on a point (needs `lat` / `lon` in the file) … |
| `--size KM [KM]` | … with this size in km: one value = square, two = width × height (default 500) |
| `--xlim XMIN XMAX`, `--ylim YMIN YMAX` | zoom in grid coordinates (km), e.g. read from ncview |
| `--window ROW0 ROW1 COL0 COL1` | part of the grid as file indices (what the Crop button sets) |
| `--zoom` | preset: block centred on Dumont d'Urville, out to Mertz Glacier |
| `--grid` | model grid on the ice |
| `--contours M` | ice-surface contour lines every M metres |
| `--bathymetry` | bedrock below sea level coloured by depth |
| `--scale-bar` | scale bar (km) and north arrow |
| `--pin NAME LAT LON [#RRGGBB]`, `--pin-xy NAME X Y [#RRGGBB]` | marker at a point (degrees, south / west negative; or km) with an optional head colour, repeatable, e.g. `--pin "Dome C" -75.1 123.35 '#e41a1c'` |
| `--sun-elev`, `--sun-az`, `--sun-energy` | sun height and direction (degrees), strength |
| `--video DIR` | render a video (PNG per time step + `video.mp4`) instead of opening the window |
| `--first`, `--last`, `--step`, `--fps` | time steps and speed of the video |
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
./explore.sh BedMachineAntarctica-v3.nc --rename H=thickness S=surface Bsoc=bed
```

Large grids (more than 1 million points, e.g. BedMachine at 500 m) are automatically thinned
(one point out of N, printed at start-up); choose it yourself with `--stride N`.
Decreasing `x` / `y` axes are handled.

Names that can be renamed: `time`, `x`, `y`, `lat`, `lon`, `sealevel`, `H`, `S`, `B`, `Bsoc`, `Mk`.
Optional variables:
- `time`: without it, fields may be 2D `(y, x)`: a single time step, no date shown;
- `B`: without it, the ice base is computed as `S − H`;
- `Mk`: without it, grounded / floating ice is found with the flotation criterion
  (floating where `Bsoc + H·ρi/ρw < sea level`). Only map a mask with `--rename Mk=…` if it uses the
  same convention (0 = grounded); e.g. the BedMachine `mask` does not;
- `sealevel`: 0 m if absent;
- `lat` / `lon`: only needed for `--zoom` / `--center`.
If a variable is missing, the script stops and says which one.

## Rendering

- ice coloured by the selected variable, grounding line (`Mk` boundary) in black;
- transparent ocean between the bedrock and sea level (or the ice-shelf base);
- brown bedrock with a dark line along the cut faces.

## Credits

Colour maps: Crameri, F. (2018), Scientific colour maps, Zenodo, doi:10.5281/zenodo.1243862;
Thyng, K. M. et al. (2016), True colors of oceanography, Oceanography 29(3), doi:10.5670/oceanog.2016.66 (cmocean).
Both are distributed under the MIT licence; their colours are stored in `colormaps.json`.

## Acknowledgements

Parts of the code and of this README were written with the assistance of Claude.
The scientific choices, the testing on model output and the final review were done by the author.
