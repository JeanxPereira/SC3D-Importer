<p align="center">
  <img src="res/logo_blender.svg" width="256" alt="Blender Logo" />
  &nbsp;&nbsp;&nbsp;&nbsp;
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="res/logo_supercell_white.svg" />
    <img src="res/logo_supercell.svg" width="256" alt="Supercell Logo" />
  </picture>
</p>

<h1 align="center">Supercell SC3D (.scw) Importer</h1>
<p align="center">Blender add-on to import Supercell <code>.scw</code> scenes: meshes, materials, skeleton/skin, cameras, and animations.</p>

## Features

* Imports Supercell **`.scw`** (SC3D) geometry with **UVs** (multi-UV support) and **split normals**
* Builds an **Armature** from bind matrices (falls back to node hierarchy when bind data is missing)
* **Skinning**: creates vertex groups and Armature modifier from joint/weight buffers
* **Materials** (Principled BSDF): diffuse/ambient color, diffuse texture, alpha mask, lightmaps (diffuse/spec), emission map
* **Cameras**: creates Camera objects with clip planes and FOV (X-FOV → V-FOV conversion, aspect preserved)
* **Animations**:
  * Imports separate `.scw` animation files into Actions
  * Keys **bones**, the **CHARACTER** root, and **cameras/empties**
  * Rest-pose aware; **Linear** interpolation; **auto FPS** (reads `HEAD.frame_rate`, defaults to 30)
* **Base camera tracks**: files ending with **`_base_cam.scw`** are applied as camera/base pose animations in one pass
* **Library resolution**: resolves `HEAD.lib_name` in nearby folders (including `sc3d/`)
* Organizes output in an **SC3D_Import** collection

<!-- ## Issues / Limitations

* UV set selection is heuristic; edge cases may prefer a different set/order
* No normal-map hookup (format provides per-vertex normals; shader graph kept minimal)
* Game-specific shaders and blend ops are approximations
* Bone coverage depends on source; partial hierarchies animate only available nodes -->

## Supported Filetypes

* **`.scw`** — SC3D container (geometry, skeleton data, materials, nodes; may also contain cameras and animation tracks)

## Requirements

* **Blender**: 4.0.0 or newer (tested on 4.5)
* **License**: see `LICENSE`
* **Author**: JeanxPereira

## Installation

1. Download/clone this repository.
2. Zip the `io_brawlstars` folder (zip root must contain `__init__.py`, etc.).
3. In Blender: **Edit → Preferences → Add-ons → Install…** and select the zip.
4. Enable **Supercell 3D (.scw)**.
5. Access via **File → Import → Supercell 3D (.scw)**.

> Developer install (Windows): copy/symlink `io_brawlstars` into  
> `C:\Program Files\Blender Foundation\Blender 4.5\4.5\scripts\addons_core\`  
> (or the equivalent `scripts/addons` path on your OS).

## How to Use

### Basic (UI)

1. **File → Import → Supercell 3D (.scw)**
2. Select one or more **model** `.scw` files.
3. (Optional) Enable **Import animations**:
   * A second dialog opens for **animation** `.scw` files.
   * Use **Import all .scw in this folder** to grab all animations in the chosen directory.
   * Files named like **`*_base_cam.scw`** are treated as **base camera/pose** tracks and applied first.
4. Import. Objects appear under **SC3D_Import**.

### Python Console

```python
import bpy

# Import a model only (no second dialog)
bpy.ops.import_scene.scw_brawlstars(
    filepath="sc3d/8bit_geo.scw",
    import_anims=False,
)

# Import specific animations
bpy.ops.import_scene.scw_brawlstars_anim(
    directory="D:/Supercell/anims/",
    files=[{"name":"8bit_base_cam.scw"}, {"name":"8bit_idle.scw"}, {"name":"8bit_win.scw"}],
    import_all_in_directory=False,
)
```