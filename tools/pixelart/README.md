# Pixel-art pipeline

Draws sprites from simple shapes, then auto-shades, auto-outlines and
quantizes them to ramp palettes. `build_sprites.py` writes them to
`game/sprites.js`, which `game/game.js` draws as SVG.

| File | Purpose |
|---|---|
| `pixgen.py` | The pipeline: `Canvas` (ellipse, rect, poly, line, px, clip, mask, `style()` for per-material shading options), `render()`, `to_rows()`, `save_png()`, plus `compose`, `place`, `ring`, `bayer` and the tiny font. Material ramps in `RAMPS` (outline, deep, dark, base, light; light from the top left, selective lighter outline on lit edges), flat detail colors in `FLAT` or any `'#rrggbb'`. |
| `art.py` | Gathers every sprite by name, plus `FACE_BOX`/`PHONE_BOX` and the name lists the preview uses. |
| `art_portraits.py` | Portraits 96x96 (Linda, Brian, Robert, Jessica; three moods each) from one shared face kit, and Sarah's photo 64x64. Moods change only pixels inside `FACE_BOX` (Brian's phone also inside `PHONE_BOX`). |
| `art_badges.py` | Badges 48x48: one medal, a distinct icon each, plus the `badge_generic` fallback. |
| `face_kit.py` | The face kit every portrait shares: head silhouette (cheekbones, jaw corner, flat chin), real-head proportions, curve-drawn eyes, brows and mouths, nose, ears, age lines, fingers. |
| `art_scenes.py` | Level banners 256x64 (`banner_l1`..`banner_l5`), the Level 2 map 256x160 (`map_atlantis`, with its facility sites in `MAP_SITES`, region tones and the land and sea tones the post-solve ring is checked against) and the flat-painting helpers. |
| `art_title.py` | The title scene 256x96 (`title_art`). |
| `art_thanks.py` | The closing picture 216x132 (`thanks_photo`): the MCH R User Group co-leads in a taped photo print, shown at the end of the ending page. |
| `measure_faces.py` | Prints each face's width, height, ratio, jaw-corner height and chin width against the proportion targets. |
| `preview.py` | Contact sheets for review in `_dev/art-preview/v6/` (gitignored): one per character (4x, 2x, 1x), badges, banners, title, a cast lineup, and a before/after against the last committed art; plus `_dev/art-preview/map/` with the map at 4x and with a mark on every site. |
| `build_sprites.py` | Regenerates `game/sprites.js` from `art.py`. Each sprite gets its own palette (one character per color) and run-length rows (`"a3.1b2c1"` = `aaa.bbc`, `.` = transparent). `NAMES` lists the sprites to include: every portrait, Sarah's photo, the badges, the banners, the title, the map and the closing picture. It also rewrites the `UM_MAP_SITES` block in `game/story.js` (between `/* BEGIN MAP SITES */` and `/* END MAP SITES */`) from `art_scenes.MAP_SITES`, so the engine's marks follow the art. |

Requires Python 3 with numpy and Pillow (Playwright is only for preview
screenshots). One-time setup, from the project root:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

After editing `art.py`, rebuild the game sprites:

```bash
.venv/bin/python tools/pixelart/build_sprites.py   # writes game/sprites.js and the UM_MAP_SITES block in game/story.js
.venv/bin/python tools/pixelart/preview.py         # writes _dev/art-preview/v6/*.png and map/*.png
```

`tests/py/test_sprites.py` checks sizes, that the encoding round-trips, mood
stability (moods change only `FACE_BOX`/`PHONE_BOX`), outline contrast on the
portrait background, the face proportions from `measure_faces.py`, and that
`game/sprites.js` is up to date and under 250 KB.
