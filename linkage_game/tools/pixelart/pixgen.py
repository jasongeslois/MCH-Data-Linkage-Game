"""Shape-to-pixel-art pipeline: draw shapes at native res, then auto-shade,
auto-outline and quantize to ramp palettes. Output: row strings + palette.

Shading model (light from the top left):
  - each shaded material has a ramp: outline, deep, dark, base, light;
  - the edge of a shape that faces the light gets the light tone, the far
    (bottom and right) edge gets a band of the dark tone;
  - a shape drawn in front of another casts a short shadow down and to the
    right onto it (deep, then dark), which separates overlapping parts;
  - the outside outline uses the outline tone, except on edges that face the
    light, which get a slightly lighter, hue-matched outline ("selective
    outline") that still keeps 3:1 contrast on the portrait background.
Flat colors (FLAT, or any '#rrggbb' material name) are drawn as-is and never
change the shading of the shapes underneath.
"""
import numpy as np
from PIL import Image, ImageDraw

PORTRAIT_BG = '#9FB4C7'

# Material ramps: outline, deep, dark, base, light. Shadows lean cool,
# highlights lean warm. Palette family: navy, teal, amber, cream, slate.
RAMPS = {
 'navy':   ['#070c16', '#101a2b', '#1B2A41', '#283d5f', '#3e5b87'],
 'teal':   ['#072c28', '#11564f', '#1f776d', '#2A9D8F', '#5cc2b4'],
 'amber':  ['#3d2305', '#86520f', '#b5791e', '#E9A23B', '#f7cc7f'],
 'cream':  ['#3f3220', '#b3a07c', '#d6c6a4', '#F4EBD9', '#fffaf0'],
 'slate':  ['#161d29', '#323d50', '#4b586e', '#6b7a90', '#94a3b8'],
 'white':  ['#262e3c', '#8f9aab', '#c3cbd7', '#e6eaf0', '#ffffff'],
 'device': ['#06070b', '#0f1218', '#1a1e27', '#2a2f3b', '#4a5263'],
 'wood':   ['#22130a', '#4a2a17', '#6b3f22', '#8c5a32', '#b07b4b'],
 'metal':  ['#151a22', '#3a4352', '#5d6879', '#8592a5', '#c2ccd9'],
 'leaf':   ['#0a2418', '#174a32', '#226446', '#2f8058', '#5aa874'],
 'red':    ['#2e0b0b', '#6e1d1a', '#952b24', '#b8402f', '#dc6a4f'],
 # Skin, deepest to lightest across the cast
 'skin_deep':  ['#22100a', '#432313', '#5c321d', '#7a482c', '#9a6442'],   # Linda
 'skin_tan':   ['#2c150a', '#61371e', '#82502e', '#a46842', '#c2855c'],   # Jessica
 'skin_warm':  ['#36200e', '#7d522c', '#a06c3f', '#c28d5d', '#dcab7b'],   # Robert
 'skin_gold':  ['#3a210f', '#a26e49', '#c08a61', '#dcab82', '#f0c8a0'],   # Sarah
 'skin_light': ['#47241a', '#b6785f', '#d79d80', '#efc3a5', '#fcdcc6'],   # Brian
 # Hair
 'silver':   ['#26282f', '#6b707c', '#989da8', '#bcc0c8', '#e0e3e8'],
 'ash':      ['#1e2026', '#4b505a', '#6d727d', '#9196a1', '#b9bcc4'],
 'hair_blk': ['#060505', '#120e0d', '#1d1715', '#2c2423', '#463b3d'],
 'hair_brn': ['#100906', '#22150d', '#362316', '#513620', '#765232'],
 'hair_dbr': ['#0e0704', '#261209', '#3b1d10', '#56301a', '#7c4a2a'],
 'note':     ['#4a3e0a', '#b39a2c', '#d4bc45', '#f4dd72', '#fff1b0'],
 'paper':    ['#3a3426', '#bdb49d', '#dcd5c2', '#f2ede0', '#ffffff'],
}
# Same ramp under another name, so parts shade as separate shapes
for _alias, _base in {
        'lapel': 'navy', 'collar': 'white', 'collar2': 'cream', 'pocket': 'white', 'sleeve': 'teal',
        'hand_deep': 'skin_deep', 'hand_light': 'skin_light', 'hand_warm': 'skin_warm', 'hand_tan': 'skin_tan',
        'ear_deep': 'skin_deep', 'ear_light': 'skin_light', 'ear_warm': 'skin_warm', 'ear_tan': 'skin_tan',
        'ear_gold': 'skin_gold', 'neck_deep': 'skin_deep', 'neck_light': 'skin_light', 'neck_warm': 'skin_warm',
        'neck_tan': 'skin_tan', 'neck_gold': 'skin_gold', 'arm_tan': 'skin_tan',
        'fringe_blk': 'hair_blk', 'fringe_brn': 'hair_brn', 'fringe_dbr': 'hair_dbr', 'fringe_ash': 'silver',
        'bun': 'hair_blk', 'beard': 'ash', 'mustache': 'silver', 'cardigan': 'slate', 'cardigan2': 'slate',
        'tie_knot': 'teal', 'link_t': 'teal', 'link_s': 'slate', 'link_a': 'amber', 'strip_r': 'cream',
        'mug': 'cream', 'binder': 'navy', 'card': 'paper', 'card2': 'paper', 'card3': 'paper', 'card4': 'paper', 'medal': 'amber',
        'medal_in': 'cream', 'ribbon': 'teal', 'ribbon2': 'teal', 'ribbon_a': 'amber', 'ribbon_a2': 'amber',
        'steel': 'metal', 'steel2': 'metal', 'wood2': 'wood', 'leaf2': 'leaf', 'navy2': 'navy',
        'slate2': 'slate', 'cream2': 'cream', 'amber2': 'amber', 'teal2': 'teal', 'device2': 'device',
        'paper2': 'paper', 'cardigan_cream': 'cream', 'pencil': 'amber', 'lanyard': 'amber',
        'cuff': 'teal', 'sleeve_l': 'teal', 'sleeve_r': 'teal'}.items():
    RAMPS[_alias] = RAMPS[_base]

