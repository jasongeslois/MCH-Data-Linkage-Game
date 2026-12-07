"""Contact sheets for reviewing the art.

Writes PNGs to _dev/art-preview/v6/ (gitignored):
  <character>.png   all moods at 4x on the portrait background, then 2x and 1x
  badges.png        every badge at 4x and 1x, labeled with its name
  banners.png       the five level banners at 3x, labeled
  title.png         the title scene at 3x
  cast-lineup.png   the four first-mood portraits at 2x and Sarah's photo at 3x
                    on navy
  before-after.png  the previous round's portraits and Sarah's photo (a
                    snapshot kept in _dev/art-preview/v5-src/) next to the
                    current ones, both at 4x
and to _dev/art-preview/map/:
  map.png           the Level 2 map at 4x
  map-marked.png    the map at 4x with a post-solve mark on every site, drawn
                    like the engine's (a layout check: every site is marked,
                    so it shows no level answer)
Usage: .venv/bin/python tools/pixelart/preview.py
"""
import importlib.util
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import art  # noqa: E402
import art_scenes  # noqa: E402

ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(ROOT, '_dev', 'art-preview', 'v6')
MAP_OUT = os.path.join(ROOT, '_dev', 'art-preview', 'map')
SNAPSHOT = os.path.join(ROOT, '_dev', 'art-preview', 'v5-src')
CHANGED = ('brian',)   # characters redrawn this round (Sarah's photo is always shown)
PORTRAIT_BG = (0x9F, 0xB4, 0xC7)
NAVY = (0x1B, 0x2A, 0x41)
CREAM = (0xF4, 0xEB, 0xD9)
SHEET_BG = (0x14, 0x1E, 0x2F)
INK = (0xF4, 0xEB, 0xD9)
PAD = 16
FONT = ImageFont.load_default(size=14)


def to_image(img, scale):
    h, w = img.shape
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    for y in range(h):
        for x in range(w):
            v = img[y, x]
            if v:
                im.putpixel((x, y), tuple(int(v[i:i + 2], 16) for i in (1, 3, 5)) + (255,))
    return im.resize((w * scale, h * scale), Image.NEAREST)


def tile(img, scale, bg, pad=6):
    """The sprite on a solid background box, like the game's frames."""
    sp = to_image(img, scale)
    box = Image.new('RGBA', (sp.width + 2 * pad, sp.height + 2 * pad), bg + (255,))
    box.alpha_composite(sp, (pad, pad))
    return box


