"""Level banners (256x64) and the Level 2 map of Atlantis (256x160), plus the
flat-painting helpers the title scene (art_title.py) shares.

Backgrounds are painted flat (walls, sky, floor) straight into the image;
props are drawn as shaded, outlined shapes on their own canvas and stacked on
top, so every prop gets a clean outline against the room. Light comes from
the top left everywhere, as in the portraits. No text in any scene.
"""
import numpy as np

from pixgen import Canvas, bayer, compose, ring, shift

BW, BH = 256, 64     # banner size


# ---------------------------------------------------------------------------
# Flat painting helpers (work on a rendered image: a 2-D array of '#rrggbb')
# ---------------------------------------------------------------------------
def blank(w, h, color):
    return np.full((h, w), color, object)


def fill(img, box, color, where=None):
    x0, y0, x1, y1 = box
    sub = img[y0:y1 + 1, x0:x1 + 1]
    if where is None:
        sub[...] = color
    else:
        sub[where[y0:y1 + 1, x0:x1 + 1]] = color


def dots(img, pts, color):
    h, w = img.shape
    for x, y in pts:
        if 0 <= x < w and 0 <= y < h: img[y, x] = color


def bands(img, box, stops, dither=2):
    """Horizontal color bands inside box; stops = [(y, color), ...] top down.
    Each change of band gets a short ordered-dither seam."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0 + 1, y1 - y0 + 1
    for y in range(y0, y1 + 1):
        col = stops[0][1]
        for sy, c in stops:
            if y >= sy: col = c
        img[y, x0:x1 + 1] = col
    for (sa, ca), (sb, cb) in zip(stops, stops[1:]):
        for k in range(1, dither + 1):
            y = sb - k
            if y0 <= y <= y1:
                m = bayer(4, w, 0.5 if k == 1 else 0.25)[y % 4]
                row = img[y, x0:x1 + 1]
                row[m] = cb


def obj():
    return Canvas(BW, BH)


def over(img, *layers):
    return compose(img, *layers)


def glow(img, mask, color, level=0.5):
    """Lay a light tint over img with an ordered dither."""
    h, w = img.shape
    m = mask & bayer(h, w, level)
    img[m] = color


# ---------------------------------------------------------------------------
# Shared props
# ---------------------------------------------------------------------------
def plant(c, x, y, mat='leaf', pot='amber2'):
    """A potted plant whose pot's top-left corner is (x, y)."""
    c.style(pot, sh=2)
    c.poly(pot, [(x, y), (x + 11, y), (x + 9, y + 10), (x + 2, y + 10)])
    for i, (dx, dy, rw, rh) in enumerate(((-4, -10, 9, 7), (4, -14, 9, 8), (0, -20, 8, 9), (6, -8, 8, 6), (-2, -4, 7, 5))):
        m = mat if i % 2 == 0 else mat + '2'
        c.style(m, hi=1, sh=2)
        c.ellipse(m, (x + dx, y + dy, x + dx + rw, y + dy + rh))


def record_card(c, mat, box, field='field_t', flag=False):
    x0, y0, x1, y1 = box
    c.style(mat, sh=1, ol=True)
    c.rect(mat, box)
    c.rect(field, (x0 + 2, y0 + 2, x0 + 4, y0 + 3))
    for i, y in enumerate(range(y0 + 2, y1 - 1, 2)):
        c.line('rule', [(x0 + 6, y), (x1 - 2 - (i % 2) * 3, y)])
    if flag:
        c.rect('flag', (x1 - 2, y0 - 2, x1, y0 + 1))


