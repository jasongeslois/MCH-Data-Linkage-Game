"""Badges, 48x48: one medal with a distinct icon each. The badge name is shown
as text next to the art, so the art carries no lettering.

Every badge shares the same medal (amber rim, cream face, teal ribbon tails);
the bonus badge has amber tails so it reads as a bonus.
"""
import numpy as np

from pixgen import Canvas, ring

S = 48
CX, CY = 23.5, 20.5   # center of the medal face


def _medal(c, bonus=False):
    rib = 'ribbon_a' if bonus else 'ribbon'
    rib2 = 'ribbon_a2' if bonus else 'ribbon2'
    c.style(rib, sh=2); c.style(rib2, sh=2)
    c.poly(rib, [(13, 30), (23, 34), (18, 47), (15, 43), (10, 47)])
    c.poly(rib2, [(34, 30), (24, 34), (29, 47), (32, 43), (37, 47)])
    c.style('medal', hi=2, sh=3, deep=1)
    c.ellipse('medal', (4, 1, 43, 40))
    yy, xx = np.mgrid[0:S, 0:S]
    d = np.hypot(xx - CX, yy - CY)
    ang = np.arctan2(yy - CY, xx - CX)
    # Reeded rim: short notches around the edge
    c.mask('#b5791e', (d > 16.6) & (d < 18.2) & (np.round(ang / (np.pi / 16)) % 2 == 0) & (yy + xx > 38))
    c.mask('#f7cc7f', (d > 16.6) & (d < 18.2) & (np.round(ang / (np.pi / 16)) % 2 == 0) & (yy + xx <= 38))
    c.style('medal_in', hi=1, sh=2)
    c.ellipse('medal_in', (9, 6, 38, 35))
    # Soft shading on the face: a lit crescent top left
    c.mask('#fffaf0', (np.hypot(xx - CX + 4, yy - CY + 4) > 13) & (d < 14.2) & (xx + yy < 40))


MEDAL_PARTS = {'medal', 'medal_in', 'ribbon', 'ribbon2', 'ribbon_a', 'ribbon_a2'}


def _done(c):
    """Outline every icon shape where it sits on the medal face, then render."""
    for mat, _, shaded in c.layers:
        if shaded and mat not in MEDAL_PARTS:
            c.style(mat, ol=True)
    return c.render()


# ---------------------------------------------------------------------------
def badge_join_inspector():
    """A magnifier over two record cards joined by a link."""
    c = Canvas(S, S); _medal(c)
    for mat, x0 in (('card', 11), ('card2', 26)):
        c.style(mat, sh=1)
        c.rect(mat, (x0, 15, x0 + 10, 27))
        c.rect('field_t' if x0 < 20 else 'field_a', (x0 + 2, 17, x0 + 4, 19))
        c.line('rule', [(x0 + 2, 22), (x0 + 8, 22)]); c.line('rule', [(x0 + 2, 24), (x0 + 6, 24)])
    c.mask('link_t', ring(S, S, (17, 18, 30, 25), 2))
    c.style('steel', hi=1, sh=1)
    c.line('navy', [(28, 26), (34, 32)], 3)
    c.mask('steel', ring(S, S, (14, 10, 30, 26), 2))
    c.px('glint', [(18, 13), (17, 14), (16, 15)])
    return _done(c)


def badge_leftover_hunter():
    """Records falling out of a funnel."""
    c = Canvas(S, S); _medal(c)
    # Cards waiting in the funnel's mouth
    for mat, box in (('card', (15, 8, 21, 14)), ('card2', (22, 7, 28, 13)), ('paper2', (27, 9, 32, 14))):
        c.style(mat, sh=1); c.rect(mat, box)
    c.style('steel', hi=1, sh=2, deep=1)
    c.poly('steel', [(12, 12), (35, 12), (35, 14), (27, 22), (27, 26), (20, 26), (20, 22), (12, 14)])
    c.line('#c2ccd9', [(13, 13), (33, 13)])
    c.px('#3a4352', [(21, 24), (23, 24), (25, 24)])
    # Leftovers falling out, one flagged orange
    c.style('card3', sh=1); c.style('card4', sh=1)
    c.poly('card3', [(13, 26), (20, 27), (19, 33), (12, 32)])
    c.poly('card4', [(26, 28), (33, 26), (34, 32), (27, 34)])
    c.rect('flag', (12, 26, 14, 28)); c.rect('flag', (31, 26, 33, 28))
    c.px('rule', [(15, 29), (16, 29), (17, 29), (15, 31), (16, 31), (28, 31), (29, 30), (30, 30)])
    c.px('#8592a5', [(22, 28), (23, 30), (24, 32), (22, 33)])   # motion ticks
    return _done(c)


