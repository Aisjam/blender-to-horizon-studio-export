"""PNG header inspection and deterministic, colour-unmanaged PNG re-encoding.

Uses only Python's standard library: no Pillow dependency in Blender.
Existing integer channel values are not passed through Blender view transforms.
"""
from __future__ import annotations
import math
import struct
import zlib
from pathlib import Path

SIGNATURE = b'\x89PNG\r\n\x1a\n'
COLOUR_TYPES = {0: 'Grayscale', 2: 'RGB', 3: 'Indexed', 4: 'Grayscale + Alpha', 6: 'RGBA'}
CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
LEGAL_DEPTHS = {0: {1, 2, 4, 8, 16}, 2: {8, 16}, 3: {1, 2, 4, 8}, 4: {8, 16}, 6: {8, 16}}
ADAM7 = ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
         (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))
# Avoid zlib bombs and pathological files. 16K x 16K is more than enough for this tool.
MAX_DIMENSION = 16384
MAX_UNCOMPRESSED = 1024 * 1024 * 1024


class PNGError(ValueError):
    pass


def _chunk(name, payload):
    body = name + payload
    return struct.pack('>I', len(payload)) + body + struct.pack('>I', zlib.crc32(body) & 0xffffffff)


def parse_png(data, check_pixels=True):
    """Check signature, chunk CRC/ordering, IHDR, IDAT inflate and scanline filters."""
    if not data.startswith(SIGNATURE):
        raise PNGError('Invalid PNG signature')
    offset, chunks, idat, seen_iend = 8, [], [], False
    seen_ihdr = seen_idat = False
    while offset < len(data):
        if offset + 12 > len(data):
            raise PNGError('Truncated chunk header')
        length = struct.unpack_from('>I', data, offset)[0]
        if length > len(data) - offset - 12:
            raise PNGError('Truncated PNG chunk')
        name = data[offset + 4:offset + 8]
        payload = data[offset + 8:offset + 8 + length]
        crc = struct.unpack_from('>I', data, offset + 8 + length)[0]
        if zlib.crc32(name + payload) & 0xffffffff != crc:
            raise PNGError(f'CRC mismatch in {name.decode("latin-1")}')
        if not seen_ihdr and name != b'IHDR':
            raise PNGError('IHDR must be first')
        if name == b'IHDR':
            if seen_ihdr or length != 13:
                raise PNGError('Duplicate or invalid IHDR')
            seen_ihdr = True
        if name == b'IDAT':
            idat.append(payload)
            seen_idat = True
        if name == b'IEND':
            if length:
                raise PNGError('Invalid IEND')
            seen_iend = True
            if offset + length + 12 != len(data):
                raise PNGError('Trailing data after IEND')
        chunks.append((name, payload))
        offset += length + 12
        if seen_iend:
            break
    if not seen_ihdr or not seen_idat or not seen_iend:
        raise PNGError('Missing required PNG chunks')
    width, height, depth, color, comp, filt, interlace = struct.unpack('>IIBBBBB', chunks[0][1])
    if not (0 < width <= MAX_DIMENSION and 0 < height <= MAX_DIMENSION):
        raise PNGError('Invalid or unsupported dimensions')
    if color not in LEGAL_DEPTHS or depth not in LEGAL_DEPTHS[color]:
        raise PNGError('Invalid PNG colour type / bit-depth combination')
    if comp or filt or interlace not in (0, 1):
        raise PNGError('Unsupported PNG encoding method')
    palette = next((payload for k, payload in chunks if k == b'PLTE'), None)
    if color == 3 and palette is None:
        raise PNGError('Indexed PNG is missing PLTE')
    if palette is not None and (len(palette) == 0 or len(palette) > 768 or len(palette) % 3):
        raise PNGError('Invalid PNG palette data')
    if color == 3 and palette is not None and len(palette) // 3 > 2 ** depth:
        raise PNGError('Palette has too many entries for indexed bit depth')
    if check_pixels:
        _decode_raw(idat, width, height, depth, color, interlace)
    return {'width': width, 'height': height, 'bit_depth': depth, 'colour_type': color,
            'colour_name': COLOUR_TYPES[color], 'alpha': color in (4, 6) or any(k == b'tRNS' for k, _ in chunks),
            'indexed': color == 3, 'grayscale': color in (0, 4), 'interlaced': bool(interlace),
            'icc': any(k == b'iCCP' for k, _ in chunks),
            'srgb': any(k == b'sRGB' for k, _ in chunks),
            'gamma': any(k == b'gAMA' for k, _ in chunks),
            'metadata': [k.decode('latin-1') for k, _ in chunks if k in (b'tEXt', b'zTXt', b'iTXt', b'eXIf', b'tIME')],
            'file_size': len(data), 'chunks': chunks}


