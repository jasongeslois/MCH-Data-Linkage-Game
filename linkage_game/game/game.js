/* =============================================================================
 * The Unmatched: game-feel layer
 *
 * Turns plain Quarto divs into game components. Every component is
 * progressive enhancement: without JavaScript, the story text still reads
 * top to bottom and the R exercises still work.
 *
 *   .um-hud        Case progress bar (level, badges, Presenter view, reset) with
 *                  the level menu as its second row (nav "Levels": Title, 1 to
 *                  5, Ending). The menu links to every page at any time; each
 *                  numbered link also shows that level's state (solved,
 *                  skipped, not solved yet).
 *   .um-menubar    Title page: a bar that holds only the level menu
 *   .um-dialogue   Character dialogue, one line at a time
 *   .um-ask        Last child of a .um-dialogue: a three-choice question on the
 *                  dialogue's last panel. Misses cross out a choice and show its
 *                  hint; the right answer is saved (progress.asked) and never
 *                  touches levels, badges, report boxes or the board.
 *   .um-report     Answer box: salted-hash check, badge, evidence, on-solve scene.
 *                  After 3 wrong tries a "Skip and continue" button marks the
 *                  level skipped: on-solve scene shown, no badge, no answer.
 *                  A link to #um-report-N lands on the box, input focused.
 *   .um-where      Inside .um-report: where-to-look help, shown after 2 wrong tries
 *   .um-board      Case board: theory sticky notes, evidence cards, pinned photo
 *   .um-viewer     CRT "Record Viewer" bezel around real text (code, tables)
 *   .um-linkage    Markdown table of record pairs, drawn as strips that link;
 *                  a no-match pair keeps its birth (labeled kept)
 *   .um-flow       Births bar sketch: a list of [label]{.um-flow-bar data-smm
 *                  data-lost} items, each with a sentence, drawn as bars with a
 *                  legend. Widths are made-up sketch numbers, never real ones.
 *   .um-keycompare Two stored keys compared: .um-kc-chars lines the two values
 *                  up one character per box; .um-kc-parts colors a date's parts
 *   .um-fanout     One birth, two stays: a joined-rows table drawn as strips
 *                  that fan out, with a toggle that leaves the extra rows out
 *   .um-title      Title screen art above a real h1 and subtitle
 *   .um-banner     Decorative level banner art (data-level="1" draws banner_l1)
 *   .um-answer     Inline span with data-level="N": "?" until level N is solved,
 *                  then the player's answer (also inside on-solve dialogue)
 *   .um-map        Level map art above a visible facility table; post-solve marks
 *   .um-bonus      Wraps a quarto-live exercise; a correct grade awards a bonus badge
 *   .um-next       Link to the next level ("Next: Level 3, Inspect the Keys ▶")
 *   .um-prevnext   Bottom of a page: a list of two plain links (a.um-pn-prev,
 *                  a.um-pn-next) drawn as the always-shown "previous level /
 *                  next level" row (nav "Previous and next level")
 *   .um-levels     Title-page level list: marks each solved level ✓ "(solved)",
 *                  each skipped level "(skipped)"
 *   .um-ending-status  Ending page line: "Solve all five levels..." until all are
 *                  solved, with links back to any skipped levels' report boxes
 *   .um-ending-closed  Hidden until all five levels are solved (shown without JS)
 *
 * Security: no user input is ever inserted as HTML. Answers are compared as
 * salted SHA-256 hashes. Progress lives in this browser only (localStorage),
 * wrapped in try/catch so private windows still work.
 * ========================================================================== */
