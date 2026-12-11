import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
const require = createRequire(import.meta.url);
const { normalizeAnswer, sha256Hex, checkAnswer } = require("../../game/answer.js");
const vectors = JSON.parse(readFileSync(new URL("../answer_vectors.json", import.meta.url)));

for (const v of vectors) {
  if (v.mode) {
    test(`normalize ${v.mode} ${JSON.stringify(v.raw)} decimals=${v.decimals}`, () => {
      assert.equal(normalizeAnswer(v.raw, v.mode, v.decimals), v.normalized);
    });
  } else if (v.item !== undefined) {
    test(`item hash ${v.salt}${v.item}`, async () => {
      assert.equal(await sha256Hex(v.salt + "item:" + v.item), v.hash);
    });
  } else {
    test(`hash ${v.salt}${v.normalized}`, async () => {
      assert.equal(await sha256Hex(v.salt + v.normalized), v.hash);
    });
  }
}

const salt = "test-salt:";
const hv = (n) => vectors.find((v) => v.salt === salt && v.normalized === n).hash;
const spec = { salt, mode: "percent", hash: hv("42"), wrong: { [hv("1234")]: "Close, check the denominator." } };

test("checkAnswer correct", async () => {
  const r = await checkAnswer(" 0.42 ", spec);
  assert.equal(r.status, "correct");
  assert.equal(r.normalized, "42");
});
test("checkAnswer empty", async () => {
  assert.equal((await checkAnswer("   ", spec)).status, "empty");
});
test("checkAnswer known wrong", async () => {
  const r = await checkAnswer("1,234", spec);
  assert.equal(r.status, "wrong");
  assert.equal(r.message, "Close, check the denominator.");
});
test("checkAnswer other wrong", async () => {
  const r = await checkAnswer("7", spec);
  assert.equal(r.status, "wrong");
  assert.equal(r.message, undefined);
});

const dspec = { ...spec, decimals: 0 };
test("checkAnswer rounds unrounded input when decimals is set", async () => {
  for (const raw of ["0.4207", "42.07", "0.415", "42.49%"]) {
    const r = await checkAnswer(raw, dspec);
    assert.equal(r.status, "correct", raw);
    assert.equal(r.normalized, "42");
  }
});
test("checkAnswer without decimals keeps exact matching", async () => {
  assert.equal((await checkAnswer("0.4207", spec)).status, "wrong");
});
test("checkAnswer wrong-value hashes use the decimals rule", async () => {
  const r = await checkAnswer("1234.4", { ...dspec, mode: "number" });
  assert.equal(r.message, "Close, check the denominator.");
});
test("normalizeAnswer rejects bad decimals", () => {
  for (const d of [-1, 1.5, "2", NaN]) assert.throws(() => normalizeAnswer("4", "number", d));
});
test("decimals is ignored for text and list modes", () => {
  assert.equal(normalizeAnswer(" A.55 ", "text", 0), "a.55");
  assert.equal(normalizeAnswer("b,a", "sorted-list", 0), "A,B");
});

test("partial counts distinct items", async () => {
  const ih = (i) => vectors.find((v) => v.salt === "t:" && v.item === i).hash;
  const lspec = { salt: "t:", mode: "sorted-list", hash: "x", wrong: {}, items: [ih("H01"), ih("H03")] };
  const cases = [
    ["H01,H02", { right: 1, typed: 2, total: 2 }],
    ["h01, H01", { right: 1, typed: 1, total: 2 }],
    ["H07,H08,H09", { right: 0, typed: 3, total: 2 }],
  ];
  for (const [raw, want] of cases) {
    const r = await checkAnswer(raw, lspec);
    assert.equal(r.status, "wrong", raw);
    assert.deepEqual(r.partial, want, raw);
  }
});
test("a repeated item doesn't stop a right list answer", async () => {
  const ih = (i) => vectors.find((v) => v.salt === "t:" && v.item === i).hash;
  const correct = await sha256Hex("t:H01,H03");
  const lspec = { salt: "t:", mode: "sorted-list", hash: correct, wrong: {}, items: [ih("H01"), ih("H03")] };
  for (const raw of ["H01,H03,H01", "h03, H03, h01"]) {
    const r = await checkAnswer(raw, lspec);
    assert.equal(r.status, "correct", raw);
    assert.equal(r.normalized, "H01,H03");
  }
});
test("IDs not split by commas read as one item", async () => {
  const ih = (i) => vectors.find((v) => v.salt === "t:" && v.item === i).hash;
  const lspec = { salt: "t:", mode: "sorted-list", hash: "x", wrong: {}, items: [ih("H01"), ih("H03")] };
  for (const raw of ["H01 H03", "H01;H03", "H01 and H03"]) {
    const r = await checkAnswer(raw, lspec);
    assert.deepEqual(r.partial, { right: 0, typed: 1, total: 2 }, raw);
  }
});
test("partial is absent for the correct answer, other modes and specs without items", async () => {
  const ih = (i) => vectors.find((v) => v.salt === "t:" && v.item === i).hash;
  const items = [ih("H01"), ih("H03")];
  const correct = await sha256Hex("t:H01,H03");
  const ok = await checkAnswer("H03,H01", { salt: "t:", mode: "sorted-list", hash: correct, wrong: {}, items });
  assert.equal(ok.status, "correct");
  assert.equal("partial" in ok, false);
  const bare = await checkAnswer("H01", { salt: "t:", mode: "sorted-list", hash: correct, wrong: {} });
  assert.equal("partial" in bare, false);
  const num = await checkAnswer("7", { ...spec, items });
  assert.equal("partial" in num, false);
});
