"""The closing picture 216x132 (`thanks_photo`): a taped photo print of the
MCH R User Group co-leads, fists raised, over the words THANK YOU!

The two figures are drawn 96x96 with the same face kit as the cast, then
placed side by side on the print.
"""
import numpy as np

from pixgen import Canvas, RAMPS, compose, mix, place, text_px, text_width
from face_kit import Head, JAWS, fingers, shoulders, tone

# A jaw that starts to narrow at mouth level and comes to a smaller chin
JAWS['taper'] = dict(side_in=1.8, corner=0.70, round=1.6, chin_hw=4)

SIZE = 96
TOP, CHIN = 14, 66
for alias, base in {'arm_l': 'navy', 'arm_r': 'navy', 'blazer': 'device', 'barm_l': 'device', 'barm_r': 'device',
                    'blapel': 'device', 'cuff_w': 'white', 'cuff_w2': 'white', 'top_blk': 'device',
                    'fist_l': 'skin_light', 'fist_r': 'skin_light', 'hair_back': 'hair_brn',
                    'bangs': 'hair_brn', 'hair_top': 'hair_blk', 'hair_gray': 'ash'}.items():
    RAMPS[alias] = RAMPS[base]


def mir(pts, cx=48):
    return [(2 * cx - 1 - x, y) for x, y in pts]


def raised_arms(c, sleeve_l, sleeve_r, skin, cuff=None, x_in=18, x_out=4, top=25, bottom=92, base=0):
    """Both arms straight up beside the head, fists closed."""
    left = [(x_out + 6 + base, bottom), (x_in + 9 + base, bottom - 9), (x_in + 6, 56), (x_in, top), (x_out, top),
            (x_out + 3, 56)]   # base moves the shoulder end in, for a narrower body
    c.poly(sleeve_l, left); c.poly(sleeve_r, mir(left))
    if cuff:
        c.rect(cuff[0], (x_out, top - 3, x_in, top)); c.rect(cuff[1], (95 - x_in, top - 3, 95 - x_out, top))
    for name, x0 in (('fist_l', x_out - 1), ('fist_r', 95 - x_in - 1)):
        if not cuff:
            c.rect(name, (x0 + 3, top - 7, x0 + (x_in - x_out) - 1, top + 1))      # wrist, down into the sleeve
        c.ellipse(name, (x0, top - 19, x0 + (x_in - x_out) + 2, top - 3))
        fingers(c, skin, x0 + 1, top - 20, n=4, length=7, vertical=True, w=3)
        c.ellipse(skin + '_f2', (x0 + 2, top - 11, x0 + 11, top - 7))        # thumb across the fist


