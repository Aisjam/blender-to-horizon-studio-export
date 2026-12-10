# Blender to Horizon Studio Export

[← Back to Aisjam's Blender Tools](https://github.com/Aisjam/Blender)

**Version 0.2.0 (prototype)** · **Blender 5.2+** · **Meta Horizon Studio**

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
2. Extract the archive. In Blender open **Edit > Preferences > Add-ons > Install from Disk** and select the downloadable `horizon_studio_export-0.2.0.zip` extension ZIP from the release assets, or build an extension ZIP from the package folder.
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
| **PNG** | PNG-to-PNG normalisation uses a pure-Python encoder. Non-PNG conversion still goes through Blender and can quantise floating-point or HDR pixel values. |
| **Alpha textures** | Transparency and filtering must be checked in Horizon Studio. |
| **Texture collisions** | Output texture names now contain hashes to avoid different files sharing one destination; identical encoded PNG files are shared. |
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


## v0.2.0 — PNG compatibility controls

This update adds a **Texture Settings** section to the **3D Viewport → N → Horizon Studio** panel. It preserves the existing USDA, geometry, pivot and export tools. **Original is the default preset, and texture sizes stay unchanged unless you deliberately choose resizing or power-of-two adjustment.** Small 32 × 32, 64 × 64 and 128 × 128 textures are valid PNG sizes, including rectangular atlases.

The error **“Level.png couldn't be confirmed. Check Assets or contact support before uploading it again.”** is not a precise PNG diagnostic. It can arise for reasons unrelated to the PNG encoding. The checks below distinguish **confirmed invalid PNG files** from **potential compatibility concerns**. None of the presets represents a verified Meta Horizon Studio minimum or maximum size requirement.

### Texture Settings — controls

| Control | What it does |
|---|---|
| **Texture Settings** (arrow) | Expands/collapses the texture options. |
| **Compatibility Preset** | Loads a predefined set of PNG conversion options. |
| **Normalise PNG Textures** | If enabled, exported image files are re-encoded using these settings; if disabled, valid PNG pixel data is copied unchanged. |
| **Colour Mode: Preserve** | Keep original PNG colour type where possible (including indexed/gray, when no conversion is required). |
| **Colour Mode: RGB** | Output RGB; removes transparency if present. |
| **Colour Mode: RGBA** | Output RGBA and preserves available alpha values. Opaque originals receive full alpha. |
| **Bit Depth: Preserve** | Retain the original 8- or 16-bit depth; for indexed/low-bit images that must be resized/converted, use an 8-bit RGB/RGBA output. |
| **Bit Depth: 8-bit** | Encode 8 bits per output channel; a 16-bit source is quantised. |
| **Bit Depth: 16-bit** | Encode 16 bits per output channel. Upscaling an 8-bit source does not add precision. |
| **Resolution: Original** | Preserve original image dimensions. **Default.** |
| **Resolution: 32 / 64 / 128 / 256 / 512 / 1024 / 2048 / 4096** | Choose the target edge length; with aspect preservation, the longest side matches this setting. |
| **Resize Mode: Preserve Aspect Ratio** | Resize proportionally, without stretching the original image shape. |
| **Resize Mode: Square** | Resize both sides to the chosen resolution. |
| **Power of Two: Disabled** | Keep dimensions unchanged by power-of-two rules. |
| **Power of Two: Round Up** | Round both dimensions up separately to powers of two. |
| **Power of Two: Round Down** | Round both dimensions down separately. |
| **Power of Two: Nearest** | Round both dimensions to the nearest powers of two. |
| **Resampling: Nearest Neighbour** | Use nearest pixel; recommended for UV-driven gradient lookup atlases. Does not introduce new colours by interpolation. |
| **Resampling: Bilinear** | Blend between nearby source pixels; useful for smooth photographic textures. |
| **Resampling: Bicubic** | Apply smooth cubic interpolation; not recommended for indexed gradient atlases. |
| **Compression: 0–100%** | Controls lossless zlib compression effort from low to high; **not** JPEG-style image quality. |
| **Strip Metadata** | Remove optional text/EXIF/time chunks where possible while keeping data and essential transparency/profile chunks. |
| **Colour Space: Preserve** | Preserve original PNG colour profile/gamma annotations where supported. |
| **Colour Space: sRGB** | Write an sRGB PNG annotation, without applying Blender AgX/display transforms to the pixels. **Only choose it if the pixel values are intended as sRGB.** |
| **Colour Space: Linear** | Write linear gamma information, leaving encoded pixel values untouched. Does not convert sRGB values into linear numbers. |
| **Interlacing** | Write Adam7 interlaced PNG when enabled, or standard non-interlaced PNG when disabled. |

### Presets

| Preset | Normalise | Colour | Depth | Resolution | Other options |
|---|---|---|---|---|---|
| **Original** | Off | Preserve | Preserve | Original | No automatic resizing; source PNGs copied unchanged. |
| **Horizon Compatibility** | On | RGB | 8-bit | Original | sRGB annotation, non-interlaced, strip nonessential metadata. An **experimental troubleshooting profile**, not an official Meta spec. |
| **Gradient Atlas** | On | RGB | 8-bit | Original | Nearest neighbour, no resizing, no power-of-two change. RGB drops any alpha channel. |
| **Transparency** | On | RGBA | 8-bit | Original | Preserve alpha and resolution. |
| **Compatibility Test** | On | RGB | 8-bit | 256 × 256 | Square, sRGB annotation, non-interlaced. |
| **Custom** | Unchanged | Unchanged | Unchanged | Unchanged | Shows that you have selected custom settings. |

Changing an individual setting does not change the selected preset label to Custom automatically; its current settings always govern actual output. Choose a preset again to restore its values.

### New action buttons

| Button | What it does | Output |
|---|---|---|
| **Validate Textures** | Inspects image textures referenced by the **selected mesh objects**. Checks PNG signatures, CRC, decompression/scanlines, dimensions, bit depths, colour type, alpha, indexed colour, grayscale, interlacing, colour profile annotations, packed image data, file sizes, missing paths and duplicate source basenames. | `horizon_texture_validation.json` in the export folder; compact INFO/WARNING/ERROR status in the panel. |
| **Normalise Textures** | Re-encodes referenced texture images of selected meshes into **new files** under `textures/`, without replacing original source images. Also repackages existing USDA files in the export root or immediate asset folders and rewrites their texture references. | New PNG files, updated existing exported USDA paths (where found), `horizon_texture_normalisation.json`. |
| **Generate Test Textures** | Creates eight non-interlaced PNGs with matching swatch patterns to manually test format and size acceptance in Meta Horizon Studio. | `compatibility_tests/` containing eight PNGs. |
| **Export to Horizon Studio** | Includes texture preflight, temporary evaluated meshes, PNG normalisation if enabled, relative USDA reference rewrite, post-export PNG integrity checks and reporting. | `.usda`, `textures/`, and `horizon_export_report.json` when enabled. |

### Generated test files

| Filename | Size | PNG format |
|---|---|---|
| `test_032.png` | 32 × 32 | RGB 8-bit |
| `test_064.png` | 64 × 64 | RGB 8-bit |
| `test_128.png` | 128 × 128 | RGB 8-bit |
| `test_256.png` | 256 × 256 | RGB 8-bit |
| `test_512.png` | 512 × 512 | RGB 8-bit |
| `test_alpha.png` | 128 × 128 | RGBA 8-bit |
| `test_rectangular.png` | 16 × 256 | RGB 8-bit |
| `test_16bit.png` | 128 × 128 | RGB 16-bit |

Every test texture is non-interlaced and has the same basic colour swatch pattern, with an sRGB PNG annotation. `test_alpha.png` also has a left-to-right alpha gradient.

### Troubleshooting: `Level.png couldn't be confirmed`

1. Select the objects using the image in Blender; click **Validate Textures**. Review `horizon_texture_validation.json` for **ERROR** findings such as a damaged PNG or missing external file. Resolve those first.
2. If no errors are found, try **Horizon Compatibility**: RGB, 8-bit, non-interlaced, original resolution. Enable **Normalise PNG Textures** and export again. If alpha is important, use **Transparency** instead of RGB.
3. If your asset uses a pixel-art or gradient lookup, try **Gradient Atlas** so the resolution and UV mapping remain unchanged. Avoid unnecessary smoothing or dimension changes.
4. Click **Generate Test Textures** and manually upload the files to Horizon Studio one at a time. Record which uploads pass and fail; this can distinguish size/colour/depth issues from asset or account/backend problems.
5. Keep the `.usda` and `textures/` folder together, and check that every `@./textures/name.png@` reference points to an existing file.
6. If correctly encoded PNG files still fail, check the Horizon Studio asset system/status or support. The **“couldn't be confirmed”** message alone does **not** prove that a particular PNG format is unsupported.

### Important colour/UV limitations

- **No AgX, exposure, view or display transform** is applied by the PNG-to-PNG re-encoder. Source integer RGB values are preserved when resolution/depth remain unchanged. Re-tagging a texture as sRGB or linear changes metadata, not its encoded samples; choose the annotation to match the values already stored in the image.
- **8-bit conversion intentionally loses 16-bit precision.** Resampling also intentionally changes pixel values, and RGB output intentionally discards alpha. If the source PNG is 16-bit or uses a palette, start with **Original** unless you need a compatibility experiment.
- **No UV coordinates are changed** by these texture tools. If you resize an atlas you may change its intended sampling even with untouched UVs; keep **Original** dimensions for indexed gradient maps.
- The addon calls Blender's USD exporter for sampler settings, where supported. Horizon Studio may not reproduce every Blender node filtering mode; test nearest-neighbour behaviour after import.
- Converting **non-PNG** images uses Blender's image load/save route, which can quantise HDR or floating-point source data. Check the exported colours. The standalone PNG-to-PNG re-encoder is pure Python and does not require Pillow.
- Processing an existing USDA through **Normalise Textures** changes the **exported USDA** and creates new image files; source `.blend` objects and source image files are left untouched.

### Automated checks

Run `python -m unittest discover -s tests -v` from the repository root. Tests cover PNG headers/CRC, damage, dimensions, RGB/RGBA, 8/16-bit values, transparency, indexed/grayscale conversion, interlacing, metadata, resampling, generated tests, collision-safe output names, sharing identical images, and USDA texture path rewriting.

**Not yet tested inside Blender 5.2 or the Meta Horizon Studio importer.** This is a compatibility investigation tool, not a guarantee that a syntactically valid PNG will be accepted by Studio.
