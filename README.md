# Blender to Horizon Studio Export

[← Back to Aisjam's Blender Tools](https://github.com/Aisjam/Blender)

**Version 0.1.0 (prototype)** · **Blender 5.2+** · **Meta Horizon Studio**

Export Blender mesh assets as ASCII Universal Scene Description (`.usda`) files with locally referenced PNG textures. This add-on uses Blender's built-in USD exporter and adds a single panel for preparing files for **Meta Horizon Studio**.

## What it does

- Exports selected meshes, each selected mesh separately, an active collection, or all scene meshes.
- Writes `.usda` files with UV maps, normals, and optional USD Preview Surface materials.
- Disables Blender World material conversion. This prevents the World background from generating a `DomeLight` EXR such as `color_0C0C0C.exr`.
- Copies or converts referenced texture files to `.png` and updates paths inside the exported USDA.
- Evaluates modifiers and Geometry Nodes on disposable mesh copies, without applying them to your original scene objects.
- Runs basic checks and writes an optional JSON export report.

**Scope:** This is an early asset exporter, not a complete automatic converter of every Blender shader or Geometry Nodes setup. Meta Horizon Studio importer compatibility still needs testing with actual assets.

## Install

1. Download the source code ZIP from this repository.
2. Extract the archive. In Blender open **Edit > Preferences > Add-ons > Install from Disk** and select the downloadable `horizon_studio_export-0.1.0.zip` extension ZIP from the release assets, or build an extension ZIP from the package folder.
3. Enable **Blender to Horizon Studio Export**.
4. In the 3D Viewport open the sidebar with **N** and select **Horizon Studio**.

For a simple manual installation, copy the entire `horizon_studio_export` folder into your Blender user scripts `addons` directory and enable it in Preferences. The GitHub repository ZIP itself contains an extra parent folder, so it is **not** directly an installable Blender extension package.

## Quick start

1. Select one or more mesh objects.
2. Choose **Selected Objects** as the Mode.
3. Choose the export folder and asset filename.
4. Leave **Convert Textures to PNG**, **UV Maps**, and **USD Preview Materials** on.
5. Click **Validate Assets** to see common issues.
6. Click **Export to Horizon Studio**.
7. In Horizon Studio, import the `.usda` file and keep its `textures` directory beside it.

## Interface: every setting and button

### Export location and selection

| Control | What it does |
|---|---|
| **Mode: Selected Objects** | Exports selected mesh objects together as one USDA. |
| **Mode: Individual Assets** | Exports each selected mesh separately, with its own folder and USDA. |
| **Mode: Active Collection** | Exports mesh objects from the active collection and its child collections. |
| **Mode: Entire Scene** | Exports all mesh objects in the scene. |
| **Export Folder** | Sets the output folder. `//` means relative to the current `.blend` file. |
| **Asset Name** | Sets the single USDA filename. Individual Assets use object names instead. |
| **Pivot: Preserve Position** | Keeps original positions in the exported file. |
| **Pivot: Object Origin** | Shifts the exported group so the first object origin is at (0,0,0). |
| **Pivot: Bottom Centre** | Shifts the exported group so its lowest bounding-box centre is at (0,0,0). |

### Geometry

| Control | What it does |
|---|---|
| **Evaluate Modifiers** | Evaluates mesh modifiers and Geometry Nodes on temporary copies. Original objects are unchanged. |
| **Triangulate** | Asks Blender's USD exporter to split polygons into triangles. |
| **UV Maps** | Includes mesh UV coordinates and names the active render UV map `st` for USD. |
| **Normals** | Includes surface normals. |

### Materials and output

| Control | What it does |
|---|---|
| **USD Preview Materials** | Exports supported materials as USD Preview Surface networks; doesn't bake arbitrary procedural shaders. |
| **Convert Textures to PNG** | Converts referenced non-PNG image files to PNG, leaves existing PNG pixels unchanged, and rewrites USDA asset paths. |
| **Overwrite Existing Files** | Allows files at the destination to be replaced on later exports. |
| **Write Export Report** | Writes `horizon_export_report.json` containing exported filenames, object names and warnings. |
| **Validate Before Export** | Adds warning-level preflight findings to the export report. Critical errors, such as no meshes, still block export. |

### Action buttons

| Button | What it does |
|---|---|
| **Validate Assets** | Checks export selection, missing source images, UV maps, and potentially unsupported shader nodes. |
| **Export to Horizon Studio** | Runs validation, creates temporary export meshes, exports USDA, converts texture references to PNG and optionally writes a report. |
| **File > Export > Horizon Studio (.usda)** | Runs the same export operation using the settings stored on the scene. |

## Folder structure

For Selected Objects or Entire Scene:

```text
Exports/HorizonStudio/
├── Horizon_Asset.usda
├── textures/
│   ├── Stone.png
│   └── Gradient_4Color.png
└── horizon_export_report.json
```

For Individual Assets:

```text
Exports/HorizonStudio/
├── Tower/
│   ├── Tower.usda
│   └── textures/
├── Platform/
│   ├── Platform.usda
│   └── textures/
└── horizon_export_report.json
```

## Technical limitations and known issues

| Area | Limitation |
|---|---|
| **Meta Horizon Studio** | Tested only by static code checks so far. Verify USD import, textures, scale and orientation in Studio. |
| **Blender testing** | Blender is not installed in the build environment. Operators and registration need a live Blender 5.2 test. |
| **Materials** | Blender converts supported node networks to USD Preview Surface. Unsupported procedural shaders are not baked. |
| **Geometry Nodes instances** | Some instance-only results require a **Realize Instances** node. |
| **PNG** | Blender's save operation handles bit depth and colour conversion; it may alter floating-point or HDR image values. Gradient lookup textures originally stored as PNG are copied unchanged. |
| **Alpha textures** | Transparency and filtering must be checked in Horizon Studio. |
| **Texture collisions** | Files with identical names can conflict in the shared textures directory; check the report and output before import. |
| **Scene exports** | Only mesh geometry is exported: cameras, lights, volumes, curves and animations are excluded. |
| **Pivot** | Export-level translation does not modify original Blender transforms. Group pivot uses the first object for Object Origin. |
| **Existing exports** | A failed export may leave partial output files. |

## Testing checklist

- [ ] Install the addon in Blender 5.2 and confirm the panel appears.
- [ ] Export a UV-mapped cube with a PNG base-colour texture.
- [ ] Confirm the USDA has **no `DomeLight` or `color_0C0C0C.exr` reference**.
- [ ] Export `Tower.blend` with its gradient-mapped PNG material.
- [ ] Verify Geometry Nodes meshes and multiple materials.
- [ ] Verify batch export, pivot options and restored Blender selection.
- [ ] Import the files into Meta Horizon Studio and verify appearance and orientation.

## References

- [Blender 5.2 USD export API](https://docs.blender.org/api/5.2/bpy.ops.wm.html)
- [Blender USD exporter manual](https://docs.blender.org/manual/en/5.2/files/import_export/usd.html)
- [Meta Horizon Studio](https://developers.meta.com/horizon/studio)

---

## Support & Connect

If you find this tool useful, consider giving the repository a ⭐ on GitHub. It helps others discover the project and supports the continued development of free creative tools.

- [Website](https://aisjam.com.au/)
- [GitHub](https://github.com/Aisjam)
- [YouTube — Aisjam](https://www.youtube.com/@Aisjam)
- [YouTube — Aisjam 3D](https://www.youtube.com/@aisjam3D)
- [YouTube — Aisjam Immersive](https://www.youtube.com/@AisjamImmersive)
- [Explore more Blender tools](https://github.com/Aisjam/Blender)

Created by [Aisjam](https://aisjam.com.au/)