FLAT = {  # unshaded detail colors
 'eye': '#16131c', 'glint': '#ffffff', 'sclera': '#f2eee6', 'sclera2': '#d9d3cb', 'pearl': '#f3efe8',
 'iris_brn': '#3b2416', 'iris_dk': '#20150f', 'iris_haz': '#4b3a1f',
 'lens': '#cfe3f2', 'lens2': '#a9c6dd', 'frame': '#22242e',
 'brow_dk': '#151010', 'brow_br': '#2e1d12', 'brow_dbr': '#24130a', 'brow_gr': '#4d525c', 'hair_part': '#0d0705',
 'nose_deep': '#4b2817', 'nose_tan': '#6e4127', 'nose_warm': '#8a5b33', 'nose_gold': '#a7724c',
 'nose_light': '#c48469',
 'lid_deep': '#4b2817', 'lid_tan': '#6e4127', 'lid_warm': '#8a5b33', 'lid_light': '#c48469', 'lid_gold': '#a7724c',
 'lip_deep': '#2c120d', 'lip_deep2': '#7e3f33', 'lip_tan': '#3d1a10', 'lip_tan2': '#99503f',
 'lip_warm': '#4a2414', 'lip_warm2': '#a35d48', 'lip_light': '#7a3a2c', 'lip_light2': '#c06f5d',
 'lip_gold': '#6e2f22', 'lip_gold2': '#c06b56', 'mouth_in': '#3a1414', 'tongue': '#c0605a',
 'tooth': '#fbf7ef', 'blush': '#e09a80', 'blush_tan': '#c36f58', 'blush_deep': '#94503a', 'blush_warm': '#d0805e',
 'crease_deep': '#5c321d', 'crease_tan': '#82502e', 'crease_warm': '#a06c3f', 'crease_light': '#d79d80',
 'crease_gold': '#c08a61',
 'screen': '#e9eff5', 'screen2': '#d4dfeb', 'glow': '#bff0e6', 'bar_t': '#2A9D8F', 'bar_a': '#E9A23B',
 'axis': '#6b7a90', 'ink_red': '#b8322a', 'ink': '#1B2A41', 'ink_t': '#1f776d', 'tie_dk': '#1f776d',
 'note_ink': '#8a6a1c', 'ribbon_s': '#11564f', 'button': '#2a2f3b', 'stitch': '#94a3b8',
 'photo_bg': '#a7cfc8', 'photo_bg2': '#8dbab3', 'photo_win': '#d9ece8',
 'rule': '#9db0c4', 'hole': '#b9a983', 'field_t': '#2A9D8F', 'field_a': '#E9A23B',
 'bg_navy': '#1B2A41', 'bg_navy2': '#213350', 'bg_dot': '#2c4266',
 'led_t': '#6ff0d8', 'led_a': '#ffc35c', 'led_r': '#ff6b5a', 'flag': '#f08a2c', 'flag_dk': '#b45f14',
}