def _passes(w, h, interlace):
    if not interlace:
        return [(0, 0, 1, 1, w, h)]
    result = []
    for x, y, sx, sy in ADAM7:
        pw = max(0, (w - x + sx - 1) // sx)
        ph = max(0, (h - y + sy - 1) // sy)
        if pw and ph:
            result.append((x, y, sx, sy, pw, ph))
    return result


def _inflate(chunks, limit):
    decompressor = zlib.decompressobj()
    out = bytearray()
    for compressed in chunks:
        out.extend(decompressor.decompress(compressed, max(0, limit - len(out) + 1)))
        if len(out) > limit or decompressor.unconsumed_tail:
            raise PNGError('Image exceeds safe decoded-data limit')
    out.extend(decompressor.flush())
    if len(out) > limit or not decompressor.eof or decompressor.unused_data:
        raise PNGError('Truncated or invalid zlib stream')
    return out


def _decode_raw(idats, w, h, depth, colour, interlace):
    channels = CHANNELS[colour]
    bits = channels * depth
    passes = _passes(w, h, interlace)
    limit = sum(ph * (1 + (pw * bits + 7) // 8) for _, _, _, _, pw, ph in passes)
    if limit > MAX_UNCOMPRESSED:
        raise PNGError('Image too large to decode')
    raw = _inflate(idats, limit)
    if len(raw) != limit:
        raise PNGError('PNG scanline data has incorrect length')
    pos, result = 0, []
    for x, y, sx, sy, pw, ph in passes:
        rows = []
        stride = (pw * bits + 7) // 8
        bpp = max(1, (bits + 7) // 8)
        prev = bytearray(stride)
        for _ in range(ph):
            f = raw[pos]
            pos += 1
            line = bytearray(raw[pos:pos + stride])
            pos += stride
            if f not in (0, 1, 2, 3, 4):
                raise PNGError(f'Invalid PNG scanline filter {f}')
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                if f == 1:
                    v = a
                elif f == 2:
                    v = b
                elif f == 3:
                    v = (a + b) // 2
                elif f == 4:
                    p = a + b - c
                    da, db, dc = abs(p-a), abs(p-b), abs(p-c)
                    v = a if da <= db and da <= dc else b if db <= dc else c
                else:
                    v = 0
                line[i] = (line[i] + v) & 255
            rows.append(line)
            prev = line
        result.append((x, y, sx, sy, pw, ph, rows))
    return result


def _channel_values(row, depth, count):
    if depth == 8:
        return list(row[:count])
    if depth == 16:
        return [struct.unpack_from('>H', row, i * 2)[0] for i in range(count)]
    values = []
    mask = (1 << depth) - 1
    for i in range(count):
        byte = row[(i * depth) // 8]
        shift = 8 - depth - ((i * depth) % 8)
        values.append((byte >> shift) & mask)
    return values


def rgba_pixels(data, info=None):
    """Decode to 16-bit RGBA byte buffer; no gamma/view transform."""
    info = info or parse_png(data)
    w, h, d, col = (info[k] for k in ('width', 'height', 'bit_depth', 'colour_type'))
    chunks = info['chunks']
    palette = next((p for k, p in chunks if k == b'PLTE'), b'')
    trans = next((p for k, p in chunks if k == b'tRNS'), b'')
    idats = [p for k, p in chunks if k == b'IDAT']
    transparent_gray = struct.unpack('>H', trans)[0] if col == 0 and len(trans) >= 2 else None
    transparent_rgb = struct.unpack('>HHH', trans[:6]) if col == 2 and len(trans) >= 6 else None
    scale = 65535 / ((1 << d) - 1)
    result = bytearray(w * h * 8)
    for x, y, sx, sy, pw, ph, rows in _decode_raw(idats, w, h, d, col, info['interlaced']):
        for ry, row in enumerate(rows):
            values = _channel_values(row, d, pw * CHANNELS[col])
            for rx in range(pw):
                c = values[rx * CHANNELS[col]:(rx + 1) * CHANNELS[col]]
                if col == 0:
                    v = int(round(c[0] * scale))
                    rgba = (v, v, v, 0 if c[0] == transparent_gray else 65535)
                elif col == 2:
                    rgba = tuple(c[:3]) + (0 if tuple(c[:3]) == transparent_rgb else ((1 << d)-1),)
                    rgba = tuple(int(round(v * scale)) for v in rgba)
                elif col == 3:
                    idx = c[0]
                    if idx * 3 + 2 >= len(palette):
                        raise PNGError('Palette index out of bounds')
                    rgba = tuple(palette[idx * 3 + i] * 257 for i in range(3)) + ((trans[idx] if idx < len(trans) else 255) * 257,)
                elif col == 4:
                    v = int(round(c[0] * scale))
                    rgba = (v, v, v, int(round(c[1] * scale)))
                else:
                    rgba = tuple(int(round(v * scale)) for v in c)
                off = ((y + ry * sy) * w + x + rx * sx) * 8
                struct.pack_into('>HHHH', result, off, *rgba)
    return result


def _sample(pixels, w, h, x, y):
    x, y = min(max(int(x), 0), w-1), min(max(int(y), 0), h-1)
    return struct.unpack_from('>HHHH', pixels, (y * w + x) * 8)


def resize_rgba(pixels, width, height, neww, newh, method='NEAREST'):
    if (width, height) == (neww, newh):
        return pixels
    out = bytearray(neww * newh * 8)
    for y in range(newh):
        sy = (y + .5) * height / newh - .5
        for x in range(neww):
            sx = (x + .5) * width / neww - .5
            if method == 'NEAREST':
                v = _sample(pixels, width, height, round(sx), round(sy))
            else:
                ix, iy = math.floor(sx), math.floor(sy)
                if method == 'BICUBIC':
                    def weight(t):
                        t = abs(t)
                        return (1.5*t**3-2.5*t*t+1) if t < 1 else (-.5*t**3+2.5*t*t-4*t+2) if t < 2 else 0
                    sample = [(weight(sx - xx)*weight(sy - yy), _sample(pixels,width,height,xx,yy))
                              for yy in range(iy-1, iy+3) for xx in range(ix-1, ix+3)]
                else:
                    fx, fy = sx-ix, sy-iy
                    sample = [((1-fx)*(1-fy), _sample(pixels,width,height,ix,iy)),
                              (fx*(1-fy), _sample(pixels,width,height,ix+1,iy)),
                              ((1-fx)*fy, _sample(pixels,width,height,ix,iy+1)),
                              (fx*fy, _sample(pixels,width,height,ix+1,iy+1))]
                v = tuple(min(65535, max(0, round(sum(weight * p[i] for weight,p in sample)))) for i in range(4))
            struct.pack_into('>HHHH', out, (y*neww+x)*8, *v)
    return out


def _rescale_axis(value, policy):
    if policy == 'OFF':
        return value
    lower = 1 << (value.bit_length()-1)
    upper = lower if lower == value else lower * 2
    if policy == 'UP':
        return upper
    if policy == 'DOWN':
        return lower
    return lower if value - lower <= upper - value else upper


def target_dimensions(w, h, resolution='ORIGINAL', mode='ASPECT', pot='OFF'):
    if resolution != 'ORIGINAL':
        size = int(resolution)
        if mode == 'SQUARE':
            w, h = size, size
        else:
            ratio = size / max(w, h)
            w, h = max(1, round(w*ratio)), max(1, round(h*ratio))
    return _rescale_axis(w, pot), _rescale_axis(h, pot)


def _png_rows(pixels, w, h, depth, rgba):
    channels = 4 if rgba else 3
    for y in range(h):
        out = bytearray(1 + w * channels * (depth // 8))
        k = 1
        for x in range(w):
            at = (y*w+x)*8
            for c in range(channels):
                value = struct.unpack_from('>H', pixels, at + c*2)[0]
                if depth == 8:
                    out[k] = (value + 128)//257
                    k += 1
                else:
                    struct.pack_into('>H', out, k, value)
                    k += 2
        yield out


def encode_png(pixels, w, h, depth=8, rgba=False, compression=75, interlace=False, space='PRESERVE'):
    """Write deterministic RGB/RGBA PNG with filter 0 and valid CRCs."""
    if depth not in (8,16):
        raise PNGError('Output encoding requires 8- or 16-bit channels')
    ct = 6 if rgba else 2
    header = struct.pack('>IIBBBBB', w, h, depth, ct, 0, 0, int(interlace))
    extra = []
    if space == 'SRGB':
        extra.append(_chunk(b'sRGB', b'\x00'))
    elif space == 'LINEAR':
        extra.append(_chunk(b'gAMA', struct.pack('>I', 100000)))
    if interlace:
        stream = bytearray()
        channels = 4 if rgba else 3
        for x0,y0,sx,sy,pw,ph in _passes(w,h,True):
            for py in range(ph):
                row = bytearray([0])
                for px in range(pw):
                    at = ((y0+py*sy)*w+x0+px*sx)*8
                    for c in range(channels):
                        value = struct.unpack_from('>H', pixels, at + c*2)[0]
                        row.extend(bytes([(value+128)//257]) if depth == 8 else struct.pack('>H',value))
                stream.extend(row)
        compressed = zlib.compress(stream, level=min(9, round(compression*9/100)))
    else:
        compressor = zlib.compressobj(level=min(9, round(compression*9/100)))
        parts = [compressor.compress(row) for row in _png_rows(pixels,w,h,depth,rgba)]
        parts.append(compressor.flush())
        compressed = b''.join(parts)
    return SIGNATURE + _chunk(b'IHDR', header) + b''.join(extra) + _chunk(b'IDAT', compressed) + _chunk(b'IEND', b'')


def _raw_chunks_rewrite(data, info, strip, color_space):
    """Preserve exact IDAT bytes and encoded pixel values for no-resize, no-mode-change exports."""
    new = [SIGNATURE]
    for name, payload in info['chunks']:
        if strip and (name[0] & 32) and name not in (b'tRNS', b'sRGB', b'gAMA', b'cHRM', b'iCCP'):
            continue
        if color_space != 'PRESERVE' and name in (b'sRGB',b'gAMA',b'cHRM',b'iCCP'):
            continue
        new.append(_chunk(name, payload))
        if name == b'IHDR' and color_space == 'SRGB':
            new.append(_chunk(b'sRGB', b'\x00'))
        elif name == b'IHDR' and color_space == 'LINEAR':
            new.append(_chunk(b'gAMA', struct.pack('>I',100000)))
    return b''.join(new)


def normalise_png(data, *, colour='PRESERVE', depth='PRESERVE', resolution='ORIGINAL',
                  resize_mode='ASPECT', power_of_two='OFF', resampling='NEAREST',
                  compression=75, strip_metadata=True, color_space='PRESERVE', interlace=False):
    info = parse_png(data)
    w,h = info['width'], info['height']
    nw,nh = target_dimensions(w,h,resolution,resize_mode,power_of_two)
    old_type, old_depth = info['colour_type'],info['bit_depth']
    preserve_type = colour == 'PRESERVE'
    preserve_depth = depth == 'PRESERVE'
    if (w,h)==(nw,nh) and preserve_type and preserve_depth and bool(interlace)==info['interlaced']:
        return _raw_chunks_rewrite(data,info,strip_metadata,color_space)
    pixels = rgba_pixels(data, info)
    pixels = resize_rgba(pixels,w,h,nw,nh,resampling)
    rgba = colour == 'RGBA' or (colour == 'PRESERVE' and info['alpha'])
    target_depth = old_depth if preserve_depth and old_depth in (8,16) else (16 if depth=='16' else 8)
    # Indexed / low-bit grayscale require original pixel-packed encoding; for resizing use RGB 8-bit.
    return encode_png(pixels,nw,nh,depth=target_depth,rgba=rgba,compression=compression,
                      interlace=interlace,space=color_space)


def inspect_file(path):
    path = Path(path)
    info = parse_png(path.read_bytes())
    return {k: v for k,v in info.items() if k != 'chunks'}


def generate_test_textures(folder):
    """Same exact RGB colour pattern at every size; no external Pillow dependency."""
    folder = Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    result=[]
    cases = [('test_032.png',32,32,8,False),('test_064.png',64,64,8,False),
             ('test_128.png',128,128,8,False),('test_256.png',256,256,8,False),
             ('test_512.png',512,512,8,False),('test_alpha.png',128,128,8,True),
             ('test_rectangular.png',16,256,8,False),('test_16bit.png',128,128,16,False)]
    for name,w,h,depth,alpha in cases:
        pixels=bytearray(w*h*8)
        for y in range(h):
            for x in range(w):
                # Four quadrant swatches, with checker accents and a solid centre stripe.
                r,g,b = [(255,0,0),(0,255,0),(0,0,255),(255,255,255)][(x>=w//2)+2*(y>=h//2)]
                if x in range(w//4,w//4+max(1,w//16)):
                    r,g,b=32,128,224
                a = 255 if not alpha else round(255*x/max(1,w-1))
                struct.pack_into('>HHHH',pixels,(y*w+x)*8,r*257,g*257,b*257,a*257)
        target=folder/name
        target.write_bytes(encode_png(pixels,w,h,depth=depth,rgba=alpha,compression=75,space='SRGB'))
        result.append(str(target))
    return result
