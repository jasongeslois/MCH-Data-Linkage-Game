"""Shared face kit: one construction for every face in the cast.

Proportions follow a real head, measured from the crown (top) to the chin:
  - the eyes sit on the vertical midline of the head;
  - the eyes are one eye-width apart, and about one eye-width in from the
    sides of the face (the face is about five eye-widths wide);
  - the bottom of the nose is halfway between the eyes and the chin;
  - the mouth is a third of the way from the nose to the chin, about as wide
    as the distance between the pupils;
  - the ears run from the brow line down to the bottom of the nose.

Eyes, brows and mouths are drawn from smooth curves, not stamped templates,
so expressions stay subtle: a mood moves the brows (height, angle), the upper
lids (how open) and the mouth (corners, a slight parting), and nothing else.
Both eyes always share one shape. Light comes from the top left.
"""
import math

from pixgen import RAMPS, mix


def tone(mat, i):
    """A flat color taken from a ramp (0 outline .. 4 light)."""
    return RAMPS[mat][i]


for _sk in ('skin_deep', 'skin_tan', 'skin_warm', 'skin_light', 'skin_gold'):
    RAMPS[_sk + '_f1'] = RAMPS[_sk]; RAMPS[_sk + '_f2'] = RAMPS[_sk]

JAWS = {  # head silhouette below the cheekbones (eye level), in pixels:
    # side_in  how far the side of the face moves in from the cheekbone to the
    #          jaw corner (it runs nearly straight down);
    # corner   the jaw corner's height as a fraction of hairline-to-chin;
    # round    how much the jaw corner is softened (0 = a sharp corner);
    # chin_hw  half width of the chin's flat bottom.
    'soft':   dict(side_in=0.5, corner=0.80, round=1.6, chin_hw=5),
    'narrow': dict(side_in=0.5, corner=0.81, round=1.6, chin_hw=4),
    'small':  dict(side_in=0.5, corner=0.83, round=1.0, chin_hw=3),     # the 64x64 photo
    'square': dict(side_in=0.5, corner=0.78, round=0.8, chin_hw=6),
    'broad':  dict(side_in=0.5, corner=0.80, round=1.0, chin_hw=6),
}
JAWS['oval'] = JAWS['soft']; JAWS['round'] = JAWS['broad']

HEADS = []   # every Head built, newest last (for measure_faces.py)


def shoulders(c, mat, cx, top, nw, sw, bottom=96):
    """Shoulders and chest: the trapezius slopes from the sides of the neck
    (half width nw, at y top) out to the shoulder points (half width sw)."""
    half = [(cx - nw - 1, top), (cx - nw - 9, top + 3), (cx - sw + 8, top + 8), (cx - sw + 2, top + 12),
            (cx - sw - 1, top + 18), (cx - sw - 2, bottom + 4)]
    c.poly(mat, half + [(2 * cx - 1 - x, y) for x, y in reversed(half)])


