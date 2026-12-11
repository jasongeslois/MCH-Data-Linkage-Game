"""The Unmatched: original pixel-art sprites, one function per sprite.

The sprites live in a few focused modules; this module gathers them so the
build and preview scripts can look any sprite up by name:

  art_portraits.py  portraits 96x96 (three moods each) and Sarah's photo 64x64
  art_badges.py     badges 48x48
  art_scenes.py     level banners 256x64, the Level 2 map 256x160
                    (and flat-painting helpers)
  art_title.py      the title scene 256x96
  art_thanks.py     the closing picture 216x132
  (face_kit.py holds the eyes, brows and mouths all portraits share)

Each mood changes only the brows, eyes, mouth and cheeks, inside FACE_BOX
(plus Brian's phone and the hand under it, inside PHONE_BOX).
"""
from art_portraits import (  # noqa: F401
    FACE_BOX, PHONE_BOX,
    linda_neutral, linda_skeptical, linda_approving,
    brian_eager, brian_impatient, brian_gracious,
    robert_neutral, robert_wry, robert_aha,
    jessica_neutral, jessica_convinced, jessica_sheepish,
    sarah_photo,
)
from art_badges import (  # noqa: F401
    badge_join_inspector, badge_leftover_hunter, badge_key_reader, badge_link_smith,
    badge_defensible_number, badge_plot_twist, badge_generic,
)
from art_scenes import (  # noqa: F401
    banner_l1, banner_l2, banner_l3, banner_l4, banner_l5,
    map_atlantis,
)
from art_title import title_art  # noqa: F401
from art_thanks import thanks_photo  # noqa: F401

CHARACTERS = {
    'linda': ['linda_neutral', 'linda_skeptical', 'linda_approving'],
    'brian': ['brian_eager', 'brian_impatient', 'brian_gracious'],
    'robert': ['robert_neutral', 'robert_wry', 'robert_aha'],
    'jessica': ['jessica_neutral', 'jessica_convinced', 'jessica_sheepish'],
}
BADGES = {
    'badge_join_inspector': 'Join Inspector',
    'badge_leftover_hunter': 'Leftover Hunter',
    'badge_key_reader': 'Key Reader',
    'badge_link_smith': 'Link Smith',
    'badge_defensible_number': 'Defensible Number',
    'badge_plot_twist': 'Plot Twist (bonus)',
}
BANNERS = {
    'banner_l1': 'Level 1: Recreate the Number',
    'banner_l2': "Level 2: Who Didn't Match?",
    'banner_l3': 'Level 3: Inspect the Keys',
    'banner_l4': 'Level 4: Repair the Link',
    'banner_l5': 'Level 5: Report to the Director',
}
