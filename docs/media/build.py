"""Builds Media/ of the addon: the Onest fonts and the textures (docs/ui-kit.md, "Media").

    uv run --no-project --python 3.13 --with fonttools==4.60.1 --with pillow==12.0.0 docs/media/build.py

The font comes from Google Fonts at a fixed commit and is checked by its hash. Everything else is drawn here, but the
logo (sign.png beside this file, our own)."""
import hashlib
import struct
import urllib.request
from io import BytesIO
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
MEDIA = HERE.parents[1] / 'Media'
SOURCE = 'https://raw.githubusercontent.com/google/fonts/4c1db3aec83c67dd223dd82a68c039cab30917a9/ofl/onest/'
SHA = {'Onest%5Bwght%5D.ttf': '966c5c29b4755da84b6854d5c21dd4eaa2420225d0e9874de602de176d4a9f31',
       'OFL.txt': '071195d8806e226faeee60259c28ca67b458227af5195a73f5cfcab06e3003bc'}
TEXT = [*range(0x20, 0x7F), *range(0xA0, 0x180), *range(0x400, 0x460), 0x490, 0x491,           # Latin, Cyrillic
        *range(0x2010, 0x2016), *range(0x2018, 0x201F), 0x2022, 0x2026, 0x2039, 0x203A, 0x2116, 0x2212]
DIGITS = ('zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine')
SUMS = [ord(c) for c in '0123456789 ,.+-gsckM<\u2212\u2013\u2014']
TRACKING = 25              # of 1000: the mock-up's letter-spacing .025em, which the game cannot set itself
SMOOTH = 8                 # shapes are drawn this many times larger


def fetch(name):
    data = urllib.request.urlopen(SOURCE + name, timeout=60).read()
    if hashlib.sha256(data).hexdigest() != SHA[name]:
        raise SystemExit(f'{name}: not the file this script was written for')
    return data


def font(data, weight, name, letters, tracking=TRACKING, columns=False):
    """columns: digits of one width, for numbers under each other."""
    f = instancer.instantiateVariableFont(TTFont(BytesIO(data), recalcTimestamp=False), {'wght': weight})
    for table in f['cmap'].tables if columns else ():    # for good: the game knows no font features
        for i, digit in enumerate(DIGITS):
            if 0x30 + i in table.cmap:
                table.cmap[0x30 + i] = f'{digit}.tf'
    options = subset.Options(layout_features=[], hinting=False, name_IDs=[0, 1, 2, 3, 4, 5, 6, 13, 14], notdef_outline=True)
    s = subset.Subsetter(options)
    s.populate(unicodes=letters)
    s.subset(f)
    for glyph, (width, left) in f['hmtx'].metrics.items():
        if width:
            f['hmtx'].metrics[glyph] = (width + tracking, left)
    family = name.replace('-', ' ')
    for record in list(f['name'].names):
        text = {1: family, 2: 'Regular', 3: f'PriceHead {name}', 4: family, 6: name}.get(record.nameID)
        if text:
            f['name'].setName(text, record.nameID, record.platformID, record.platEncID, record.langID)
    f.save(MEDIA / f'{name}.ttf')


def tga(image, name):
    """32 bit, not compressed, rows from the bottom: what every client reads."""
    w, h = image.size
    header = struct.pack('<BBBHHBHHHHBB', 0, 0, 2, 0, 0, 0, 0, 0, w, h, 32, 8)
    r, g, b, a = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).split()
    (MEDIA / f'{name}.tga').write_bytes(header + Image.merge('RGBA', (b, g, r, a)).tobytes())


def shape(size, draw):
    """White, its form in the alpha channel: the addon gives the colour."""
    mask = Image.new('L', (size * SMOOTH,) * 2, 0)
    draw(ImageDraw.Draw(mask))
    white = Image.new('RGBA', (size, size), (255, 255, 255, 0))
    white.putalpha(mask.resize((size, size), Image.Resampling.BOX))
    return white


def rounded(size, radius, corners=(True, True, True, True), line=False):
    """Corners: top left, top right, bottom right, bottom left."""
    end = size * SMOOTH - 1

    def draw(d):
        d.rounded_rectangle((0, 0, end, end), radius * SMOOTH, fill=255, corners=corners)
        if line:
            d.rounded_rectangle((SMOOTH, SMOOTH, end - SMOOTH, end - SMOOTH), (radius - 1) * SMOOTH, fill=0)

    return shape(size, draw)


