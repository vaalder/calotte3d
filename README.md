# calotte3d

3D visualisation of ice-sheet simulations (NetCDF output) with **Blender**:
a diagram showing bedrock, ocean and ice (grounded / floating),
coloured by surface velocity.

Pick a NetCDF file and a time step: Blender opens on the scene, you navigate with the mouse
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
./explore.sh run.nc --zoom --year -12000 --var Hdot
```

Blender opens with a **"Calotte" side panel** (key `N`), like ncview:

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

Start-up options: `--year` / `--index` (time step), `--var`, `--vmin`, `--vmax`, `--log` / `--no-log`, `--cmap`,
`--exag` (default 50), `--zoom` (block centred on Dumont d'Urville, out to Mertz Glacier), `--no-grounding-line`.

In Blender you look through the camera, and navigating moves it:

| Action | Control |
|---|---|
| orbit | middle-click drag |
| pan | Shift + middle-click drag |
| zoom | mouse wheel |
| final render of what you see | `F12` (then `Alt+S` to save) |
| real-time render in the viewport | `Z` → Rendered |
| change the exaggeration on the fly | `A`, then `S` `Z` factor, `Enter` |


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

## Rendering

- ice coloured by the selected variable, grounding line (`Mk` boundary) in black;
- transparent ocean between the bedrock and sea level (or the ice-shelf base);
- brown bedrock with a dark line along the cut faces.
