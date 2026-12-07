"""Character portraits, 96x96, three moods each, and Sarah's photo, 64x64.

Every face is built by the one shared kit in face_kit.py (same proportions,
same eye, brow and mouth construction), so the cast reads as one set;
identity comes from face width, jaw, skin, hair, age, build and props.

Each mood changes only the brows, upper lids and mouth (plus a blush or a
gaze shift), all inside FACE_BOX, so a character's identity stays the same
across moods. Brian's phone (and the hand under it) also moves, inside
PHONE_BOX.
"""
import numpy as np

from face_kit import Head, fingers, hair_px, shoulders, tone
from pixgen import Canvas, compose, ring, text_px, text_width

SIZE = 96
# Regions a mood may change in a 96x96 portrait (x0, y0, x1, y1, inclusive):
# brows (y 27-34), eyes (y 35-44), blush and mouth (y 45-62).
FACE_BOX = (30, 26, 65, 62)
PHONE_BOX = (0, 58, 52, 95)

# One head geometry for the whole cast (crown y 14, chin y 66, eyes on y 40)
TOP, CHIN = 14, 66
# Hair, glasses and streaks were laid out for a wider head; they are fitted to
# each narrower face by scaling their x about the center line.
K_LINDA, K_BRIAN, K_ROBERT, K_JESSICA, K_SARAH = 0.86, 0.85, 0.8, 0.85, 0.88


def mirror_pts(pts, cx=48):
    return pts + [(2 * cx - 1 - x, y) for x, y in pts]


# ---------------------------------------------------------------------------
# Dr. Linda Jackson, Title V Director
# ---------------------------------------------------------------------------
LINDA = {
    'neutral':   dict(brows=dict(arch=1.4), eyes=dict(open=1.0), mouth=dict(cl=-0.6)),
    'skeptical': dict(brows=(dict(raise_=3.4, arch=2.2), dict(raise_=-0.5, inner=1.4, arch=0.6)),
                      eyes=dict(open=0.8, gaze=(0.6, 0)), mouth=dict(cl=0.8, cr=-1.2, width=0.8)),
    'approving': dict(brows=dict(raise_=1.8, arch=1.8), eyes=dict(open=0.88, lower=0.45),
                      mouth=dict(cl=-3.0, width=1.15)),
}


