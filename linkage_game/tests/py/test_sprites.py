"""Sprite checks: sizes, encoding, mood stability, contrast, face proportions and the built sprites.js."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "pixelart"))
import art  # noqa: E402
import build_sprites  # noqa: E402
import measure_faces  # noqa: E402

PORTRAIT_BG = "#9FB4C7"
SPRITES_JS = ROOT / "game" / "sprites.js"
CAST_JS = ROOT / "game" / "cast.js"
MAX_JS_BYTES = 250 * 1024
# The forbidden-term pattern lives in the gitignored _dev/forbidden-terms.txt
# (kept out of shipped files); the term check is skipped when it is absent.
_TERMS = ROOT / "_dev" / "forbidden-terms.txt"
FORBIDDEN = (re.compile(_TERMS.read_text(encoding="utf-8").splitlines()[0], re.I)
             if _TERMS.exists() else None)

# Each character's moods; the first is the base the others are compared to.
MOODS = art.CHARACTERS
# The boxes each character's moods may change.
MOOD_BOXES = {"linda": ("FACE_BOX",), "brian": ("FACE_BOX", "PHONE_BOX"),
              "robert": ("FACE_BOX",), "jessica": ("FACE_BOX",)}
PORTRAITS = [n for m in MOODS.values() for n in m]


def expected_size(name):
    """(width, height) of each sprite."""
    if name == "title_art":
        return (256, 96)
    if name == "map_atlantis":
        return (256, 160)
    if name == "thanks_photo":
        return (216, 132)
    if name.startswith("banner_"):
        return (256, 64)
    if name.startswith("badge_"):
        return (48, 48)
    if name == "sarah_photo":
        return (64, 64)
    return (96, 96)


@pytest.fixture(scope="module")
def built():
    return build_sprites.build_all()


def test_names_cover_all_art():
    want = {*PORTRAITS, "sarah_photo", *art.BADGES, "badge_generic", *art.BANNERS, "title_art", "map_atlantis",
            "thanks_photo"}
    assert want == set(build_sprites.NAMES)


def test_mood_boxes_cover_every_character():
    assert set(MOOD_BOXES) == set(MOODS)


@pytest.mark.parametrize("name", build_sprites.NAMES)
def test_size_and_rows(built, name):
    rows = [build_sprites.decode_row(r) for r in built[name]["rows"]]
    assert len({len(r) for r in rows}) == 1, f"{name}: ragged rows"
    assert (len(rows[0]), len(rows)) == expected_size(name)


@pytest.mark.parametrize("name", build_sprites.NAMES)
def test_encoding_round_trips(built, name):
    """Decoding the run-length rows with the sprite's own palette gives the art back exactly."""
    spr = built[name]
    pal = spr["palette"]
    assert len(pal) <= len(build_sprites.CHARS)
    assert all(k in build_sprites.CHARS for k in pal)
    img = getattr(art, name)()
    for y, row in enumerate(spr["rows"]):
        plain = build_sprites.decode_row(row)
        got = [None if c == "." else pal[c] for c in plain]
        assert got == list(img[y]), f"{name}: row {y} differs"


def test_palette_chars_never_look_like_counts():
    assert "." not in build_sprites.CHARS
    assert not re.search(r"[0-9\"\\]", build_sprites.CHARS)
    assert len(set(build_sprites.CHARS)) == len(build_sprites.CHARS)


def test_decode_row():
    assert build_sprites.decode_row("a3.1b2c1") == "aaa.bbc"
    assert build_sprites.encode_row("aaa.bbc") == "a3.1b2c1"
    assert build_sprites.encode_row("." * 12) == ".12"


def test_rows_never_put_two_letters_together(built):
    """Every run writes its length, so the data can never spell a word by accident."""
    for name, spr in built.items():
        for row in spr["rows"]:
            assert not re.search(r"[A-Za-z]{2}", row), f"{name}: {row[:40]}"


@pytest.mark.parametrize("char", MOODS)
def test_moods_change_only_a_little(char):
    base = getattr(art, MOODS[char][0])()
    total = base.size
    for name in MOODS[char][1:]:
        img = getattr(art, name)()
        diff = int((img != base).sum())
        assert diff >= 10, f"{name}: mood barely differs ({diff} px)"
        assert diff < 0.15 * total, f"{name}: identity drifts ({diff} px)"


def _inside(boxes, x, y):
    return any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in boxes)


@pytest.mark.parametrize("char", MOODS)
def test_moods_change_only_face_and_phone(char):
    """Moods may change brows, eyes, mouth and cheeks (and Brian's phone), nothing else."""
    boxes = MOOD_BOXES[char]
    allowed = [getattr(art, b) for b in boxes]
    base = getattr(art, MOODS[char][0])()
    for name in MOODS[char][1:]:
        ys, xs = (getattr(art, name)() != base).nonzero()
        outside = [(int(x), int(y)) for x, y in zip(xs, ys) if not _inside(allowed, x, y)]
        assert not outside, f"{name} changes pixels outside {boxes}: {outside[:8]}"


def _lum(hexc):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def _contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