def widen(t, label):
    """Center a small tile in a box at least as wide as its label."""
    w = int(FONT.getlength(label)) + 4
    if t.width >= w:
        return t
    box = Image.new('RGBA', (w, t.height), (0, 0, 0, 0))
    box.alpha_composite(t, ((w - t.width) // 2, 0))
    return box


def sheet(items, path, title=None):
    """items: rows of (label, tile image). Lays rows top to bottom."""
    items = [[(label, widen(t, label)) for label, t in row] for row in items]
    rows = []
    for row in items:
        w = sum(t.width for _, t in row) + PAD * (len(row) + 1)
        h = max(t.height for _, t in row) + PAD * 2 + 18
        rows.append((row, w, h))
    top = 34 if title else 0
    W = max(w for _, w, _ in rows); H = sum(h for _, _, h in rows) + top
    im = Image.new('RGBA', (W, H), SHEET_BG + (255,))
    d = ImageDraw.Draw(im)
    if title:
        d.text((PAD, 10), title, fill=INK, font=FONT)
    y = top
    for row, _, h in rows:
        x = PAD
        for label, t in row:
            im.alpha_composite(t, (x, y + PAD))
            d.text((x, y + PAD + t.height + 3), label, fill=INK, font=FONT)
            x += t.width + PAD
        y += h
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.convert('RGB').save(path)
    print('wrote', os.path.relpath(path, ROOT))
    return path


def load_snapshot(folder, modules, main):
    """Import an older copy of the art modules from folder under private names,
    so it doesn't clash with the current modules."""
    saved = {m: sys.modules.get(m) for m in modules}
    try:
        for m in modules:
            spec = importlib.util.spec_from_file_location(m, os.path.join(folder, m + '.py'))
            mod = importlib.util.module_from_spec(spec)
            sys.modules[m] = mod
            spec.loader.exec_module(mod)
        return sys.modules[main]
    finally:
        for m, mod in saved.items():
            if mod is None: sys.modules.pop(m, None)
            else: sys.modules[m] = mod


def previous_art():
    """The portraits from the previous round's snapshot (or, without it, HEAD),
    and the scale that shows them at 192 px."""
    if os.path.isdir(SNAPSHOT):
        old = load_snapshot(SNAPSHOT, ['pixgen', 'face_kit', 'art_portraits'], 'art_portraits')
        return old, 384 // old.linda_neutral().shape[0]
    tmp = tempfile.mkdtemp(prefix='um-art-head-')
    for name in ('art.py', 'pixgen.py'):
        src = subprocess.run(['git', 'show', f'HEAD:tools/pixelart/{name}'], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout
        with open(os.path.join(tmp, name), 'w') as f:
            f.write(src)
    return load_snapshot(tmp, ['pixgen', 'art'], 'art'), 4


def draw_marks(im, scale):
    """Draw a post-solve mark on every map site, as game.css draws them: a
    dashed amber ring 15 art pixels across with a dark outline inside and
    out, and a ✗ at its lower right."""
    d = ImageDraw.Draw(im)
    amber, dark = (0xE9, 0xA2, 0x3B), (0x0C, 0x14, 0x20)
    r = 7.5 * scale
    bw = max(2, round(scale))            # the 3 px border is about 1 art pixel at 768 px
    for x, y in art_scenes.MAP_SITES.values():
        cx, cy = (x + 0.5) * scale, (y + 0.5) * scale
        d.ellipse((cx - r - bw, cy - r - bw, cx + r + bw, cy + r + bw), outline=dark, width=bw)
        d.ellipse((cx - r + bw, cy - r + bw, cx + r - bw, cy + r - bw), outline=dark, width=bw)
        for k in range(16):              # dashes: every other 1/16 of the circle
            if k % 2: continue
            a0, a1 = k * 22.5, k * 22.5 + 22.5
            d.arc((cx - r, cy - r, cx + r, cy + r), a0, a1, fill=amber, width=bw)
        # The ✗, drawn as two strokes (the default font has no ✗)
        tx, ty, h = cx + r * 0.75, cy + r * 0.75, 2.2 * scale
        for col, w in ((dark, bw + 2), (amber, bw)):
            d.line((tx - h, ty - h, tx + h, ty + h), fill=col, width=w)
            d.line((tx - h, ty + h, tx + h, ty - h), fill=col, width=w)
    return im


def map_previews():
    """map.png and map-marked.png, both at 4x."""
    os.makedirs(MAP_OUT, exist_ok=True)
    img = art.map_atlantis()
    plain = to_image(img, 4)
    paths = [sheet([[('map_atlantis (4x)', plain)]], os.path.join(MAP_OUT, 'map.png'),
                   'Level 2 map: 256x160')]
    marked = draw_marks(to_image(img, 4), 4)
    paths.append(sheet([[('map_atlantis (4x), every site marked', marked)],
                        [('2x', to_image(img, 2)), ('2x marked', draw_marks(to_image(img, 2), 2))]],
                       os.path.join(MAP_OUT, 'map-marked.png'),
                       'post-solve marks on every site (a layout check, not a level answer)'))
    return paths


def main():
    os.makedirs(OUT, exist_ok=True)
    map_previews()
    paths = []
    for who, names in art.CHARACTERS.items():
        imgs = {n: getattr(art, n)() for n in names}
        paths.append(sheet([
            [(n + ' (4x)', tile(imgs[n], 4, PORTRAIT_BG)) for n in names],
            [(n.split('_')[1] + ' 2x', tile(imgs[n], 2, PORTRAIT_BG, 4)) for n in names]
            + [(n.split('_')[1] + ' 1x', tile(imgs[n], 1, PORTRAIT_BG, 3)) for n in names],
        ], os.path.join(OUT, f'{who}.png'), f'{who}: 96x96, moods side by side (2x is the in-game size)'))

    # Badges, banners and title are unchanged since v2: reuse the last sheets
    # when they exist, otherwise draw them.
    import shutil
    v2 = os.path.join(ROOT, '_dev', 'art-preview', 'v5')
    reuse = all(os.path.exists(os.path.join(v2, f)) for f in ('badges.png', 'banners.png', 'title.png'))
    if reuse:
        for f in ('badges.png', 'banners.png', 'title.png'):
            shutil.copy(os.path.join(v2, f), os.path.join(OUT, f)); print('copied', f, 'from v5')
    badge_imgs = {n: getattr(art, n)() for n in art.BADGES} if not reuse else {}
    if not reuse: paths.append(sheet([
        [(label, tile(badge_imgs[n], 4, NAVY)) for n, label in list(art.BADGES.items())[:3]],
        [(label, tile(badge_imgs[n], 4, NAVY)) for n, label in list(art.BADGES.items())[3:]],
        [(label.split(' (')[0] + ' 1x', tile(badge_imgs[n], 1, NAVY, 4)) for n, label in art.BADGES.items()]
        + [('fallback 1x', tile(art.badge_generic(), 1, NAVY, 4))],
    ], os.path.join(OUT, 'badges.png'), 'badges: 48x48, shown at 4x and 1x on the dialog navy'))

    if not reuse: paths.append(sheet([[(label + ' (3x)', tile(getattr(art, n)(), 3, NAVY, 0))]
                        for n, label in art.BANNERS.items()],
                       os.path.join(OUT, 'banners.png'), 'level banners: 256x64'))
    if not reuse: paths.append(sheet([[('title_art (3x)', tile(art.title_art(), 3, NAVY, 0))]],
                       os.path.join(OUT, 'title.png'), 'title scene: 256x96'))

    lineup = [(names[0] + ' (2x)', tile(getattr(art, names[0])(), 2, NAVY, 0))
              for names in art.CHARACTERS.values()]
    lineup.append(('sarah_photo (3x)', tile(art.sarah_photo(), 3, NAVY, 0)))
    paths.append(sheet([lineup], os.path.join(OUT, 'cast-lineup.png'), 'cast lineup on navy, all 192 px'))

    old, old_scale = previous_art()
    SIZE_NEW = art.linda_neutral().shape[0]
    rows = []
    for who, names in art.CHARACTERS.items():
        if who not in CHANGED: continue
        row = [('before: ' + n, tile(getattr(old, n)(), old_scale, PORTRAIT_BG)) for n in names
               if hasattr(old, n)]
        if row: rows.append(row)
        rows.append([('after: ' + n, tile(getattr(art, n)(), 384 // SIZE_NEW, PORTRAIT_BG)) for n in names])
    ps = old.sarah_photo()
    rows.append([('before: sarah_photo', tile(ps, 256 // ps.shape[0], CREAM)),
                 ('after: sarah_photo', tile(art.sarah_photo(), 4, CREAM))])
    paths.append(sheet(rows, os.path.join(OUT, 'before-after.png'),
                       'before (previous round) and after (this round), both at 4x'))
    return paths


if __name__ == '__main__':
    main()
