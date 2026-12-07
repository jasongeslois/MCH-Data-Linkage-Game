"""Measure each character's head silhouette against the proportion targets.

For each first-mood portrait (and Sarah's photo) this draws the sprite, takes
the skin silhouette of the face (the head shape the face kit drew, without
ears or neck) and the visible skin in the rendered image, and prints:

  width   face width at the eye line (the cheekbones), px
  height  hairline to chin bottom, px (the hairline is the first visible
          skin pixel going down the face's center column)
  ratio   width / height                       target 0.70-0.78
          (Brian and Sarah 0.80-0.84, approved by the presenter)
  jaw %   jaw corner row, as % of the height down from the hairline
          (first row below the eyes where the face is 2+ px narrower than
          at the cheekbones)                   target 75-80%
  chin    width of the chin's flat bottom row  target 10-12 men, 8-10 women
          (scaled by sprite size for Sarah's 64x64 photo: 5-7)

Usage: .venv/bin/python tools/pixelart/measure_faces.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import art_portraits  # noqa: E402
import face_kit  # noqa: E402
from face_kit import RAMPS  # noqa: E402

SPRITES = [('linda', 'linda_neutral', 'w'), ('brian', 'brian_eager', 'm'), ('robert', 'robert_neutral', 'm'),
           ('jessica', 'jessica_neutral', 'w'), ('sarah', 'sarah_photo', 'w')]


def measure(fn):
    face_kit.HEADS.clear()
    img = fn()
    h = face_kit.HEADS[-1]
    m = h.face_mask
    skin = set(RAMPS[h.skin][1:]) | {h.shade, h.crease}
    cx = h.cx
    hairline = next(y for y in range(m.shape[0]) if m[y, cx - 1] and img[y, cx - 1] in skin)
    rows = [y for y in range(m.shape[0]) if m[y].any()]
    chin = rows[-1]
    width = lambda y: int(m[y].sum())   # noqa: E731
    w_eye = width(h.eye_y)
    height = chin - hairline + 1
    corner = next(y for y in range(h.eye_y, chin + 1) if width(y) <= w_eye - 2)
    return dict(width=w_eye, height=height, ratio=w_eye / height,
                jaw=100 * (corner - hairline) / height, chin=width(chin))


def table():
    lines = ['| character | width | height | ratio | jaw % | chin flat | in target |',
             '|---|---|---|---|---|---|---|']
    ok_all = True
    for who, name, sex in SPRITES:
        r = measure(getattr(art_portraits, name))
        lo, hi = (10, 12) if sex == 'm' else (8, 10)
        if who == 'sarah': lo, hi = 5, 7
        rlo, rhi = (0.80, 0.84) if who in ('brian', 'sarah') else (0.70, 0.78)
        ok = rlo <= r['ratio'] <= rhi and 75 <= r['jaw'] <= 80 and lo <= r['chin'] <= hi
        ok_all &= ok
        lines.append(f"| {who} | {r['width']} | {r['height']} | {r['ratio']:.2f} | {r['jaw']:.0f}% | "
                     f"{r['chin']} | {'yes' if ok else 'NO'} |")
    return '\n'.join(lines), ok_all


if __name__ == '__main__':
    text, ok = table()
    print(text)
    sys.exit(0 if ok else 1)
