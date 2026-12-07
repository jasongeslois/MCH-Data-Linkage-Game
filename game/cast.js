/* The cast. Sprite values are names looked up in window.UM_SPRITES. A missing
 * sprite falls back to the character's first mood. alt gives each mood's
 * portrait label for screen readers (name, role and mood). ask names the moods
 * a dialogue question switches to: doubt after a miss, approve after the right
 * answer (both are existing moods). */
window.UM_CAST = {
  linda: {
    name: "Dr. Linda Jackson", role: "Title V Director",
    sprites: { neutral: "linda_neutral", skeptical: "linda_skeptical", approving: "linda_approving" },
    ask: { doubt: "skeptical", approve: "approving" },
    alt: {
      neutral: "Dr. Linda Jackson, Title V Director, looking neutral and attentive",
      skeptical: "Dr. Linda Jackson, Title V Director, looking skeptical, one eyebrow raised",
      approving: "Dr. Linda Jackson, Title V Director, smiling with approval"
    }
  },
  robert: {
    name: "Robert Nguyen", role: "Data Integration Lead",
    sprites: { neutral: "robert_neutral", wry: "robert_wry", aha: "robert_aha" },
    ask: { doubt: "wry", approve: "aha" },
    alt: {
      neutral: "Robert Nguyen, Data Integration Lead, looking neutral, gray-bearded, a pencil behind his ear, holding a mug that says JOIN ME",
      wry: "Robert Nguyen, Data Integration Lead, with a wry half smile and one eyebrow raised, holding his JOIN ME mug",
      aha: "Robert Nguyen, Data Integration Lead, with an aha look, brows up and mouth open, holding his JOIN ME mug"
    }
  },
  jessica: {
    name: "Jessica Ramirez", role: "Hospital Association Data Coordinator",
    sprites: { neutral: "jessica_neutral", convinced: "jessica_convinced", sheepish: "jessica_sheepish" },
    ask: { doubt: "neutral", approve: "convinced" },
    alt: {
      neutral: "Jessica Ramirez, Hospital Association Data Coordinator, looking neutral, holding a clipboard with a checklist",
      convinced: "Jessica Ramirez, Hospital Association Data Coordinator, looking convinced, with a small confident smile",
      sheepish: "Jessica Ramirez, Hospital Association Data Coordinator, looking sheepish, brows tilted up and cheeks flushed"
    }
  },
  brian: {
    name: "Brian Walker", role: "Communications",
    sprites: { eager: "brian_eager", impatient: "brian_impatient", gracious: "brian_gracious" },
    ask: { doubt: "impatient", approve: "gracious" },
    alt: {
      eager: "Brian Walker, Communications, looking eager, holding up a phone that shows a draft",
      impatient: "Brian Walker, Communications, looking impatient, brows lowered, phone tilted",
      gracious: "Brian Walker, Communications, smiling graciously, phone lowered"
    }
  }
};