@pytest.mark.parametrize("name", PORTRAITS)
def test_portrait_outline_reads_on_background(name):
    """Every outline pixel against the portrait background is at least 3:1 (WCAG 1.4.11)."""
    img = getattr(art, name)()
    h, w = img.shape
    for y in range(h):
        for x in range(w):
            if img[y, x] is None:
                continue
            edge = any(not (0 <= y + dy < h and 0 <= x + dx < w) or img[y + dy, x + dx] is None
                       for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            # The bottom edge of the canvas is cropped, not an outline.
            if edge and y < h - 1 and 0 < x < w - 1:
                assert _contrast(img[y, x], PORTRAIT_BG) >= 3, f"{name} ({x},{y}) {img[y, x]}"


def test_face_proportions_in_target():
    text, ok = measure_faces.table()
    assert ok, text


def test_cast_uses_built_sprite_names():
    cast = CAST_JS.read_text(encoding="utf-8")
    for n in PORTRAITS:
        assert f'"{n}"' in cast


def test_sprites_js_is_current_and_clean():
    js = SPRITES_JS.read_text(encoding="utf-8")
    assert "window.UM_SPRITES" in js
    assert "UM_PALETTE" not in js
    assert ("TC" + "D_") not in js
    if FORBIDDEN is not None:
        assert not FORBIDDEN.search(js)
    assert js == build_sprites.render_js(), "game/sprites.js is stale: run build_sprites.py"


def test_sprites_js_is_small():
    assert SPRITES_JS.stat().st_size < MAX_JS_BYTES


# ---------------------------------------------------------------------------
# Level 2 map: sites, land and sea, ring contrast, generated block, alt text
# ---------------------------------------------------------------------------
import csv  # noqa: E402
import itertools  # noqa: E402

import art_scenes  # noqa: E402

STORY_JS = ROOT / "game" / "story.js"
FACILITIES = ROOT / "data" / "facilities.csv"
MARK_AMBER = "#E9A23B"     # the post-solve ring color in game/game.css
SITE_IDS = {f"H0{i}" for i in range(1, 10)} | {"BC1"}


def _facilities():
    with FACILITIES.open(encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["facility_id"] in SITE_IDS]


@pytest.fixture(scope="module")
def map_img():
    return art.map_atlantis()


def test_map_sites_are_the_facilities():
    assert set(art_scenes.MAP_SITES) == SITE_IDS
    assert {r["facility_id"] for r in _facilities()} == SITE_IDS


def test_map_sites_inside_the_map():
    for fid, (x, y) in art_scenes.MAP_SITES.items():
        assert isinstance(x, int) and isinstance(y, int), fid
        assert 6 <= x <= 256 - 1 - 6 and 6 <= y <= 160 - 1 - 6, (fid, x, y)


def test_map_sites_far_enough_apart():
    for (a, pa), (b, pb) in itertools.combinations(art_scenes.MAP_SITES.items(), 2):
        d = ((pa[0] - pb[0]) ** 2 + (pa[1] - pb[1]) ** 2) ** 0.5
        assert d >= 14, f"{a} and {b} are {d:.1f} px apart"


# Radius, in art pixels, of the smallest ring (16 px on the smallest map)
RING_FOOTPRINT = 3


def test_map_sites_on_land():
    """Each site's ring footprint lies on land (the icon pixel alone can't tell:
    an icon drawn in the sea would still not be a sea color)."""
    land = art_scenes.map_land()
    h, w = land.shape
    r = RING_FOOTPRINT
    for fid, (x, y) in art_scenes.MAP_SITES.items():
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx * dx + dy * dy <= r * r:
                    px, py = x + dx, y + dy
                    assert 0 <= px < w and 0 <= py < h and land[py, px], (fid, px, py)


def test_map_sites_in_their_regions():
    for r in _facilities():
        x, y = art_scenes.MAP_SITES[r["facility_id"]]
        assert art_scenes.map_region_at(x, y) == r["region"], r["facility_id"]


def test_map_regions_are_distinct():
    tones = list(art_scenes.MAP_REGION_TONES.values())
    assert len(art_scenes.MAP_REGION_TONES) == 6 and len(set(tones)) == 6


def test_map_palette_size(built):
    assert len(built["map_atlantis"]["palette"]) <= 91


def test_map_ring_contrast_on_land_and_sea():
    """The amber ring is at least 3:1 on every land and sea tone (WCAG 1.4.11)."""
    for c in (*art_scenes.MAP_LAND_TONES, *art_scenes.MAP_SEA_TONES):
        assert _contrast(MARK_AMBER, c) >= 3, c


def test_map_tones_cover_the_map(map_img):
    """The declared land and sea tones are most of the map (so the check above means something)."""
    tones = {c.lower() for c in (*art_scenes.MAP_LAND_TONES, *art_scenes.MAP_SEA_TONES)}
    px = [v.lower() for v in map_img.ravel()]
    assert sum(v in tones for v in px) >= 0.85 * len(px)


def test_story_map_sites_block_is_current():
    js = STORY_JS.read_text(encoding="utf-8")
    m = re.search(r"/\* BEGIN MAP SITES \*/\n(.*?)/\* END MAP SITES \*/", js, re.S)
    assert m, "story.js has no MAP SITES block"
    assert m.group(1) == build_sprites.render_sites_block(), "UM_MAP_SITES is stale: run build_sprites.py"
    assert "Placeholder" not in m.group(1)


def test_map_alt_text_names_no_facility():
    js = STORY_JS.read_text(encoding="utf-8")
    m = re.search(r'map_atlantis:\s*((?:"[^"]*"\s*\+?\s*)+)', js)
    assert m, "no alt text for map_atlantis"
    alt = "".join(re.findall(r'"([^"]*)"', m.group(1)))
    assert len(alt) > 60
    for r in _facilities():
        assert r["facility_id"] not in alt and r["facility_name"].lower() not in alt.lower()
    assert not re.search(r"\bH0\d|BC1", alt)
