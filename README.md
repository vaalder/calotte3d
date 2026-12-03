# calotte3d

3D visualisation of ice-sheet simulations (NetCDF output) with **Blender**:
a cut-away block diagram showing bedrock, ocean and ice (grounded / floating),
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

### Explore a time step

```bash
./explore.sh --file run.nc --year -12000
./explore.sh --file run.nc --index 30 --zoom --exag 20
./explore.sh --file run.nc --cmap viridis --vmin 10 --vmax 1000
```

| Option | Meaning |
|---|---|
| `--file` | NetCDF file (required) |
| `--year` | date in years (the nearest time step is used) |
| `--index` | raw time-step index, overrides `--year` |
| `--zoom` | block centred on Dumont d'Urville, out to Mertz Glacier |
| `--exag` | vertical exaggeration (default 50) |
| `--cmap` | velocity colour map: `default`, `viridis`, `plasma`, `magma`, `blues` |
| `--vmin`, `--vmax` | velocity range of the colour bar, in m/yr, log scale (default 1 and 3000) |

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
| `Umag` | surface velocity (m/yr) |

## Rendering

- ice coloured by surface velocity on a log scale (floating ice: tinted cyan to stay distinct);
- transparent ocean between the bedrock and sea level (or the ice-shelf base);
- brown bedrock with a dark line along the cut faces.