def chain(c, x0, y, n, mats=('link_t', 'link_s'), size=(9, 6)):
    """n chain links in a row from x0, alternating face-on rings and edge-on bars."""
    w, h = size
    x = x0
    for i in range(n):
        if i % 2 == 0:
            c.style(mats[0], hi=1, sh=1)
            c.mask(mats[0], ring(c.w, c.h, (x, y - h // 2, x + w, y + h // 2), 2))
            x += w - 2
        else:
            c.style(mats[1], hi=1, sh=1)
            c.rect(mats[1], (x, y - 1, x + w - 2, y + 1))
            x += w - 4
    return x


# ---------------------------------------------------------------------------
# L1: Recreate the Number -- Bureau of Family Health office
# ---------------------------------------------------------------------------
def banner_l1():
    img = blank(BW, BH, '#3b4f6c')
    fill(img, (0, 0, 255, 2), '#2e405a')
    fill(img, (0, 50, 255, 63), '#24324a')                 # floor
    dots(img, [(x, 50) for x in range(256)], '#1a2538')
    fill(img, (0, 53, 255, 53), '#2b3b56'); fill(img, (0, 58, 255, 58), '#2b3b56')
    # Window with a sea view
    wx0, wy0, wx1, wy1 = 14, 6, 104, 44
    bands(img, (wx0, wy0, wx1, 27), [(wy0, '#7fc4dc'), (12, '#9fd4e4'), (19, '#c2e6ea'), (24, '#dff3ec')])
    bands(img, (wx0, 28, wx1, wy1), [(28, '#4fb3a8'), (31, '#2A9D8F'), (36, '#1f776d'), (41, '#1a6860')])
    # Clouds
    for cx, cy, r in ((30, 12, 6), (40, 13, 4), (78, 10, 5), (86, 11, 3)):
        yy, xx = np.mgrid[0:BH, 0:BW]
        m = ((xx - cx) ** 2 / (r * 1.8) ** 2 + (yy - cy) ** 2 / (r * 0.6) ** 2 <= 1)
        img[m & (yy <= cy + 1)] = '#f4fbfb'
        img[m & (yy > cy + 1)] = '#d4ecef'
    # A small island with two hills and a palm
    yy, xx = np.mgrid[0:BH, 0:BW]
    hill = (((xx - 62) / 15) ** 2 + ((yy - 29) / 7) ** 2 <= 1) | (((xx - 74) / 9) ** 2 + ((yy - 29) / 5) ** 2 <= 1)
    hill &= (yy <= 28)
    img[hill] = '#2f8058'
    img[hill & ((xx - 62) + (yy - 29) * 2 < -10)] = '#5aa874'
    img[hill & (xx > 70) & (yy > 25)] = '#226446'
    fill(img, (46, 28, 84, 28), '#f2e3b8')                  # beach
    dots(img, [(57, 21), (57, 20), (58, 19), (58, 18), (58, 17)], '#6b3f22')
    dots(img, [(55, 17), (56, 16), (57, 16), (59, 16), (60, 16), (61, 17), (56, 18), (60, 18), (58, 16)], '#226446')
    # Sun glints on the water
    dots(img, [(30, 31), (31, 31), (44, 34), (45, 34), (90, 32), (91, 32), (70, 38), (24, 39), (98, 37)], '#bff0e6')
    win = obj()
    win.style('cream', hi=1, sh=1)
    win.mask('cream', _frame_mask(BW, BH, (wx0 - 2, wy0 - 2, wx1 + 2, wy1 + 2), 2))
    win.rect('cream2', (wx0 - 4, wy1 + 2, wx1 + 4, wy1 + 4))   # sill
    win.rect('cream', (58, wy0, 59, wy1)); win.rect('cream', (wx0, 26, wx1, 27))
    # Light falling from the window onto the wall and floor
    spill = np.zeros((BH, BW), bool)
    for y in range(50, 64):
        x0 = 20 + (y - 50) * 2
        spill[y, x0:x0 + 70] = True
    glow(img, spill, '#2f4060', 0.5)
    # Wall clock and a framed chart
    deco = obj()
    deco.style('white', hi=1, sh=2)
    deco.ellipse('white', (118, 6, 131, 19))
    deco.px('ink', [(124, 9), (124, 10), (124, 11), (124, 12), (125, 12), (126, 12), (127, 12)])
    deco.style('wood', sh=1)
    deco.rect('wood', (212, 8, 240, 30)); deco.rect('paper', (215, 11, 237, 27))
    for i, h in enumerate((5, 8, 6, 11, 13)):
        deco.rect('bar_t' if i != 2 else 'bar_a', (218 + 4 * i, 25 - h, 220 + 4 * i, 25))
    # Desk, monitor, keyboard, mug, papers, plant
    desk = obj()
    desk.style('wood', hi=1, sh=1); desk.style('wood2', sh=3)
    desk.rect('wood2', (112, 47, 248, 63))
    desk.rect('wood', (108, 43, 252, 47))
    desk.rect('#5a3820', (122, 51, 160, 56)); desk.rect('#b07b4b', (138, 53, 144, 54))
    desk.rect('#5a3820', (200, 51, 238, 56)); desk.rect('#b07b4b', (216, 53, 222, 54))
    mon = obj()
    mon.style('device', hi=1, sh=1)
    mon.rect('device2', (171, 36, 177, 43)); mon.rect('device2', (164, 41, 184, 43))
    mon.rect('device', (148, 9, 200, 37))
    mon.rect('#0f1a2b', (151, 12, 197, 34))
    for i, h in enumerate((6, 10, 8, 14, 17)):
        x = 156 + 8 * i
        mon.rect('#2A9D8F' if i != 2 else '#E9A23B', (x, 32 - h, x + 4, 32))
        mon.line('#5cc2b4' if i != 2 else '#f7cc7f', [(x, 32 - h), (x + 4, 32 - h)])
    mon.line('#3e5b87', [(153, 32), (195, 32)])
    mon.px('#bff0e6', [(152, 13), (153, 13), (152, 14)])
    mon.style('slate', sh=1)
    mon.rect('slate', (150, 39, 160, 42))      # keyboard edge peeking out
    mon.rect('slate', (186, 40, 206, 42))
    mon.style('paper', sh=1)
    mon.rect('paper', (118, 39, 138, 42)); mon.rect('paper2', (120, 37, 139, 40))
    mon.style('mug', sh=1)
    mon.rect('mug', (212, 33, 219, 42)); mon.mask('mug', ring(BW, BH, (217, 35, 223, 40), 2))
    plant(mon, 232, 32)
    plant(mon, 2, 42, pot='slate2')
    return over(img, win.render(), deco.render(), desk.render(), mon.render())


def _frame_mask(w, h, box, t):
    x0, y0, x1, y1 = box
    m = np.zeros((h, w), bool)
    m[y0:y1 + 1, x0:x1 + 1] = True
    m[y0 + t:y1 - t + 1, x0 + t:x1 - t + 1] = False
    return m


# ---------------------------------------------------------------------------
# L2: Who Didn't Match? -- records room
# ---------------------------------------------------------------------------
def banner_l2():
    img = blank(BW, BH, '#46546a')
    fill(img, (0, 0, 255, 4), '#36435a')
    fill(img, (0, 52, 255, 63), '#2a3446')
    fill(img, (0, 52, 255, 52), '#1d2534')
    for x in range(0, 256, 16):
        fill(img, (x, 53, x, 63), '#243042')
    # Two hanging lamps with light cones
    yy, xx = np.mgrid[0:BH, 0:BW]
    for lx in (70, 186):
        cone = (yy > 8) & (np.abs(xx - lx) < (yy - 4) * 0.9)
        glow(img, cone, '#55647b', 0.5)
        fill(img, (lx, 0, lx, 4), '#1d2534')
        dots(img, [(lx + d, 5) for d in range(-4, 5)] + [(lx + d, 6) for d in range(-5, 6)], '#1d2534')
        dots(img, [(lx + d, 7) for d in range(-3, 4)], '#fff1b0')
    c = obj()
    # A row of four-drawer file cabinets
    c.style('slate', hi=1, sh=2); c.style('slate2', hi=1, sh=2)
    xs = [8, 46, 84, 160, 198]
    for i, x in enumerate(xs):
        mat = 'slate' if i % 2 == 0 else 'slate2'
        c.rect(mat, (x, 12, x + 35, 56))
    for i, x in enumerate(xs):
        for k in range(4):
            y = 14 + k * 10
            c.line('#323d50', [(x + 2, y + 9), (x + 33, y + 9)])
            c.rect('#e6eaf0', (x + 13, y + 2, x + 22, y + 4)); c.line('#94a3b8', [(x + 14, y + 3), (x + 21, y + 3)])
            c.rect('#c2ccd9', (x + 15, y + 6, x + 20, y + 6)); c.px('#161d29', [(x + 15, y + 7), (x + 20, y + 7)])
    # The middle cabinet has a drawer pulled out, folders standing in it
    c.style('steel', hi=1, sh=2)
    c.rect('slate', (122, 12, 157, 56))
    for k in (0, 2, 3):
        y = 14 + k * 10
        c.line('#323d50', [(124, y + 9), (155, y + 9)])
        c.rect('#e6eaf0', (135, y + 2, 144, y + 4))
        c.rect('#c2ccd9', (137, y + 6, 142, y + 6))
    c.rect('#161d29', (124, 24, 155, 33))
    folders = obj()
    for i, x in enumerate(range(124, 150, 4)):
        mat = 'cream' if i % 2 == 0 else 'cream2'
        folders.style(mat, hi=1, sh=1)
        folders.rect(mat, (x, 20 - (i % 3), x + 5, 30))
        if i in (2, 5):
            folders.rect('flag', (x + 1, 17 - (i % 3), x + 3, 20 - (i % 3)))
    drawer = obj()
    drawer.style('steel', hi=1, sh=2)
    drawer.rect('steel', (119, 27, 160, 40))
    drawer.rect('#c2ccd9', (133, 31, 146, 33)); drawer.rect('#e6eaf0', (135, 35, 144, 37))
    # Loose folders: on top of the cabinets and on the floor, some orange-flagged
    loose = obj()
    loose.style('amber2', hi=1, sh=1); loose.style('cream', hi=1, sh=1)
    loose.style('paper', hi=1, sh=1); loose.style('paper2', hi=1, sh=1)
    loose.rect('paper', (14, 8, 34, 11)); loose.rect('paper2', (16, 6, 33, 8))
    loose.rect('flag', (30, 3, 32, 6))
    loose.rect('cream', (52, 7, 72, 11)); loose.line('#b3a07c', [(53, 9), (71, 9)])
    loose.style('card', hi=1, sh=1)
    loose.rect('card', (204, 8, 224, 11)); loose.rect('flag', (206, 5, 208, 8))
    loose.rect('amber2', (88, 52, 104, 57)); loose.rect('flag', (101, 49, 103, 52))
    loose.poly('paper', [(166, 58), (184, 55), (186, 60), (168, 62)])
    loose.rect('flag', (182, 52, 184, 55))
    loose.poly('cream2', [(236, 56), (252, 50), (254, 56), (238, 61)])
    loose.rect('flag', (248, 47, 250, 50))
    # A stack of archive boxes at the end of the row
    loose.style('wood', hi=1, sh=2); loose.style('wood2', hi=1, sh=2)
    loose.rect('wood', (238, 34, 255, 47)); loose.rect('wood2', (240, 22, 255, 34))
    loose.rect('#d6c6a4', (243, 38, 250, 41)); loose.rect('#d6c6a4', (245, 26, 252, 29))
    return over(img, c.render(), folders.render(), drawer.render(), loose.render())


# ---------------------------------------------------------------------------
# L3: Inspect the Keys -- server racks, a vendor laptop showing a calendar
# ---------------------------------------------------------------------------
def banner_l3():
    img = blank(BW, BH, '#111b2c')
    fill(img, (0, 0, 255, 3), '#0b1220')
    fill(img, (0, 54, 255, 63), '#16223a')
    for x in range(0, 256, 12):
        fill(img, (x, 54, x, 63), '#0f1830')
    fill(img, (0, 58, 255, 58), '#0f1830')
    # Cool glow on the floor below the racks
    yy, xx = np.mgrid[0:BH, 0:BW]
    glow(img, (yy >= 54) & (xx < 178), '#1d3a4a', 0.4)
    racks = obj()
    rack_x = [6, 46, 86, 126]
    for i, x in enumerate(rack_x):
        mat = 'device' if i % 2 == 0 else 'device2'
        racks.style(mat, hi=1, sh=2)
        racks.rect(mat, (x, 4, x + 35, 56))
    leds = obj()
    rng = np.random.default_rng(2026)
    for i, x in enumerate(rack_x):
        for k in range(8):
            y = 7 + k * 6
            leds.rect('#2a2f3b', (x + 3, y, x + 32, y + 4))
            leds.line('#1a1e27', [(x + 3, y + 4), (x + 32, y + 4)])
            for v in range(x + 14, x + 30, 2):
                leds.px('#0f1218', [(v, y + 2)])
            col = ['#6ff0d8', '#6ff0d8', '#ffc35c', '#6ff0d8'][int(rng.integers(0, 4))]
            leds.px(col, [(x + 5, y + 2)])
            if rng.random() < 0.6:
                leds.px('#6ff0d8', [(x + 8, y + 2)])
    # Cables dropping from the ceiling tray
    cab = obj()
    cab.style('teal2', hi=0, sh=1); cab.style('amber2', hi=0, sh=1)
    cab.rect('slate', (0, 0, 175, 2))
    cab.line('teal2', [(44, 2), (44, 6)], 2); cab.line('amber2', [(84, 2), (84, 6)], 2)
    cab.line('teal2', [(124, 2), (124, 6)], 2)
    # A table with the vendor's laptop showing a calendar
    t = obj()
    t.style('slate', hi=1, sh=1)
    t.rect('slate', (182, 42, 252, 45))
    t.rect('slate2', (186, 46, 189, 60)); t.rect('slate2', (245, 46, 248, 60))
    t.style('metal', hi=1, sh=1)
    t.poly('metal', [(196, 41), (238, 41), (242, 44), (192, 44)])
    t.rect('metal', (200, 14, 234, 41))
    t.rect('#e9eff5', (203, 17, 231, 38))
    t.rect('#2A9D8F', (203, 17, 231, 20))
    t.px('#f4ebd9', [(206, 18), (207, 18), (227, 18), (228, 18)])
    for r in range(4):
        for k in range(5):
            x, y = 205 + k * 5, 23 + r * 4
            t.rect('#c3cbd7', (x, y, x + 3, y + 2))
    t.rect('#E9A23B', (215, 27, 218, 29)); t.rect('#f08a2c', (225, 31, 228, 33))
    t.px('#ffffff', [(204, 22), (205, 22), (204, 23)])
    t.style('mug', sh=1)
    t.rect('mug', (241, 34, 247, 41))
    return over(img, racks.render(), leds.render(outline=False), cab.render(), t.render())


# ---------------------------------------------------------------------------
# L4: Repair the Link -- a workbench, two record cards joined by a chain
# ---------------------------------------------------------------------------
def banner_l4():
    img = blank(BW, BH, '#6b5640')
    fill(img, (0, 0, 255, 3), '#57452f')
    # Pegboard holes
    for y in range(7, 40, 5):
        for x in range(4 + (y // 5) % 2 * 0, 256, 6):
            img[y, x] = '#4f3f2c'
    fill(img, (0, 41, 255, 63), '#2c2a30')
    # Warm lamp light pooled on the wall and bench
    yy, xx = np.mgrid[0:BH, 0:BW]
    pool = ((xx - 128) / 70) ** 2 + ((yy - 30) / 26) ** 2 <= 1
    glow(img, pool & (yy < 41), '#7d6649', 0.5)
    tools = obj()
    # Hanging tools: hammer, wrench, pliers, a coil of chain
    tools.style('wood', hi=1, sh=1); tools.style('steel', hi=1, sh=1); tools.style('steel2', hi=1, sh=1)
    tools.rect('wood', (20, 12, 22, 30)); tools.rect('steel', (15, 8, 27, 12))
    tools.rect('steel2', (40, 10, 42, 30)); tools.mask('steel2', ring(BW, BH, (37, 6, 45, 13), 2))
    tools.mask('steel2', ring(BW, BH, (37, 27, 45, 34), 2))
    tools.line('amber2', [(60, 10), (64, 28)], 2); tools.line('amber', [(68, 10), (64, 28)], 2)
    tools.mask('steel', ring(BW, BH, (62, 6, 66, 12), 1))
    tools.style('link_s', hi=1, sh=1)
    for k in range(4):
        tools.mask('link_s', ring(BW, BH, (214 + k * 3, 8 + k * 6, 222 + k * 3, 14 + k * 6), 2))
    tools.style('wood2', sh=1); tools.style('paper', sh=1)
    tools.rect('wood2', (232, 8, 248, 32)); tools.rect('paper', (234, 12, 246, 30))
    tools.rect('steel', (237, 6, 243, 10))
    for y in range(15, 29, 3):
        tools.line('#9db0c4', [(236, y), (244 - (y % 2) * 3, y)])
    # Clamp lamp
    lamp = obj()
    lamp.style('teal', hi=1, sh=2)
    lamp.line('slate', [(118, 0), (118, 6)], 2)
    lamp.poly('teal', [(110, 6), (126, 6), (132, 14), (104, 14)])
    lamp.line('#fff1b0', [(108, 15), (128, 15)])
    # Bench
    bench = obj()
    bench.style('wood', hi=1, sh=1); bench.style('wood2', sh=2)
    bench.rect('wood', (0, 41, 255, 47))
    bench.line('#b07b4b', [(0, 42), (255, 42)])
    for x in range(0, 256, 40):
        bench.line('#6b3f22', [(x + 17, 44), (x + 29, 44)])
    bench.rect('wood2', (8, 48, 15, 63)); bench.rect('wood2', (240, 48, 247, 63))
    bench.rect('wood2', (120, 48, 136, 56))
    # A vise on the left
    bench.style('navy', hi=1, sh=2)
    bench.rect('navy', (24, 30, 46, 41)); bench.rect('navy2', (20, 33, 26, 40))
    bench.line('steel', [(14, 36), (24, 36)], 2)
    # The two record cards being joined by a chain
    cards = obj()
    record_card(cards, 'card', (70, 22, 104, 40), 'field_t')
    record_card(cards, 'card2', (154, 22, 188, 40), 'field_a')
    ch = obj()
    x = chain(ch, 101, 30, 7, size=(10, 7))
    ch.style('link_a', hi=1, sh=1)
    ch.mask('link_a', ring(BW, BH, (124, 26, 133, 34), 2))   # the link being closed, in amber
    sparks = obj()
    sparks.px('#ffc35c', [(127, 23), (130, 22), (133, 24), (122, 22), (136, 21), (125, 20)])
    sparks.px('#fff1b0', [(128, 22), (134, 22)])
    return over(img, tools.render(), lamp.render(), bench.render(), cards.render(), ch.render(),
                sparks.render(outline=False))


# ---------------------------------------------------------------------------
# L5: Report to the Director -- director's office at golden hour
# ---------------------------------------------------------------------------
def banner_l5():
    img = blank(BW, BH, '#4a3a43')
    fill(img, (0, 0, 255, 2), '#3a2d36')
    fill(img, (0, 52, 255, 63), '#33262d')
    fill(img, (0, 52, 255, 52), '#261c22')
    # Wide window: sunset sky over the sea
    wx0, wy0, wx1, wy1 = 128, 6, 246, 42
    bands(img, (wx0, wy0, wx1, 30), [(wy0, '#3e3a6a'), (11, '#7a4f78'), (16, '#c96a5a'), (21, '#E9A23B'),
                                     (26, '#f7cc7f')])
    bands(img, (wx0, 31, wx1, wy1), [(31, '#b5791e'), (34, '#86520f'), (38, '#4a3a43')])
    yy, xx = np.mgrid[0:BH, 0:BW]
    sun = ((xx - 200) ** 2 + (yy - 30) ** 2 <= 49) & (yy <= 30)
    img[sun] = '#fff1b0'
    img[sun & ((xx - 200) ** 2 + (yy - 30) ** 2 <= 16)] = '#fffaf0'
    for y, w in ((32, 10), (34, 7), (36, 5), (39, 3)):
        fill(img, (200 - w, y, 200 + w, y), '#f7cc7f')
    dots(img, [(150, 33), (151, 33), (166, 36), (230, 35), (231, 35), (178, 39)], '#f7cc7f')
    # Distant headland
    hill = (((xx - 150) / 24) ** 2 + ((yy - 31) / 5) ** 2 <= 1) & (yy <= 30)
    img[hill] = '#5a3f4f'
    # Warm light from the window: a glow on the wall around it and a patch
    # on the floor in front of it
    inwin = (xx >= wx0 - 2) & (xx <= wx1 + 2) & (yy <= wy1 + 4)
    d = ((xx - 187) / 80) ** 2 + ((yy - 24) / 34) ** 2
    glow(img, (d < 1) & ~inwin, '#56404a', 0.5)
    glow(img, (d < 0.82) & ~inwin, '#5e4646', 0.75)
    floor = (yy >= 53) & (np.abs(xx - 180 + (yy - 53) * 2) < 52)
    glow(img, floor, '#4a3330', 0.5)
    win = obj()
    win.style('wood', hi=1, sh=1)
    win.mask('wood', _frame_mask(BW, BH, (wx0 - 2, wy0 - 2, wx1 + 2, wy1 + 2), 2))
    win.rect('wood', (186, wy0, 187, wy1))
    win.rect('wood2', (wx0 - 4, wy1 + 2, wx1 + 4, wy1 + 4))
    # Bookshelf with binders, a framed chart
    shelf = obj()
    shelf.style('wood', hi=1, sh=2)
    shelf.rect('wood', (6, 6, 52, 52))
    shelf.rect('#22130a', (9, 9, 49, 24)); shelf.rect('#22130a', (9, 28, 49, 49))
    for i, x in enumerate(range(10, 48, 4)):
        col = ['navy', 'teal2', 'navy2', 'amber2', 'cream2'][i % 5]
        shelf.style(col, hi=1, sh=1)
        shelf.rect(col, (x, 12 + (i % 3), x + 3, 24))
        if i % 3 != 1:
            shelf.rect(['slate', 'navy', 'teal'][i % 3], (x, 31 + (i % 2) * 2, x + 3, 49))
    shelf.style('wood2', sh=1)
    shelf.rect('wood2', (70, 10, 100, 30)); shelf.rect('paper', (73, 13, 97, 27))
    shelf.line('#6b7a90', [(76, 25), (94, 25)])
    shelf.line('#2A9D8F', [(76, 23), (81, 19), (86, 21), (94, 15)])
    shelf.px('#E9A23B', [(94, 15), (93, 15), (94, 16)])
    # Desk with the report, a lamp, a pen and a blank nameplate
    desk = obj()
    desk.style('wood', hi=1, sh=1); desk.style('wood2', sh=3)
    desk.rect('wood2', (64, 47, 214, 63))
    desk.rect('wood', (58, 43, 220, 47))
    desk.rect('#5a3820', (80, 51, 120, 57)); desk.rect('#5a3820', (158, 51, 198, 57))
    desk.rect('#b07b4b', (97, 53, 103, 54)); desk.rect('#b07b4b', (175, 53, 181, 54))
    top = obj()
    # The report: a thick bound stack with a teal cover and a small chart
    top.style('paper', hi=1, sh=1); top.style('teal2', hi=1, sh=2)
    top.rect('paper', (114, 37, 150, 42))
    top.line('#bdb49d', [(115, 40), (149, 40)])
    top.poly('teal2', [(112, 31), (148, 31), (152, 37), (116, 37)])
    top.poly('#f2ede0', [(122, 32), (136, 32), (138, 35), (124, 35)])
    top.px('#E9A23B', [(126, 34), (127, 34), (130, 33), (131, 33), (134, 33)])
    top.line('ribbon_a', [(144, 37), (145, 43)], 2)
    # A pen lying beside it
    top.style('navy', hi=1, sh=1)
    top.line('navy', [(156, 41), (166, 39)], 2); top.px('#E9A23B', [(164, 39), (165, 39)])
    # Blank nameplate
    top.style('device', sh=1)
    top.poly('device', [(176, 37), (196, 37), (198, 42), (174, 42)]); top.rect('#b5791e', (180, 39, 192, 40))
    # Desk lamp, lit, at the left end of the desk
    top.style('amber2', hi=1, sh=1)
    top.rect('amber2', (68, 40, 80, 42))
    top.line('amber2', [(74, 40), (78, 29)], 2)
    top.poly('amber2', [(75, 22), (81, 22), (86, 30), (70, 30)])
    top.line('#fff1b0', [(72, 31), (84, 31)])
    plant(top, 236, 41)
    return over(img, win.render(), shelf.render(), desk.render(), top.render())


BANNERS = ['banner_l1', 'banner_l2', 'banner_l3', 'banner_l4', 'banner_l5']


# ---------------------------------------------------------------------------
# Level 2 map of Atlantis (256x160)
# ---------------------------------------------------------------------------
# An irregular island with a harbor bay on the west coast and three small
# offshore islands, split into six regions in slate and teal tones. Nine
# hospital icons and a birth-center icon; the bundle hospitals carry a small
# ribbon and the closed unit a barricade. A compass rose with a tiny trident
# in the corner. No text: the facility table under the map names everything.
# The engine draws its post-solve marks at MAP_SITES (build_sprites.py copies
# them into game/story.js); none of that is drawn here.
MW, MH = 256, 160    # map size

# Facility ID -> (x, y): the center pixel of that facility's icon
MAP_SITES = {
    'H01': (120, 30), 'H02': (64, 86), 'H03': (84, 122), 'H04': (110, 70), 'H05': (186, 60),
    'H06': (200, 100), 'H07': (138, 98), 'H08': (124, 130), 'H09': (60, 56), 'BC1': (66, 108),
}
MAP_BUNDLE = ('H01', 'H03', 'H06')     # bundle participants: a ribbon
MAP_CLOSED = 'H09'                     # labor and delivery unit closed: a barricade

# Regions: seed points (a Voronoi split with wobbly borders) and tones. Every
# tone keeps the amber post-solve ring (#E9A23B) at 3:1 or more.
MAP_REGION_SEEDS = {
    'North Coast': (128, 26), 'Upland': (60, 50), 'Harbor': (58, 104),
    'Central Valley': (124, 86), 'East Shore': (198, 80), 'South Coast': (132, 140),
}
MAP_REGION_TONES = {
    'North Coast': '#2a5d63', 'Upland': '#4a566b', 'Harbor': '#34587a',
    'Central Valley': '#2c5e4c', 'East Shore': '#305468', 'South Coast': '#3b5560',
}
_SEA_DEEP, _SEA_MID, _SEA_SHALLOW = '#1B2A41', '#22364f', '#2c4a66'
_SEA_WAVE, _SEA_SHADOW, _RIVER = '#3e5b87', '#141f33', '#2c4a66'
_BORDER, _TREE, _FIELD = '#1d3340', '#1f4f3c', '#24503f'
_SAND, _SAND_DK = '#d6c6a4', '#b3a07c'
MAP_SEA_TONES = (_SEA_DEEP, _SEA_MID, _SEA_SHALLOW, _SEA_WAVE, _SEA_SHADOW, _RIVER)
MAP_LAND_TONES = (*MAP_REGION_TONES.values(), _BORDER, _TREE, _FIELD)


def _grid():
    return np.mgrid[0:MH, 0:MW]


def _island():
    """Main island mask: a wobbly ellipse with a harbor bay cut into the west
    coast, a few capes added and a few coves cut."""
    yy, xx = _grid()
    cx, cy = 128, 80
    th = np.arctan2(yy - cy, xx - cx)
    wob = (1 + 0.07 * np.sin(3 * th + 0.5) + 0.05 * np.sin(5 * th + 1.3) + 0.035 * np.sin(7 * th + 0.4)
           + 0.02 * np.sin(13 * th + 2.0) + 0.012 * np.sin(23 * th + 0.7))
    land = ((xx - cx) / 104) ** 2 + ((yy - cy) / 66) ** 2 <= wob ** 2
    bay = ((xx - 34) / 20) ** 2 + ((yy - 98) / 9) ** 2 <= 1
    land &= ~bay
    # A headland that shelters the bay from the south; capes and coves
    def oval(x, y, rx, ry):
        return ((xx - x) / rx) ** 2 + ((yy - y) / ry) ** 2 <= 1
    land |= oval(34, 114, 14, 5)
    land |= oval(30, 74, 10, 6) | oval(192, 30, 14, 8) | oval(204, 128, 13, 6) | oval(96, 144, 12, 6)
    land &= ~(oval(160, 10, 11, 8) | oval(166, 152, 11, 8) | oval(244, 96, 9, 10) | oval(70, 16, 9, 6))
    return land


def _offshore():
    yy, xx = _grid()
    return ((((xx - 24) / 9) ** 2 + ((yy - 20) / 5) ** 2 <= 1) |
            (((xx - 233) / 11) ** 2 + ((yy - 24) / 6) ** 2 <= 1) |
            (((xx - 22) / 7) ** 2 + ((yy - 145) / 4) ** 2 <= 1))


def map_land():
    """Land mask of the map: the main island and the offshore islands."""
    return _island() | _offshore()


def _regions():
    """Index into MAP_REGION_SEEDS for every pixel (Voronoi with wobbly borders)."""
    yy, xx = _grid()
    d = []
    for i, (sx, sy) in enumerate(MAP_REGION_SEEDS.values()):
        wob = 3.5 * np.sin(xx / 7.0 + i * 1.7) + 3.5 * np.cos(yy / 6.0 + i * 2.3)
        d.append(np.hypot(xx - sx, yy - sy) + wob)
    return np.argmin(np.stack(d), axis=0)


def map_region_at(x, y):
    """Region name at pixel (x, y) of the map."""
    return list(MAP_REGION_SEEDS)[int(_regions()[y, x])]


def _grow(m, n=1):
    """m grown by n pixels (4-neighbors)."""
    for _ in range(n):
        m = m | shift(m, 1, 0) | shift(m, -1, 0) | shift(m, 0, 1) | shift(m, 0, -1)
    return m


def _glyph(img, rows, x0, y0, colors, outline='#0b1220'):
    """Paint a tiny flat glyph (rows of characters, '.' = none) with a dark
    one-pixel outline around it."""
    h, w = img.shape
    pts = [(x0 + dx, y0 + dy, colors[ch]) for dy, r in enumerate(rows) for dx, ch in enumerate(r) if ch != '.']
    on = {(x, y) for x, y, _ in pts}
    for x, y, _ in pts:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            q = (x + dx, y + dy)
            if q not in on and 0 <= q[0] < w and 0 <= q[1] < h:
                img[q[1], q[0]] = outline
    for x, y, c in pts:
        if 0 <= x < w and 0 <= y < h: img[y, x] = c


# Icon glyphs (9x9 buildings; their center pixel is the map site)
HOSPITAL = ['..wwwww..',
            '..ww+wS..',
            '..w+++S..',
            '..ww+wS..',
            'sssssssss',
            '.wwwwwwS.',
            '.wawwaSS.',
            '.wwwdwwS.',
            '.wwwdwwS.']
BIRTH_CENTER = ['....l....',
                '...lrr...',
                '..lrrrr..',
                '.lrrrrrR.',
                'lrrrrrrRR',
                '.cccccCC.',
                '.cacccdC.',
                '.cccccdC.',
                '.cccccdC.']
RIBBON = ['.ttt.', '.t.t.', '..t..', '.t.t.', 't...t']
BARRICADE = ['xWxWxWx', 'p.....p', 'p.....p']
ICON_COLORS = {'w': '#e6eaf0', 'S': '#c3cbd7', 's': '#6b7a90', '+': '#2A9D8F', 'a': '#f7cc7f',
               'd': '#1B2A41', 'l': '#f7cc7f', 'r': '#E9A23B', 'R': '#b5791e', 'c': '#F4EBD9',
               'C': '#d6c6a4', 't': '#5cc2b4', 'p': '#c3cbd7', 'x': '#dc6a4f', 'W': '#fffaf0'}
TRIDENT = ['a.a.a', 'a.a.a', 'aaaaa', '..a..', '..a..', '..a..']


def map_atlantis():
    yy, xx = _grid()
    land = map_land()
    # Sea: deeper away from the coast, with a dithered seam between depths
    near1, near3, near6 = _grow(land, 2), _grow(land, 4), _grow(land, 7)
    img = blank(MW, MH, _SEA_DEEP)
    img[near6 & bayer(MH, MW, 0.5)] = _SEA_MID
    img[near3] = _SEA_MID
    img[near3 & ~near1 & bayer(MH, MW, 0.5)] = _SEA_SHALLOW
    img[near1] = _SEA_SHALLOW
    rng = np.random.default_rng(2026)
    offshore = ~_grow(land, 6)
    for _ in range(46):
        x, y = int(rng.integers(2, MW - 6)), int(rng.integers(2, MH - 2))
        if offshore[y, x:x + 4].all() and not (x > 218 and y > 116):
            img[y, x:x + 3] = _SEA_WAVE
    # Land: one tone per region, darker borders between regions
    reg = _regions()
    names = list(MAP_REGION_SEEDS)
    for i, n in enumerate(names):
        img[land & (reg == i)] = MAP_REGION_TONES[n]
    border = land & ((shift(reg, 0, 1, -1) != reg) | (shift(reg, 1, 0, -1) != reg))
    border &= shift(land, 0, 1) & shift(land, 1, 0)
    island = _island()
    img[border & island] = _BORDER
    # Textures (kept clear of the icons)
    clear = np.ones((MH, MW), bool)
    for x, y in MAP_SITES.values():
        clear &= ~((np.abs(xx - x) <= 8) & (np.abs(yy - y) <= 8))
    # Central Valley fields: rows of furrows
    cv = island & (reg == names.index('Central Valley')) & clear & ~_grow(border, 1)
    img[cv & (yy % 4 == 0) & ((xx // 9 + yy // 8) % 2 == 0)] = _FIELD
    # Trees on the coasts and the east shore
    for x, y in ((90, 26), (96, 30), (150, 22), (156, 26), (162, 22), (176, 34), (212, 70), (218, 76),
                 (214, 120), (220, 112), (160, 140), (166, 136), (100, 142), (94, 138), (44, 78), (40, 84),
                 (232, 22), (24, 19), (21, 145)):
        if land[y, x] and clear[y, x]:
            dots(img, [(x, y), (x + 1, y), (x - 1, y + 1), (x, y + 1), (x + 1, y + 1), (x + 2, y + 1)], _TREE)
    # Upland peaks: small two-tone mountains
    up = names.index('Upland')
    for x, y in ((40, 50), (49, 42), (78, 44), (88, 52), (76, 64), (60, 36), (34, 58)):
        if not (island[y, x] and reg[y, x] == up and clear[y, x]): continue
        for k in range(5):
            fill(img, (x - k, y - 4 + k, x - 1, y - 4 + k), '#5d6a80')
            fill(img, (x, y - 4 + k, x + k, y - 4 + k), '#323d50')
        img[y - 4, x] = '#94a3b8'; img[y - 3, x - 1] = '#94a3b8'
    # River from the uplands to the south coast
    for i in range(160):
        t = i / 159
        x = int(round(88 + 24 * t + 3 * np.sin(t * 7)))
        y = int(round(64 + 92 * t))
        if island[y, x]:
            img[y, x] = _RIVER
            if t > 0.3 and island[y, x + 1]: img[y, x + 1] = _RIVER
    # Coast: a sand rim, with a shadow in the water below the south-facing shore
    rim = land & ~(shift(land, 1, 0) & shift(land, -1, 0) & shift(land, 0, 1) & shift(land, 0, -1))
    img[rim] = _SAND
    img[rim & ~shift(land, -1, 0) & ~shift(land, 0, -1)] = _SAND_DK
    img[~land & shift(land, 1, 0) & shift(land, 1, 1)] = _SEA_SHADOW
    # Harbor: a pier into the bay and two boats
    fill(img, (46, 97, 54, 98), '#8c5a32'); fill(img, (46, 99, 54, 99), '#4a2a17')
    for bx, by in ((26, 95), (36, 101)):
        fill(img, (bx, by, bx + 4, by), '#8c5a32'); fill(img, (bx + 1, by + 1, bx + 3, by + 1), '#4a2a17')
        fill(img, (bx + 2, by - 3, bx + 2, by - 1), '#F4EBD9'); img[by - 1, bx + 1] = '#F4EBD9'
    # Compass rose, bottom right, with a tiny trident above its north point
    cr = Canvas(MW, MH)
    ox, oy = 236, 142
    cr.style('cream', hi=1, sh=1); cr.style('slate', hi=1, sh=1)
    cr.poly('slate', [(ox - 5, oy - 5), (ox + 5, oy + 5), (ox, oy), (ox + 5, oy - 5), (ox - 5, oy + 5), (ox, oy)])
    cr.poly('slate', [(ox - 4, oy - 4), (ox + 4, oy - 4), (ox + 4, oy + 4), (ox - 4, oy + 4)])
    cr.poly('cream', [(ox, oy - 11), (ox + 3, oy), (ox, oy + 11), (ox - 3, oy)])
    cr.poly('cream2', [(ox - 11, oy), (ox, oy - 3), (ox + 11, oy), (ox, oy + 3)])
    cr.px('#E9A23B', [(ox, oy)])
    out = compose(img, cr.render())
    # Tiny glyphs: the trident, the ribbons and the barricade
    _glyph(out, TRIDENT, ox - 2, oy - 18, {'a': '#E9A23B'})
    # Buildings: hospitals (a cross on the roof block), the birth center (a
    # house with an amber roof); ribbons on the bundle hospitals; the closed
    # unit has a gray cross, dark windows and a barricade
    for fid, (x, y) in MAP_SITES.items():
        if fid.startswith('BC'):
            _glyph(out, BIRTH_CENTER, x - 4, y - 4, ICON_COLORS)
        elif fid == MAP_CLOSED:
            _glyph(out, HOSPITAL, x - 4, y - 4, {**ICON_COLORS, '+': '#94a3b8', 'a': '#4b586e'})
            _glyph(out, BARRICADE, x - 15, y + 2, ICON_COLORS)
        else:
            _glyph(out, HOSPITAL, x - 4, y - 4, ICON_COLORS)
        if fid in MAP_BUNDLE:
            _glyph(out, RIBBON, x + 5, y - 7, ICON_COLORS)
    return out