def _author_one():
    c = Canvas(SIZE, SIZE)
    sk = 'skin_light'
    c.style('navy', sh=4); c.style('lapel', sh=1, ol=True); c.style('arm_l', sh=3, ol=True); c.style('arm_r', sh=3, ol=True)
    c.style('white', sh=3); c.style('collar', ol=True); c.style('cuff_w', ol=True); c.style('cuff_w2', ol=True)
    c.style('hair_top', hi=2, sh=2); c.style('hair_gray', hi=2, sh=2); c.style(sk, hi=1, sh=3, cast=2)
    c.style('fist_l', hi=1, sh=2, ol=True); c.style('fist_r', hi=1, sh=2, ol=True)
    h = Head(c, sk, top=TOP, chin=CHIN, hw=17, jaw='broad', ew=7, gap=7, mouth_w=7, hairline=24,
             brow='brow_dk')
    h.neck('neck_light', w=10)
    shoulders(c, 'navy', 48, 75, 10, 37)
    raised_arms(c, 'arm_l', 'arm_r', sk, cuff=('cuff_w', 'cuff_w2'), x_in=17, x_out=5, top=26)
    # White shirt, open collar, under a navy jacket
    c.poly('white', [(37, 74), (58, 74), (54, 96), (41, 96)])
    c.poly('neck_light', [(39, 74), (56, 74), (48, 86)])
    c.poly('collar', [(35, 71), (41, 74), (46, 87), (36, 84)])
    c.poly('collar', [(60, 71), (54, 74), (49, 87), (59, 84)])
    c.poly('lapel', [(33, 75), (38, 76), (45, 96), (36, 96), (26, 86)])
    c.poly('lapel', [(62, 75), (57, 76), (50, 96), (59, 96), (69, 86)])
    # Short dark hair going gray, swept to one side
    k = 0.9
    c.squeeze(k); c.ellipse('hair_top', (26, 9, 69, 47)); c.squeeze(1)
    h.ears('ear_light')
    h.head_shape()
    h.contours(); c.squeeze(k)
    c.poly('hair_top', [(27, 45), (27, 27), (31, 17), (40, 10), (51, 8), (61, 11), (67, 19), (69, 30), (68, 45),
                        (66, 45), (65, 33), (62, 27), (56, 24), (49, 22), (42, 22), (37, 24), (32, 29), (30, 45)])
    # going gray: streaks combed through the front and top, grayer at the temples
    gray, gray_hi = tone('ash', 3), tone('ash', 4)
    streaks = []
    for x0, y0, n in ((35, 22, 9), (38, 18, 12), (42, 15, 13), (46, 13, 12), (51, 12, 10), (56, 13, 7),
                      (40, 21, 10), (45, 19, 11), (50, 17, 9), (55, 17, 7), (60, 17, 4)):
        streaks += [(x0 + i, y0 - (i // 3)) for i in range(n) if (x0 + i + y0) % 3]
    streaks = mir(streaks)                 # combed the other way: the part is on his left
    c.px(gray, streaks)
    c.line('hair_part', [(61, 13), (60, 21)])
    c.px(gray_hi, [p for i, p in enumerate(streaks) if i % 4 == 0])
    c.px(gray, [(29, 31), (29, 32), (29, 34), (30, 36), (30, 37), (29, 39), (30, 41), (30, 43),
                (66, 31), (66, 32), (66, 34), (65, 36), (65, 37), (66, 39), (65, 41), (65, 43)])
    c.squeeze(1)
    h.age_lines(forehead=False, eyes=True, cheeks=True)
    h.nose(w=4)
    c.px(h.shade, [(h.cx + 1, y) for y in range(h.eye_y, h.eye_y + 3)])                # bridge, from eye level
    c.px(tone(sk, 4), [(h.cx - 2, y) for y in range(h.eye_y + 1, h.eye_y + 4)])         # a light edge on the other side
    h.brows(dict(raise_=1.2, arch=1.3))
    h.eyes(open=0.92, lower=0.45)
    # Short stubble along the jaw and around the mouth (drawn before the mouth)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE]
    f = h.face_mask
    side = np.abs(xx - 47.5)
    stub = f & (yy >= 51 + np.clip(11 - side, 0, 11) * 0.45) & (yy <= CHIN)
    stub &= ~(((xx - 47.5) / 9.0) ** 2 + ((yy - 58.5) / 3.6) ** 2 <= 1)
    c.mask(mix(tone(sk, 2), '#6d727d', 0.32), h.symmetric(stub))
    speck = stub & ((xx * 7 + yy * 13) % 11 == 0)
    c.mask(mix(tone(sk, 1), '#4b505a', 0.5), h.symmetric(speck))
    must = [(40, 55), (41, 54), (42, 54), (43, 53), (44, 53), (45, 53), (46, 54)]
    c.px(mix(tone(sk, 2), '#6d727d', 0.32), must + mir(must))
    h.mouth(cl=-3.0, open=2, width=1.27, teeth=True)
    return c.render()


def _author_two():
    c = Canvas(SIZE, SIZE)
    sk = 'skin_light'
    c.style('blazer', sh=3, hi=1); c.style('blapel', sh=1, ol=True, hi=1)
    c.style('barm_l', sh=3, ol=True, hi=1); c.style('barm_r', sh=3, ol=True, hi=1); c.style('top_blk', flatten=True)
    c.style('hair_back', hi=2, sh=4); c.style('bangs', hi=2, sh=2); c.style(sk, hi=1, sh=3, cast=2)
    c.style('fist_l', hi=1, sh=2, ol=True); c.style('fist_r', hi=1, sh=2, ol=True)
    h = Head(c, sk, top=TOP, chin=CHIN - 1, hw=16, jaw='taper', ew=7, gap=6, mouth_w=6, hairline=27,
             brow='brow_br', iris='#4f7696', lash=True)
    k = 0.9
    # Long straight hair behind, past the shoulders
    c.squeeze(k)
    c.ellipse('hair_back', (23, 9, 72, 70))
    c.poly('hair_back', [(22, 40), (73, 40), (76, 96), (19, 96)])
    c.squeeze(1)
    h.neck('neck_light', w=8)
    shoulders(c, 'blazer', 48, 76, 8, 31)
    raised_arms(c, 'barm_l', 'barm_r', sk, x_in=17, x_out=5, top=26, bottom=98, base=6)
    c.poly('top_blk', [(40, 78), (55, 78), (52, 96), (43, 96)])
    c.poly('neck_light', [(40, 77), (55, 77), (48, 87)])
    c.poly('blapel', [(38, 76), (41, 78), (46, 96), (39, 96), (31, 88)])
    c.poly('blapel', [(57, 76), (54, 78), (49, 96), (56, 96), (64, 88)])
    # front locks falling over the blazer on each side
    c.squeeze(k)
    c.poly('bangs', [(24, 50), (30, 48), (33, 70), (34, 96), (22, 96)])
    c.poly('bangs', mir([(24, 50), (30, 48), (33, 70), (34, 96), (22, 96)]))
    c.squeeze(1)
    h.ears('ear_light')
    h.head_shape()
    h.contours(); c.squeeze(k)
    # Hair framing the face; bangs split at a part on her right (viewer's left): a short sweep to
    # that side, and a longer one across the forehead to the other
    c.poly('bangs', [(27, 54), (26, 30), (31, 18), (40, 12), (48, 11), (56, 12), (64, 18), (69, 30), (68, 54),
                     (65, 54), (64.5, 41), (63, 36), (60, 34), (55, 32), (50, 29), (46, 25), (43, 21),
                     (40, 25), (36, 29), (33, 32), (31, 37), (30, 54)])
    c.line('hair_part', [(43, 12), (43, 20)])
    lite, mid, dk = tone('hair_brn', 4), tone('hair_brn', 2), tone('hair_brn', 1)
    # strands following each sweep
    c.px(dk, [(45, 22), (46, 23), (47, 24), (48, 25), (50, 26), (51, 27), (53, 28), (54, 29), (56, 30), (57, 30),
              (59, 31), (61, 32), (41, 22), (40, 23), (39, 24), (37, 26), (36, 27), (34, 29)])
    c.px(lite, [(46, 19), (47, 20), (48, 21), (50, 22), (51, 23), (53, 24), (54, 25), (56, 26), (58, 27), (60, 28),
                (62, 30), (40, 19), (39, 20), (38, 21), (36, 23), (35, 24), (33, 26),
                (47, 15), (48, 15), (49, 15), (50, 16), (51, 16), (37, 16), (38, 15), (39, 15),
                (25, 60), (25, 61), (25, 62), (71, 60), (71, 61), (27, 78), (27, 79), (69, 78), (69, 79)])
    c.px(mid, [(28, 68), (28, 69), (28, 70), (68, 68), (68, 69), (68, 70), (30, 86), (30, 87), (66, 86), (66, 87)])
    c.squeeze(1)
    h.nose(w=3)
    h.brows(dict(raise_=1.4, arch=1.2))
    h.eyes(open=0.92, lower=0.5)
    h.mouth(cl=-2.8, open=2, width=1.22, teeth=True)
    h.blush()
    return c.render()


W, H, NAVY = 216, 132, '#1B2A41'


def thanks_photo():
    """Both figures in a white-bordered print, taped to the navy board."""
    bg = Canvas(W, H)
    bg.rect(NAVY, (0, 0, W - 1, H - 1))
    bg.px('#2c4266', [(x, y) for y in range(3, H, 6) for x in range(3 + (y % 12) // 2, W, 6)])
    bg.rect('#070c16', (10, 8, W - 7, H - 2))                       # the print's shadow
    bg.rect('#ffffff', (6, 4, W - 11, H - 6)); bg.rect('#e6eaf0', (6, H - 8, W - 11, H - 6))
    bg.rect('#a7cfc8', (12, 10, W - 17, 104)); bg.rect('#8dbab3', (12, 92, W - 17, 104))
    bg.rect('#d9ece8', (96, 16, 116, 40))                           # a window between them
    bg.line('#a7cfc8', [(106, 16), (106, 40)]); bg.line('#a7cfc8', [(96, 28), (116, 28)])
    fig = compose(place(_author_two(), W, H, 11, 9), place(_author_one(), W, H, 105, 9))
    fig[:, :12] = None; fig[:, W - 16:] = None; fig[:10, :] = None; fig[105:, :] = None
    txt = Canvas(W, H)
    words = 'THANK YOU!'
    txt.px(NAVY, text_px(words, (W - 4 - text_width(words, scale=3, bold=True)) // 2, 109, scale=3, bold=True))
    tape = Canvas(W, H)
    tape.poly('#e8dcb2', [(90, 0), (122, 0), (124, 9), (88, 9)])
    tape.px('#d8c999', [(92, 9), (100, 8), (109, 9), (118, 8)])
    return compose(bg.render(outline=False), fig, txt.render(outline=False), tape.render(outline=False))