LIGHT = (1, 1)   # light comes from the top left


def is_flat(mat):
    return mat in FLAT or mat.startswith('#')


def flat_color(mat):
    return mat if mat.startswith('#') else FLAT[mat]


def hex_rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def rgb_hex(c):
    return '#%02x%02x%02x' % tuple(int(round(max(0, min(255, v)))) for v in c)


def mix(a, b, t):
    """Color between a and b (t=0 is a)."""
    ca, cb = hex_rgb(a), hex_rgb(b)
    return rgb_hex([x + (y - x) * t for x, y in zip(ca, cb)])


def luminance(hexc):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = hex_rgb(hexc)
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


_SELOUT = {}


def selout(mat):
    """The lighter outline for lit edges: partway from the outline tone to the
    dark tone, backed off until it keeps 3:1 against the portrait background."""
    if mat not in _SELOUT:
        o, _, d = RAMPS[mat][:3]
        col = o
        for t in (0.6, 0.5, 0.4, 0.3, 0.2):
            cand = mix(o, d, t)
            if contrast(cand, PORTRAIT_BG) >= 3.1:
                col = cand
                break
        _SELOUT[mat] = col
    return _SELOUT[mat]


def shift(a, dy, dx, fill=False):
    """r[y, x] = a[y - dy, x - dx] (content moved down dy, right dx)."""
    H, W = a.shape
    r = np.full_like(a, fill)
    ys = slice(max(dy, 0), H + min(dy, 0)); yd = slice(max(-dy, 0), H + min(-dy, 0))
    xs = slice(max(dx, 0), W + min(dx, 0)); xd = slice(max(-dx, 0), W + min(-dx, 0))
    r[ys, xs] = a[yd, xd]
    return r


