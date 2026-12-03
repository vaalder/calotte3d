# calotte3d

3D visualisation of ice-sheet simulations (NetCDF output) with **Blender**:
a cut-away block diagram showing bedrock, ocean and ice (grounded / floating),
coloured by surface velocity.

Pick a NetCDF file and a time step: Blender opens on the scene, you navigate with the mouse
and press `F12` to render what you see.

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
```

| Option | Meaning |
|---|---|
| `--file` | NetCDF file (required) |
| `--year` | date in years (the nearest time step is used) |
| `--index` | raw time-step index, overrides `--year` |
| `--zoom` | block centred on Dumont d'Urville, out to Mertz Glacier |
| `--exag` | vertical exaggeration (default 50) |

In Blender you look through the camera, and navigating moves it:

| Action | Control |
|---|---|
| orbit | middle-click drag |
| pan | Shift + middle-click drag |
| zoom | mouse wheel |
| final render of what you see | `F12` (then `Alt+S` to save) |
| real-time render in the viewport | `Z` → Rendered |
| change the exaggeration on the fly | `A`, then `S` `Z` factor, `Enter` |

### Advanced

`explore.sh` runs `render_frame.py` inside Blender. The script can also be called directly, with more options
(`--view top` for a map view with the grounding line, `--background {charcoal,grey,white,night,sky}`,
`--ocean-alpha`, `--stride`, …):

```bash
blender -P render_frame.py -- --nc run.nc --year 0 --view top
blender -b -P render_frame.py -- --help
```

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
| `Umag` | surface velocity (m/yr), log scale 1–3000 |

## Rendering

- ice coloured by surface velocity (floating ice: a more cyan palette);
- transparent ocean between the bedrock and sea level (or the ice-shelf base);
- brown bedrock with a dark line along the cut faces;
- top view: grounding line (`Mk` boundary) in black;
- orange pin on Dumont d'Urville when the site lies inside the grid.