def cross(d):
    k, a, b, r = 32 * SMOOTH / 24, 6, 18, 32 * SMOOTH / 24
    for line in ((a, a, b, b), (b, a, a, b)):
        x1, y1, x2, y2 = (v * k for v in line)
        d.line((x1, y1, x2, y2), fill=255, width=round(2 * r))


def stroke(points, width):
    """A line through points of a 24 x 24 drawing, with round ends."""
    def draw(d):
        k = 32 * SMOOTH / 24
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            d.line((x1 * k, y1 * k, x2 * k, y2 * k), fill=255, width=round(width * k))
        for x, y in points:
            r = width * k / 2
            d.ellipse((x * k - r, y * k - r, x * k + r, y * k + r), fill=255)
    return draw


def glass(d):
    k = 32 * SMOOTH / 24
    d.ellipse((3.5 * k, 3.5 * k, 18.5 * k, 18.5 * k), fill=255)
    d.ellipse((5.5 * k, 5.5 * k, 16.5 * k, 16.5 * k), fill=0)
    stroke(((16, 16), (20.5, 20.5)), 2)(d)


def grip(d):
    for line in (((22, 3), (3, 22)), ((22, 13), (13, 22))):
        stroke(line, 2.6)(d)


def whole(form):
    """A form over the whole texture: "ellipse", or points of it as shares."""
    end = 16 * SMOOTH - 1
    return lambda d: d.ellipse((0, 0, end, end), fill=255) if form == 'ellipse' else d.polygon([(x * end, y * end) for x, y in form], fill=255)


def main():
    MEDIA.mkdir(exist_ok=True)
    data = fetch('Onest%5Bwght%5D.ttf')
    font(data, 400, 'Onest-Regular', TEXT)
    font(data, 500, 'Onest-Medium', TEXT)
    font(data, 400, 'Onest-Sum', SUMS, tracking=0)                                   # the large sums
    font(data, 400, 'Onest-Table', SUMS, columns=True)                               # the axis and the table
    font(data, 700, 'Onest-Mark', [ord(c) for c in 'PriceHead'])
    (MEDIA / 'OFL.txt').write_bytes(fetch('OFL.txt'))
    for radius, size in ((10, 32), (7, 16), (6, 16)):                               # window and cards, buttons, the hover card
        tga(rounded(size, radius), f'Fill{radius}')
        tga(rounded(size, radius, line=True), f'Line{radius}')
    tga(rounded(32, 11), 'Fill11')                                                  # a switch, 22 high
    tga(shape(16, whole('ellipse')), 'Knob')
    tga(rounded(8, 3), 'Fill3')                                                     # a check box, the scroll bar
    tga(rounded(8, 3, line=True), 'Line3')
    tga(shape(32, stroke(((4, 12.5), (9.5, 18), (20, 6.5)), 4)), 'Tick')
    tga(shape(32, glass), 'Find')
    tga(shape(16, whole(((0.1, 0.25), (0.9, 0.25), (0.5, 0.8)))), 'Down')             # a sorted column; upside down for "up"
    tga(rounded(32, 13), 'Fill13')                                                  # a pill of the header, 26 high
    tga(rounded(32, 10, (True, True, False, False)), 'Top10')                        # the header of the window
    tga(rounded(32, 10, (False, False, False, True)), 'Foot10')                      # its menu
    tga(rounded(32, 10, (False, False, True, True)), 'Base10')                       # the foot of a table
    tga(rounded(16, 4, (True, True, False, False)), 'Bar')
    tga(Image.new('RGBA', (8, 8), (255, 255, 255, 255)), 'Block')                    # a bar too small for corners
    tga(shape(32, cross), 'Close')
    tga(shape(32, grip), 'Grip')                                                    # the corner that scales the window
    tga(Image.open(HERE / 'sign.png').convert('RGBA').resize((64, 64), Image.Resampling.LANCZOS), 'Sign')
    for path in sorted(MEDIA.iterdir()):
        print(f'{path.stat().st_size:7} {path.name}')


main()
