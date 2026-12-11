# Blender to Horizon Studio Export

[← Back to Aisjam's Blender Tools](https://github.com/Aisjam/Blender)

**Version 0.3.0 (prototype)** · **Blender 5.2+** · **Meta Horizon Studio**

[Horizon studio link](https://developers.meta.com/horizon/studio)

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
2. Extract the archive. In Blender open **Edit > Preferences > Add-ons > Install from Disk** and select the downloadable `horizon_studio_export-0.3.0.zip` extension ZIP from the release assets, or build an extension ZIP from the package folder.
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
| **Mode: Individual Assets** | Exports each selected mesh to a separate USDA directly in the export folder, with one shared textures folder. |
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
├── Tower.usda
├── Platform.usda
├── textures/
│   ├── Stone.png
│   └── Gradient_4Color.png
└── horizon_export_report.json
```

Individual USDA files use relative `./textures/…` references to the shared directory. Identical image files are reused across assets and later exports to the same folder. Original texture names are preserved (e.g. `Clouds.png`), with content hashes used internally only. If different images have the same name, a numeric suffix such as `Clouds02.png` keeps existing assets intact; optional Horizon channel-map suffixes remain at the end of the filename (e.g. `Clouds02_BR.png`). New exports do not reuse legacy `_hs_<hash>` filenames; existing files and references are left untouched. USD material definitions stay in each asset, and the shared image files are stored once. Keep the USDA files and shared textures directory together when moving or importing them. Existing per-asset folders from earlier exports are not changed or removed.

## Technical limitations and known issues

| Area | Limitation |
|---|---|
| **Meta Horizon Studio** | Tested only by static code checks so far. Verify USD import, textures, scale and orientation in Studio. |
| **Blender testing** | Blender is not installed in the build environment. Operators and registration need a live Blender 5.2 test. |
| **Materials** | Blender converts supported node networks to USD Preview Surface. Unsupported procedural shaders are not baked. |
| **Geometry Nodes instances** | Some instance-only results require a **Realize Instances** node. |
| **PNG** | PNG-to-PNG normalisation uses a pure-Python encoder. Non-PNG conversion still goes through Blender and can quantise floating-point or HDR pixel values. |
| **Alpha textures** | Transparency and filtering must be checked in Horizon Studio. |
| **Texture collisions** | Output textures are collision-safe; identical ordinary images are shared across assets. Named Horizon channel maps retain their material base and suffix. |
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


## v0.3.0 — Horizon Texture Naming (optional)

**This is an experimental *legacy Horizon Worlds* naming profile.** The suffix conventions below are documented for the **older Horizon Worlds FBX/Desktop Editor workflow**, not established as requirements for **Meta Horizon Studio USDA**. They are optional, and **off by default**. The normal USD Preview Surface export continues to work independently.

Open **3D Viewport → N → Horizon Studio → Texture Settings → Horizon Texture Naming**. Enable **Use Horizon Naming Conventions** to activate the controls. Use **Preview Naming** before exporting. Material and image datablocks in the source `.blend` are never renamed.

### New controls and buttons

| Control | Default | What it does |
|---|---|---|
| **Horizon Texture Naming** arrow | Closed | Opens or closes the naming section inside Texture Settings. |
| **Use Horizon Naming Conventions** | **Off** | Opts into experimental legacy suffix rules; off means the old export path is used. |
| **Material Detection** | Automatic | Detects material type from the active shader output and connected nodes. Manual chooses one type for materials without a per-material override. |
| **Manual Material Type** | Standard PBR | The global type when detection is set to Manual. |
| **Rename Exported Materials** | On (when naming is used) | Applies suffixes to temporary exported USD material prim names using OpenUSD namespace editing, including fixing material binding paths. Source Blender materials are unchanged. |
| **Rename Exported Textures** | On (when naming is used) | Creates new, collision-safe legacy names only when the actual channels can be justified. When packing is off, a base-only PNG is **not** falsely renamed to `_BR`. |
| **Pack Texture Channels** | **Off** | Creates safe packed textures from direct USD texture links and/or constant shader values. Invalid or ambiguous mappings are skipped with warnings. Packed generated files always carry their channel suffix. |
| **Update USDA References** | On | Uses OpenUSD APIs to edit exported texture paths and USD Preview Surface connections. Disabling this skips naming changes that require post-processing. |
| **Preview Naming** | — | Lists the source material, detected type, proposed material and texture names, channel suffixes, and a short validation status. No source edits. |
| **Override** (per material) | Automatic | Appears in each preview entry; chooses an individual type before export. Click Preview Naming again to update the suggested names. |
| **Validate Naming** | — | Checks duplicate names, missing source images and ambiguous mappings; writes `horizon_naming_validation.json` with findings. |

### Material variants and suffixes

| Material type | Material suffix | Automatic classification |
|---|---|---|
| Standard PBR | None | Default lit Principled BSDF without opacity/vertex data or explicit secondary texture input. |
| Single Texture Metallic PBR | `_Metal` | **Manual:** its specialised packing rules have not been verified. |
| Double Texture PBR | None | Principled material with a directly linked metallic or emission map; second map is conservative/conditional. |
| Unlit | `_Unlit` | Active **Emission** shader, not merely a Principled material with an emission input. |
| Unlit Blend | `_Blend` | Transparent BSDF is detected as a candidate; confirm manually. |
| Transparent | `_Transparent` | Principled material with non-opaque or connected Alpha, without a verified binary mask. |
| Masked | `_Masked` | Connected binary comparison into Alpha, or explicit clipping mode. Verify the threshold. |
| Vertex Colour PBR | `_VXC` | Principled Base Color sourced from a colour attribute and no connected image textures. |
| Vertex Colour Single Texture | `_VXM` | Colour attribute plus connected image textures. Specialised packing is not automatic. |
| UI Optimised | `_UIO` | **Manual only**; cannot reliably be detected from shader appearance. |

Automatic detection checks the **active material output** and walks connected Principled, Emission, Transparent, image, attribute, separation/combine and simple math nodes. Connected node groups are flagged as uncertain; they are not flattened or baked. Material name or texture filename alone never decides the type. **Transmission is not opacity.** A constant emission input on a Principled shader does **not** make it Unlit.

### Texture suffix and channel reference

| Suffix | Red | Green | Blue | Alpha | When used |
|---|---|---|---|---|---|
| `_B.png` | Base R | Base G | Base B | — | Unlit opaque base colour. |
| `_BA.png` | Base R | Base G | Base B | Opacity | Unlit Blend or Masked when safe. |
| `_BR.png` | Base R | Base G | Base B | Roughness | Standard/Double/Transparent lit base map. |
| `_MEO.png` | Metallic | Emission strength (scalar) | Occlusion | — | Conservative secondary texture; AO uses white fallback. |
| `_MESA.png` | Metallic | Emission strength (scalar) | Specular | Opacity | Conservative Transparent secondary texture. |

`_BR` outputs an **RGBA8** PNG: RGB colour and a **linear roughness** scalar stored in Alpha. `_BA` uses Alpha for opacity instead. `_MEO` outputs **RGB8**, and `_MESA` outputs **RGBA8**. Data map channels are treated as **linear** values; RGB base pixels are not passed through AgX or a display transform. 8-bit channel packing quantises scalar values. Source image dimensions (including 32×32, 128×4 and 16×256) are preserved; mismatched dimensions or UV sampling prevent unsafe merging. No texture is automatically upscaled.

**Important limitations:** USD Preview Surface has no dedicated occlusion input, and its emissive colour is RGB rather than a single scalar. The `_MEO`/`_MESA` Green channel is generated only for compatible constant grayscale emission, but the original USD emission constant remains connected instead of claiming an equivalent shader connection. Occlusion defaults to white/1.0. RGB emission textures, different UV maps, altered UVTexture scale/bias, non-raw scalar map encoding and unsupported node networks are **not** packed if that could change appearance. For skipped variants, the original USD texture links and shader connections are kept, with WARNING findings. `_Metal`, `_VXC`, `_VXM`, `_UIO` are naming-only until their exact packing rules are verified.

### Automatic detection decisions

| Active shader setup | Result | Notes |
|---|---|---|
| Emission shader directly connected to material output | Unlit | Not inferred from a Principled emission input. |
| Principled with base colour/roughness | Standard PBR | Constant or directly connected inputs recognised. |
| Principled with secondary metallic or emission texture | Double Texture PBR | Packing may still be declined if channels cannot be represented exactly. |
| Principled Alpha connected or less than 1 | Transparent | May require manual override for masked/dithered opacity. |
| Explicit clipping or binary Alpha comparison | Masked | Alpha threshold still needs importer testing. |
| Colour attribute used as active base with no used image textures | Vertex Colour PBR | Disabled specialised packing. |
| Colour attribute and used image textures | Vertex Colour Single Texture | Disabled specialised packing. |
| Node group or mixed shaders | WARNING | Use a manual override; source shader is not baked. |

### Example names and folder

A source material called `Chronolith Level` produces the following names **when the corresponding channels can be safely produced**:

| Chosen type | Export material | Generated packed PNGs |
|---|---|---|
| Standard PBR | `ChronolithLevel` | `ChronolithLevel_BR.png` |
| Unlit | `ChronolithLevel_Unlit` | `ChronolithLevel_B.png` |
| Transparent | `ChronolithLevel_Transparent` | `ChronolithLevel_BR.png`, `ChronolithLevel_MESA.png` (if safe) |

```text
Exports/HorizonStudio/
├── ChronolithTower.usda
├── textures/
│   ├── ChronolithLevel_BR.png
│   ├── ChronolithLevel_MEO.png
│   └── Stone.png  # original map retained when packing cannot safely replace it
├── horizon_naming_validation.json
└── horizon_export_report.json
```

Every exported USD texture file is stored under a relative `./textures/` path. With the optional naming enabled, material renames use OpenUSD `NamespaceEditor`, which is intended to maintain relationship targets and shader paths. Generated maps use **new** filenames. Existing original images and Blender datablocks are untouched, and repeated outputs use stable names (with numeric collision suffixes when needed).

### Gradient mapping workflow

For palette-based assets such as Chronolith, use **Texture Settings → Gradient Atlas**, leave **Resolution → Original**, **Power of Two → Disabled**, **Resampling → Nearest**, and keep **Pack Texture Channels → Off** unless your USD shader directly connects the correct map channels. Existing gradient UVs and pixel locations are preserved. A base-only colour palette is **not** assumed to have roughness packed in its Alpha. If packing is requested, a constant roughness can be inserted into the packed Alpha without resizing the RGB atlas, but visually confirm the results in Horizon Studio.

### Troubleshooting

| Issue | Suggested response |
|---|---|
| Wrong detected material | Click **Preview Naming**, change the **Override** for that material, then preview again. |
| Naming options not visible | Open **Texture Settings** first and expand **Horizon Texture Naming**. |
| Packed suffix does not appear | Check export report; unsafe channel packing is skipped, rather than mislabelling an image. |
| Roughness looks like opacity | Confirm `_BR` Alpha connects to **roughness**, not opacity; run **Validate Naming**, then inspect exported USD. |
| Palette colours look wrong | Use **Gradient Atlas**, preserve original size and sampling, disable packing while isolating the issue. |
| Existing source textures changed | Source textures should never be overwritten; if this occurs, report a bug with the original asset and exported report. |
| Missing `pxr` (OpenUSD) module | Naming cannot run. Disable naming to use the ordinary USD Preview Surface exporter. |
| Horizon Studio rejects a PNG | Use **Validate Textures** and **Generate Test Textures** from v0.2.0; test the resulting formats in the Studio importer. |

### Testing and compatibility status

The Python tests cover naming suffixes, deterministic collisions, active shader classification, opacity vs transmission, constant scalar channels, base RGB + roughness/opacity packing, exact sizes, and unchanged input PNG bytes, in addition to the v0.2.0 tests. **The Blender runtime and actual Horizon Studio importer have not been tested in this build environment.** OpenUSD material binding, namespace edits, UVTexture connections and generated `_MEO/_MESA` maps must be verified using a Blender 5.2 test scene before production use. No suffix is described here as a confirmed Horizon Studio USDA requirement.

**References:** [Meta Horizon Worlds: Importing Custom Models (legacy FBX)](https://developers.meta.com/horizon/learn/videos/importing-custom-models/) · [OpenUSD Namespace Editing](https://openusd.org/dev/user_guides/namespace_editing.html) · [Meta Horizon Studio](https://developers.meta.com/horizon/studio)

---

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

Run `python -m unittest discover -s tests -v` from the repository root. Tests cover PNG headers/CRC, damage, dimensions, RGB/RGBA, 8/16-bit values, transparency, indexed/grayscale conversion, interlacing, metadata, resampling, generated tests, collision-safe output names, sharing identical images across asset exports, and USDA texture path rewriting. The batch layout and report paths can also be smoke-tested with `blender -b --factory-startup --python-exit-code 1 --python tests/blender_shared_export_smoke.py` (the USD backend is stubbed; this does not validate actual USD export or Horizon Studio import).

**Not yet tested inside Blender 5.2 or the Meta Horizon Studio importer.** This is a compatibility investigation tool, not a guarantee that a syntactically valid PNG will be accepted by Studio.