def _linda(mood):
    c = Canvas(SIZE, SIZE)
    sk = 'skin_deep'
    c.style('navy', sh=4); c.style('lapel', sh=1, ol=True)
    c.style('hair_blk', hi=2, sh=3); c.style('bun', hi=2, sh=3); c.style('fringe_blk', hi=2, sh=2)
    c.style(sk, hi=1, sh=3, cast=2)
    h = Head(c, sk, top=TOP, chin=CHIN, hw=16, jaw='soft', ew=6, gap=6, mouth_w=6, hairline=24,
             brow='brow_dk', lash=True)
    # Navy blazer over a cream blouse
    h.neck('neck_deep', w=10)
    shoulders(c, 'navy', 48, 75, 10, 40)
    c.poly('cream', [(38, 77), (57, 77), (53, 96), (42, 96)])
    c.poly('neck_deep', [(39, 76), (56, 76), (48, 89)])
    c.poly('lapel', [(36, 75), (41, 77), (47, 96), (38, 96), (25, 87)])
    c.poly('lapel', [(59, 75), (54, 77), (48, 96), (57, 96), (70, 87)])
    c.rect('amber', (29, 87, 31, 89)); c.px('#fff1b0', [(29, 87)])          # lapel pin
    # Hair pulled back into a bun
    c.squeeze(K_LINDA)                 # hair drawn for a wider head, fitted
    c.ellipse('bun', (37, 0, 58, 18))
    c.ellipse('hair_blk', (26, 9, 69, 56))
    c.squeeze(1)
    h.ears('ear_deep')
    h.head_shape()
    h.contours(); c.squeeze(K_LINDA)
    c.poly('fringe_blk', [(28, 46), (27, 31), (31, 20), (39, 14), (48, 12.5), (56, 14), (64, 20), (68, 31),
                          (67, 46), (65, 46), (64, 34), (59, 27), (52, 24), (48, 23.5), (43, 24), (36, 27),
                          (31, 34), (30, 46)])
    # Silver streaks swept back toward the bun, hair sheen
    streak = [(32, 29), (33, 27), (34, 25), (35, 24), (36, 23), (37, 22), (38, 21), (39, 20),
              (30, 36), (30, 34), (31, 32), (44, 4), (45, 3), (46, 3), (49, 6), (50, 7), (52, 9)]
    c.px('#bcc0c8', streak + [(95 - x, y) for x, y in streak[:8]])
    c.px('#e0e3e8', [(35, 24), (36, 23), (60, 24), (46, 3)])
    hair_px(c, 'hair_blk', [(44, 17), (45, 16), (46, 16), (47, 16), (48, 16), (40, 18), (41, 18),
                            (41, 6), (42, 5), (29, 38), (29, 39)])
    # Glasses pushed up onto the hair
    for x0 in (34, 50):
        c.rect('lens', (x0 + 1, 17, x0 + 10, 20))
        c.line('lens2', [(x0 + 1, 20), (x0 + 10, 20)])
        c.line('frame', [(x0, 16), (x0 + 11, 16)]); c.line('frame', [(x0, 21), (x0 + 11, 21)])
        c.line('frame', [(x0, 16), (x0, 21)]); c.line('frame', [(x0 + 11, 16), (x0 + 11, 21)])
        c.px('glint', [(x0 + 2, 17), (x0 + 3, 17), (x0 + 2, 18)])
    c.line('frame', [(46, 17), (49, 17)])
    c.px('pearl', [(26, 53), (26, 54), (69, 53), (69, 54)]); c.px('glint', [(26, 53), (69, 53)])
    # Face
    c.squeeze(1)
    h.nose()
    m = LINDA[mood]
    b = m['brows']
    h.brows(*(b if isinstance(b, tuple) else (b,)))
    h.eyes(**m['eyes']); h.mouth(**m['mouth'])
    # Tablet with a bar chart, held at the chest
    c.style('device', sh=1)
    c.ellipse('hand_deep', (51, 80, 60, 95))
    c.rect('device', (57, 70, 95, 100))
    c.rect('screen', (60, 73, 93, 98))
    c.line('screen2', [(60, 73), (93, 73)])
    c.line('axis', [(64, 92), (91, 92)]); c.line('axis', [(64, 77), (64, 92)])
    for x, hh, col in ((67, 8, 'bar_t'), (73, 12, 'bar_t'), (79, 5, 'bar_a'), (85, 10, 'bar_t')):
        c.rect(col, (x, 91 - hh, x + 3, 91))
        c.px('glow', [(x, 91 - hh), (x + 1, 91 - hh)])
    c.ellipse('skin_deep_f1', (56, 81, 65, 86))       # thumb over the bezel
    return c.render()


def linda_neutral(): return _linda('neutral')
def linda_skeptical(): return _linda('skeptical')
def linda_approving(): return _linda('approving')


# ---------------------------------------------------------------------------
# Brian Walker, Communications
# ---------------------------------------------------------------------------
BRIAN = {
    'eager':     dict(brows=dict(raise_=2.6, arch=1.6), eyes=dict(open=1.12), mouth=dict(cl=-2.8, open=2, width=1.15,
                                                                                         teeth=True),
                      phone=(0, False)),
    'impatient': dict(brows=dict(raise_=-0.6, inner=1.6, arch=0.6), eyes=dict(open=0.72),
                      mouth=dict(cl=0.9, width=0.85), phone=(-2, True)),
    'gracious':  dict(brows=dict(arch=0.7, tail=0.6), eyes=dict(open=0.66, lower=0.45),
                      mouth=dict(cl=-2.6, width=1.05), phone=(4, False)),
}


