// Every mood of every drawn character has alt text naming the character and the
// mood, and every badge, the photo and the title scene have alt text.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

const ctx = { window: {} };
vm.createContext(ctx);
for (const f of ["game/sprites.js", "game/cast.js", "game/story.js"]) {
  vm.runInContext(readFileSync(new URL(`../../${f}`, import.meta.url), "utf8"), ctx);
}
const { UM_CAST: cast, UM_SPRITES: sprites, UM_ART_ALT: artAlt } = ctx.window;

// Characters whose portraits are drawn
const drawn = Object.entries(cast).filter(([, who]) =>
  Object.values(who.sprites || {}).some((name) => sprites[name]));

test("the whole cast is drawn", () => {
  assert.deepEqual(drawn.map(([id]) => id).sort(), ["brian", "jessica", "linda", "robert"]);
});

test("Robert and Jessica have their names, roles and moods", () => {
  assert.equal(cast.robert.name, "Robert Nguyen");
  assert.equal(cast.robert.role, "Data Integration Lead");
  assert.deepEqual(Object.keys(cast.robert.sprites), ["neutral", "wry", "aha"]);
  assert.equal(cast.jessica.name, "Jessica Ramirez");
  assert.equal(cast.jessica.role, "Hospital Association Data Coordinator");
  assert.deepEqual(Object.keys(cast.jessica.sprites), ["neutral", "convinced", "sheepish"]);
});

for (const [id, who] of drawn) {
  for (const [mood, name] of Object.entries(who.sprites)) {
    test(`${id} ${mood} is drawn and has alt text`, () => {
      assert.ok(sprites[name], `missing sprite ${name}`);
      const alt = who.alt && who.alt[mood];
      assert.equal(typeof alt, "string");
      assert.ok(alt.includes(who.name), alt);
      assert.ok(alt.includes(who.role), alt);
      // a word built on the mood's stem, e.g. "approval" for approving
      assert.ok(alt.toLowerCase().includes(mood.slice(0, 6)), alt);
    });
  }
}

const badges = Object.keys(sprites).filter((n) => n.startsWith("badge_"));

test("all six badges and the fallback are drawn", () => {
  assert.equal(badges.length, 7);
  assert.ok(badges.includes("badge_generic"));
});

for (const name of [...badges, "sarah_photo", "title_art", "thanks_photo"]) {
  test(`${name} has alt text`, () => {
    assert.equal(typeof artAlt[name], "string");
    assert.ok(artAlt[name].length > 20, artAlt[name]);
  });
}

test("each level has a banner", () => {
  for (let i = 1; i <= 5; i++) assert.ok(sprites[`banner_l${i}`], `banner_l${i}`);
});

// Dialogue questions switch the portrait to a doubtful mood after a miss and
// an approving one after the right answer, using moods that are already drawn.
for (const [id, who] of Object.entries(cast)) {
  test(`${id} has ask moods that are among its sprites`, () => {
    assert.ok(who.ask, `${id} has no ask moods`);
    for (const key of ["doubt", "approve"]) {
      assert.equal(typeof who.ask[key], "string", `${id} ask.${key}`);
      assert.ok(Object.hasOwn(who.sprites, who.ask[key]), `${id} ask.${key} = ${who.ask[key]}`);
    }
  });
}

test("ask moods follow the design", () => {
  const moods = Object.fromEntries(Object.entries(cast).map(([id, who]) => [id, who.ask && { ...who.ask }]));
  assert.deepEqual(JSON.parse(JSON.stringify(moods)), {
    linda: { doubt: "skeptical", approve: "approving" },
    robert: { doubt: "wry", approve: "aha" },
    brian: { doubt: "impatient", approve: "gracious" },
    jessica: { doubt: "neutral", approve: "convinced" }
  });
});
