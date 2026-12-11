/* Answer normalization and hashing. Must match tools/answers_lib.py exactly. */
(function (root, factory) {
  var api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.UM_ANSWER = api;
})(typeof window !== "undefined" ? window : globalThis, function () {
  "use strict";
  var WS = "[ \\t\\n\\r\\f\\v\\u00a0]";  // one explicit set, identical to tools/answers_lib.py
  var WS_TRIM = new RegExp("^" + WS + "+|" + WS + "+$", "g");
  var WS_ALL = new RegExp(WS + "+", "g");
  var NUM = /^-?[0-9]+(\.[0-9]+)?$/;

  function trimZeros(s) {
    return s.indexOf(".") >= 0 ? s.replace(/0+$/, "").replace(/\.$/, "") : s;
  }
  function number(s) {
    s = s.replace(/[ ,]/g, "").replace(/^(-?)(\.[0-9]+)$/, "$10$2");
    return NUM.test(s) ? trimZeros(s.replace(/^(-?)0+(?=[0-9])/, "$1")) : s;
  }
  // Multiply a non-negative decimal string by 100 by shifting the point.
  function times100(s) {
    var parts = s.split(".");
    var frac = (parts[1] || "") + "00";
    var out = parts[0] + frac.slice(0, 2) + (frac.length > 2 ? "." + frac.slice(2) : "");
    out = out.replace(/^0+(?=\d)/, "");
    return trimZeros(out);
  }
  function isBetween0And1(s) {
    return /^0(\.[0-9]+)?$/.test(s) && /[1-9]/.test(s);
  }

  // Round a canonical decimal string to `d` places, half away from zero, on
  // the digits themselves (no binary floats). Non-numbers pass through.
  function roundTo(s, d) {
    if (!NUM.test(s)) return s;
    var neg = s.charAt(0) === "-";
    if (neg) s = s.slice(1);
    var parts = s.split("."), ip = parts[0], fp = parts[1] || "";
    if (fp.length <= d) return (neg && s !== "0" ? "-" : "") + s;
    var digits = (ip + fp.slice(0, d)).split("");
    if (fp.charAt(d) >= "5") {
      var k = digits.length - 1;
      while (k >= 0 && digits[k] === "9") { digits[k] = "0"; k--; }
      if (k < 0) digits.unshift("1"); else digits[k] = String(Number(digits[k]) + 1);
    }
    var cut = digits.length - d;
    var out = digits.slice(0, cut).join("") + (d > 0 ? "." + digits.slice(cut).join("") : "");
    out = trimZeros(out).replace(/^0+(?=[0-9])/, "");
    return (neg && out !== "0" ? "-" : "") + out;
  }

  function checkDecimals(decimals) {
    if (decimals === undefined || decimals === null) return null;
    if (typeof decimals !== "number" || !Number.isInteger(decimals) || decimals < 0) {
      throw new Error("decimals must be a whole number, 0 or more");
    }
    return decimals;
  }

  // decimals (optional, number and percent modes): round to that many places
  // after any percent scaling. Leave it out for exact matching.
  function normalizeAnswer(raw, mode, decimals) {
    var d = checkDecimals(decimals);
    var s = String(raw).replace(WS_TRIM, "").toLowerCase();
    if (mode === "text") return s;
    if (mode === "number") {
      s = number(s);
      return d === null ? s : roundTo(s, d);
    }
    if (mode === "percent") {
      var hadPct = s.slice(-1) === "%";
      if (hadPct) s = s.slice(0, -1);
      s = number(s);
      if (!hadPct && NUM.test(s) && isBetween0And1(s)) s = times100(s);
      return d === null ? s : roundTo(s, d);
    }
    if (mode === "sorted-list") {
      // Empty and repeated items are dropped: "A, B, A" is "A,B"
      var items = String(raw).toUpperCase().replace(WS_ALL, "").split(",")
        .filter(function (x, i, a) { return x !== "" && a.indexOf(x) === i; });
      items.sort(function (a, b) { return a < b ? -1 : a > b ? 1 : 0; });
      return items.join(",");
    }
    throw new Error("unknown mode: " + mode);
  }

  function sha256Hex(text) {
    var c = globalThis.crypto;
    if (!c || !c.subtle) return Promise.resolve(null);
    return c.subtle.digest("SHA-256", new TextEncoder().encode(text)).then(function (buf) {
      return Array.prototype.map.call(new Uint8Array(buf), function (b) {
        return b.toString(16).padStart(2, "0");
      }).join("");
    });
  }

  function checkAnswer(raw, spec) {
    var normalized = normalizeAnswer(raw, spec.mode, spec.decimals);
    if (normalized === "") return Promise.resolve({ status: "empty", normalized: normalized });
    return sha256Hex(spec.salt + normalized).then(function (h) {
      if (h === null) return { status: "unsupported", normalized: normalized };
      if (h === spec.hash) return { status: "correct", normalized: normalized };
      var res = { status: "wrong", normalized: normalized };
      if (spec.wrong && Object.prototype.hasOwnProperty.call(spec.wrong, h)) res.message = spec.wrong[h];
      if (spec.mode !== "sorted-list" || !spec.items) return res;
      // Partial credit: how many of the distinct typed items are right.
      var typed = normalized.split(",").filter(function (x, i, a) { return a.indexOf(x) === i; });
      return Promise.all(typed.map(function (it) { return sha256Hex(spec.salt + "item:" + it); }))
        .then(function (hs) {
          res.partial = {
            right: hs.filter(function (x) { return spec.items.indexOf(x) >= 0; }).length,
            typed: typed.length,
            total: spec.items.length
          };
          return res;
        });
    });
  }

  return { normalizeAnswer: normalizeAnswer, sha256Hex: sha256Hex, checkAnswer: checkAnswer };
});