def _brian(mood):
    c = Canvas(SIZE, SIZE)
    sk = 'skin_light'
    c.style('white', sh=4); c.style('hair_brn', hi=2, sh=2); c.style('fringe_brn', hi=2, sh=2)
    c.style('collar', ol=True); c.style('pocket', ol=True, sh=1); c.style('tie_knot', ol=True)
    c.style(sk, hi=1, sh=3, cast=2)
    h = Head(c, sk, top=TOP, chin=CHIN, hw=17, jaw='square', ew=6, gap=6, mouth_w=6, hairline=25,
             brow='brow_br')
    # White shirt, broad shoulders, open collar and a loosened teal tie
    h.neck('neck_light', w=11)
    shoulders(c, 'white', 48, 72, 11, 46)
    c.poly('neck_light', [(37, 73), (58, 73), (48, 88)])
    c.poly('collar', [(34, 70), (40, 73), (46, 88), (35, 85)])
    c.poly('collar', [(61, 70), (55, 73), (49, 88), (60, 85)])
    c.poly('teal', [(46, 93), (53, 93), (55, 96), (44, 96)])
    c.poly('tie_knot', [(43, 86), (51, 84), (54, 91), (45, 93)])
    c.px('tie_dk', [(50, 94), (50, 95)])
    # Shirt pocket with sticky notes
    c.rect('pocket', (64, 86, 80, 96))
    c.rect('note', (64, 78, 72, 86)); c.rect('amber', (72, 80, 80, 88))
    c.px('note_ink', [(66, 81), (67, 81), (68, 81), (69, 81), (66, 83), (67, 83), (74, 83), (75, 83),
                      (76, 83), (77, 83)])
    # Short brown hair, side-swept from a part on his right
    c.squeeze(K_BRIAN)
    c.ellipse('hair_brn', (27, 8, 68, 48))
    c.squeeze(1)
    h.ears('ear_light')
    h.head_shape()
    h.contours(); c.squeeze(K_BRIAN)
    c.poly('fringe_brn', [(28, 46), (28, 25), (33, 15), (42, 9), (52, 8), (61, 11), (67, 19), (69, 30),
                          (68, 46), (66, 46), (65, 34), (62, 29), (56, 27), (49, 25), (43, 23), (39, 22),
                          (36, 25), (32, 31), (30, 46)])
    c.line('hair_part', [(37, 11), (39, 19)])
    hair_px(c, 'hair_brn', [(42, 12), (43, 12), (44, 12), (45, 12), (46, 13), (47, 13), (48, 14), (49, 14),
                            (31, 21), (31, 22), (32, 20), (57, 13), (58, 14), (59, 15)])
    c.px(tone('hair_brn', 1), [(45, 18), (46, 18), (47, 19), (48, 19), (49, 20), (50, 20), (55, 18), (56, 19),
                               (57, 20), (58, 21), (60, 21), (61, 22), (63, 24)])
    c.squeeze(1)
    h.nose()
    m = BRIAN[mood]
    h.brows(m['brows']); h.eyes(**m['eyes']); h.mouth(**m['mouth'])
    dy, tilt = m['phone']
    _phone(c, 1, 64 + dy, tilt)
    return c.render()