(function () {
  "use strict";

  const SPR = window.UM_SPRITES || {};
  const SVG_NS = "http://www.w3.org/2000/svg";
  const STORE_KEY = "um:the-unmatched:v1";
  const PRESENTER_KEY = "um:presenter";
  const TOTAL_LEVELS = 5;
  const reduceMotion = window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Unknown speakers fall back to a plain nameplate with no portrait.
  const CHARACTERS = window.UM_CAST || {};

  // ---------------------------------------------------------------------------
  // Small helpers
  // ---------------------------------------------------------------------------
  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined) continue;
      if (k === "text") node.textContent = v;
      else if (k === "class") node.className = v;
      else node.setAttribute(k, v);
    }
    (children || []).forEach(c => c && node.appendChild(c));
    return node;
  }

  function attr(node, name) {
    // Pandoc writes custom attributes as data-*; accept either form.
    return node.getAttribute("data-" + name) ?? node.getAttribute(name);
  }

  function svgEl(tag, attrs) {
    const node = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) node.setAttribute(k, v);
    return node;
  }

  // A sprite is { palette: { char: "#rrggbb" }, rows: [...] }. Each row is a
  // list of runs: one palette character ('.' = transparent) and its length,
  // so "a3.1b2c1" is aaa, one clear pixel, bb, c (see build_sprites.py).
  const RUN = /([^0-9])([0-9]+)/g;
  function rowRuns(row) {
    const runs = [];
    for (const m of row.matchAll(RUN)) runs.push([m[1], Number(m[2])]);
    return runs;
  }

  function spriteSize(spr) {
    return { w: rowRuns(spr.rows[0]).reduce((n, r) => n + r[1], 0), h: spr.rows.length };
  }

  // Draw a sprite into an SVG group: one <rect> per run, which keeps the DOM small.
  function drawRows(group, spr) {
    const pal = spr.palette || {};
    spr.rows.forEach((row, y) => {
      let x = 0;
      for (const [c, run] of rowRuns(row)) {
        if (c !== "." && pal[c]) {
          group.appendChild(svgEl("rect", {
            x, y, width: run + 0.02, height: 1.02, fill: pal[c]
          }));
        }
        x += run;
      }
    });
  }

  // Alt text for art outside the dialogue (window.UM_ART_ALT, from story.js)
  function artAlt(name) {
    const alts = window.UM_ART_ALT || {};
    return typeof alts[name] === "string" ? alts[name] : null;
  }

  function sprite(name, label, scale) {
    const spr = SPR[name];
    if (!spr || !Array.isArray(spr.rows) || !spr.rows.length) {
      // No art yet: an empty, labeled placeholder keeps the alt text available.
      const ph = el("span", { class: "um-sprite um-sprite-missing" });
      if (label) { ph.setAttribute("role", "img"); ph.setAttribute("aria-label", label); }
      else ph.setAttribute("aria-hidden", "true");
      return ph;
    }
    const { w, h } = spriteSize(spr), s = scale || 4;
    const svg = svgEl("svg", {
      viewBox: `0 0 ${w} ${h}`, width: w * s, height: h * s,
      "shape-rendering": "crispEdges", class: "um-sprite"
    });
    if (label) {
      svg.setAttribute("role", "img");
      svg.setAttribute("aria-label", label);
    } else {
      svg.setAttribute("aria-hidden", "true");
      svg.setAttribute("focusable", "false");
    }
    drawRows(svg, spr);
    return svg;
  }

  // ---------------------------------------------------------------------------
  // Progress (per-browser convenience only)
  // ---------------------------------------------------------------------------
  let storageBlocked = false;

  function loadProgress() {
    try {
      const raw = window.localStorage.getItem(STORE_KEY);
      const data = raw ? JSON.parse(raw) : null;
      if (data && typeof data === "object" && data.levels) {
        // Saves from before bonus badges have no bonus field
        if (!data.bonus || typeof data.bonus !== "object" || Array.isArray(data.bonus)) data.bonus = {};
        // ...and saves from before dialogue questions have no asked field
        if (!data.asked || typeof data.asked !== "object" || Array.isArray(data.asked)) data.asked = {};
        return data;
      }
    } catch (e) { storageBlocked = true; }   // storage blocked or corrupt
    return { levels: {}, bonus: {}, asked: {} };
  }

  function saveProgress(p) {
    try { window.localStorage.setItem(STORE_KEY, JSON.stringify(p)); }
    catch (e) { storageBlocked = true; }
  }

  let progress = loadProgress();

  // Saved progress can change behind this page's back: another tab saves (a
  // `storage` event), or the Back button brings this page out of the browser's
  // back/forward cache as it was (`pageshow` with `persisted`). Either way,
  // read the save again and redraw, so the menu is current and the next save
  // from this page does not write old progress over newer.
  function reloadProgress() {
    progress = loadProgress();
    refreshAll();
  }
  window.addEventListener("storage", e => {
    // key is null when the whole store was cleared
    if (e.key === STORE_KEY || e.key === null) reloadProgress();
  });
  window.addEventListener("pageshow", e => { if (e.persisted) reloadProgress(); });

  function solvedCount() {
    return Object.values(progress.levels).filter(l => l && l.solved).length;
  }

  function isSolved(level) {
    const lv = progress.levels[level];
    return !!(lv && lv.solved);
  }

  // A skipped level: { skipped: true, at }. It has no answer and no badge; a
  // later correct answer replaces it with the usual solved entry.
  function isSkipped(level) {
    const lv = progress.levels[level];
    return !!(lv && lv.skipped && !lv.solved);
  }

  function skippedLevels() {
    return Object.keys(progress.levels).map(Number)
      .filter(n => Number.isInteger(n) && n >= 1 && n <= TOTAL_LEVELS && isSkipped(n)).sort((a, b) => a - b);
  }

  // ---------------------------------------------------------------------------
  // HUD
  // ---------------------------------------------------------------------------
  const huds = [];

  // One persistent live region per HUD, made once and kept in place (only its
  // text changes), so screen readers announce the change instead of seeing a
  // brand-new element.
  const hudStatuses = new WeakMap();
  function hudStatus(hud) {
    let n = hudStatuses.get(hud);
    if (!n) {
      n = el("span", { class: "um-hud-item um-hud-warn", role: "status" });
      hudStatuses.set(hud, n);
    }
    return n;
  }

  // Presenter view: larger type for screen sharing, remembered per browser.
  function presenterOn() {
    return document.documentElement.classList.contains("um-presenter");
  }

  function setPresenter(on) {
    document.documentElement.classList.toggle("um-presenter", on);
    try { window.localStorage.setItem(PRESENTER_KEY, on ? "1" : "0"); } catch (e) { /* not saved */ }
    document.querySelectorAll(".um-presenter-btn").forEach(b => b.setAttribute("aria-pressed", String(on)));
  }

  // One persistent button per HUD.
  const hudPresenterBtns = new WeakMap();
  function hudPresenter(hud) {
    let b = hudPresenterBtns.get(hud);
    if (!b) {
      b = el("button", { type: "button", class: "um-btn um-btn-ghost um-presenter-btn", text: "Presenter view",
        title: "Larger text for screen sharing. In Presenter view, press N for the next section and P for the previous one." });
      b.addEventListener("click", () => setPresenter(!presenterOn()));
      hudPresenterBtns.set(hud, b);
    }
    b.setAttribute("aria-pressed", String(presenterOn()));
    return b;
  }

  // Level menu: links to the title page, each level and the ending, always
  // available (never gated by progress). The numbered links are the progress
  // squares: each one's look and accessible name carry that level's state.
  // One persistent menu per host, updated in place, so a focused link keeps
  // focus when progress changes. `here` is "title", a level number or "ending".
  const levelMenus = new WeakMap();
  function levelMenu(host, here) {
    let menu = levelMenus.get(host);
    if (!menu) {
      const link = (href, text, key) => {
        const a = el("a", { href: siteOffset() + href, text });
        if (key === here) a.setAttribute("aria-current", "page");
        return a;
      };
      const title = link("index.html", "Title", "title");
      title.className = "um-menu-page";
      title.setAttribute("aria-label", "Title page");
      const ending = link("ending.html", "Ending", "ending");
      ending.className = "um-menu-page";
      ending.setAttribute("aria-label", "Ending");
      const levels = [];
      for (let i = 1; i <= TOTAL_LEVELS; i++) levels.push(link(`levels/level-${i}.html`, String(i), i));
      menu = { levels, nav: el("nav", { class: "um-levelmenu", "aria-label": "Levels" }, [title, ...levels, ending]) };
      levelMenus.set(host, menu);
    }
    menu.levels.forEach((a, idx) => {
      const i = idx + 1;
      a.className = "um-pip" + (isSolved(i) ? " is-on" : isSkipped(i) ? " is-skipped" : "");
      a.setAttribute("aria-label",
        `Level ${i}, ${isSolved(i) ? "solved" : isSkipped(i) ? "skipped" : "not solved yet"}`);
    });
    return menu.nav;
  }

  // The title page has no HUD: its bar holds only the menu.
  const menuBars = [];
  function renderMenuBar(bar) {
    const nav = levelMenu(bar, "title");
    if (nav.parentNode !== bar) bar.replaceChildren(nav);
    bar.classList.add("is-ready");
  }

  // The HUD is built once and updated in place, so a focused menu link or
  // button keeps keyboard focus when progress changes.
  const hudParts = new WeakMap();
  function buildHud(hud) {
    // A HUD without data-level (the ending page) names no level
    const level = Number(attr(hud, "level")) || null;
    const reset = el("button", { type: "button", class: "um-btn um-btn-ghost", text: "Reset" });
    reset.addEventListener("click", () => {
      if (window.confirm("Reset your case progress in this browser?")) {
        progress = { levels: {}, bonus: {}, asked: {} };
        saveProgress(progress);
        window.location.reload();
      }
    });
    const parts = {
      level,
      found: el("span", { class: "visually-hidden" }),
      badges: el("span", { class: "um-hud-item" })
    };
    hud.setAttribute("role", "region");
    hud.setAttribute("aria-label", "Case progress");
    hud.replaceChildren(
      el("span", { class: "um-hud-title", text: "The Unmatched" }),
      el("span", { class: "um-hud-item", text: level ? `Level ${level}/${TOTAL_LEVELS}` : "Ending" }),
      parts.badges,
      el("span", { class: "um-hud-actions" }, [hudPresenter(hud), reset]),
      // The menu is the bar's second row, so it comes last here too: Tab
      // order follows what is on screen.
      el("div", { class: "um-hud-menu" }, [levelMenu(hud, level || "ending"), parts.found]),
      hudStatus(hud)
    );
    hudParts.set(hud, parts);
    return parts;
  }

  function renderHud(hud) {
    const parts = hudParts.get(hud) || buildHud(hud);
    const solved = solvedCount();
    const skipped = skippedLevels().length;
    const badges = Object.values(progress.levels).filter(l => l && l.badge).length +
      Object.values(progress.bonus).filter(b => b && b.badge).length;
    levelMenu(hud, parts.level || "ending");
    parts.found.textContent = `Evidence: ${solved} of ${TOTAL_LEVELS} found` + (skipped ? `, ${skipped} skipped` : "");
    parts.badges.textContent = `Badges ${badges}`;
    hudPresenter(hud);
    hudStatus(hud).textContent = storageBlocked ? "Progress won't be saved in this browser." : "";
  }

  // ---------------------------------------------------------------------------
  // Dialogue
  // ---------------------------------------------------------------------------
  function initDialogue(box) {
    const who = CHARACTERS[attr(box, "speaker")] || null;
    const lines = Array.from(box.children).filter(n => n.tagName === "P");
    if (!lines.length) return;

    // Per-line mood: a leading .um-mood span switches the portrait from that line on.
    const baseMood = attr(box, "mood");
    const lineMoods = lines.map(p => {
      const m = p.querySelector(":scope > .um-mood");
      if (!m) return null;
      const mood = m.getAttribute("data-mood");
      if (m.textContent.trim()) m.replaceWith(...m.childNodes); else m.remove();
      return mood;
    });

    // The mood key in effect at line idx (falls back to the first mood)
    function moodFor(idx) {
      if (!who) return null;
      let mood = baseMood;
      for (let k = 0; k <= idx; k++) if (lineMoods[k]) mood = lineMoods[k];
      const names = Object.keys(who.sprites || {});
      return who.sprites && who.sprites[mood] ? mood : (names[0] || null);
    }

    // The visible log is not live; only each newly revealed line is announced,
    // through a separate visually hidden live region.
    const text = el("div", { class: "um-dialogue-text" });
    const live = el("div", { class: "visually-hidden um-dialogue-live", "aria-live": "polite" });
    const counter = el("span", { class: "um-dialogue-count" });
    const next = el("button", { type: "button", class: "um-btn" });
    const portrait = who ? el("div", { class: "um-portrait" }) : null;
    const plate = el("div", { class: "um-nameplate" }, [
      who && who.name ? el("strong", { text: who.name }) : null,
      who && who.role ? el("span", { text: who.role }) : null
    ]);

    function drawPortrait(mood) {
      if (!portrait) return;
      const name = mood ? who.sprites[mood] : null;
      const label = (who.alt && who.alt[mood]) || `${who.name}, ${who.role}`;
      const art = sprite(name, label, 2);
      art.setAttribute("data-sprite", name || "");
      portrait.replaceChildren(art);
    }

    // An optional question is one more panel after the last line.
    const ask = initAsk(box, who, {
      live,
      setMood: drawPortrait,
      answered: () => { updateNav(); next.focus(); }
    });
    const panels = lines.length + (ask ? 1 : 0);
    const onAsk = () => ask && i === lines.length;

    const scene = box.closest(".um-on-solve");
    const sceneLevel = scene ? Number(attr(scene, "level")) : null;

    let i = 0;
    function updateNav() {
      counter.textContent = `${i + 1}/${panels}`;
      const last = i === panels - 1;
      next.textContent = last ? "Done" : "Next ▶";
      if (last) next.removeAttribute("aria-label");
      else next.setAttribute("aria-label", "Next line");
      // On an unanswered question the choices take the button's place
      next.hidden = (last && box.classList.contains("is-done")) || (onAsk() && !ask.isAnswered());
    }
    function show(announce) {
      const shown = lines.slice(0, i + 1).map(p => p.cloneNode(true));
      if (onAsk()) shown.push(ask.questionLine());
      text.replaceChildren(...shown);
      // Fill in the player's own answer (kept out of the page source)
      fillAnswers(text, sceneLevel);
      if (i > 0) text.lastElementChild.classList.add("is-new");
      if (announce) live.textContent = text.lastElementChild.textContent.trim();
      if (ask) ask.panel.hidden = !onAsk();
      drawPortrait((onAsk() && ask.mood()) || moodFor(Math.min(i, lines.length - 1)));
      updateNav();
    }
    next.addEventListener("click", () => {
      if (i < panels - 1) { i++; show(true); }
      else {
        box.classList.add("is-done"); next.hidden = true;
        // The button is gone: keep focus on the dialogue instead of <body>
        box.setAttribute("tabindex", "-1");
        box.focus();
      }
    });

    if (sceneLevel) ["um:solved", "um:skipped"].forEach(type => document.addEventListener(type, (ev) => {
      if (ev.detail && ev.detail.level === sceneLevel) show(true);
    }));

    lines.forEach(p => p.remove());
    if (!portrait) box.classList.add("no-portrait");
    else box.append(portrait);
    box.append(
      el("div", { class: "um-dialogue-body" }, [
        plate, text, ask ? ask.panel : null, live, el("div", { class: "um-dialogue-nav" }, [counter, next])])
    );
    box.classList.add("is-ready");
    // A question answered earlier opens on its panel, answered and done
    if (ask && ask.isAnswered()) { i = lines.length; box.classList.add("is-done"); }
    show(false);
  }

  // ---------------------------------------------------------------------------
  // Dialogue questions (.um-ask, the last child of a .um-dialogue)
  // ---------------------------------------------------------------------------
  // Pandoc renders the question as <div class="um-ask" data-id><p>question</p>
  // <ul><li><span class="um-opt" data-hint>…</span></li>…</ul></div>: without
  // JavaScript it reads as a question and a plain list. Exactly three .um-opt,
  // one of them .is-answer (with data-reply), and a data-id unique on the page;
  // otherwise a console warning and the dialogue has no question.
  const askIds = new Set();

  function readAsk(box) {
    const ask = box.querySelector(":scope > .um-ask");
    if (!ask) return null;
    ask.remove();
    const id = (ask.getAttribute("data-id") || "").trim();   // not the element's own id
    const domId = "um-ask-" + id.replace(/[^A-Za-z0-9_-]/g, "-");
    const question = ask.querySelector(":scope > p");
    const opts = Array.from(ask.querySelectorAll(".um-opt"));
    const problem = !id ? "it has no data-id"
      : askIds.has(domId) ? `its data-id "${id}" is used twice`
      : !question ? "it has no question text"
      : opts.length !== 3 ? `it has ${opts.length} .um-opt choices, not 3`
      : opts.filter(o => o.classList.contains("is-answer")).length !== 1 ? "it needs exactly one .is-answer"
      : null;
    if (problem) {
      console.warn(`The Unmatched: dialogue question "${id}" left out: ${problem}.`);
      return null;
    }
    askIds.add(domId);
    // Missing feedback text is an authoring slip, not fatal: the question still works
    opts.forEach((o, n) => {
      const right = o.classList.contains("is-answer");
      if (!attr(o, right ? "reply" : "hint")) {
        console.warn(`The Unmatched: dialogue question "${id}": choice ${n + 1} has no ${right ? "data-reply" : "data-hint"}.`);
      }
    });
    return { id, domId, question, opts };
  }

  // ui: { live, setMood(mood), answered() }. Returns null when the dialogue has
  // no (valid) question.
  function initAsk(box, who, ui) {
    const spec = readAsk(box);
    if (!spec) return null;
    const moods = (who && who.ask) || {};
    let mood = null;
    let answered = !!progress.asked[spec.id];

    const group = el("div", { class: "um-ask-choices", role: "group", "aria-labelledby": spec.domId });
    const panel = el("div", { class: "um-ask-panel" }, [group]);
    let hint = null;
    const choices = spec.opts.map(opt => {
      const right = opt.classList.contains("is-answer");
      const btn = el("button", { type: "button", class: "um-ask-opt" },
        Array.from(opt.childNodes).map(n => n.cloneNode(true)));
      btn.addEventListener("click", () => {
        if (btn.disabled || answered) return;
        if (right) answer(btn, attr(opt, "reply") || "", true);
        else miss(btn, attr(opt, "hint") || "");
      });
      group.appendChild(btn);
      return { btn, right, reply: attr(opt, "reply") || "" };
    });

    function setMood(key) {
      if (!key || !who || !who.sprites || !who.sprites[key]) return;
      mood = key;
      ui.setMood(key);
    }

    function miss(btn, text) {
      btn.classList.add("is-wrong");
      btn.disabled = true;
      btn.appendChild(el("span", { class: "visually-hidden", text: " (not this one)" }));
      setMood(moods.doubt);
      if (!hint) { hint = el("p", { class: "um-ask-hint" }); panel.appendChild(hint); }
      hint.textContent = text;
      ui.live.textContent = text;
      const open = choices.find(c => !c.btn.disabled);
      if (open) open.btn.focus();
      const hr = hint.getBoundingClientRect();
      if (hr.bottom > window.innerHeight || hr.top < 0) {
        const motionOff = reduceMotion || document.documentElement.classList.contains("um-reduce-motion");
        try { hint.scrollIntoView({ block: "nearest", behavior: motionOff ? "instant" : "smooth" }); }
        catch (e) { hint.scrollIntoView(false); }
      }
    }

    // fresh: a click now (saved, announced); otherwise restored from progress.
    function answer(btn, reply, fresh) {
      answered = true;
      btn.classList.add("is-right");
      btn.prepend(el("span", { "aria-hidden": "true", text: "✓ " }));
      btn.appendChild(el("span", { class: "visually-hidden", text: " (right answer)" }));
      choices.forEach(c => { c.btn.disabled = true; });
      group.classList.add("is-answered");
      setMood(moods.approve);
      if (hint) { hint.remove(); hint = null; }
      panel.appendChild(el("p", { class: "um-ask-reply", text: reply }));
      if (!fresh) return;
      progress.asked[spec.id] = true;
      saveProgress(progress);
      ui.live.textContent = reply;
      ui.answered();
    }

    if (answered) {
      const c = choices.find(x => x.right);
      answer(c.btn, c.reply, false);
    }

    return {
      panel,
      isAnswered: () => answered,
      mood: () => mood,
      questionLine: () => {
        const p = spec.question.cloneNode(true);
        p.id = spec.domId;
        return p;
      }
    };
  }

  // ---------------------------------------------------------------------------
  // Case board
  // ---------------------------------------------------------------------------
  const boards = [];
  // Evidence card titles, one per level (window.UM_BOARD_TITLES, from story.js)
  const BOARD_TITLES = Array.isArray(window.UM_BOARD_TITLES) ? window.UM_BOARD_TITLES : [];
  const PHOTO_ALT = artAlt("sarah_photo") || "Pinned photo: Sarah Lee, former analyst";

  function answerFor(level) {
    const lv = progress.levels[level];
    return lv && lv.solved ? (lv.answer || "") : null;
  }

  // Every .um-answer under root: the answer of its data-level (or of
  // `fallback`, the level of the on-solve scene it sits in) once that level
  // is solved, or "(skipped)" if it was skipped. Unsolved spans with a
  // data-level read "?". The answer lives only in this browser's progress,
  // never in the page source; textContent only, so it never becomes markup.
  function fillAnswers(root, fallback) {
    root.querySelectorAll(".um-answer").forEach(span => {
      const own = Number(attr(span, "level"));
      const scene = !own && !fallback ? span.closest(".um-on-solve") : null;
      const level = own || fallback || (scene ? Number(attr(scene, "level")) : 0);
      if (!level) return;
      const ans = answerFor(level);
      if (ans) span.textContent = ans;
      else if (isSkipped(level)) span.textContent = "(skipped)";
      else span.textContent = "?";
    });
  }

  function theoryNote(t) {
    const ans = t.struckBy ? answerFor(t.struckBy) : null;
    const struck = ans !== null;
    // textContent only: the player's answer never becomes markup.
    const kids = struck
      ? [el("span", { class: "um-note-flag", text: "✗ Ruled out: " }),
         el("s", { class: "um-note-text", text: t.text }),
         t.note ? el("span", { class: "um-note-why", text: t.note.split("{answer}").join(ans) }) : null]
      : [el("span", { class: "um-note-kicker", text: "Theory: " }),
         el("span", { class: "um-note-text", text: t.text })];
    return el("li", { class: "um-note" + (struck ? " is-struck" : ""), "data-theory": t.id || null }, kids);
  }

  function renderBoard(board) {
    board.replaceChildren();
    board.setAttribute("role", "region");
    board.setAttribute("aria-label", "Case board");
    board.appendChild(el("h3", { class: "um-board-title", text: "Case Board" }));

    const theories = Array.isArray(window.UM_THEORIES) ? window.UM_THEORIES : [];
    const photo = el("figure", { class: "um-photo" }, [
      el("span", { class: "um-pin", "aria-hidden": "true" }),
      sprite("sarah_photo", PHOTO_ALT, 2),
      el("figcaption", { text: "Sarah Lee" })
    ]);
    const notes = el("ul", { class: "um-notes", "aria-label": "Theories" }, theories.map(theoryNote));
    board.appendChild(el("div", { class: "um-board-top" }, [photo, notes]));

    const grid = el("ol", { class: "um-board-grid", "aria-label": "Evidence" });
    for (let i = 1; i <= TOTAL_LEVELS; i++) {
      const lv = progress.levels[i];
      const open = lv && lv.solved;
      const skipped = isSkipped(i);
      grid.appendChild(el("li", { class: "um-card" + (open ? " is-open" : skipped ? " is-skipped" : "") }, [
        el("span", { class: "um-card-level", text: `Level ${i}` }),
        el("strong", { text: BOARD_TITLES[i - 1] || `Case ${i}` }),
        el("span", { class: "um-card-body", text: open ? lv.evidence : skipped ? "Skipped" : "Not solved yet" })
      ]));
    }
    board.appendChild(grid);
  }

  // ---------------------------------------------------------------------------
  // Title-page level list and ending status
  // ---------------------------------------------------------------------------
  // The list's links are plain Markdown, so they work without JavaScript. Each
  // link to levels/level-N gains a check mark (decorative) and the words
  // "(solved)" for screen readers once level N is solved, or the visible
  // words "(skipped)" if level N was skipped.
  const levelLists = [];
  const LEVEL_HREF = /level-(\d+)\.html(?:[?#].*)?$/;

  function renderLevels(box) {
    box.querySelectorAll(".um-level-done, .um-level-skipped").forEach(n => n.remove());
    box.querySelectorAll("a[href]").forEach(a => {
      const m = LEVEL_HREF.exec(a.getAttribute("href"));
      const n = m ? Number(m[1]) : null;
      if (n && isSkipped(n)) {
        a.appendChild(el("span", { class: "um-level-skipped", text: " (skipped)" }));
        return;
      }
      if (!n || !isSolved(n)) return;
      a.appendChild(el("span", { class: "um-level-done" }, [
        el("span", { "aria-hidden": "true", text: " ✓" }),
        el("span", { class: "visually-hidden", text: " (solved)" })
      ]));
    });
    box.classList.add("is-ready");
  }

  // Pages sit at different depths; Quarto's offset meta leads back to the site
  // root. Without it, a page directly under /levels/ is one folder down.
  function siteOffset() {
    const meta = document.querySelector('meta[name="quarto:offset"]');
    if (meta) return meta.getAttribute("content") || "";
    return /\/levels\/[^/]+$/.test(window.location.pathname) ? "../" : "";
  }

  // Empty in the page source; filled here, and hidden once every level is
  // solved. Skipped levels are listed, each linking back to its report box.
  const endingStatuses = [];
  function renderEndingStatus(box) {
    const n = solvedCount();
    box.hidden = n >= TOTAL_LEVELS;
    if (n >= TOTAL_LEVELS) { box.replaceChildren(); return; }
    const skipped = skippedLevels();
    const list = skipped.length ? el("ul", { class: "um-ending-skipped" }, skipped.map(i =>
      el("li", {}, [el("a", { href: `${siteOffset()}levels/level-${i}.html#um-report-${i}`,
        text: `Level ${i}: ${BOARD_TITLES[i - 1] || `Case ${i}`} (skipped)` })]))) : null;
    box.replaceChildren(document.createTextNode(`Solve all five levels to close the case. You've solved ${n}.`));
    if (list) box.appendChild(list);
  }

  // The closed-case ending: visible in the page source (for readers without
  // JavaScript), hidden here until every level is solved.
  const endingClosed = [];
  function renderEndingClosed(box) {
    box.hidden = solvedCount() < TOTAL_LEVELS;
  }

  function refreshAll() {
    huds.forEach(renderHud);
    menuBars.forEach(renderMenuBar);
    levelLists.forEach(renderLevels);
    endingStatuses.forEach(renderEndingStatus);
    endingClosed.forEach(renderEndingClosed);
    reports.forEach(sync => sync());
    boards.forEach(renderBoard);
    maps.forEach(renderMap);
    fillAnswers(document);
  }

  // ---------------------------------------------------------------------------
  // Badge dialog
  // ---------------------------------------------------------------------------
  // "Plot Twist" -> "plot_twist"
  function snakeName(name) {
    return String(name || "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
  }

  // "Join Inspector" -> "badge_join_inspector"; unknown art falls back to badge_generic.
  function badgeSprite(name) {
    const key = "badge_" + snakeName(name);
    return SPR[key] ? key : "badge_generic";
  }

  // opts.bonus: a bonus badge, which adds nothing to the case board.
  function showBadge(name, evidence, onClose, opts) {
    const bonus = !!(opts && opts.bonus);
    const dlg = el("dialog", { class: "um-badge-dialog", "aria-labelledby": "um-badge-h" });
    const close = el("button", { type: "button", class: "um-btn", text: "Back to the case" });
    const key = badgeSprite(name);
    // Decorative: the dialog heading already names the badge
    const art = sprite(key, null, 2);
    art.setAttribute("data-sprite", key);
    dlg.append(
      el("div", { class: "um-badge-art um-pop" }, [art]),
      el("p", { class: "um-badge-kicker", text: bonus ? "Bonus badge earned" : "Badge earned" }),
      el("h2", { id: "um-badge-h", class: "um-badge-name", text: name }),
      bonus ? (evidence ? el("p", { text: evidence }) : null)
        : el("p", { text: `Added to the case board: ${evidence}` }),
      close
    );
    close.addEventListener("click", () => dlg.close());
    dlg.addEventListener("close", () => { dlg.remove(); if (onClose) onClose(); });
    document.body.appendChild(dlg);
    if (typeof dlg.showModal === "function") { dlg.showModal(); close.focus(); }
    else { dlg.setAttribute("open", ""); close.focus(); }
  }

  // ---------------------------------------------------------------------------
  // Report box
  // ---------------------------------------------------------------------------
  // How the answer box rounds, in plain words (from the level's decimals field)
  function roundingTip(spec) {
    const d = spec.decimals;
    if (!Number.isInteger(d) || d < 0) return "";
    if (d === 0) return spec.mode === "percent" ? "Round to a whole percent, like 42." : "Round to a whole number.";
    return `Round to ${d} decimal place${d === 1 ? "" : "s"}.`;
  }

  const reports = [];
  const WHERE_AFTER = 2;   // wrong tries before the where-to-look help shows
  const SKIP_AFTER = 3;    // wrong tries before the Skip button appears
  const SKIPPED_NOTE = "Skipped. You can still report the answer here to earn the badge.";

  // Wrong list answer with item counts: says how many typed items are right,
  // never which ones. One wrong item for a longer answer is most likely IDs
  // split by spaces, semicolons or "and", so say how to separate them.
  function partialMessage(p) {
    if (!p) return "";
    if (p.typed === 1 && p.total > 1 && p.right === 0) return "Separate the IDs with commas, like A, B, C.";
    let msg = p.right === 0 ? `None of your ${p.typed} are right.`
      : `${p.right} of your ${p.typed} ${p.right === 1 ? "is" : "are"} right.`;
    if (p.typed !== p.total) msg += ` The answer has ${p.total} in all.`;
    return msg;
  }

  function initReport(box) {
    const level = Number(attr(box, "level"));
    const evidence = attr(box, "evidence") || "";
    const badge = attr(box, "badge") || "";
    const prompt = box.querySelector(":scope > p");
    const id = `um-report-${level}`;

    // Where-to-look help (author HTML, kept as is): hidden under the form
    // until the second wrong try.
    const where = box.querySelector(":scope > .um-where");
    if (where) {
      where.hidden = true;
      const first = where.querySelector(":scope > p") || where;
      first.prepend(el("strong", { class: "um-where-label", text: "Where to look: " }));
    }

    const input = el("input", {
      id, type: "text", inputmode: attr(box, "inputmode") || "text",
      autocomplete: "off", spellcheck: "false", class: "um-input", maxlength: "40"
    });
    const label = el("label", { for: id, class: "um-report-label", text: prompt ? prompt.textContent : "Your answer" });
    const submit = el("button", { type: "submit", class: "um-btn", text: "Report ▶", "aria-label": "Report" });
    const feedback = el("p", { class: "um-feedback", role: "status", "aria-live": "polite" });
    const form = el("form", { class: "um-report-form", novalidate: "" }, [
      label, el("div", { class: "um-report-row" }, [input, submit]), feedback
    ]);

    const onSolve = document.querySelectorAll(`.um-on-solve[data-level="${level}"], .um-on-solve[level="${level}"]`);
    let skipBtn = null;
    const dropSkip = () => { if (skipBtn) { skipBtn.remove(); skipBtn = null; } };
    const revealSolved = () => {
      box.classList.remove("is-skipped");
      box.classList.add("is-solved");
      input.disabled = true; submit.disabled = true;
      dropSkip();
      feedback.textContent = "Case note filed. Nice work, analyst.";
      onSolve.forEach(n => { n.hidden = false; });
    };
    // Skipped: the scene shows, but the input stays open for the real answer.
    const revealSkipped = () => {
      box.classList.remove("is-solved");
      box.classList.add("is-skipped");
      input.disabled = false; submit.disabled = false;
      onSolve.forEach(n => { n.hidden = false; });
      feedback.textContent = SKIPPED_NOTE;
      if (where) where.hidden = false;   // already read on the way here; no announcement
      dropSkip();
    };
    // Sync this box with current progress (for cross-tab storage events and
    // back/forward cache restores), without disturbing an in-progress open box.
    const syncReport = () => {
      if (isSolved(level)) {
        if (!box.classList.contains("is-solved")) revealSolved();
      } else if (isSkipped(level)) {
        if (!box.classList.contains("is-skipped") || box.classList.contains("is-solved")) revealSkipped();
      } else if (box.classList.contains("is-solved") || box.classList.contains("is-skipped")) {
        box.classList.remove("is-solved", "is-skipped");
        input.disabled = false; submit.disabled = false;
        input.value = "";
        feedback.textContent = "";
        if (where) where.hidden = true;
        dropSkip();
        tries = 0;
        onSolve.forEach(n => { n.hidden = true; });
      }
    };

    // After the badge dialog closes the button is disabled; send focus to the scene.
    const refocus = () => {
      const target = onSolve[0] || feedback;
      target.setAttribute("tabindex", "-1");
      target.focus();
    };

    function skipLevel() {
      // Solved in another tab (even before a storage event arrives): keep the
      // solve and sync this page from saved progress instead of replacing it.
      const latest = loadProgress();
      if (latest.levels[level] && latest.levels[level].solved) {
        progress = latest;
        refreshAll();
        return;
      }
      progress.levels[level] = { skipped: true, at: new Date().toISOString() };
      saveProgress(progress);
      revealSkipped();
      refreshAll();
      document.dispatchEvent(new CustomEvent("um:skipped", { detail: { level } }));
      refocus();
    }

    function offerSkip() {
      if (skipBtn || isSkipped(level)) return;
      skipBtn = el("button", { type: "button", class: "um-btn um-btn-ghost um-skip", text: "Skip and continue" });
      skipBtn.addEventListener("click", skipLevel);
      box.appendChild(skipBtn);
    }

    // Wrong tries are counted per page load, not saved.
    let tries = 0;
    let pending = false;
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      if (pending || box.classList.contains("is-solved")) return;
      const latest = loadProgress();
      if (latest.levels[level] && latest.levels[level].solved) {
        progress = latest;
        refreshAll();
        return;
      }
      const spec = window.UM_ANSWERS && window.UM_ANSWERS[level];
      if (!spec || !window.UM_ANSWER) { feedback.textContent = "This answer box isn't set up yet."; return; }
      if (!input.value.trim()) { feedback.textContent = "Type your answer first."; input.focus(); return; }
      let res;
      pending = true; submit.disabled = true;
      try { res = await window.UM_ANSWER.checkAnswer(input.value, spec); }
      catch (e) { res = { status: "error" }; }
      finally { pending = false; if (!box.classList.contains("is-solved")) submit.disabled = false; }
      if (box.classList.contains("is-solved")) return;
      if (res.status === "error") { feedback.textContent = "That answer is not in a format this box can read."; input.select(); return; }
      if (res.status === "empty") { feedback.textContent = "Type your answer first."; input.focus(); return; }
      if (res.status === "unsupported") { feedback.textContent = "This browser can't check answers here. Open the page over https."; return; }
      if (res.status === "correct") {
        const answer = res.normalized;
        const filled = evidence.split("{answer}").join(answer);
        progress.levels[level] = { solved: true, answer, evidence: filled, badge, at: new Date().toISOString() };
        saveProgress(progress);
        revealSolved();
        refreshAll();
        document.dispatchEvent(new CustomEvent("um:solved", { detail: { level, answer } }));
        if (badge) showBadge(badge, filled, refocus);
        else refocus();
      } else {
        tries++;
        feedback.textContent = res.message || partialMessage(res.partial) || (tries < SKIP_AFTER
          ? "That doesn't match the figure in my records. Please check your code's output and try again."
          : ("Still not matching. Open a hint above, or re-run your code and check its result. " +
             roundingTip(spec)).trim());
        // The help is not live itself: announce it once, with this try's message.
        if (where && where.hidden && tries >= WHERE_AFTER) {
          where.hidden = false;
          feedback.appendChild(el("span", { class: "visually-hidden", text: " " + where.textContent.trim() }));
        }
        if (tries >= SKIP_AFTER) offerSkip();
        if (!reduceMotion) { box.classList.remove("is-shake"); void box.offsetWidth; box.classList.add("is-shake"); }
        input.select();
      }
    });

    box.replaceChildren(el("div", { class: "um-report-head", "aria-hidden": "true", text: "Report to the Director" }), form);
    if (where) box.appendChild(where);
    onSolve.forEach(n => { n.hidden = true; });
    reports.push(syncReport);
    syncReport();
  }

  // ---------------------------------------------------------------------------
  // Record Viewer
  // ---------------------------------------------------------------------------
  // Wrap every literal occurrence of `needle` inside `root` in a .um-circle span.
  // Works on text nodes, so it also finds text split across syntax-highlight
  // spans ("na.rm =" + " " + "TRUE"); Range.extractContents splits those spans
  // cleanly. No HTML parsing is involved.
  function circleText(root, needle) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const nodes = [];
    let full = "";
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      if (n.parentElement && n.parentElement.closest(".um-circle")) { full += "\u0000".repeat(n.data.length); }
      else full += n.data;
      nodes.push({ node: n, start: full.length - n.data.length });
    }
    const hits = [];
    for (let at = full.indexOf(needle); at !== -1; at = full.indexOf(needle, at + needle.length)) hits.push(at);
    const locate = (pos, isEnd) => {
      for (let k = 0; k < nodes.length; k++) {
        const { node, start } = nodes[k];
        const len = node.data.length;
        if (pos < start + len || (isEnd && pos === start + len)) return [node, pos - start];
      }
      return null;
    };
    // Last match first, so earlier offsets stay valid.
    hits.reverse().forEach(at => {
      const a = locate(at, false), b = locate(at + needle.length, true);
      if (!a || !b) return;
      const range = document.createRange();
      range.setStart(a[0], a[1]);
      range.setEnd(b[0], b[1]);
      const ring = el("span", { class: "um-circle" });
      ring.appendChild(range.extractContents());
      range.insertNode(ring);
    });
  }

  function initViewer(box) {
    const title = attr(box, "title") || "RECORD VIEWER";
    const screen = el("div", { class: "um-viewer-screen" }, Array.from(box.childNodes));
    const needle = attr(box, "circle");
    if (needle) {
      screen.querySelectorAll("code").forEach(c => circleText(c, needle));
      // An author typo in data-circle would otherwise fail silently
      if (!screen.querySelector("code .um-circle")) {
        console.warn(`The Unmatched: data-circle text not found in the code of viewer "${title}"`);
      }
    }
    screen.querySelectorAll(".um-mismatch").forEach(m => {
      if (!m.querySelector(".um-sr-flag")) m.appendChild(el("span", { class: "visually-hidden um-sr-flag", text: " (mismatch)" }));
    });
    box.setAttribute("role", "region");
    box.setAttribute("aria-label", title);
    box.replaceChildren(
      el("div", { class: "um-viewer-title", "aria-hidden": "true", text: title }),
      screen,
      el("div", { class: "um-viewer-chin", "aria-hidden": "true" }, [el("span", { class: "um-viewer-led" })])
    );
    box.classList.add("is-ready");
  }

  // ---------------------------------------------------------------------------
  // Linkage strips
  // ---------------------------------------------------------------------------
  // Two chain links with a crack between them (decorative; the text says ✗).
  function brokenChain() {
    const svg = svgEl("svg", { viewBox: "0 0 24 12", width: "36", height: "18", class: "um-chain",
      "aria-hidden": "true", focusable: "false", "shape-rendering": "crispEdges" });
    [[0, 3, 9, 6], [15, 3, 9, 6]].forEach(([x, y, w, h]) => {
      svg.appendChild(svgEl("rect", { x: x + 1, y: y + 1, width: w - 2, height: h - 2, fill: "none",
        stroke: "currentColor", "stroke-width": "2" }));
    });
    svg.appendChild(svgEl("path", { d: "M11 2 L13 5 M13 7 L11 10", stroke: "currentColor", "stroke-width": "1.5", fill: "none" }));
    return svg;
  }

  // extra: "kept" adds the kept label (a no-match birth stays in a left
  // join); "unlinked" fades the stay that no birth found.
  function cellStrip(cell, side, label, extra) {
    const body = el("span", { class: "um-strip-body" });
    cell.childNodes.forEach(n => body.appendChild(n.cloneNode(true)));
    body.querySelectorAll(".um-mismatch").forEach(m => {
      if (!m.querySelector(".um-sr-flag")) m.appendChild(el("span", { class: "visually-hidden um-sr-flag", text: " (mismatch)" }));
    });
    const kids = [el("span", { class: "um-strip-tag", text: label }), body];
    // "hospital columns NA" stays on one line; the label may wrap after "Kept ·"
    if (extra === "kept") kids.push(el("span", { class: "um-strip-kept" }, [
      document.createTextNode("Kept · "),
      el("span", { class: "um-strip-kept-what", text: "hospital columns NA" })]));
    return el("div", { class: `um-strip um-strip-${side}` + (extra === "unlinked" ? " is-unlinked" : "") }, kids);
  }

  function initLinkage(box) {
    const table = box.querySelector("table");
    if (!table) return;
    const rows = Array.from(table.querySelectorAll("tbody tr"));
    const heads = Array.from(table.querySelectorAll("thead th")).map(th => th.textContent.trim());
    const caption = attr(box, "caption");
    if (caption && !table.querySelector("caption")) table.prepend(el("caption", { text: caption }));

    const strips = el("div", { class: "um-strips", "aria-hidden": "true" });
    rows.forEach((tr, idx) => {
      const cells = tr.querySelectorAll("td");
      if (cells.length < 3) return;
      const status = cells[2].textContent.trim();
      const matched = status.includes("✓") || /^matched/i.test(status);
      const link = matched
        ? el("div", { class: "um-link is-matched" }, [
            el("span", { class: "um-link-line" }),
            el("span", { class: "um-link-chip", text: "✓ MATCHED" }),
            el("span", { class: "um-link-line" })])
        : el("div", { class: "um-link is-broken" }, [
            el("span", { class: "um-link-line" }),
            el("span", { class: "um-link-chip" }, [brokenChain(), el("span", { text: "✗ NO MATCH" })]),
            el("span", { class: "um-link-line" })]);
      // No match: the birth is still kept (left join), only the stay is missing
      const pair = el("div", { class: "um-pair " + (matched ? "is-matched" : "is-broken") }, [
        cellStrip(cells[0], "birth", (heads[0] || "Birth record").replace(/ record$/i, "").toUpperCase(),
          matched ? null : "kept"),
        link,
        cellStrip(cells[1], "stay", (heads[1] || "Hospital stay").replace(/^hospital /i, "").toUpperCase(),
          matched ? null : "unlinked")
      ]);
      // Read as two sentences: "✗ No match. The birth is kept, ..."
      if (!matched) {
        const stop = /[.!?]$/.test(status) ? " " : ". ";
        cells[2].appendChild(el("span", { class: "um-sr-kept", text: stop + "The birth is kept, with no hospital stay." }));
      }
      pair.style.setProperty("--um-i", idx);
      strips.appendChild(pair);
    });

    const hidden = el("div", { class: "visually-hidden" });
    table.replaceWith(hidden);
    hidden.appendChild(table);

    const kids = [];
    if (caption) kids.push(el("p", { class: "um-linkage-caption", "aria-hidden": "true", text: caption }));
    kids.push(strips, hidden);

    // Motion: strips start apart ("armed") and slide together once in view.
    const DURATION = 1400 + 250 * rows.length;
    let timer = null;
    function play() {
      box.classList.remove("is-animating");
      void box.offsetWidth;                       // restart the CSS animation
      box.classList.add("is-animating");
      box.classList.remove("is-armed");
      clearTimeout(timer);
      timer = setTimeout(() => box.classList.remove("is-animating"), DURATION);
    }
    if (!reduceMotion) {
      const replay = el("button", { type: "button", class: "um-btn um-btn-ghost um-replay",
        "aria-label": "Replay linkage animation", text: "Replay ⟲" });
      replay.addEventListener("click", play);
      kids.push(el("div", { class: "um-linkage-nav" }, [replay]));
      if ("IntersectionObserver" in window) {
        box.classList.add("is-armed");
        const io = new IntersectionObserver((entries) => {
          if (entries.some(e => e.isIntersecting)) { io.disconnect(); play(); }
        }, { threshold: 0, rootMargin: "0px 0px -20% 0px" });   // also fires for blocks taller than the screen
        io.observe(box);
      }
    }
    box.replaceChildren(...kids);
    box.setAttribute("role", "figure");
    if (caption) box.setAttribute("aria-label", caption);
    box.classList.add("is-ready");
  }

  // ---------------------------------------------------------------------------
  // Teaching pictures
  // ---------------------------------------------------------------------------
  // Each picture is drawn from plain page text and keeps that text for screen
  // readers. None of them moves, so reduced motion needs no special case.

  // The author's "**The point:** ..." paragraph, styled as the takeaway.
  function markTake(p) {
    if (p) p.classList.add("um-take");
    return p;
  }

  function sketchWidth(node, name) {
    const n = Number(attr(node, name));
    return Number.isFinite(n) ? Math.min(100, Math.max(0, n)) : 0;
  }

  // Births bar sketch. Each list item is one bar: a .um-flow-bar span holds
  // the label and two sketch widths (data-smm, data-lost, out of 100); the
  // rest of the item is the sentence screen readers get in place of the bar.
  const FLOW_LEGEND = [["smm", "Linked, SMM found"], ["ok", "Linked, no SMM"],
    ["lost", 'Not linked, so counted as "no SMM"']];

  function initFlow(box) {
    const items = Array.from(box.querySelectorAll("li")).filter(li => li.querySelector(".um-flow-bar"));
    if (!items.length) return;
    const caption = attr(box, "caption");
    const rows = el("ul", { class: "um-flow-rows" });
    items.forEach(li => {
      const bar = li.querySelector(".um-flow-bar");
      const smm = sketchWidth(bar, "smm");
      const lost = sketchWidth(bar, "lost");
      const label = bar.textContent.trim();
      bar.remove();
      const segSmm = el("span", { class: "um-flow-seg um-flow-smm" }, [el("span", { class: "um-flow-seg-text", text: "SMM" })]);
      segSmm.style.flexBasis = smm + "%";
      const segLost = el("span", { class: "um-flow-seg um-flow-lost" },
        lost >= 30 ? [el("span", { class: "um-flow-seg-chip", text: "Not linked" })] : []);
      segLost.style.flexBasis = lost + "%";
      const desc = el("span", { class: "visually-hidden um-flow-desc" });
      desc.textContent = li.textContent.trim();
      rows.appendChild(el("li", { class: "um-flow-row" }, [
        el("span", { class: "um-flow-year", text: label }),
        el("span", { class: "um-flow-track", "aria-hidden": "true" }, [
          segSmm,
          el("span", { class: "um-flow-seg um-flow-ok" }, [el("span", { class: "um-flow-seg-text", text: "Linked, no SMM" })]),
          segLost]),
        desc]));
    });
    const legend = el("ul", { class: "um-flow-legend" }, FLOW_LEGEND.map(([kind, text]) =>
      el("li", {}, [el("span", { class: "um-flow-swatch um-flow-" + kind, "aria-hidden": "true" }),
        el("span", { text })])));
    const take = markTake(box.querySelector(":scope > p"));
    const kids = [];
    if (caption) kids.push(el("p", { class: "um-flow-caption", "aria-hidden": "true", text: caption }));
    kids.push(rows, legend);
    if (take) kids.push(take);
    box.replaceChildren(...kids);
    box.setAttribute("role", "figure");
    if (caption) box.setAttribute("aria-label", caption);
    box.classList.add("is-ready");
  }

  // Line two texts up, one character per column. Returns [a, b] pairs with
  // null where that side has no character (longest common subsequence).
  function alignChars(a, b) {
    const m = a.length, n = b.length;
    const len = Array.from({ length: m + 1 }, () => new Array(n + 1).fill(0));
    for (let i = m - 1; i >= 0; i--) {
      for (let j = n - 1; j >= 0; j--) {
        len[i][j] = a[i] === b[j] ? len[i + 1][j + 1] + 1 : Math.max(len[i + 1][j], len[i][j + 1]);
      }
    }
    const cols = [];
    let i = 0, j = 0;
    while (i < m || j < n) {
      if (i < m && j < n && a[i] === b[j]) cols.push([a[i++], b[j++]]);
      else if (j >= n || (i < m && len[i + 1][j] >= len[i][j + 1])) cols.push([a[i++], null]);
      else cols.push([null, b[j++]]);
    }
    return cols;
  }

  // "Birth registry: <value> (note)" -> the text before the value, no colon
  function whoOf(li) {
    const first = li.firstChild;
    const text = first && first.nodeType === Node.TEXT_NODE ? first.textContent : "";
    return text.replace(/:\s*$/, "").trim();
  }

  function kcRow(who, body, extra) {
    return el("div", { class: "um-kc-row" + (extra ? " " + extra : ""), "aria-hidden": "true" },
      [el("span", { class: "um-kc-who", text: who }), body]);
  }

  // Runs of characters only one side has, quoted: “MRN-” and “00”
  function onlyRuns(cols, side) {
    const runs = [];
    let run = "";
    cols.forEach(c => {
      if (c[side] !== null && c[1 - side] === null) run += c[side];
      else if (run) { runs.push(run); run = ""; }
    });
    if (run) runs.push(run);
    return runs.map(r => "“" + r + "”").join(" and ");
  }

  function initKeyChars(group) {
    const items = Array.from(group.querySelectorAll("li")).filter(li => li.querySelector(".um-kc-value"));
    if (items.length !== 2) return { rows: [], note: null };
    const whos = items.map(whoOf);
    const vals = items.map(li => li.querySelector(".um-kc-value").textContent.trim());
    const cols = alignChars(vals[0], vals[1]);
    const rows = [0, 1].map(side => kcRow(whos[side], el("span", { class: "um-kc-cells" }, cols.map(c => {
      if (c[side] === null) return el("span", { class: "um-kc-cell is-gap" });
      return el("span", { class: "um-kc-cell" + (c[1 - side] === null ? " is-only" : ""), text: c[side] });
    }))));
    const said = [0, 1].map(side => {
      const runs = onlyRuns(cols, side);
      return runs ? `Only in the ${whos[side]} value: ${runs}. ` : "";
    }).join("");
    const note = el("p", { class: "um-kc-note", text: said ? said +
      "In the picture those characters have a solid orange border, and the other row has an empty dashed box in each of those places."
      : "The two values are the same, character for character." });
    return { rows, note };
  }

  const KC_PARTS = ["year", "month", "day"];

  // A date chip: its part's letter (Y, M or D), then the digits or, in the
  // key, the part's name. The letter tells month from day without the colors.
  function kcChip(part, text) {
    if (!KC_PARTS.includes(part)) return el("span", { class: "um-kc-chip", text });
    return el("span", { class: "um-kc-chip um-kc-" + part }, [
      el("span", { class: "um-kc-letter", text: part[0].toUpperCase() }),
      el("span", { class: "um-kc-digits", text })]);
  }

  function initKeyParts(group) {
    const items = Array.from(group.querySelectorAll("li")).filter(li => li.querySelector(".um-kc-value"));
    const rows = items.map(li => {
      const value = li.querySelector(".um-kc-value");
      const parts = (attr(value, "parts") || "").split(/[\s,]+/).filter(Boolean);
      let k = 0;
      const date = el("span", { class: "um-kc-date" }, value.textContent.trim().split(/(\d+)/).filter(Boolean).map(piece => {
        if (!/^\d+$/.test(piece)) return el("span", { class: "um-kc-sep", text: piece });
        return kcChip(parts[k++], piece);
      }));
      return kcRow(whoOf(li), date);
    });
    if (rows.length) {
      rows.push(kcRow("Key", el("span", { class: "um-kc-date" },
        KC_PARTS.map(part => kcChip(part, part))), "um-kc-key"));
    }
    return { rows, note: null };
  }

  function initKeyCompare(box) {
    box.querySelectorAll(":scope > .um-kc-chars, :scope > .um-kc-parts").forEach(group => {
      const list = group.querySelector("ul, ol");
      if (!list) return;
      const drawn = group.classList.contains("um-kc-chars") ? initKeyChars(group) : initKeyParts(group);
      if (!drawn.rows || !drawn.rows.length) return;
      const label = attr(group, "label");
      const hidden = el("div", { class: "visually-hidden" }, [list]);   // moves the list
      if (drawn.note) hidden.appendChild(drawn.note);
      const kids = label ? [el("p", { class: "um-kc-sub", text: label })] : [];
      group.replaceChildren(...kids, ...drawn.rows, hidden);
    });
    markTake(box.querySelector(":scope > p"));
    box.classList.add("is-ready");
  }

  // An ID or a date (letters and digits joined by hyphens) is put in a span
  // that never wraps, so it is not split across two lines. Text nodes only:
  // nothing here is read as markup.
  const HYPHENATED = /[A-Za-z0-9]+(?:-[A-Za-z0-9]+)+/g;
  function keepValuesWhole(root) {
    const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const texts = [];
    for (let t = walk.nextNode(); t; t = walk.nextNode()) {
      if (!t.parentElement.closest(".um-nb")) texts.push(t);
    }
    texts.forEach(t => {
      const text = t.textContent;
      const parts = [];
      let last = 0;
      for (const m of text.matchAll(HYPHENATED)) {
        if (m.index > last) parts.push(document.createTextNode(text.slice(last, m.index)));
        parts.push(el("span", { class: "um-nb", text: m[0] }));
        last = m.index + m[0].length;
      }
      if (!last) return;
      if (last < text.length) parts.push(document.createTextNode(text.slice(last)));
      t.replaceWith(...parts);
    });
  }

  // One birth, two stays. The table is the joined rows: the first row is the
  // stay the birth belongs with, each later row is an extra match. The strips
  // above it repeat the table (hidden from screen readers); the toggle leaves
  // the extra rows out, and the count line (a live region) says so.
  function fanStrip(kind, tag, cell) {
    const body = el("span", { class: "um-fan-body" });
    body.textContent = cell.textContent.trim();
    keepValuesWhole(body);
    return el("div", { class: "um-fan-strip um-fan-" + kind }, [el("span", { class: "um-fan-tag", text: tag }), body]);
  }

  function initFanout(box) {
    const table = box.querySelector("table");
    if (!table) return;
    const trs = Array.from(table.querySelectorAll("tbody tr")).filter(tr => tr.cells.length >= 2);
    if (trs.length < 2) return;
    const caption = attr(box, "caption");
    if (!table.querySelector("caption")) table.prepend(el("caption", { class: "visually-hidden", text: "Rows after the join" }));
    table.classList.add("um-fanout-table");
    table.querySelectorAll("tbody td").forEach(keepValuesWhole);

    const stays = trs.map((tr, i) => {
      const strip = fanStrip("stay", "STAY", tr.cells[1]);
      if (i > 0) { strip.classList.add("is-extra"); tr.classList.add("is-extra"); }
      return strip;
    });
    // Lines from the birth to each stay, spread evenly down the right side
    const svg = svgEl("svg", { viewBox: "0 0 100 100", preserveAspectRatio: "none", class: "um-fan-lines",
      "aria-hidden": "true", focusable: "false" });
    const lines = trs.map((tr, i) => {
      const y = ((i + 0.5) / trs.length) * 100;
      const path = svgEl("path", { d: `M0 50 C50 50 50 ${y} 100 ${y}`, fill: "none",
        "vector-effect": "non-scaling-stroke", class: "um-fan-line" + (i > 0 ? " is-extra" : "") });
      svg.appendChild(path);
      return path;
    });
    const fan = el("div", { class: "um-fan", "aria-hidden": "true" }, [
      el("div", { class: "um-fan-side" }, [fanStrip("birth", "BIRTH", trs[0].cells[0])]),
      el("div", { class: "um-fan-mid" }, [svg]),
      el("div", { class: "um-fan-side" }, stays)]);

    const count = el("p", { class: "um-fanout-count" });
    const takeOff = markTake(box.querySelector(":scope > p"));
    const takeOn = box.querySelector(":scope > .um-fanout-fixed");
    if (takeOn) markTake(takeOn.querySelector("p"));
    const btn = el("button", { type: "button", class: "um-btn um-fanout-toggle", "aria-pressed": "false",
      text: attr(box, "button") || "Leave the extra stays out" });

    function render(on) {
      const shown = on ? 1 : trs.length;
      btn.setAttribute("aria-pressed", String(on));
      trs.forEach((tr, i) => { tr.hidden = on && i > 0; });
      stays.forEach((strip, i) => {
        if (i === 0) return;
        strip.classList.toggle("is-off", on);
        const label = strip.querySelector(".um-fan-off-label");
        if (on && !label) strip.appendChild(el("span", { class: "um-fan-off-label", text: "Filtered out" }));
        if (!on && label) label.remove();
      });
      lines.forEach((path, i) => { if (i > 0) path.style.display = on ? "none" : ""; });
      count.replaceChildren(document.createTextNode("1 birth went in. "),
        el("b", { text: `${shown} ${shown === 1 ? "row" : "rows"} came out.` }));
      count.classList.toggle("is-fixed", on);
      if (takeOn) {
        takeOn.hidden = !on;
        if (takeOff) takeOff.hidden = on;
      }
    }
    btn.addEventListener("click", () => render(btn.getAttribute("aria-pressed") !== "true"));
    render(false);

    const kids = [];
    if (caption) kids.push(el("p", { class: "um-fanout-caption", "aria-hidden": "true", text: caption }));
    kids.push(fan, el("div", { class: "um-fanout-rows" }, [table]), el("div", { role: "status" }, [count]));
    if (takeOff) kids.push(takeOff);
    if (takeOn) kids.push(takeOn);
    kids.push(el("div", { class: "um-fanout-nav" }, [btn]));
    box.replaceChildren(...kids);
    box.setAttribute("role", "group");
    if (caption) box.setAttribute("aria-label", caption);
    box.classList.add("is-ready");
  }

  // ---------------------------------------------------------------------------
  // Bonus badges
  // ---------------------------------------------------------------------------
  // Stores progress.bonus[snake_name] and shows the badge dialog, once.
  function awardBonus(name, evidence) {
    if (typeof name !== "string") return;
    const key = snakeName(name);
    if (!key || progress.bonus[key]) return;
    progress.bonus[key] = { badge: name, at: new Date().toISOString() };
    saveProgress(progress);
    refreshAll();
    showBadge(name, typeof evidence === "string" ? evidence : "", null, { bonus: true });
  }

  // quarto-live marks a correct grade with ".alert.exercise-grade.alert-success"
  // (feedbackAsHtmlAlert() in _extensions/r-wasm/live/resources/live-runtime.js
  // adds "alert", "exercise-grade" and, for type "success" or correct = TRUE,
  // "alert-success"). Watch the wrapped exercise for that alert.
  const CORRECT_FEEDBACK = ".alert.exercise-grade.alert-success";

  function initBonus(box) {
    const badge = attr(box, "badge");
    if (!badge || progress.bonus[snakeName(badge)]) return;
    const exercise = attr(box, "exercise");
    const evidence = attr(box, "evidence") || "Bonus exercise solved.";
    const obs = new MutationObserver(check);
    function check() {
      const hit = Array.from(box.querySelectorAll(CORRECT_FEEDBACK)).some(a => {
        const ex = a.closest("[data-exercise]");
        return !exercise || !ex || ex.getAttribute("data-exercise") === exercise;
      });
      if (hit) { obs.disconnect(); awardBonus(badge, evidence); }
    }
    obs.observe(box, { subtree: true, childList: true, attributes: true, attributeFilter: ["class"] });
    check();
  }

  // ---------------------------------------------------------------------------
  // Map
  // ---------------------------------------------------------------------------
  // The map art sits above the level's facility table, which stays visible:
  // the table is the accessible version. After the level is solved, each
  // facility in the answer gets a mark on the map (decorative) and the table
  // gains a "2025 linkage" column that says the same thing in words.
  const maps = [];
  const MAP_SPRITE = "map_atlantis";
  const MAP_COL = "um-map-status";

  function initMap(box) {
    const table = box.querySelector("table");
    const caption = attr(box, "caption");
    if (table && caption && !table.querySelector("caption")) table.prepend(el("caption", { text: caption }));
    const spr = SPR[MAP_SPRITE];
    const size = spr && Array.isArray(spr.rows) && spr.rows.length ? spriteSize(spr) : null;
    const art = sprite(MAP_SPRITE, artAlt(MAP_SPRITE) || "Map of Atlantis", 3);
    art.setAttribute("data-sprite", MAP_SPRITE);
    const marks = el("div", { class: "um-map-marks", "aria-hidden": "true" });
    box.prepend(el("div", { class: "um-map-art" }, [art, marks]));
    box.classList.add("is-ready");
    maps.push({ box, level: Number(attr(box, "level")), table, marks, size, shown: undefined });
  }

  function idColumn(table) {
    const heads = Array.from(table.querySelectorAll("thead th")).map(th => th.textContent.trim());
    const i = heads.findIndex(h => /^(facility[ _]?)?id$/i.test(h));
    return i < 0 ? 0 : i;
  }

  // broken: a Set of facility IDs, or null to remove the column. Rows whose ID
  // is not a hospital (H01..H99), such as the birth center, have no hospital
  // stay to link. After the solve, a note under the table says what "Broken"
  // means; it is added here, so it is never in the page before the solve.
  const HOSPITAL_ID = /^H\d{2}$/;
  const MAP_NOTE = "um-map-note";
  function setLinkageColumn(box, table, broken) {
    table.querySelectorAll("." + MAP_COL).forEach(n => n.remove());
    box.querySelectorAll("." + MAP_NOTE).forEach(n => n.remove());
    if (!broken) return;
    const col = idColumn(table);
    const headRows = table.tHead ? table.tHead.rows : [];
    if (headRows.length) {
      // Right after the ID column, so it stays in view on narrow screens
      const hr = headRows[headRows.length - 1];
      hr.insertBefore(el("th", { class: MAP_COL, scope: "col", text: "2025 linkage" }), hr.cells[col + 1] || null);
    }
    Array.from(table.tBodies).forEach(tb => Array.from(tb.rows).forEach(tr => {
      const cell = tr.cells[col];
      const id = cell ? cell.textContent.trim().toUpperCase() : "";
      const [state, text] = !HOSPITAL_ID.test(id) ? ["is-none", "— Not linked (no hospital stay)"]
        : broken.has(id) ? ["is-broken", "✗ Broken"] : ["is-linking", "✓ Linking"];
      tr.insertBefore(el("td", { class: `${MAP_COL} ${state}`, text }), tr.cells[col + 1] || null);
    }));
    box.appendChild(el("p", { class: MAP_NOTE,
      text: "“✗ Broken” means the hospital’s discharge export moved to the new AHDS platform, " +
        "and its 2025 births no longer link to their hospital stays." }));
  }

  function renderMap(m) {
    const ans = answerFor(m.level);
    if (m.shown === ans) return;            // unchanged: don't replay the fade-in
    m.shown = ans;
    const ids = ans ? ans.split(",").map(s => s.trim().toUpperCase()).filter(Boolean) : [];
    const sites = window.UM_MAP_SITES || {};
    m.marks.replaceChildren();
    if (m.size) ids.forEach(id => {
      const site = sites[id];
      if (!Array.isArray(site) || site.length < 2) return;
      const mark = el("span", { class: "um-map-mark", "data-site": id, "aria-hidden": "true" },
        [el("span", { class: "um-map-x", text: "✗" })]);
      // Percentages of the art, so the marks follow the map at any width
      mark.style.left = `${((Number(site[0]) + 0.5) / m.size.w) * 100}%`;
      mark.style.top = `${((Number(site[1]) + 0.5) / m.size.h) * 100}%`;
      m.marks.appendChild(mark);
    });
    if (m.table) setLinkageColumn(m.box, m.table, ans === null ? null : new Set(ids));
  }

  // ---------------------------------------------------------------------------
  // Next link
  // ---------------------------------------------------------------------------
  // data-label "Level 3: Inspect the Keys" -> "Next: Level 3, Inspect the Keys ▶"
  function initNext(box) {
    const href = attr(box, "href");
    if (!href) return;
    let ok = false;
    try { ok = ["http:", "https:", "file:"].includes(new URL(href, window.location.href).protocol); }
    catch (e) { ok = false; }
    if (!ok) { console.warn(`The Unmatched: .um-next link not allowed: ${href}`); return; }
    const label = (attr(box, "label") || "the next level").replace(/:\s*/, ", ");
    box.replaceChildren(el("a", { class: "um-btn um-next-link", href }, [
      el("span", { text: `Next: ${label}` }),
      el("span", { class: "um-next-arrow", "aria-hidden": "true", text: " ▶" })
    ]));
    box.classList.add("is-ready");
  }

  // ---------------------------------------------------------------------------
  // Previous / next level row
  // ---------------------------------------------------------------------------
  // The page source holds a plain list of two links (a.um-pn-prev and
  // a.um-pn-next), which works without JavaScript. Drawn here as a row of two
  // quiet buttons, shown whether or not the level is solved. It moves between
  // pages; Presenter view's Prev / Next buttons move between sections of one page.
  function initPrevNext(box) {
    const links = [];
    [["um-pn-prev", "Previous: ", "◀", true], ["um-pn-next", "Next: ", "▶", false]].forEach(([cls, word, arrow, before]) => {
      const src = box.querySelector(`a.${cls}[href]`);
      if (!src) return;
      const href = src.getAttribute("href");
      let ok = false;
      try { ok = ["http:", "https:", "file:"].includes(new URL(href, window.location.href).protocol); }
      catch (e) { ok = false; }
      if (!ok) { console.warn(`The Unmatched: .um-prevnext link not allowed: ${href}`); return; }
      const mark = el("span", { "aria-hidden": "true", text: arrow });
      const label = [el("span", { class: "visually-hidden", text: word }), el("span", { text: src.textContent.trim() })];
      links.push(el("a", { class: `um-btn um-btn-ghost ${cls}`, href }, before ? [mark, ...label] : [...label, mark]));
    });
    if (!links.length) return;
    box.replaceChildren(el("nav", { "aria-label": "Previous and next level" }, links));
    box.classList.add("is-ready");
  }

  // ---------------------------------------------------------------------------
  // Title block
  // ---------------------------------------------------------------------------
  function initTitle(box) {
    let h = box.querySelector("h1, h2");
    let sub = box.querySelector("p");
    if (!h) {
      h = el("h1", { text: attr(box, "title") || "THE UNMATCHED: An Atlantis Data Linkage Case" });
      box.appendChild(h);
    }
    if (!sub && attr(box, "subtitle")) { sub = el("p", { text: attr(box, "subtitle") }); box.appendChild(sub); }
    h.classList.add("um-title-h");
    if (sub) sub.classList.add("um-title-sub");
    const art = el("div", { class: "um-title-art" }, [
      sprite("title_art", attr(box, "alt") || artAlt("title_art") || "Title art for The Unmatched", 3)
    ]);
    box.prepend(art);
    box.classList.add("is-ready");
  }

  // ---------------------------------------------------------------------------
  // Closing picture (the last thing on the ending page)
  // ---------------------------------------------------------------------------
  // The tagline comes first, then the picture, then the credit lines.
  function initThanks(box) {
    const art = el("div", { class: "um-thanks-art" }, [
      sprite("thanks_photo", attr(box, "alt") || artAlt("thanks_photo") || "Thank you!", 3)
    ]);
    const tagline = box.querySelector("p");
    if (tagline) tagline.after(art); else box.prepend(art);
    box.classList.add("is-ready");
  }

  // ---------------------------------------------------------------------------
  // Level banner
  // ---------------------------------------------------------------------------
  // Decorative: the level title already says which level this is.
  function initBanner(box) {
    const name = `banner_l${Number(attr(box, "level"))}`;
    box.setAttribute("aria-hidden", "true");
    if (!SPR[name]) { box.hidden = true; return; }
    const art = sprite(name, null, 3);
    art.setAttribute("data-sprite", name);
    box.replaceChildren(art);
    box.classList.add("is-ready");
  }

  // Quarto renders collapsible callout headers (the hints) as plain divs, which
  // keyboard users can't reach. Make them focusable buttons; Bootstrap already
  // keeps aria-expanded in sync when they're clicked.
  function initCalloutToggle(header) {
    header.setAttribute("tabindex", "0");
    header.setAttribute("role", "button");
    // Name it after the hint title (Quarto's default label is "Toggle callout")
    const title = header.querySelector(".callout-title-container")?.cloneNode(true);
    if (title) {
      title.querySelectorAll(".screen-reader-only").forEach(n => n.remove());
      header.setAttribute("aria-label", title.textContent.trim());
    }
    header.addEventListener("keydown", e => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); header.click(); }
    });
  }

  // quarto-live's editor buttons (Run Code, Show Solution, Start Over) run
  // their click handler on every keydown, so tabbing past "Show Solution"
  // would reveal it. Let only Enter and Space through to them. Capture phase
  // on the document, because the buttons are drawn after page load.
  function guardExerciseButtons() {
    document.addEventListener("keydown", (e) => {
      const btn = e.target && e.target.closest && e.target.closest(".btn-exercise-editor");
      if (!btn) return;
      if (e.key === " ") { e.preventDefault(); return; }   // no page scroll
      if (e.key !== "Enter") e.stopPropagation();
    }, true);
  }

  // quarto-live's code editors have no accessible name, so a screen reader
  // only says "edit text". Name each one after its cell's caption. An explicit
  // tabindex="0" keeps the editor in the tab order as before, and tells
  // checkers that a cell too wide for the window can be scrolled from the
  // keyboard. Editors are drawn once webR loads, so watch for them.
  function nameEditors() {
    document.querySelectorAll(".exercise-editor .cm-content:not([data-um-named])").forEach(ed => {
      const header = ed.closest(".exercise-editor").querySelector(".card-header");
      // The caption is the header's first text block, before the buttons
      const first = header && header.querySelector(":scope > div > div:first-child");
      const caption = (first ? first.textContent : "").replace(/\s+/g, " ").trim();
      ed.setAttribute("aria-label", caption ? `Code: ${caption}` : "Code");
      if (!ed.hasAttribute("tabindex")) ed.setAttribute("tabindex", "0");
      ed.setAttribute("data-um-named", "");
      gradeLive(ed.closest(".exercise-cell"));
    });
    announceGrades();
  }

  // quarto-live draws each grading message ("Correct!", "Not quite...") as a
  // new element, which screen readers don't read out. Each exercise gets a
  // hidden live region, made with the editor (before any message), that
  // repeats the latest message.
  function gradeLive(cell) {
    if (!cell) return null;
    let live = cell.querySelector(":scope > .um-grade-live");
    if (!live) {
      live = el("p", { class: "visually-hidden um-grade-live", role: "status", "aria-live": "polite" });
      cell.appendChild(live);
    }
    return live;
  }

  function announceGrades() {
    // When a cell's message goes away (Start Over clears the output), clear
    // the hidden copy too, so an old "Correct!" can't be read out later.
    document.querySelectorAll(".um-grade-live").forEach(live => {
      if (live.textContent && !live.parentElement.querySelector(".exercise-grade")) {
        live.textContent = "";
      }
    });
    document.querySelectorAll(".exercise-grade:not([data-um-said])").forEach(g => {
      g.setAttribute("data-um-said", "");
      const live = gradeLive(g.closest(".exercise-cell"));
      if (!live) return;
      const text = g.textContent.replace(/\s+/g, " ").trim();
      live.textContent = "";   // the same message twice is still read out
      requestAnimationFrame(() => { if (g.isConnected) live.textContent = text; });
    });
  }

  function watchEditors() {
    let queued = false;
    new MutationObserver(() => {
      if (queued) return;
      queued = true;
      requestAnimationFrame(() => { queued = false; nameEditors(); });
    }).observe(document.body, { subtree: true, childList: true });
    nameEditors();
  }

  // ---------------------------------------------------------------------------
  // Section jumps (Presenter view only)
  // ---------------------------------------------------------------------------
  // N / P step through the page like slides: the HUD (or the page title), each
  // visible h2 in the main content, the story-so-far box, dialogues (see
  // dialogueStop), the report box and the case board. Single character
  // shortcuts must be switchable off (WCAG 2.1.4), so they only work while
  // Presenter view is on; the Prev / Next buttons do the same by mouse.
  // A dialogue is a stop when it opens a run of dialogues (the element just
  // before it is not a dialogue) or holds a question, so a scene of several
  // speakers is one stop, not one per speaker.
  function dialogueStop(box) {
    if (box.querySelector(".um-ask-panel")) return true;
    const prev = box.previousElementSibling;
    return !(prev && prev.classList.contains("um-dialogue"));
  }

  function sections() {
    const main = document.querySelector("main") || document.body;
    const first = document.querySelector(".um-hud") || main.querySelector("h1");
    const list = Array.from(main.querySelectorAll("h2, .um-sofar, .um-report, .um-board"));
    main.querySelectorAll(".um-dialogue").forEach(d => { if (dialogueStop(d)) list.push(d); });
    if (first && !list.includes(first)) list.unshift(first);
    return list
      .filter(n => n.getClientRects().length > 0 && !n.closest("dialog, [hidden]"))
      .sort((a, b) => (a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING) ? -1 : 1);
  }

  // Height of any fixed or sticky bar at the top of the window.
  function topBarHeight() {
    let h = 0;
    document.querySelectorAll("#quarto-header, .navbar, header").forEach(n => {
      const pos = getComputedStyle(n).position;
      if (pos !== "fixed" && pos !== "sticky") return;
      const r = n.getBoundingClientRect();
      if (r.top <= 0 && r.bottom > 0) h = Math.max(h, r.bottom);
    });
    return h;
  }

  let lastJump = null;   // { target, at }: the smooth scroll may still be running
  function currentSection(list) {
    // Right after a jump the smooth scroll may still be running, so the scroll
    // position is not yet meaningful: trust the jump target for a moment.
    // After that, the scroll position wins (the presenter may have scrolled
    // by hand while focus stayed on the old section).
    if (lastJump && performance.now() - lastJump.at < 1500 && list.includes(lastJump.target)) {
      return list.indexOf(lastJump.target);
    }
    const line = window.innerHeight * 0.3;
    let cur = -1;
    list.forEach((n, i) => { if (n.getBoundingClientRect().top <= line) cur = i; });
    if (cur < 0 && window.scrollY <= 4 && list[0].getBoundingClientRect().bottom <= window.innerHeight) cur = 0;
    return cur;
  }

  function jumpSection(step) {
    const list = sections();
    if (!list.length) return;
    const i = Math.min(list.length - 1, Math.max(0, currentSection(list) + step));
    const target = list[i];
    const motionOff = reduceMotion || document.documentElement.classList.contains("um-reduce-motion");
    const top = target.getBoundingClientRect().top + window.scrollY - topBarHeight() - 16;
    try {
      window.scrollTo({ top: Math.max(0, top), behavior: motionOff ? "instant" : "smooth" });
    } catch (e) {          // browsers without "instant": no smooth scroll either way
      document.documentElement.style.scrollBehavior = "auto";
      window.scrollTo(0, Math.max(0, top));
      document.documentElement.style.scrollBehavior = "";
    }
    if (!target.hasAttribute("tabindex")) {
      target.setAttribute("tabindex", "-1");
      target.classList.add("um-section-target");
    }
    target.focus({ preventScroll: true });
    lastJump = { target, at: performance.now() };
  }

  function typingTarget(node) {
    return !!(node && node.closest && node.closest(
      "input, textarea, select, [contenteditable]:not([contenteditable='false']), .cm-editor, .CodeMirror, [role='textbox']"));
  }

  function initSectionJumps() {
    if (!sections().length) return;
    const prev = el("button", { type: "button", class: "um-btn um-btn-ghost", "aria-label": "Previous section",
      "aria-keyshortcuts": "P", text: "▲ Prev" });
    const next = el("button", { type: "button", class: "um-btn um-btn-ghost", "aria-label": "Next section",
      "aria-keyshortcuts": "N", text: "Next ▼" });
    prev.addEventListener("click", () => jumpSection(-1));
    next.addEventListener("click", () => jumpSection(1));
    document.body.appendChild(el("nav", { class: "um-section-nav", "aria-label": "Sections" }, [prev, next]));

    document.addEventListener("keydown", (e) => {
      if (!presenterOn() || e.defaultPrevented || e.ctrlKey || e.altKey || e.metaKey || e.isComposing) return;
      const key = (e.key || "").toLowerCase();
      if (key !== "n" && key !== "p") return;
      if (typingTarget(e.target) || typingTarget(document.activeElement)) return;
      if (document.querySelector("dialog[open], .modal.show, [aria-modal='true']")) return;
      e.preventDefault();
      jumpSection(key === "n" ? 1 : -1);
    });
  }

  // ---------------------------------------------------------------------------
  // Landing on a report box from a link (#um-report-N)
  // ---------------------------------------------------------------------------
  // The ending links skipped levels to #um-report-N, an id the engine makes,
  // so the browser may have looked for it before it existed. Scroll the whole
  // box into view (its head and question show; see scroll-margin-top in
  // game.css) and focus its input. Again once on load, after fonts and
  // images have moved the layout, unless the player has moved on.
  function landOnReport() {
    if (!/^#um-report-\d+$/.test(location.hash)) return;
    const input = document.getElementById(location.hash.slice(1));
    const box = input && input.closest(".um-report");
    if (!box) return;
    const go = () => {
      const motionOff = reduceMotion || document.documentElement.classList.contains("um-reduce-motion");
      box.scrollIntoView({ block: "start", behavior: motionOff ? "instant" : "smooth" });
      if (!input.disabled) input.focus({ preventScroll: true });
    };
    go();
    if (document.readyState !== "complete") {
      window.addEventListener("load", () => {
        const active = document.activeElement;
        if (active === input || active === document.body || !active) go();
      }, { once: true });
    }
  }

  // ---------------------------------------------------------------------------
  // Boot
  // ---------------------------------------------------------------------------
  function boot() {
    guardExerciseButtons();
    watchEditors();
    document.documentElement.classList.add("um-js");
    if (reduceMotion) document.documentElement.classList.add("um-reduce-motion");
    try {
      if (window.localStorage.getItem(PRESENTER_KEY) === "1") document.documentElement.classList.add("um-presenter");
    } catch (e) { /* storage blocked: presenter view starts off */ }
    document.querySelectorAll(".um-hud").forEach(h => { huds.push(h); });
    document.querySelectorAll(".um-menubar").forEach(b => { menuBars.push(b); });
    document.querySelectorAll(".um-board").forEach(b => { boards.push(b); });
    document.querySelectorAll(".um-levels").forEach(b => { levelLists.push(b); });
    document.querySelectorAll(".um-ending-status").forEach(b => { endingStatuses.push(b); });
    document.querySelectorAll(".um-ending-closed").forEach(b => { endingClosed.push(b); });
    document.querySelectorAll(".um-report").forEach(initReport);   // before dialogues: hides on-solve scenes
    document.querySelectorAll(".um-dialogue").forEach(initDialogue);
    document.querySelectorAll(".um-title").forEach(initTitle);
    document.querySelectorAll(".um-thanks").forEach(initThanks);
    document.querySelectorAll(".um-banner").forEach(initBanner);
    document.querySelectorAll(".um-viewer").forEach(initViewer);
    document.querySelectorAll(".um-linkage").forEach(initLinkage);
    document.querySelectorAll(".um-flow").forEach(initFlow);
    document.querySelectorAll(".um-keycompare").forEach(initKeyCompare);
    document.querySelectorAll(".um-fanout").forEach(initFanout);
    document.querySelectorAll(".um-map").forEach(initMap);
    document.querySelectorAll(".um-next").forEach(initNext);
    document.querySelectorAll(".um-prevnext").forEach(initPrevNext);
    document.querySelectorAll(".um-bonus").forEach(initBonus);
    document.querySelectorAll('.callout-header[data-bs-toggle="collapse"]').forEach(initCalloutToggle);
    initSectionJumps();
    refreshAll();
    landOnReport();
  }

  // Small public API. getProgress: the solved level numbers, as a fresh list
  // each call (read-only view for other pages). getSkipped: the skipped
  // (unsolved) level numbers, likewise. awardBonus(name, evidence): award a
  // bonus badge once.
  window.UM_GAME = Object.freeze({
    getProgress: () => Object.keys(progress.levels)
      .filter(k => isSolved(k))
      .map(Number).filter(Number.isInteger).sort((a, b) => a - b),
    getSkipped: skippedLevels,
    awardBonus
  });

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
