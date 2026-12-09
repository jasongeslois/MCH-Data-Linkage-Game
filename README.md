# The Unmatched: An Atlantis Data Linkage Case

An R learning game about maternal health data. A birth-to-hospital
record linkage in the fictional State of Atlantis has broken, and the player
works through short R exercises (using `dplyr` and `stringr`) to find out why
records are going unmatched. R runs in the browser through
[webR](https://docs.r-wasm.org/webr/latest/), so there is nothing to install
for players.

![The title page: a pixel-art harbor town at night under two record cards joined by a broken chain, with the title "The Unmatched: An Atlantis Data Linkage Case"](screenshots/title.png)

![Level 1: a case briefing, then Brian Walker from Communications announces that severe maternal morbidity dropped by half](screenshots/level-1.png)

The game is a [Quarto](https://quarto.org) site built with the
[quarto-live](https://github.com/r-wasm/quarto-live) extension (MIT license).

> **All data, places, organizations and people in this game are fictional and
> synthetic.** No real records, persons or agencies are used anywhere. Any
> resemblance to real people, places or organizations is coincidental. (The
> thank-you picture at the end of the game shows its two authors.)

## Play it on your computer

No GitHub account is needed. You need R, plus RStudio or Positron (both
come with Quarto, which builds the game). With plain R, install
[Quarto](https://quarto.org/docs/get-started/) too.

**First time only**, install three R packages:

```r
install.packages(c("knitr", "rmarkdown", "httpuv"))
```

**Then paste these lines into the R console.** They download the MCH R
User Group repository (about 35 MB) into a folder called
`MCH-R-User-Group` in your home folder, find the game in it (in the
`26.12_Data Linkage Game` folder), build it and open it in your browser:

```r
options(timeout = 600)   # allow up to 10 minutes for the download
zip <- tempfile(fileext = ".zip")
download.file("https://github.com/Dawn-Amos/MCH-R-User-Group/archive/refs/heads/main.zip", zip, mode = "wb")
unzip(zip, exdir = path.expand("~/MCH-R-User-Group"))
games <- list.files(path.expand("~/MCH-R-User-Group"), pattern = "^launch[.]R$", recursive = TRUE, full.names = TRUE)
source(games[file.exists(file.path(dirname(games), "game", "game.js"))][1])
```

The first build takes a minute or so. When you're done, close the game's
browser tab: the launcher notices and stops by itself a few seconds later.
You can also press **Stop** (or Esc) in the console.

**To play again later**, run only the last two lines. To get a newer
version, run all of them again.

### If you already have the folder

Open `launch.R` from the game folder in RStudio or Positron, select
everything in it (Ctrl+A, or Cmd+A on a Mac) and press **Run**, or click
**Source**. From a terminal, `Rscript launch.R` does the same. The script
says plainly if anything (Quarto or a package) is missing. The game is
served to this computer only.

## Levels

| Page | Title | Play |
|---|---|---|
| `index.qmd` | Title page: the story, how to play, the level list | |
| `levels/level-1.qmd` | Level 1: Recreate the Number | Live |
| `levels/level-2.qmd` | Level 2: Who Didn't Match? | Live |
| `levels/level-3.qmd` | Level 3: Inspect the Keys | Live |
| `levels/level-4.qmd` | Level 4: Repair the Link | Take-home |
| `levels/level-5.qmd` | Level 5: Report to the Director | Take-home |
| `ending.qmd` | Closing the case: the full case board and lessons once all five levels are solved, next steps | |

Each level opens on its own in a fresh browser; nothing from an earlier
level is needed to play it. Progress (solved levels and badges) is saved in
the player's browser only, and **Reset** in the top bar clears it.

## Prerequisites

- **R** with `dplyr`, `stringr`, `jsonlite`, `testthat`, `knitr` and `rmarkdown`.
- **Quarto 1.4 or newer.**
- **Python 3**, with the packages in `requirements.txt` (numpy, pillow,
  playwright, pytest). One-time setup from this folder:

  ```bash
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
  .venv/bin/playwright install chromium     # browser for the end-to-end tests
  ```

## Setup

### Add the quarto-live extension

The extension is committed in `_extensions/r-wasm/live/`, so a fresh clone
needs nothing here. If you ever need to reinstall it, run this from the
project folder:

```bash
mkdir -p /tmp/um-hold
mv *.qmd levels /tmp/um-hold/         # quarto add scans .qmd files first,
quarto add r-wasm/quarto-live --no-prompt
mv /tmp/um-hold/*.qmd /tmp/um-hold/levels .   # so move them out, then back
```

This creates `_extensions/r-wasm/live/`. The move is needed because a game
page includes a file from the extension, and `quarto add` fails on that
include before it installs anything.

If `quarto add` fails for another reason, download the latest
`r-wasm/quarto-live` release from GitHub and unpack it into
`_extensions/r-wasm/live/` by hand.

### Author notes: quarto-live internals

Two things depend on quarto-live details that are not part of its public
interface. Check both after `quarto add` or any extension update:

- `_extensions/r-wasm/live/templates/webr-setup.ojs` carries a small local
  patch: its resource fetch is wrapped in try/catch, so a failed case-file
  download shows the page's "Case file not found" message instead of
  stopping R. Re-apply it after an update;
  `tests/e2e/test_level1.py::test_level1_csv_missing` catches a regression.
- Exercise check chunks read quarto-live's internal `.result` (the value
  of the learner's code) and `.envir_prep` (the environment the setup chunk
  ran in). If an update renames either, the checks stop grading;
  `tests/e2e/test_level1.py` catches a regression.

`quarto add` does not copy the extension's license. Keep
`_extensions/r-wasm/live/LICENSE.md` (quarto-live's MIT license) in place
after a reinstall or update.

### Author notes: adding a level page

`_quarto.yml` lists the pages to render under `project: render:`. Add each
new level page there (for example `levels/level-2.qmd`), or Quarto will not
build it.

Each level page uses the same parts, in this order: HUD, banner, the
briefing (Level 1) or a story-so-far box (Levels 2 to 5), the opening
dialogues, the case file, a look-at-the-data cell, the steps, the report
box, the on-solve scene, the case board and the previous / next level row.
`game/game.js` lists every component in its header comment.

- **Level menu** (in `.um-hud`; nothing to write on the page): the engine
  draws a row of links, Title, 1 to 5 and Ending, in the bar at the top of
  each level and the ending. It is always available and never locked by
  progress. Each numbered link shows that level's state (filled: solved;
  dashed outline: skipped; solid outline: not solved yet) and says it in
  its accessible name ("Level 2, solved"); the current page's link has a
  second ring and `aria-current="page"`. The links are built from Quarto's
  `quarto:offset` meta, so they stay relative. The title page has no HUD:
  an empty `::: {.um-menubar}` div there holds the same menu on its own.
- **`.um-prevnext`** (the last thing on each level page and the ending): a
  list of two plain links, `[Level 1: Recreate the Number](level-1.qmd){.um-pn-prev}`
  and `[Level 3: Inspect the Keys](level-3.qmd){.um-pn-next}` (the title
  page comes before Level 1 and the ending after Level 5; the ending has
  only a previous link). The engine draws them as two quiet buttons that
  always show. Link to the `.qmd` file so Quarto keeps the path relative,
  and keep the gold `.um-next` button inside `.um-on-solve` as it is: it
  stays the main way forward after a solve or a skip. Moving ahead shows
  no answer: on-solve scenes, `.um-answer` spans, the map and the ending
  all follow saved progress, not the page you came from.

- **`.um-sofar`** (Levels 2 to 5, right after the banner): "The story so
  far", "What you're looking for now" and "New terms" (only the terms that
  level adds). A level can be opened on its own, so the box must make sense
  cold. It never states that level's answer or an earlier report answer as
  a figure; use `[?]{.um-answer data-level="N"}` if a figure is needed.
- **Look-at-the-data cell:** a plain `{webr}` cell (no `exercise`) inside
  `::: {#look}`, with a caption that starts "Look at the data:", before the
  first exercise. It runs `glimpse()` or `head()` on the level's tables, and
  one sentence under it says what to notice. Any column a blank asks for
  must show up in its output; nothing in it may compute a report answer.
- **Comments in code:** the first time a dplyr, stringr or base verb (or
  `|>`) appears on a page, its line gets a short plain comment, such as
  `# filter(): keep only the rows that pass a test`. Comments must not name
  a blank's answer, and some exercise checks read the learner's code with
  `grepl()`, so keep check patterns out of comments. Keep lines short
  enough that no editor scrolls sideways at 1280 px in Presenter view.
- **Code colors:** every fenced block declares what it holds: R code
  (```` ```r ````, `{r}` or `{webr}`), which is highlighted, or raw page
  markup (`{=html}`). `tests/py/test_code_fences.py` checks every fence
  and lists the one cell that stays plain on purpose (the vendor memo,
  `lang: text`); any other kind of fence must be added to its list with a
  reason. Each role has
  one color per background: plain names, comments, functions, operators
  and assignment, argument names and keywords (keywords are also bold),
  strings, numbers and constants. The page colors are in
  `styles/code-light.theme` and `styles/code-dark.theme`; Quarto builds
  both the static-block colors and the editors' colors from them. The
  Record Viewer screen is dark in both themes, so `game/game.css` holds a
  copy of the dark colors for it (`--um-code-*`). Change a color in the
  theme file, copy a dark change to game.css, and update the ratio table
  at the top of game.css: every color must keep 4.5:1 on each background
  listed there, including selected text in an editor (the selection
  colors are set in game.css, one per theme). Comment, function and
  number differ in lightness as well as hue, and so do operator and
  argument name, so they stay apart for color-blind viewers;
  `tests/py/test_code_contrast.py` recomputes the table and those
  separations without a browser. Don't color text that isn't R code
  (memos, printed output).
- **`.um-where`** (inside `.um-report`): one or two sentences naming the
  step, table, row and column, and the format, never the value. The engine
  shows it after two wrong reports, with "Where to look:" in front.
- **Skipped state:** after three wrong reports, a "Skip and continue"
  button appears. Skipping saves `{ skipped: true }` for the level: the
  on-solve scene opens, the next level unlocks, each `.um-answer` for the
  level reads "(skipped)", and no badge or evidence is given. The player
  can still report the right answer later to earn the badge; Reset clears
  skipped levels too. The HUD and the title page count solved levels only
  and mark skipped ones separately. Wrong tries are counted per page load.
  Write the sentences around a `.um-answer` so they read sensibly with
  "(skipped)" in place of the number: never glue a unit to the span
  ("[?]{.um-answer} per 10,000" reads "(skipped) per 10,000").
- **`.um-ask`** (the last child of a `.um-dialogue`): a dialogue question
  on the dialogue's last panel. It holds the question as a paragraph and a
  list of exactly three `[choice]{.um-opt}` spans, each wrong one with
  `data-hint` and the right one marked `.is-answer` with `data-reply`, and
  a `data-id` unique across the whole game: answered questions are saved in
  progress by id for every page, and the engine only warns about a
  duplicate on the same page. Questions check reasoning about the data or
  the story, never R syntax, and never contain a report answer. Pandoc
  doesn't curl quotes inside attributes, so type curly apostrophes and
  quotes (’ “ ”) in `data-hint` and `data-reply` yourself.
- **`.um-ending-closed`** (ending page): the closing scene, from the first
  closing line through "What you learned". The engine hides it until all
  five levels are solved; without JavaScript it shows. `.um-ending-status`
  above it lists any skipped levels, each linking to its report box, so a
  skipped level keeps the case open.

- **Teaching pictures.** Three still pictures, each drawn by the engine
  from plain page text that stays on the page for screen readers. None of
  them is a Presenter stop: like the viewer and the linkage strips, a
  picture belongs to the section it sits in.
  - **`.um-flow`** (Levels 1 and 5, inside `.um-on-solve`, so it shows only
    after a solve or a skip): a births bar sketch. `data-caption` must
    include "Sketch, not to scale". Each list item is one bar:
    `[2025]{.um-flow-bar data-smm="6" data-lost="50"}` and then a sentence
    that describes the bar in words. The two numbers are made-up sketch
    widths out of 100, never real shares: keep each one clearly away from
    the match rates, the unmatched shares and the SMM rates in the data,
    and print no figure in the picture.
    `tests/py/test_level_sources.py` works the real shares out from the
    case files and fails if a width comes close. End with a
    `**The point:**` paragraph.
  - **`.um-keycompare`** (Level 3, inside the Case file 03 viewer, right
    after `.um-record-pair`): two stored keys, side by side.
    `.um-kc-chars` takes a list of two `Label: [value]{.um-kc-value}`
    items and lines them up one character per box; a character only one
    side has gets a solid orange border, and the other side gets an empty
    dashed box. `.um-kc-parts` takes the same kind of list with
    `data-parts="year month day"` on each value, plus the order in words
    after it, and colors the date parts. Each group's `data-label` is its
    small heading. Use the values from the record cards above it, and name
    no column and no count.
  - **`.um-fanout`** (Level 4, end of Step 4): a three-column table of the
    joined rows (birth, stay, counted as). The first row is the stay the
    birth belongs with; each later row is an extra match. The engine draws
    the strips and lines, keeps the table, and adds a toggle button
    (`data-button` is its label) that leaves the extra rows out. A
    `**The point:**` paragraph shows with the toggle off, and the
    `.um-fanout-fixed` div shows with it on. The rows are a real pair from
    the case files (checked in `tests/py/test_level_sources.py`); update
    them if the data is regenerated. Don't show code that fills a Step 5
    blank.

## Regenerating generated files

```bash
Rscript data-raw/make_data.R                          # synthetic data
.venv/bin/python tools/build_hashes.py                # answer hashes
.venv/bin/python tools/pixelart/build_sprites.py      # pixel art
```

The data script is public and reproduces the answers, so anyone can verify
the puzzle solutions from the shipped code.

Answers are stored in `game/answers.js` as salted SHA-256 hashes, so they are
not readable in the page source. A short numeric answer could still be found
by someone determined to guess every number; this is a learning game, not a
secure test.

A list answer (Level 2's hospitals) also has an `items` array: one salted
hash per correct item. A wrong list answer can then say how many of the
typed items are right ("2 of your 4 are right"), never which ones. The
item IDs come from a small set, so these hashes add little exposure
beyond the whole-list hash.

### Author notes: data design

All data are synthetic. The generator deliberately plants each reason a
birth can fail to link: a vendor format change at four hospitals (new date
and MRN formats, plus antepartum stays now exported alongside deliveries),
about 1.5% MRN typos, about 1.5% stays that never reached the discharge
system, and a cutover backlog of not-yet-submitted deliveries at the switched
hospitals. The corrected rate keeps `na.rm = TRUE` on purpose; the lesson is
the match-rate guard (`stopifnot(match_rate > 0.9)`), not dropping `na.rm`.

The rates are teaching values, not estimates. Three simplifications are
stated where they matter: the rate is per 10,000 hospital births (published
SMM rates are usually per 10,000 delivery hospitalizations; Level 1 says
so), unlinked births count as no SMM, so both years may read slightly low
(Level 5), and each year has only about 48 cases, so a year's rate has a
wide interval (Level 5's model briefing).

## Preview

```bash
quarto preview        # rebuilds as you edit; for authors
Rscript launch.R      # builds once and serves the game; for players
```

The first load downloads webR plus the R packages (roughly 10 to 30 MB). Later
visits are faster because the browser caches them.

## Presenting

Press **Presenter view** in the bar at the top of a level for larger text when
sharing your screen. The setting is remembered in that browser. While it is
on, you can step through a level like slides: **N** jumps to the next section
and **P** to the previous one (the bar, each heading, the story-so-far box,
the first dialogue of each group of dialogues and any dialogue with a
question, the report box and the case board). The **▲ Prev** and **Next ▼**
buttons in the bottom-right corner do the same by mouse. The keys do nothing
while you are typing in a code cell or the answer box, and they are off when
Presenter view is off.

To move between pages at any time (for example to go back to a level during
questions), use the row of links in the bar at the top of every level and
the ending: **Title**, **1** to **5** and **Ending**. The title page has
the same row under its title. A filled square is a solved level, a dashed
one a skipped level, and the page you are on has a second ring around it.
Every level page and the ending also end with **◀ previous level** and
**next level ▶** links, which show whether or not the level is solved. The
gold **Next** button still appears after a solve or a skip. Opening a level
or the ending early shows no answers: each page only shows what has been
solved in that browser.

### Run of show

A guide for a live session of about 45 minutes, not a fixed plan:

| Time | Part |
|---|---|
| 5 min | Title page and story setup. Ask everyone to open Level 1 now, so webR loads while you talk. |
| 12 min | Level 1: Recreate the Number |
| 12 min | Level 2: Who Didn't Match? |
| 10 min | Level 3: Inspect the Keys |
| 3–5 min | Wrap-up, and a pointer to Levels 4 and 5 as take-home |

### Before the talk

- **"Can you load this?" check.** A few days before, send attendees the
  link to Level 1 and ask them to open it and press **Run Code** in Step 1.
  If a table appears, their browser and network can run the game. Ask
  anyone who sees an error, or a cell that never finishes loading, to say
  so before the session.
- **Fallback on your own screen.** Keep screenshots of each step open
  locally, so the talk can go on if webR won't load on the day.
- **Dry run.** Hold one on the real setup (the presenting PC, network and
  call software) about a week before.

### If webR is blocked on company networks

The game downloads webR and the `dplyr` and `stringr` packages (plus
`ggplot2` for the Level 2 bonus) from their public servers
(`webr.r-wasm.org` and `repo.r-wasm.org`). If those are blocked, webR and
the packages can be served from the site itself instead:
put a copy of the webR release files and a package repository inside the
site, then point each page's front matter at them with quarto-live's
`webr: engine-url:` and `webr: repos:` options (relative paths, so they
work on GitHub Pages under any repo name). Test this on a company PC before
relying on it. It is not set up yet.

## Deploy to GitHub Pages

```bash
quarto publish gh-pages
```

Or run `quarto render` and push the contents of `_site/` to the branch that
GitHub Pages serves.

All links between pages are relative, so the site works under whatever repo
name or path it is published at.

## Tests and checks

Run these from the project folder:

```bash
node --test "tests/js/*.test.mjs"                     # answer checking (JavaScript)
.venv/bin/pytest tests/py -q                          # answer hashing and art tools
Rscript -e 'testthat::test_dir("tests/testthat")'     # R linkage helpers, answer rounding
quarto render                                         # build _site/ for the next steps
.venv/bin/pytest tests/e2e -q                         # browser tests (needs network for webR)
bash tools/check_no_source_refs.sh                    # forbidden-term check
.venv/bin/python tools/check_no_plaintext.py game levels _site   # no plaintext answers
```

The browser tests include a full playthrough (`test_full_playthrough.py`)
and an accessibility audit (`test_a11y_audit.py`). The audit runs axe-core
from a test-only copy in `tests/vendor/axe-core/` (Mozilla Public License
2.0); it is not part of the built site.

`check_no_source_refs.sh` reads its term list from the gitignored
`_dev/forbidden-terms.txt`. It exits 0 when no shipped file contains a term
(or prints a SKIP note when that file is absent), and otherwise lists each
offending `file:line`.

Before publishing, run `quarto render` and then `check_no_plaintext.py` on
`game levels _site`, so no answer appears in plain text in what you ship.

## Credits

- Fonts: Atkinson Hyperlegible and Jersey 10, both under the SIL Open
  Font License (`game/fonts/OFL.txt`), self-hosted so players make no
  third-party font requests.
- quarto-live by the r-wasm project, MIT license.