def _phone(c, x0, y0, tilt):
    """A phone held up with its screen showing DRAFT. tilt turns it a little."""
    w, hh = 44, 22
    t = 3 if tilt else 0
    c.style('device', sh=1, hi=1)
    c.poly('device', [(x0, y0), (x0 + w, y0 + t), (x0 + w, y0 + hh + t), (x0, y0 + hh)])
    c.poly('screen', [(x0 + 3, y0 + 3), (x0 + w - 3, y0 + 3 + t), (x0 + w - 3, y0 + hh - 3 + t),
                      (x0 + 3, y0 + hh - 3)])
    tw = text_width('DRAFT', scale=2)
    tx = x0 + (w - tw) // 2 + 1
    c.px('ink_red', text_px('DRAFT', tx, y0 + 6, (lambda i: (3 * i + 2) // 5) if tilt else (lambda i: 0), scale=2))
    c.px('glint', [(x0 + 4, y0 + 4), (x0 + 5, y0 + 4), (x0 + 4, y0 + 5)])
    # Hand holding the phone's lower right corner, fingers over the bezel
    c.ellipse('hand_light', (x0 + 27, y0 + hh + t - 1, x0 + 41, y0 + hh + 10 + t))
    fingers(c, 'skin_light', x0 + 28, y0 + hh - 3 + t, n=4, length=6, vertical=True, w=3)


def brian_eager(): return _brian('eager')
def brian_impatient(): return _brian('impatient')
def brian_gracious(): return _brian('gracious')


# ---------------------------------------------------------------------------
# Robert Nguyen, Data Integration Lead (near retirement)
# ---------------------------------------------------------------------------
ROBERT = {
    'neutral': dict(brows=dict(arch=0.8), eyes=dict(open=0.88), mouth=dict(cl=-0.3)),
    'wry':     dict(brows=(dict(arch=0.6, inner=0.5), dict(raise_=2.2, arch=1.6)),
                    eyes=dict(open=0.8, gaze=(-0.6, 0)), mouth=dict(cl=0.4, cr=-1.8)),
    'aha':     dict(brows=dict(raise_=2.4, arch=1.4), eyes=dict(open=1.15), mouth=dict(cl=-0.8, open=2, width=0.8)),
}


def _robert(mood):
    c = Canvas(SIZE, SIZE)
    sk = 'skin_warm'
    c.style('cardigan', sh=4); c.style('silver', hi=1, sh=2); c.style('fringe_ash', hi=2, sh=2)
    c.style('beard', hi=1, sh=2); c.style('mustache', hi=0, sh=1)
    c.style(sk, hi=1, sh=3, cast=2)
    h = Head(c, sk, top=TOP, chin=CHIN, hw=16, jaw='broad', ew=6, gap=6, mouth_w=6, hairline=24,
             brow='brow_gr', heavy_brow=True, mouth_dy=1)
    # Slate cardigan over a cream collared shirt; the broadest build
    h.neck('neck_warm', w=13)
    shoulders(c, 'cardigan', 48, 74, 13, 50)
    c.poly('cream', [(36, 75), (59, 75), (54, 96), (41, 96)])
    c.poly('collar2', [(34, 73), (42, 75), (46, 88), (37, 86)])
    c.poly('collar2', [(61, 73), (53, 75), (49, 88), (58, 86)])
    c.poly('cardigan2', [(31, 76), (38, 76), (45, 96), (34, 96)])
    c.poly('cardigan2', [(64, 76), (57, 76), (50, 96), (61, 96)])
    c.px('button', [(43, 89), (44, 90), (44, 95), (45, 95)])
    c.px('stitch', [(30, 80), (31, 83), (32, 86), (33, 89), (34, 92)])
    # Short gray hair, receding at the temples
    c.squeeze(K_ROBERT)
    c.ellipse('silver', (26, 11, 69, 46))
    c.squeeze(1)
    # Pencil tucked behind his right ear (viewer's right); the ear covers its middle
    c.style('pencil', hi=1, sh=1)
    c.poly('pencil', [(58, 34), (75, 26), (77, 29), (60, 37)])
    c.px('#f2e2c0', [(56, 36), (57, 37), (57, 36)]); c.px('#22242e', [(55, 37)])
    c.rect('#d98a8a', (75, 25, 78, 28))
    h.ears('ear_warm')
    h.head_shape()
    h.contours(); c.squeeze(K_ROBERT)
    c.poly('fringe_ash', [(27, 44), (26, 30), (30, 19), (38, 12), (48, 10), (57, 12), (65, 19), (69, 30),
                          (68, 44), (66, 44), (65, 35), (63, 28), (58, 24), (52, 25), (48, 23.5), (43, 25),
                          (37, 24), (32, 28), (30, 35), (29, 44)])
    c.px(tone('silver', 4), [(36, 15), (37, 14), (38, 14), (40, 13), (41, 13), (29, 26), (29, 27)])
    c.px(tone('silver', 1), [(44, 18), (45, 19), (50, 18), (51, 19), (56, 17), (57, 18), (37, 20), (38, 19),
                             (32, 30), (64, 30), (42, 21), (53, 21), (41, 15), (47, 14), (53, 15), (60, 20),
                             (34, 22), (61, 25), (29, 36), (66, 36), (30, 40), (65, 40)])
    c.px(tone('silver', 4), [(45, 12), (46, 12), (33, 18), (34, 17), (28, 31), (28, 32)])
    c.squeeze(1)
    h.age_lines()
    h.nose(w=4)
    m = ROBERT[mood]
    b = m['brows']
    h.brows(*(b if isinstance(b, tuple) else (b,)))
    h.eyes(**m['eyes'])
    c.px(h.crease, mirror_pts([(37, 44), (38, 45), (39, 45)]))       # under-eye lines
    h.mouth(**m['mouth'])
    # Beard and mustache drawn over the mouth (mood-independent shapes)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE]
    # the face's own jaw, grown a little outward and down so the beard is fuller
    f = h.face_mask
    jaw = f | np.roll(f, 1, 0) | np.roll(f, 2, 0) | np.roll(f, 3, 0) | np.roll(f, 1, 1) | np.roll(f, -1, 1)
    side = np.abs(xx - 47.5)
    beard = jaw & (yy >= 50 + np.clip(12 - side, 0, 12) * 0.5) & (yy <= 76)
    lips = ((xx - 47.5) / 8.5) ** 2 + ((yy - 59.5) / 3.2) ** 2 <= 1
    beard &= ~lips
    c.mask('beard', h.symmetric(beard))
    c.poly('mustache', [(38, 57), (42, 54), (47, 54.5), (48, 54.5), (53, 54), (57, 57), (55, 58), (48, 56.5),
                        (47, 56.5), (40, 58)])
    c.px(tone('ash', 4), [(36, 58), (37, 61), (57, 59), (40, 66), (44, 69), (54, 65)])
    c.px(tone('ash', 1), [(38, 64), (42, 67), (52, 68), (56, 62), (47, 69)])
    # The JOIN ME mug, held at the chest
    c.style('mug', sh=2, hi=1)
    c.rect('mug', (56, 66, 91, 97))
    c.mask('mug', ring(SIZE, SIZE, (86, 71, 98, 89), 3))
    c.ellipse('#4a2f1e', (57, 64, 90, 69)); c.line('#6e4a32', [(60, 66), (87, 66)])
    c.line('#f2ede0', [(58, 64), (88, 64)])
    jw = text_width('JOIN', scale=2)
    c.px('ink', text_px('JOIN', 57 + (35 - jw) // 2, 72, scale=2))
    mw = text_width('ME', scale=2)
    c.px('ink', text_px('ME', 57 + (35 - mw) // 2, 84, scale=2))
    fingers(c, sk, 89, 73, n=3, length=7, w=3)
    return c.render()


def robert_neutral(): return _robert('neutral')
def robert_wry(): return _robert('wry')
def robert_aha(): return _robert('aha')


# ---------------------------------------------------------------------------
# Jessica Ramirez, Hospital Association Data Coordinator
# ---------------------------------------------------------------------------
JESSICA = {
    'neutral':   dict(brows=dict(arch=1.3), eyes=dict(open=1.0), mouth=dict(cl=-0.4)),
    'convinced': dict(brows=dict(raise_=-0.3, inner=0.8, arch=0.9), eyes=dict(open=0.92, lower=0.6),
                      mouth=dict(cl=-1.4, cr=-2.8, width=1.05)),
    'sheepish':  dict(brows=dict(raise_=1.0, inner=-3.2, arch=0.3, tail=0.6),
                      eyes=dict(open=0.7, gaze=(-1.4, 1.0)), mouth=dict(cl=-1.2, cr=-0.2, width=0.7, pressed=True),
                      blush=True),
}


def _jessica(mood):
    c = Canvas(SIZE, SIZE)
    sk = 'skin_tan'
    c.style('teal', sh=4); c.style('hair_dbr', hi=2, sh=4); c.style('fringe_dbr', hi=2, sh=2)
    c.style(sk, hi=1, sh=3, cast=2)
    h = Head(c, sk, top=TOP, chin=CHIN, hw=15, jaw='narrow', ew=6, gap=6, mouth_w=5, hairline=27,
             brow='brow_dbr', lash=True)
    # Shoulder-length wavy hair behind; slim build in a teal shirt
    c.squeeze(K_JESSICA)
    c.ellipse('hair_dbr', (21, 10, 74, 75))
    c.poly('hair_dbr', [(21, 45), (74, 45), (78, 81), (72, 78), (68, 84), (60, 80), (35, 80), (27, 84),
                        (23, 78), (17, 81)])
    c.squeeze(1)
    h.neck('neck_tan', w=9)
    shoulders(c, 'teal', 48, 76, 9, 36)
    c.poly('neck_tan', [(39, 77), (56, 77), (48, 90)])
    c.poly('sleeve', [(36, 76), (41, 78), (46, 90), (38, 89)])
    c.poly('sleeve', [(59, 76), (54, 78), (49, 90), (57, 89)])
    # Lanyard and ID card
    c.line('lanyard', [(38, 77), (46, 91)], 2); c.line('lanyard', [(57, 77), (49, 91)], 2)
    c.rect('card', (41, 90, 54, 97))
    c.rect('#2A9D8F', (43, 92, 46, 95)); c.line('rule', [(48, 93), (52, 93)])
    h.ears('ear_tan')
    h.head_shape()
    h.contours(); c.squeeze(K_JESSICA)
    # Side-swept fringe from a part on her right
    c.poly('fringe_dbr', [(29, 47), (28, 29), (33, 18), (41, 12), (51, 12), (60, 16), (66, 23), (69, 33),
                          (68, 48), (65, 39), (61, 31), (55, 27), (47, 26), (42, 28), (37, 32), (32, 40)])
    c.line('hair_part', [(41, 12), (42, 17)])
    hair_px(c, 'hair_dbr', [(46, 15), (47, 15), (48, 15), (49, 15), (50, 16), (51, 16), (32, 24), (31, 26),
                            (31, 27), (23, 45), (23, 46), (23, 47), (22, 60), (22, 61), (72, 45), (72, 46), (74, 60)])
    c.px(tone('hair_dbr', 1), [(54, 20), (55, 21), (56, 22), (57, 23), (27, 66), (28, 67), (69, 66), (70, 65),
                               (25, 36), (24, 39), (24, 40), (25, 52), (25, 53), (26, 55), (71, 37), (72, 40),
                               (72, 41), (71, 54), (71, 55), (70, 57), (74, 70), (75, 72), (21, 70), (20, 72)])
    c.squeeze(1)
    c.px('amber', mirror_pts([(h.cx - h.hw - 2, h.nose_y), (h.cx - h.hw - 2, h.nose_y + 1)]))   # small earrings
    h.nose(w=3)
    m = JESSICA[mood]
    h.brows(m['brows']); h.eyes(**m['eyes']); h.mouth(**m['mouth'])
    if m.get('blush'): h.blush()
    # A clipboard with tabbed pages, held up; rolled sleeve on the forearm
    c.style('wood', hi=1, sh=2)
    c.rect('wood', (4, 61, 36, 99))
    c.style('paper', hi=1, sh=1)
    c.rect('paper', (7, 67, 33, 99))
    for y in range(72, 95, 4):
        c.line('#9db0c4', [(15, y), (30 - (y % 8 == 0) * 6, y)])
    c.rect('#2A9D8F', (10, 71, 12, 73)); c.rect('#E9A23B', (10, 79, 12, 81)); c.rect('#2A9D8F', (10, 87, 12, 89))
    for y, col in ((70, 'amber2'), (79, 'teal2')):
        c.style(col, hi=1, sh=1); c.rect(col, (34, y, 39, y + 5))
    c.style('steel', hi=1, sh=1)
    c.rect('steel', (13, 58, 27, 66)); c.rect('#3a4352', (17, 60, 23, 61))
    # Forearm rising from the bottom edge to the hand at the board's right edge
    c.poly('arm_tan', [(19, 96), (25, 84), (36, 81), (42, 96)])
    c.style('cuff', sh=1)
    c.poly('cuff', [(18, 96), (21, 88), (42, 88), (43, 96)])
    c.line('#11564f', [(21, 92), (42, 92)]); c.line('#5cc2b4', [(22, 88), (41, 88)])
    c.ellipse('hand_tan', (31, 74, 41, 86))
    c.ellipse('skin_tan_f2', (27, 77, 33, 81))      # thumb over the page
    return c.render()


def jessica_neutral(): return _jessica('neutral')
def jessica_convinced(): return _jessica('convinced')
def jessica_sheepish(): return _jessica('sheepish')


# ---------------------------------------------------------------------------
# Sarah Lee, former analyst: a photo print pinned to the case board (64x64)
# ---------------------------------------------------------------------------
def sarah_photo():
    W = 64
    frame = Canvas(W, W)
    frame.style('white', sh=1)
    frame.rect('white', (0, 0, 63, 63))
    frame.rect('photo_bg', (4, 4, 59, 50))
    frame.rect('photo_bg2', (4, 41, 59, 50))
    frame.rect('photo_win', (40, 8, 54, 25)); frame.line('photo_bg', [(47, 8), (47, 25)])
    frame.line('photo_bg', [(40, 16), (54, 16)])
    frame.rect('#7fa9a2', (8, 10, 13, 40))       # a shelf edge in the background
    base = frame.render()
    f = Canvas(W, W)
    sk = 'skin_gold'
    f.style('hair_blk', hi=2, sh=2); f.style('fringe_blk', hi=1, sh=1)
    f.style(sk, hi=1, sh=2, cast=2)
    h = Head(f, sk, cx=32, top=7, chin=39, hw=10, jaw='small', ew=4, gap=4, hairline=15, brow='#3a2a22', lash=True,
             mouth_w=4)
    f.squeeze(K_SARAH, 31.5)
    f.ellipse('hair_blk', (16, 3, 47, 38)); f.rect('hair_blk', (16, 20, 47, 52))
    f.squeeze(1)
    h.neck('neck_gold', w=7, bottom=56)
    shoulders(f, 'cardigan_cream', 32, 45, 7, 26)
    f.style('amber', sh=2)
    f.poly('amber', [(4, 58), (24, 45), (28, 54), (26, 64), (4, 64)])
    f.poly('amber', [(59, 58), (39, 45), (35, 54), (37, 64), (59, 64)])
    f.poly('neck_gold', [(25, 46), (38, 46), (32, 52)])
    h.ears('ear_gold')
    h.head_shape()
    h.contours(); f.squeeze(K_SARAH, 31.5)
    f.poly('fringe_blk', [(20, 27), (19, 14), (24, 7), (32, 5), (40, 7), (44, 14), (43, 27), (41, 19),
                          (37, 15), (31, 15), (25, 16), (22, 20)])
    f.px(tone('hair_blk', 4), [(26, 8), (27, 8), (28, 7), (29, 7), (21, 16), (21, 17)])
    f.squeeze(1)
    h.nose(w=2)
    h.brows(dict(raise_=0.5, arch=0.8, tail=0.5))
    h.eyes(open=1.0, lower=0.8)
    h.mouth(cl=-1.6)
    fig = f.render()
    fig[:, :4] = None; fig[:, 60:] = None; fig[:4, :] = None; fig[51:, :] = None
    out = compose(base, fig)
    tape = Canvas(W, W)
    tape.poly('#e8dcb2', [(24, 0), (40, 0), (41, 5), (23, 5)])
    tape.px('#d8c999', [(25, 5), (29, 4), (34, 5), (38, 4)])
    return compose(out, tape.render(outline=False))


