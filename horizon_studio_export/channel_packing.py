"""Deterministic, non-colour-managed packing for Blender-exported PNG channel data.

Linear scalar channels are stored as raw channel values (no AgX or gamma).
Base RGB bytes are copied without display transforms. All sources must share UVs,
resolution and sampler state; the USD integration enforces this.
"""
from __future__ import annotations
from .png_tools import parse_png, rgba_pixels, encode_png, PNGError

CHANNEL_INDEX={'r':0,'g':1,'b':2,'a':3}


def pack_texture(base_rgb=None, channels=None, *, resolution=None, compression=75, space='SRGB', rgba=True):
    """Build RGBA8 from base PNG and independent scalar channel specs.

    channels: {index (0..3): (image_png_bytes, source_letter) | scalar_float}.
    All input image dimensions must agree. For base_rgb=None use 0,0,0.
    Scalars are linear [0..1], not sRGB-encoded. 8-bit quantisation is explicit.
    """
    channels=channels or {}
    sources={}
    if base_rgb is not None:
        info=parse_png(base_rgb)
        sources['base']=(info,rgba_pixels(base_rgb,info))
        w,h=info['width'],info['height']
    elif resolution is not None:
        w,h=resolution
    else:
        raise ValueError('Base RGB or explicit resolution required')
    if w<1 or h<1:raise ValueError('Invalid resolution')
    for out_channel, spec in channels.items():
        if out_channel not in (0,1,2,3):raise ValueError('Output channel must be 0..3')
        if isinstance(spec,tuple):
            png,source_channel=spec
            if source_channel.lower() not in CHANNEL_INDEX:raise ValueError('Invalid input channel')
            info=parse_png(png)
            if (info['width'],info['height'])!=(w,h):
                raise ValueError('Packed texture dimensions differ; no implicit resizing')
            sources[out_channel]=(rgba_pixels(png,info),CHANNEL_INDEX[source_channel.lower()])
        elif not 0<=float(spec)<=1:
            raise ValueError('Scalar channel must be in [0, 1]')
    output_rgba=rgba
    b=bytearray(w*h*8)
    for i in range(w*h):
        base=sources.get('base')
        if base:
            rgba=[int.from_bytes(base[1][i*8+j*2:i*8+j*2+2],'big') for j in range(4)]
        else:rgba=[0,0,0,65535]
        for dst,spec in channels.items():
            if dst in sources:
                data,src_channel=sources[dst]
                rgba[dst]=int.from_bytes(data[i*8+src_channel*2:i*8+src_channel*2+2],'big')
            else:rgba[dst]=int(round(float(spec)*65535))
        for j,v in enumerate(rgba):
            b[i*8+j*2:i*8+j*2+2]=int(v).to_bytes(2,'big')
    return encode_png(b,w,h,depth=8,rgba=output_rgba,compression=compression,space=space)


def decoded_8bit_pixel(png,x=0,y=0):
    info=parse_png(png)
    if not (0<=x<info['width'] and 0<=y<info['height']):raise IndexError('Pixel out of range')
    r=rgba_pixels(png,info)
    off=(y*info['width']+x)*8
    return tuple(round(int.from_bytes(r[off+j*2:off+j*2+2],'big')/257) for j in range(4))
