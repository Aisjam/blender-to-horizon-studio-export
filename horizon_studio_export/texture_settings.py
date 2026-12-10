"""PNG compatibility presets and selected settings from Blender scene properties."""

PRESETS = {
    'ORIGINAL': dict(normalise=False, colour='PRESERVE', depth='PRESERVE', resolution='ORIGINAL', resize_mode='ASPECT', pot='OFF', resampling='NEAREST', compression=75, strip=False, space='PRESERVE', interlace=False),
    'HORIZON': dict(normalise=True, colour='RGB', depth='8', resolution='ORIGINAL', resize_mode='ASPECT', pot='OFF', resampling='NEAREST', compression=75, strip=True, space='SRGB', interlace=False),
    'GRADIENT': dict(normalise=True, colour='RGB', depth='8', resolution='ORIGINAL', resize_mode='ASPECT', pot='OFF', resampling='NEAREST', compression=75, strip=True, space='PRESERVE', interlace=False),
    'TRANSPARENCY': dict(normalise=True, colour='RGBA', depth='8', resolution='ORIGINAL', resize_mode='ASPECT', pot='OFF', resampling='NEAREST', compression=75, strip=True, space='PRESERVE', interlace=False),
    'TEST': dict(normalise=True, colour='RGB', depth='8', resolution='256', resize_mode='SQUARE', pot='OFF', resampling='NEAREST', compression=75, strip=True, space='SRGB', interlace=False),
}


def apply_preset(settings, preset):
    p = PRESETS[preset]
    settings.normalise_png = p['normalise']
    settings.png_colour = p['colour']
    settings.png_depth = p['depth']
    settings.png_resolution = p['resolution']
    settings.png_resize_mode = p['resize_mode']
    settings.png_pot = p['pot']
    settings.png_resampling = p['resampling']
    settings.png_compression = p['compression']
    settings.png_strip_metadata = p['strip']
    settings.png_colour_space = p['space']
    settings.png_interlaced = p['interlace']


def options(settings):
    return dict(colour=settings.png_colour, depth=settings.png_depth,
                resolution=settings.png_resolution, resize_mode=settings.png_resize_mode,
                power_of_two=settings.png_pot, resampling=settings.png_resampling,
                compression=settings.png_compression,
                strip_metadata=settings.png_strip_metadata, color_space=settings.png_colour_space,
                interlace=settings.png_interlaced)
