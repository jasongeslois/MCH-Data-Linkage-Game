"""The title scene, 256x96: the island State of Atlantis at sea level at
dusk, a small hospital and a records building, and two record cards with a
broken link floating above. The title text stays live HTML outside the image.
"""
import numpy as np

from art_scenes import bands, blank, chain, dots, fill, record_card
from pixgen import Canvas, compose, ring

TW, TH = 256, 96


# ---------------------------------------------------------------------------
# Title: the island State of Atlantis at sea level, with a hospital and a
# records building; two record cards with a broken link float above.
# ---------------------------------------------------------------------------
def title_art():
    img = blank(TW, TH, '#1B2A41')
    bands(img, (0, 0, TW - 1, 62), [(0, '#141f33'), (14, '#1B2A41'), (28, '#213350'), (40, '#2c4266'),
                                    (50, '#3e5b87'), (57, '#5f7fa6')])
    bands(img, (0, 63, TW - 1, TH - 1), [(63, '#1f776d'), (66, '#1a5f60'), (72, '#174a55'), (82, '#132f45')])
    yy, xx = np.mgrid[0:TH, 0:TW]
    rng = np.random.default_rng(7)
    for _ in range(40):
        x, y = int(rng.integers(0, TW)), int(rng.integers(0, 40))
        img[y, x] = '#94a3b8' if rng.random() < 0.7 else '#e3e8ef'
    # Moon, top right
    moon = (xx - 228) ** 2 + (yy - 14) ** 2 <= 36
    img[moon] = '#F4EBD9'
    img[moon & ((xx - 231) ** 2 + (yy - 12) ** 2 <= 25)] = '#141f33'
    # Island silhouette: two rounded hills, a low headland and a spit
    hills = ((((xx - 96) / 34) ** 2 + ((yy - 63) / 16) ** 2 <= 1) |
             (((xx - 140) / 26) ** 2 + ((yy - 63) / 11) ** 2 <= 1) |
             (((xx - 60) / 22) ** 2 + ((yy - 63) / 7) ** 2 <= 1) |
             (((xx - 172) / 20) ** 2 + ((yy - 63) / 5) ** 2 <= 1)) & (yy <= 62)
    img[hills] = '#226446'
    img[hills & (xx + (yy * 1.6) < 150)] = '#2f8058'
    img[hills & (yy <= 50) & (xx < 100) & (xx + yy * 2 < 170)] = '#5aa874'
    img[hills & (xx > 150) & (yy > 58)] = '#174a32'
    fill(img, (38, 62, 194, 62), '#d6c6a4')
    # Reflections and glints
    # The island's reflection, broken into short ripples
    for y in range(64, 72):
        rw = 60 - (y - 64) * 6
        for x in range(116 - rw, 116 + rw, 1):
            if (x // 3 + y) % 4 == 0 and (x * 7 + y * 3) % 5 < 3:
                img[y, x] = '#1f5f4c'
    dots(img, [(20, 66), (21, 66), (230, 68), (231, 68), (12, 74), (240, 80), (241, 80), (200, 76), (36, 84),
               (37, 84), (120, 88), (121, 88), (160, 72), (90, 78)], '#5cc2b4')
    # Moonlight path: short horizontal ripples widening toward the viewer
    for i, y in enumerate(range(65, TH, 3)):
        w = 2 + (y - 64) // 5
        off = (i * 5) % 7 - 3
        fill(img, (228 + off - w, y, 228 + off - w + max(2, w // 2), y), '#5f7fa6')
        fill(img, (228 + off + 2, y + 1, 228 + off + 2 + max(2, w // 3), y + 1), '#3e5b87')
    b = Canvas(TW, TH)
    # Hospital: a wide pale building with rows of lit windows and a teal sign
    b.style('white', hi=1, sh=2); b.style('slate', sh=1)
    b.rect('white', (84, 38, 118, 60))
    b.rect('slate', (82, 36, 120, 38))
    b.rect('white', (94, 30, 108, 38))
    b.rect('teal2', (98, 31, 104, 36)); b.rect('#fffaf0', (100, 32, 102, 35)); b.rect('#fffaf0', (99, 33, 103, 34))
    for y in (42, 47, 52):
        for x in range(87, 117, 5):
            b.rect('#f7cc7f' if (x + y) % 3 else '#c3cbd7', (x, y, x + 2, y + 2))
    b.rect('#1B2A41', (98, 55, 104, 60))
    # Records building: civic, with columns and an amber roof
    b.style('cream', hi=1, sh=2); b.style('amber2', hi=1, sh=1)
    b.rect('cream', (134, 46, 162, 60))
    b.poly('amber2', [(131, 46), (148, 38), (165, 46)])
    for x in range(137, 162, 6):
        b.rect('cream2', (x, 48, x + 2, 58))
    b.rect('cream', (132, 58, 164, 60))
    b.rect('#1B2A41', (146, 52, 150, 58))
    # A few houses and trees
    b.style('teal', hi=1, sh=1); b.style('leaf', hi=1, sh=1); b.style('leaf2', hi=1, sh=1)
    for x, mat in ((58, 'cream2'), (66, 'paper'), (176, 'paper2')):
        b.style(mat, hi=1, sh=1)
        b.rect(mat, (x, 54, x + 6, 60)); b.poly('amber', [(x - 1, 54), (x + 3, 50), (x + 7, 54)])
        b.rect('#f7cc7f', (x + 2, 56, x + 3, 57))
    for x in (74, 124, 168, 188):
        b.ellipse('leaf' if x % 2 else 'leaf2', (x, 51, x + 6, 58))
        b.rect('wood', (x + 3, 58, x + 3, 61))
    # Lighthouse on the headland
    b.style('white', hi=1, sh=2)
    b.poly('white', [(44, 60), (46, 44), (50, 44), (52, 60)])
    b.rect('red', (46, 49, 50, 51)); b.rect('red', (45, 55, 51, 57))
    b.rect('device', (45, 40, 51, 44)); b.rect('#fff1b0', (46, 41, 50, 43))
    town = b.render()
    beam = blank(TW, TH, None)
    for k in range(1, 20):
        dots(beam, [(44 - k * 2, 42 - k // 3), (44 - k * 2 - 1, 42 - k // 3)], '#5f7fa6' if k > 8 else '#94a3b8')
    # A small sailboat
    boat = Canvas(TW, TH)
    boat.style('cream', hi=1, sh=1); boat.style('wood', hi=1, sh=1)
    boat.poly('wood', [(18, 76), (40, 76), (36, 80), (22, 80)])
    boat.poly('cream', [(29, 74), (29, 60), (38, 74)])
    boat.poly('paper', [(28, 74), (28, 63), (21, 74)])
    fill(img, (20, 81, 38, 81), '#1f5f60')
    # Two record cards with a broken link, floating above
    cd = Canvas(TW, TH)
    record_card(cd, 'card', (50, 8, 92, 30), 'field_t')
    record_card(cd, 'card2', (164, 8, 206, 30), 'field_a')
    chn = Canvas(TW, TH)
    xr = chain(chn, 89, 19, 3, size=(10, 9))
    xl = 167 - (xr - 89)
    chain(chn, xl, 19, 3, size=(10, 9))
    br = ring(TW, TH, (114, 13, 141, 25), 3)
    chn.style('link_a', hi=1, sh=1)
    chn.mask('link_a', np.roll(br & (xx < 125), (-2, -1), axis=(0, 1)))
    chn.mask('link_a', np.roll(br & (xx > 130), (2, 1), axis=(0, 1)))
    spark = Canvas(TW, TH)
    spark.px('#ffc35c', [(127, 14), (128, 12), (129, 22), (126, 24), (130, 17)])
    spark.px('#fff1b0', [(128, 17), (127, 19)])
    return compose(img, beam, town, boat.render(), cd.render(), chn.render(), spark.render(outline=False))