class Head:
    """Geometry and drawing for one face.

    cx is the face's center line (it falls between pixels cx-1 and cx), top is
    the crown, chin the bottom of the chin, hw the half width of the face.
    """

    def __init__(self, c, skin, cx=48, top=14, chin=66, hw=19, jaw='oval', ew=8, gap=8,
                 brow='brow_dk', iris='iris_brn', lash=False, heavy_brow=False, mouth_dy=0,
                 lip_tint=0.35, mouth_w=None, hairline=None):
        self.c, self.skin = c, skin
        self.hairline = hairline if hairline is not None else top + round((chin - top) * 0.2)
        self.face_mask = None
        HEADS.append(self)
        self.cx, self.top, self.chin, self.hw, self.jaw = cx, top, chin, hw, jaw
        self.ew, self.gap = ew, gap
        self.eye_y = round((top + chin) / 2)                       # eyes on the midline
        self.eye_l = cx - gap // 2 - ew                           # left x of the left eye
        self.eye_r = cx + gap // 2                                # left x of the right eye
        self.nose_y = round((self.eye_y + chin) / 2)               # bottom of the nose
        self.mouth_y = round(self.nose_y + (chin - self.nose_y) / 3) + mouth_dy
        self.mw = mouth_w or round(ew * 0.8)                        # mouth half width
        self.brow_col, self.iris, self.lash, self.heavy = brow, iris, lash, heavy_brow
        self.lid = tone(skin, 1)
        self.crease = mix(tone(skin, 3), tone(skin, 1), 0.55)
        self.shade = mix(tone(skin, 3), tone(skin, 2), 0.6)
        self.lip_line = mix(mix(tone(skin, 0), tone(skin, 1), 0.5), '#5a1a1a', 0.3)
        self.lip_soft = mix(self.lip_line, tone(skin, 2), 0.5)
        self.lip_up = mix(tone(skin, 2), '#9a3a3a', lip_tint * 0.8)
        self.lip_lo = mix(tone(skin, 3), '#b0464a', lip_tint)
        self.lip_hi = mix(self.lip_lo, '#ffffff', 0.25)
        self.blush_c = mix(tone(skin, 3), '#e2506a', 0.25)

    # -- geometry -------------------------------------------------------------
    def mx(self, x):
        """Mirror an x coordinate across the face's center line."""
        return 2 * self.cx - 1 - x

    def head_shape(self, mat=None):
        """The head silhouette, exactly symmetric: widest at the cheekbones
        (eye level), the sides running nearly straight down to the jaw corner,
        then a diagonal to a chin with a flat bottom."""
        mat = mat or self.skin
        c, cx, hw, top, chin, ey = self.c, self.cx, self.hw, self.top, self.chin, self.eye_y
        j = JAWS[self.jaw]
        corner_y = self.hairline + j['corner'] * (chin - self.hairline)
        side = cx - hw + j['side_in']
        r = j['round']
        pts = [(cx - hw, ey), (side, corner_y - r), (side + r, corner_y + r * 1.2),
               (cx - j['chin_hw'], chin), (cx, chin), (cx, ey)]

        def draw(d):
            d.ellipse((cx - hw, top, cx + hw - 1, top + 2 * (ey - top)), fill=255)
            d.rectangle((0, ey + 1, cx, chin + 2), fill=0)     # the jaw replaces the lower ellipse
            d.polygon(pts, fill=255)
        self.face_mask = self.symmetric(c._mask(draw))
        c.mask(mat, self.face_mask)

    def contours(self, cheek=True):
        """Cheekbone shade and a shade along the jaw (same for every mood)."""
        c, cx, hw, ey, ny = self.c, self.cx, self.hw, self.eye_y, self.nose_y
        m = self.face_mask
        pts = []
        # under the cheekbone: a short diagonal from below the outer eye
        x0 = cx - hw + 2
        cheek = [(x0, ny - 3), (x0 + 1, ny - 2), (x0 + 1, ny - 1)] if cheek else []
        soft = mix(tone(self.skin, 3), self.shade, 0.5)
        c.px(soft, cheek + [(self.mx(x), y) for x, y in cheek])
        # along the jaw: one pixel in from the edge, from the corner to the chin
        H, W = m.shape
        for y in range(ny + 2, self.chin):
            xs = [x for x in range(cx) if m[y, x]]
            if xs and xs[0] > cx - hw + 1:
                pts.append((xs[0] + 1, y))
        c.px(self.shade, pts + [(self.mx(x), y) for x, y in pts])

    def symmetric(self, m):
        """Copy the left half of a mask onto the right half."""
        m = m.copy(); cx = self.cx
        m[:, cx:2 * cx] = m[:, :cx][:, ::-1]
        return m

    def ears(self, mat):
        """Ears from the brow line to the bottom of the nose."""
        c, hw, cx = self.c, self.hw, self.cx
        y0, y1 = self.eye_y - 3, self.nose_y
        x0 = cx - hw - 3
        c.ellipse(mat, (x0, y0, x0 + 5, y1))
        c.ellipse(mat, (self.mx(x0 + 5), y0, self.mx(x0), y1))
        d = tone(self.skin, 2)
        inner = [(x0 + 2, y0 + 4), (x0 + 2, y0 + 5), (x0 + 3, y0 + 6), (x0 + 3, y0 + 7), (x0 + 2, y0 + 9)]
        c.px(d, inner + [(self.mx(x), y) for x, y in inner])

    def neck(self, mat, w=None, bottom=92):
        """The neck, about two thirds as wide as the jaw, in shade under the chin."""
        w = w or round(self.hw * 0.55)
        c = self.c
        c.rect(mat, (self.cx - w, self.chin - 10, self.cx + w - 1, bottom))
        dark, deep = tone(self.skin, 2), tone(self.skin, 1)
        c.rect(dark, (self.cx - w + 1, self.chin - 10, self.cx + w - 2, self.chin + 6))
        c.rect(mix(dark, deep, 0.5), (self.cx - w + 1, self.chin - 10, self.cx + w - 2, self.chin + 1))

    # -- features that never change with mood ---------------------------------
    def nose(self, w=None):
        c, cx, ny = self.c, self.cx, self.nose_y
        w = w or max(2, round(self.ew * 0.45))
        d, dd, li = tone(self.skin, 2), tone(self.skin, 1), tone(self.skin, 4)
        bridge = [(cx + 1, y) for y in range(self.eye_y + 3, ny - 3)]
        c.px(self.shade, bridge)
        c.px(li, [(cx - 1, ny - 3), (cx - 1, ny - 2)])
        c.px(self.shade, [(cx + 1, ny - 3), (cx + 1, ny - 2), (cx + 2, ny - 1)])
        c.px(d, [(cx - w, ny - 1), (self.mx(cx - w), ny - 1)])
        c.px(dd, [(cx - w + 1, ny), (self.mx(cx - w + 1), ny)])
        c.px(mix(d, dd, 0.5), [(x, ny + 1) for x in range(cx - w + 2, self.mx(cx - w + 2) + 1)])
        c.px(self.shade, [(cx - 1, ny), (cx, ny)])

    def age_lines(self, forehead=True, eyes=True, cheeks=True):
        c, cx, ey = self.c, self.cx, self.eye_y
        d = self.crease
        pts = []
        if forehead:
            for k, y in enumerate((self.top + 9, self.top + 12)):
                pts += [(x, y) for x in range(cx - 7 + k, cx - 1)] + [(x, y) for x in range(cx + 1, cx + 7 - k)]
        if eyes:
            ox = self.eye_l - 2
            pts += [(ox, ey + 1), (ox - 1, ey + 2), (ox, ey + 3)]
        if cheeks:
            nx = cx - max(2, round(self.ew * 0.45)) - 2
            pts += [(nx, self.nose_y + 1), (nx - 1, self.nose_y + 2), (nx - 1, self.nose_y + 3)]
        c.px(d, pts + [(self.mx(x), y) for x, y in pts])

    # -- eyes -----------------------------------------------------------------
    def eyes(self, open=1.0, lower=1.0, gaze=(0.0, 0.0)):
        """Almond eyes with an iris, pupil and glint.

        open scales the upper lid (1 normal, >1 wider, <1 lids lowered);
        lower scales the lower lid (<1 raises it, as in a smile); gaze moves
        the iris (pixels; +y looks down). Both eyes share the same shape."""
        c, ew = self.c, self.ew
        cy = self.eye_y + 0.5
        Hu0 = ew * 0.40
        Hu, Hd = Hu0 * open, ew * 0.24 * lower
        for side in ('l', 'r'):
            x0 = self.eye_l if side == 'l' else self.eye_r
            inside, lid, low = set(), [], []
            for u in range(ew):
                tt = (u + 0.5) / ew if side == 'l' else (ew - u - 0.5) / ew   # 0 outer .. 1 inner
                top = cy - Hu * math.sin(math.pi * tt ** 1.15) ** 0.75
                bot = cy + Hd * math.sin(math.pi * tt ** 0.9) ** 1.1
                ys = [y for y in range(int(top) - 1, int(bot) + 2) if top <= y + 0.5 <= bot]
                x = x0 + u
                if ys:
                    inside.update((x, y) for y in ys)
                    lid.append((x, min(ys) - 1))
                    if 0.12 < tt < 0.9: low.append((x, max(ys) + 1))
                else:
                    lid.append((x, self.eye_y))
            # upper eyelid fold, fixed in place, only where the lid sits below it
            fold = [(x0 + u, round(cy - Hu0 - 1.6)) for u in range(1, ew - 1)]
            fold = [(x, y) for x, y in fold if all(ly > y for lx, ly in lid if lx == x)]
            c.px(self.crease, fold)
            c.px(self.lid if lower >= 0.8 else self.crease, low)
            c.px('sclera', list(inside))
            # the lid shades the top row of the eye white
            tops = {}
            for x, y in inside: tops[x] = min(tops.get(x, 99), y)
            c.px('sclera2', [(x, y) for x, y in tops.items()])
            ex = x0 + ew / 2 + gaze[0]
            ey = cy + 0.3 + gaze[1]
            ri = ew * 0.30
            iris = [(x, y) for x, y in inside if (x + 0.5 - ex) ** 2 + (y + 0.5 - ey) ** 2 <= ri * ri]
            pupil = [(x, y) for x, y in iris if (x + 0.5 - ex) ** 2 + (y + 0.5 - ey) ** 2 <= (ri * 0.5) ** 2 + 0.3]
            c.px(self.iris, iris)
            c.px('iris_dk', pupil)
            if iris:
                gx, gy = min(iris, key=lambda p: (p[0] + 0.5 - (ex - ri * 0.5)) ** 2 + (p[1] + 0.5 - (ey - ri * 0.6)) ** 2)
                c.px('glint', [(gx, gy)])
            c.px('eye', lid)
            if self.lash:
                ox, oy = (x0 - 1, self.eye_y - 1) if side == 'l' else (x0 + ew, self.eye_y - 1)
                outer = [p for p in lid if abs(p[0] - (x0 if side == 'l' else x0 + ew - 1)) <= 1]
                c.px('eye', [(ox, oy)] + [(x, y - 1) for x, y in outer[:1]])

    # -- brows ----------------------------------------------------------------
    def brow(self, side, raise_=0.0, inner=0.0, arch=1.2, tail=0.8):
        """One brow as a smooth curve from the inner end (above the inner eye
        corner) to the outer end. raise_ lifts it; inner > 0 pulls the inner
        end down (a frown), inner < 0 lifts it (worry)."""
        L = self.ew + 3
        base = self.eye_y - round(self.ew * 0.95)
        x_in = self.eye_l + self.ew
        pts = []
        for i in range(L):
            t = i / (L - 1)
            y = base - raise_ + inner * (1 - t) ** 1.4 - arch * math.sin(math.pi * t ** 1.5) + tail * max(0.0, t - 0.7) * 3
            yi = math.floor(y + 0.5)
            th = (3 if self.heavy and t < 0.6 else 2) if t < 0.8 else 1
            x = x_in - i
            pts += [(x if side == 'l' else self.mx(x), yi + k) for k in range(th)]
        self.c.px(self.brow_col, pts)

    def brows(self, left=None, right=None):
        left = left or {}
        self.brow('l', **left); self.brow('r', **(right if right is not None else left))

    # -- mouth ----------------------------------------------------------------
    def mouth(self, cl=0.0, cr=None, open=0, width=1.0, teeth=False, pressed=False):
        """A soft mouth: the lip line bends at the corners (negative = up, a
        smile), open parts the lips by that many rows in the middle; teeth
        shows a thin, muted line of upper teeth in the parting; pressed keeps
        the lips thin (a tight-lipped smile)."""
        cr = cl if cr is None else cr
        c, my, hw = self.c, self.mouth_y, self.mw * width
        x0 = math.floor(self.cx - hw)
        line, soft, up, lo, under, inn, tee = [], [], [], [], [], [], []
        hi = []
        for x in range(x0, self.mx(x0) + 1):
            s = (x + 0.5 - self.cx) / hw
            a = min(1.0, abs(s))
            cv = cl if s < 0 else cr
            y = math.floor(my + cv * a ** 2 + 0.5)
            (soft if a > 0.8 else line).append((x, y))
            if a < 0.6: up.append((x, y - 1))
            k = open if a < 0.55 else 0
            inn += [(x, y + 1 + j) for j in range(k)]
            if teeth and k and a < 0.42: tee.append((x, y + 1))
            if a < 0.62: lo.append((x, y + 1 + k))
            if a < 0.4: under.append((x, y + 3 + k))
            if 0.05 < a < 0.3 and s < 0: hi.append((x, y + 1 + k))
        if pressed:
            up, lo = [], [(x, y) for x, y in lo if abs(x + 0.5 - self.cx) < hw * 0.3]
        c.px(self.lip_up, up)
        c.px(self.lip_lo, lo)
        c.px(self.lip_hi, hi[:1])
        c.px('mouth_in', inn)
        c.px('#e6dccf', tee)
        c.px(self.shade, under)
        c.px(self.lip_soft, soft)
        c.px(self.lip_line, line)

    def blush(self):
        c = self.c
        y = self.nose_y - 3
        pts = [(x, yy) for x in range(self.eye_l - 1, self.eye_l + 3) for yy in (y, y + 1)]
        c.px(self.blush_c, pts + [(self.mx(x), yy) for x, yy in pts])


def hair_px(c, mat, pts, i=4):
    c.px(tone(mat, i), pts)


def fingers(c, skin, x, y, n=3, length=5, vertical=False, w=2):
    """n curled fingers, each a separate shape so they shade apart.
    Horizontal fingers stack downward from (x, y); vertical ones go right."""
    for k in range(n):
        mat = skin + ('_f1' if k % 2 == 0 else '_f2')
        if vertical:
            c.ellipse(mat, (x + w * k, y, x + w * k + w, y + length - 1))
        else:
            c.ellipse(mat, (x, y + w * k, x + length - 1, y + w * k + w))