def badge_key_reader():
    """A key with a calendar tag."""
    c = Canvas(S, S); _medal(c)
    c.style('amber2', hi=1, sh=1)
    c.line('#6b7a90', [(18, 17), (17, 21), (16, 23)])          # the tag's string
    c.mask('amber2', ring(S, S, (11, 9, 21, 19), 3))
    c.rect('amber2', (20, 13, 35, 15))
    c.rect('amber2', (29, 16, 31, 19)); c.rect('amber2', (33, 16, 35, 20))
    c.px('#fff1b0', [(13, 11), (12, 12), (22, 13), (24, 13), (26, 13)])
    # Calendar tag: teal header, grid of days, one day marked
    c.style('paper', sh=1)
    c.rect('paper', (12, 22, 25, 33))
    c.rect('teal2', (12, 22, 25, 24))
    c.px('#fffaf0', [(15, 23), (22, 23)])
    for y in (26, 28, 30, 32):
        for x in (14, 17, 20, 23):
            if y == 32 and x > 17: continue
            c.px('ink', [(x, y), (x + 1, y)])
    c.rect('#E9A23B', (19, 27, 22, 29))
    c.px('ink', [(20, 28), (21, 28)])
    return _done(c)


def badge_link_smith():
    """A hammer over an anvil with a chain link on it."""
    c = Canvas(S, S); _medal(c)
    c.style('steel', hi=1, sh=2)
    c.poly('steel', [(10, 21), (14, 23), (36, 23), (36, 26), (30, 27), (28, 30), (32, 33), (15, 33), (19, 30),
                     (17, 27), (14, 26), (10, 22)])
    c.line('#c2ccd9', [(14, 24), (35, 24)])
    c.mask('link_t', ring(S, S, (18, 17, 29, 23), 2))
    # Hammer, raised
    c.style('wood', hi=1, sh=1)
    c.line('wood', [(24, 12), (34, 19)], 3)
    c.style('steel2', hi=1, sh=1)
    c.poly('steel2', [(17, 9), (26, 4), (30, 11), (21, 16)])
    c.line('#c2ccd9', [(19, 9), (25, 6)])
    # Sparks
    c.px('#ffc35c', [(16, 15), (15, 13), (31, 16), (32, 14), (17, 18)])
    c.px('#fff1b0', [(16, 14), (31, 15)])
    return _done(c)


def badge_defensible_number():
    """A shield with a check mark."""
    c = Canvas(S, S); _medal(c)
    c.style('navy', hi=1, sh=2)
    c.poly('navy', [(13, 10), (23.5, 6), (34, 10), (34, 19), (30, 27), (23.5, 32), (17, 27), (13, 19)])
    c.style('teal2', hi=1, sh=2)
    c.poly('teal2', [(16, 12), (23.5, 9), (31, 12), (31, 19), (28, 25), (23.5, 29), (19, 25), (16, 19)])
    c.style('paper', hi=1, sh=1)
    c.line('paper', [(18, 18), (22, 23), (30, 13)], 3)
    return _done(c)


def badge_plot_twist():
    """Bonus: a small bar chart whose trend line curls into an arrow."""
    c = Canvas(S, S); _medal(c, bonus=True)
    c.line('#4b586e', [(12, 11), (12, 30), (35, 30)])
    c.style('teal2', hi=1, sh=1)
    for i, h in enumerate((6, 9, 5, 12)):
        x = 14 + 5 * i
        c.rect('teal2', (x, 29 - h, x + 3, 29))
    # The trend line: rises, loops once, then shoots up to the right
    c.style('amber2', hi=1, sh=1)
    c.line('amber2', [(14, 20), (19, 17), (23, 19)], 2)
    c.mask('amber2', ring(S, S, (21, 11, 29, 19), 2) & ~((np.mgrid[0:S, 0:S][1] < 24) & (np.mgrid[0:S, 0:S][0] > 15)))
    c.line('amber2', [(28, 16), (32, 12)], 2)
    c.poly('amber2', [(30, 9), (35, 8), (34, 13)])
    return _done(c)


def badge_generic():
    """Fallback badge: a star."""
    c = Canvas(S, S); _medal(c)
    c.style('amber2', hi=1, sh=2)
    pts = []
    for k in range(10):
        r = 12 if k % 2 == 0 else 5
        a = -np.pi / 2 + k * np.pi / 5
        pts.append((CX + r * np.cos(a), CY + 1 + r * np.sin(a)))
    c.poly('amber2', pts)
    return _done(c)


BADGES = ['badge_join_inspector', 'badge_leftover_hunter', 'badge_key_reader', 'badge_link_smith',
          'badge_defensible_number', 'badge_plot_twist']