def ring(w, h, box, thick=2):
    """Mask of an elliptical ring inside box (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = box
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 + 0.5, (y1 - y0) / 2 + 0.5
    outer = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1
    inner = ((xx - cx) / (rx - thick)) ** 2 + ((yy - cy) / (ry - thick)) ** 2 <= 1
    return outer & ~inner


def bayer(h, w, level):
    """Ordered-dither mask: True on about `level` (0..1) of the pixels."""
    m = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16
    tile = np.tile(m, (h // 4 + 1, w // 4 + 1))[:h, :w]
    return tile < level


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.layers = []   # (material, mask, shaded)
        self.opts = {}     # per-material shading options

    def style(self, mat, **kw):
        """Per-material shading: hi (light band width), sh (dark band width),
        cast (shadow length onto shapes behind), deep (1 = deep tone on the
        outermost dark pixels), flatten (True = base tone only), ol (True =
        also outline where the shape overlaps other shapes; 'hard' = no
        lighter outline on its lit side)."""
        self.opts.setdefault(mat, {}).update(kw)

    def squeeze(self, k=1.0, cx=None):
        """Scale the x of everything drawn next by k about cx (1 = off). Used to
        fit hair drawn for one head width to a narrower head."""
        self._k = k; self._kc = (self.w - 1) / 2 if cx is None else cx

    def _x(self, x):
        k = getattr(self, '_k', 1.0)
        return x if k == 1.0 else self._kc + (x - self._kc) * k

    def _box(self, b):
        x0, y0, x1, y1 = b
        return (round(self._x(x0)), y0, round(self._x(x1)), y1)

    def _pts(self, pts):
        return [(self._x(x), y) for x, y in pts]

    def _mask(self, fn):
        im = Image.new('L', (self.w, self.h), 0); fn(ImageDraw.Draw(im)); return np.array(im) > 0

    def ellipse(self, mat, box):
        box = self._box(box); self._add(mat, self._mask(lambda d: d.ellipse(box, fill=255)))

    def rect(self, mat, box):
        box = self._box(box); self._add(mat, self._mask(lambda d: d.rectangle(box, fill=255)))

    def poly(self, mat, pts):
        pts = self._pts(pts); self._add(mat, self._mask(lambda d: d.polygon(pts, fill=255)))

    def line(self, mat, pts, width=1):
        pts = self._pts(pts); self._add(mat, self._mask(lambda d: d.line(pts, fill=255, width=width)))

    def px(self, mat, pts):
        m = np.zeros((self.h, self.w), bool)
        for x, y in pts:
            x = round(self._x(x)) if getattr(self, '_k', 1.0) != 1.0 else x
            if 0 <= x < self.w and 0 <= y < self.h: m[int(y), int(x)] = True
        self._add(mat, m)

    def clip(self, box):  # clip last layer to a box
        x0, y0, x1, y1 = box; mat, m, s = self.layers[-1]
        k = np.zeros_like(m); k[y0:y1 + 1, x0:x1 + 1] = True; self.layers[-1] = (mat, m & k, s)

    def clip_mask(self, keep):  # clip last layer to a mask
        mat, m, s = self.layers[-1]; self.layers[-1] = (mat, m & keep, s)

    def mask(self, mat, m): self._add(mat, np.asarray(m, bool))
    def _add(self, mat, m): self.layers.append((mat, m, not is_flat(mat)))

    def render(self, outline=True, light=LIGHT):
        H, W = self.h, self.w
        ly, lx = light
        z = np.full((H, W), -1)
        for i, (_, m, _) in enumerate(self.layers): z[m] = i
        alpha = z >= 0
        out = np.full((H, W), None, object)
        # Shaded silhouettes ignore flat detail layers, so eyes or text don't speckle
        zs = np.full((H, W), -1)
        for i, (_, m, shaded) in enumerate(self.layers):
            if shaded: zs[m] = i
        mat_of = np.array([m for m, _, _ in self.layers] + [''], object)
        zmat = mat_of[zs]          # shaded material at each pixel ('' = none)
        edge = np.zeros((H, W), bool)
        if outline:
            inner = shift(alpha, 1, 0) & shift(alpha, -1, 0) & shift(alpha, 0, 1) & shift(alpha, 0, -1)
            edge = alpha & ~inner
        mats = {}
        for i, (mat, _, _) in enumerate(self.layers):
            mats.setdefault(mat, np.zeros((H, W), bool)); mats[mat] |= (z == i)
        for mat, vis in mats.items():
            if is_flat(mat):
                out[vis] = flat_color(mat); continue
            o, deep, dark, base, light_c = RAMPS[mat]
            op = self.opts.get(mat, {})
            out[vis] = base
            if op.get('flatten'):
                continue
            sil = (zmat == mat)
            core = sil & ~edge          # the outline ring is not lit or shaded
            hi_w, sh_w = op.get('hi', 1), op.get('sh', 2)
            lit = np.zeros((H, W), bool); shd = np.zeros((H, W), bool)
            for k in range(1, hi_w + 1):
                lit |= ~(shift(core, k * ly, 0) & shift(core, 0, k * lx))
            for k in range(1, sh_w + 1):
                # far side: the right edge, and any edge facing down-right
                # (so a jaw sloping down to the right stays lit)
                shd |= ~(shift(core, -k * ly, -k * lx) & shift(core, 0, -k * lx))
            out[vis & shd] = dark
            if op.get('deep'):
                d1 = ~(shift(core, -ly, 0) & shift(core, 0, -lx) & shift(core, -ly, -lx))
                out[vis & d1 & ~edge] = deep
            out[vis & lit & ~shd] = light_c
            # Shadows cast by shaded shapes of other materials drawn in front
            casted = np.zeros((H, W), bool)
            for k in range(1, op.get('cast', 2) + 1):
                front = np.zeros((H, W), bool)
                for dy, dx in ((ly * k, 0), (0, lx * k), (ly * k, lx * k)):
                    nb = shift(zs, dy, dx, -1)
                    front |= (nb > zs) & (nb >= 0) & (shift(zmat, dy, dx, '') != mat)
                hit = vis & sil & front & ~casted
                out[hit] = deep if k == 1 else dark
                casted |= hit
            if op.get('ol'):
                # Inner outline where this shape overlaps shapes behind it
                back_up = np.zeros((H, W), bool); back_any = np.zeros((H, W), bool)
                for dy, dx in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                    nb = shift(zs, dy, dx, -1)
                    b = (nb >= 0) & (nb < zs) & (shift(zmat, dy, dx, '') != mat)
                    back_any |= b
                    if (dy, dx) in ((1, 0), (0, 1)): back_up |= b
                ring_px = vis & sil & back_any
                out[ring_px] = o
                if op.get('ol') != 'hard':
                    out[ring_px & back_up & ~shift(back_any & ~back_up, 0, 0)] = selout(mat)
        if outline:
            up_out = ~shift(alpha, 1, 0); left_out = ~shift(alpha, 0, 1)
            down_out = ~shift(alpha, -1, 0); right_out = ~shift(alpha, 0, -1)
            lit_side = edge & (up_out | left_out) & ~down_out & ~right_out
            for y, x in zip(*np.where(edge)):
                mat = self.layers[z[y, x]][0]
                if is_flat(mat):
                    smat = zmat[y, x]
                    if not smat:
                        out[y, x] = '#16131c'; continue
                    mat = smat
                out[y, x] = selout(mat) if lit_side[y, x] else RAMPS[mat][0]
        return out


# ---------------------------------------------------------------------------
# Image helpers
# ---------------------------------------------------------------------------
def compose(*layers):
    """Stack rendered images; later layers cover earlier ones where opaque."""
    out = layers[0].copy()
    for img in layers[1:]:
        m = np.vectorize(lambda v: v is not None, otypes=[bool])(img)
        out[m] = img[m]
    return out


def place(img, w, h, ox, oy):
    """Put a small rendered image on a transparent w x h image at (ox, oy)."""
    out = np.full((h, w), None, object)
    ih, iw = img.shape
    ys0, xs0 = max(0, -oy), max(0, -ox)
    ys1, xs1 = min(ih, h - oy), min(iw, w - ox)
    out[oy + ys0:oy + ys1, ox + xs0:ox + xs1] = img[ys0:ys1, xs0:xs1]
    return out


def solid(w, h, color):
    out = np.full((h, w), color, object)
    return out


FONT = {  # 3x5 capitals for the tiny words (DRAFT, JOIN ME, THANK YOU!)
    'D': ['110', '101', '101', '101', '110'],
    'R': ['110', '101', '110', '101', '101'],
    'A': ['010', '101', '111', '101', '101'],
    'F': ['111', '100', '110', '100', '100'],
    'T': ['111', '010', '010', '010', '010'],
    'J': ['011', '001', '001', '101', '010'],
    'O': ['010', '101', '101', '101', '010'],
    'I': ['111', '010', '010', '010', '111'],
    'N': ['1001', '1101', '1011', '1001', '1001'],
    'M': ['10001', '11011', '10101', '10001', '10001'],
    'E': ['111', '100', '110', '100', '111'],
    'H': ['101', '101', '111', '101', '101'],
    'K': ['101', '101', '110', '101', '101'],
    'Y': ['101', '101', '010', '010', '010'],
    'U': ['101', '101', '101', '101', '111'],
    '!': ['1', '1', '1', '0', '1'],
    ' ': ['000', '000', '000', '000', '000'],
}


def text_px(word, x0, y0, dy=lambda i: 0, gap=1, scale=1, bold=False):
    """Pixels for a word in the tiny font; dy(i) shifts letter i down.
    scale enlarges each pixel; bold thickens strokes one pixel to the right."""
    pts, x = [], x0
    for i, ch in enumerate(word):
        g = FONT[ch]
        for y, row in enumerate(g):
            for xx, bit in enumerate(row):
                if bit != '1': continue
                for sy in range(scale):
                    for sx in range(scale + (1 if bold else 0)):
                        pts.append((x + xx * scale + sx, y0 + y * scale + sy + dy(i)))
        x += (len(g[0]) + gap) * scale + (1 if bold else 0)
    return pts


def text_width(word, gap=1, scale=1, bold=False):
    return sum((len(FONT[ch][0]) + gap) * scale + (1 if bold else 0) for ch in word) - gap * scale


def to_rows(img, chars="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", palette=None):
    palette = dict(palette or {})
    inv = {v: k for k, v in palette.items()}
    rows = []
    for r in img:
        s = ''
        for c in r:
            if c is None: s += '.'; continue
            if c not in inv:
                k = next(ch for ch in chars if ch not in palette); palette[k] = c; inv[c] = k
            s += inv[c]
        rows.append(s)
    return rows, palette


def save_png(img, path, scale=8, bg=None):
    H, W = img.shape
    im = Image.new('RGBA', (W, H), bg or (0, 0, 0, 0))
    for y in range(H):
        for x in range(W):
            if img[y, x]: im.putpixel((x, y), hex_rgb(img[y, x]) + (255,))
    im.resize((W * scale, H * scale), Image.NEAREST).save(path)
