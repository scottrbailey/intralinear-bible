# Changelog

## [Unreleased]

### Added
- **A transliteration row in MyBible's `BRI+` and `BFI+`**, with a switch for
  each row. Needs MyBible MP 6.3.0; earlier versions show the texts of both rows
  in one. `BRI+` has our transliteration, `BFI+` BSB's.

### Changed
- **MyBible's styles**: blue Hebrew and Greek and teal transliteration in
  `BRI+`; teal transliteration and gray upright English in `BFI+`. The colors
  need "Except colors" to be off in MyBible's style selection.

### Fixed
- **Raw `<p class=|indent2|>` in the English** of Deuteronomy 32:43,
  1 Chronicles 1:17 and Psalm 145:13, in every module. The tables have
  paragraph markup in the middle of those cells. Re-run
  `utils/import_bsb_table.py`, which now removes it.
- **Verse numbers run into the text in 28 footnotes** that quote whole verses
  (Genesis 11:13: "12When Arphaxad was 135 years old"). They are now
  superscript. This one also needs the import re-run.

## [1.1.8] - 2026-12-30

### Added
- **MyBible (MP) modules**: `--format mybible` builds `BRI+` with
  the Hebrew and Greek under the English, Strong's numbers, grammar explanations,
  red letters, headings that link to parallel passages, and the translators'
  notes in a companion file. `--format all` includes it, and `--zip` puts both
  files in `BRI.mybible.zip`. The file names keep the `+`, because MyBible
  names a module after its file.
- **Appearance styles for MyBible's interlinears** (`data/mybible.style.json`,
  `data/mybible_forward.style.json`), in their zips. Both use Tahoma, which comes
  with MyBible, for Hebrew and Greek: the default font shows boxes for accented
  Greek letters on the web and draws Hebrew very thin. `BRI+`'s also makes them
  larger and upright. Downloading a module from a registry selects its style for
  that module; Import data only adds it to the list of styles.
- **`BFI+`, a forward interlinear for MyBible** (`--format mybible --mode
  forward`): the Hebrew and Greek in their own order, Hebrew right to left
  and Greek left to right, with BSB's English under each word, and red letters
  in the New Testament.
- **`--mode all`** builds every mode a format has.
- **The Hebrew-calendar reading plan for MyBible** (`heb_devotional/mybible.py`):
  the MySword version's linked calendar and day pages, as a MyBible dictionary
  module, `mjaa-<year>.dictionary.SQLite3`, and zipped for the registry.
- **A key to the calendar's colors** on the reading plan's Index page, in
  MySword and MyBible.
- **Per-mode settings** (`modes` in `config.yaml`, `mode_settings.py`). The
  `transliteration` and `output` blocks are shared; a mode lists only what it
  does differently, so the forward interlinears can use BSB's own academic
  transliteration and everything else ours. Misspelled settings
  stop the build, and the settings in effect are printed.
- **Previous/next arrows in the popup of MySword's `BRI+` and `BFI+`**, to step through a
  verse by word or by morphology tag. MySword only shows them if the word is
  plain text right before its tags, so the transliteration lost its `<rt>`.
- **`BFI+` reads right to left in e-Sword's Old Testament**, with the verse
  markers on the right, and has larger Strong's numbers and morphology tags. MySword's has the same layout, with the English
  under a line at the bottom of each word. MySword can no longer hide the
  English or the transliteration.
- **Bigger Strong's links in `BRI+`** for MySword and e-Sword, and in MySword's
  `BFI+`: tapping the
  Hebrew, Greek or transliteration opens the word's Strong's entry, not just
  the small number.
- **Grammar links in MySword's `BRI+` and `BFI+` dictionaries**
  (`grammar_links.py`): the terms in a definition open their pages in
  unfoldingWord's HebrewGrammar and GreekGrammar, the books that come with
  BIB+. `--zip` adds the books to both modules' archives if they are in
  `local/`, and warns if not. Without the books, the links do nothing. Greek's aorist and present
  have no link, because their pages are unfinished drafts.

### Changed
- **Downloads and installation guides moved to
  [lowering-dabar](https://github.com/scottrbailey/lowering-dabar)**, with a
  release for each app. The modules' "about" pages link there too.
- **Pronoun suffixes on Hebrew verbs have Hebrew codes**: `V-QP-3MS` + `3MS`,
  not Greek's `PPRO-AM3S`, which called every one of them accusative. The
  importer now warns if Hebrew and Greek words share a code whose definition
  doesn't suit both. Re-run `utils/import_bsb_table.py`.
- **MySword's `BRI+` and `BFI+` take their text colors from the app's theme**,
  so the Hebrew, Greek and transliteration can be read in a dark theme. The
  Hebrew and Greek of `BFI+` are now black in the light one, and its English
  gray. e-Sword's `BFI+` has the same two colors.
- **Lighter teal and green in e-Sword's `BRI+` and `BFI+`**, to be readable in
  light and dark mode. The transliteration of `BFI+` is as large as `BRI+`'s.
  The blue and the helper line of `BTB-L1/L2/L3` are
  lighter too, in e-Sword and MySword.
- **`BRI+` has no red letters in e-Sword and MySword** any more, where it has
  enough colors already. MyBible's keeps them.
- **A fainter line between the English and the rest** in `BRI+` and `BFI+`: it
  was nearly white in a dark theme.
- **`--format all` no longer builds OSIS**, which has to be asked for with
  `--format osis`. It now includes `BFI+`, and follows `--mode` instead of
  ignoring it.
- **`--mode interlinear` is now `--mode forward`**, also under `modes` in
  `config.yaml`. On the command line, `interlinear` now builds both the
  reverse and the forward one.
- **HTML samples are only written with `--sample`.**
- **Each format's files go to a folder of their own**: `output/esword`,
  `output/mysword`, `output/mybible` and `output/osis`. The reading plans go there too.
- **Credits name the BSB's 3rd printing (2026 text)**, now public domain,
  instead of 2022 and CC BY-SA. The translation tables' credit is unchanged.
  MySword's publish date is now 2026-07-31, the date of that text.
- **MyBible modules describe themselves properly**: the list of modules says
  what is in each one, the reading plan included. They also have a history of changes, and the full page as the Bible's
  Introduction.
- **Greek names keep their capital** (*I·e·soús*, *Paú·los*) in the BTB levels
  and `BRI+`. Hebrew has no capital letters, so its names stay lowercase.
- **The silent iota under a Greek vowel (ᾳ ῃ ῳ) is no longer spelled out**:
  τῷ is *tó*, not *toí*; Ἡρῴδης *He·ró·des*, not *he·roí·des*. About 7,500
  words. Both this and the capitals need `utils/import_lemma_table.py` re-run.
- **Other Greek fixes:** a vowel with two dots is its own syllable (Isaiah is
  *E·sa·í·as*, not *E·saí·as*; Moses *Mo·u·sés*, not *mo·y·sés*); inscriptions
  stay in capitals (*HOU·TOS*, not *oU·TOS*); no stray dot between words
  (*Á·rei·os Pá·gos*).
- **The reverse interlinear uses the BTB's transliteration** instead of BSB's
  academic one: simpler to read aloud, with the stressed syllable marked.
- **The forward interlinear draft BSFI is now `BFI+`**, to pair with `BRI+`.
- **BSRB is now `BRI+`, the Berean Reverse Interlinear Bible.** It installs
  beside the old module, which readers should delete. File names leave out
  the `+` (`BRI.bbli`, `BRI.bbl.mybible`).
- **MySword gets its own morphology dictionary**, `BRI.dct.mybible`
  (abbreviation `BRI+`), so it no longer replaces an RMAC the reader already
  has. e-Sword only looks in RMAC, so `rmac.dcti` keeps its name. The forward
  interlinear has its own copy, `BFI.dct.mybible` (`BFI+`).
- **`--zip` puts the morphology dictionary in with its interlinear**: `rmac.dcti`
  in e-Sword's archive, `BRI.dct.mybible` or `BFI.dct.mybible` in MySword's.
- **Hebrew morphology tags are now short dictionary keys** (`hebrew_morph.py`).
  A Hebrew verb used to be tagged with its nearest Greek code, which lost the
  stem, conjugation and gender; it is now `V-` + stem + conjugation +
  person/gender/number (`V-AAI-3S` → `V-HW-3MS`, Hifil wayyiqtol 3ms). The
  entry spells all of it out and gives the nearest Greek form. The longest
  other codes are shortened too: `CONJ-W` → `CW`, `DIROBJM` → `OM`,
  `INTERJECTION` → `INJ`, `ADV-NEGPRT` → `NEG`, `N-PROPER-MS` → `NP-MS`,
  `NUMBER-MS` → `NU-MS`.
- **RMAC dictionary 1.4**: 920 new entries (864 of them verbs). The old codes
  stay, so existing modules keep working with it, but a BRI+ built from this
  version needs it. Re-run `utils/import_bsb_table.py`, then rebuild both.

- **Forward interlinears mark words without English** the way BSB does: `-` if
  untranslated, `…` if the English is under another word. They were blank.

### Fixed
- **`BFI+` has its own "about" page in e-Sword and MySword**, instead of two
  lines that called it an inline transliteration.
- **Directional *he* explained as "her".** The ending of "to the ground",
  "northward" or *shammah* ("there") was a 3rd person feminine suffix on 787
  nouns and adverbs. It is now `DIR`, as it is on the 295 place names that had
  a Greek accusative code (`N-ASF-L`). Re-run `utils/import_bsb_table.py`.
- **Greek verbs' definitions gave their person or case as the "Voice"**
  (`V-AIA-3S`: "Voice: 3rd Person Singular"), nearly all of them. `V-AOM-3S`
  (*genoito*, "may it be") was an imperative, not an optative. Relative and
  reciprocal pronouns were "Personal", and Hebrew adjectives had an empty line.
- **Missing closing quotes** (Acts 1:6) and other end marks in 1,905 verses, in
  every module: the tables keep them in their "End text" column, which was
  imported but never printed. It also held "[of silver]" in Exodus 38:28 and
  "Then she tightened [it]" in Judges 16:14.
- **A stray "vvv"** in Genesis 35:18, Luke 9:33 and Acts 4:36. This one needs
  `utils/import_bsb_table.py` re-run, then `utils/import_lemma_table.py`.
- **Dead morphology links in the interlinears.** A word whose parsing couldn't
  be resolved was tagged with BSB's raw text (`Interjection `, ` 1cs`). A
  pronoun suffix with no fused entry now has its own (`INJ` + `1CS`), the
  rare prefixes *she-* and *ha-* resolve, and what's left gets no tag. The
  importer lists every untagged word.
- **Empty tags on compound names.** BSB leaves the parsing of the first word
  of names like Tubal-cain blank; it is now `NP`, part of a proper name.
- **Unstressed final *-ah* in builds from bsb_tables.** The rule for words
  like קֵ֣דְמָה (*qéd·mah*, was *qé·dᵉ·mah*) matches the end of the parsing tag,
  and the build appended our own morphology code to it, so it only ever
  worked in the audits. The hint is now the source's tag alone. The rule
  also skips verbs, so הִשָּׁ֤בְעָה לִּי stays *hish·shá·vᵉ·ah*. 11 words change.
- **Wrong or incomplete RMAC entries.** `ART` was defined as the conjunctive
  waw, codes with a pronoun suffix (`PREP-3MS`) never mentioned it, and most
  duals only repeated their code ("Noun - fd", now "Noun - feminine dual").
- **Morphology tags split across lines in MySword's `BRI+`.** `V-QP-3MS` broke
  at its hyphen when two words shared a column; tags now stay whole.

## [1.1.7] - 2026-12-25

### Added
- **An "about this module" page in each module.** e-Sword's module
  information and MySword's module comments now explain how to read the
  module (each BTB level its own paragraph), give a key to the
  transliteration, and credit every source with its license, as CC BY-SA
  and CC BY require. The pages are plain HTML in `data/module_info/`
  (`BTB.html` for all three levels, `BSRB.html`), with the version filled
  in from `config.yaml`. BSFI keeps the old two-line description for now.
- **Corpus audits that check output, not just changes.** Before/after
  diffs only show what a change moves, so a bug present all along (the
  shureq sheva below) never shows up. Two audits read every distinct whole
  word, prefixes and suffixes attached, and write a summary grouping
  disagreements by pattern, so a class of error is one line:
  - `utils/check_bgdkpt.py`: our vocal/silent sheva readings against the
    text's own dagesh lene (a silent sheva before a soft BGDKPT letter
    contradicts the pointing).
  - `utils/compare_translit.py --joined`: brill_simple against bt_phonetic
    on whole words, keyed by what differs, the word's accents, the prefix
    and suffix.

  Patterns already looked at go in `data/translit_reviewed.yaml` with a
  verdict; they fold to one line, and come back as GREW if their count
  jumps. Both audits flag the shureq bug near the top when run on the code
  from before its fix.

### Fixed
- **A prefix on the divine name is set off and never stressed.** לַיהוָה
  read *laYᵉ·hó·vah*; it is now *la·Yᵉ·hó·vah* in every scheme with a
  syllable separator. A meteg or prepositive accent on the prefix no longer
  stresses it (*vᵉ·láYᵉ·hó·vah* → *vᵉ·la·Yᵉ·hó·vah*), and a maqaf before
  the name is kept (*et-Yᵉ·hó·vah*, not *etYᵉ·hó·vah*). About 840
  occurrences.
- **No stress retraction in a wayyiqtol ending in tsere.** With only a
  positional accent to go on, Niphal and Piel wayyiqtols were stressed on
  the next-to-last syllable (*vay·yiq·qá·ver*). Retraction shortens a final
  tsere to segol (וַיְבָ֫רֶךְ), so a tsere means it didn't happen: now
  *vay·yiq·qa·vér*, *vay·ma·én*. 18 occurrences; lemmas unaffected.
- **A sheva before a dagesh lene is silent.** A dagesh in a BGDKPT letter
  after a sheva can only be lene, which follows a closed syllable, but a
  sheva after a long vowel was read as vocal regardless: *ne·rᵉ·gal* for
  Nergal, *she·shᵉ·batz·tzar*, *su·mᵉ·po·nᵉ·yah*. Now *ner·gal*,
  *shesh·batz·tzar*, *sum·po·nᵉ·yah*. שְׁתַּיִם/שְׁתֵּי ("two") keeps its
  famous vocal sheva. Found by the new BGDKPT audit; about 30 words in the
  text and a handful of lemmas (re-run `import_lemma_table.py`).
- **Sheva after a shureq read as silent** (`translit.py`): the conjunction
  וּ closed its syllable, so וּבְדֶרֶךְ came out `uv·dé·rekh` instead of
  `u·vᵉ·dé·rekh` (and `ush·mu·él`, `ul·khol`). A shureq (vav + dagesh, no
  vowel point) is a long vowel, so the sheva after it is vocal; the check
  skipped the dagesh and saw no vowel. 3,253 distinct words, 4,733
  occurrences, almost all the conjunction; the rest are mid-word shureqs
  (`yu·khᵉ·lú`, `gᵉ·vu·lᵉ·khá`).

## [1.1.6] - 2026-12-22

### Added
- **5787 reading plan** (`data/parshat-5787.json`): MJAA's 2026–2027 plan,
  55 weeks (leap year: Vayakhel/Pekudei, Tazria/Metzora, Achrei
  Mot/Kedoshim and Behar/Bechukotai read separately), checked week by week
  against MJAA's PDF and matching it — including its unusual haftarah
  choices (the fast-day haftarah on Shabbat Shuva, Simchat Torah's
  haftarah on Shmini Atzeret), so the module agrees with the printed plan.
  One PDF erratum is corrected: Ha'azinu's Torah portion is printed as
  Deuteronomy 31:1-31:30, repeating the end of Nitzavim-Vayeilech; the
  module reads Deuteronomy 32:1-52 (reported to MJAA).
- **`utils/import_mjaa_plan.py`**: builds `data/parshat-<year>.json` from a
  saved copy of MJAA's reading-plan web page, applying a per-year table of
  page-vs-PDF corrections (the page is a hand-pasted copy of the PDF with
  garbled haftarot and a dropped weekday) and the PDF-only holiday
  readings.
- **`plan_path_for_year()` / `check_plan_fits_cycle()`**
  (`heb_devotional/reading_plan.py`): the generators now pick
  `data/parshat-<year>.json` (falling back to `parshat.json`) and refuse a
  plan whose week count doesn't match the cycle's.
- Translations for the eight parashiyot that are only read separately in
  leap years (`data/parashah_translations.json`).
- `tests/test_reading_plan.py`.
- **`utils/translit_snapshot.py`**: transliterates every unique token in
  macula-hebrew under every Hebrew scheme to a sorted TSV, so a
  `translit.py` change can be checked by diffing before/after runs.

### Changed
- **`--zip` makes one archive per module** (`main.py`): each output file
  gets its own zip beside it, named as the release files are
  (`BTB-L1.zip` for e-Sword, `BTB-L1.bbl.zip` for MySword), instead of one
  archive for the whole run.

### Fixed
- **Lemma transliterations had no stress marks** (`translit.py`,
  `utils/import_lemma_table.py`): Strong's headwords carry no accents, so
  no stress was ever marked on the L1/L2 lemma line. Where the headword
  occurs in the text with exactly the same pointing and an ordinary
  accent, the import now takes the most common such occurrence's stress
  (`él·leh`, not `el·léh`). Any other word with no accent gets the
  default: the last syllable, or the one before it in a segolate
  (`da·vár`, `mé·lekh`). On macula's copy of WLC the text covers 41% of
  headwords, and the default agrees with the text for 96% of those it
  covers. A word before maqaf, or a prefix joined to the divine name,
  stays unstressed.
- **Sheva after a nesigah stress read as silent** (`translit.py`): a
  conjunctive accent pulled back before a word stressed on its first
  syllable (nesigah) was treated like the word's own stress, closing the
  syllable: `vᵉ·háy·tah`, `vay·yóm·ru`, `yósh·ve`. Nesigah is rhythm, not
  syllable structure, so the sheva stays vocal: `vᵉ·há·yᵉ·tah`,
  `vay·yó·mᵉ·ru`, `yó·shᵉ·ve` (246 distinct words, 353 occurrences).
  Pausal and disjunctive stress is unchanged (`láy·lah`), and so are words
  whose final *-āh* is unstressed: directional he (`qéd·mah`; macula `Sd`,
  BSB `| 3fs` on a bare he) and masculine nouns/adverbs such as לַיְלָה and
  הָלְאָה.
- **Patach + yod-hiriq words stressed on the last syllable**
  (`translit.py`): `mitz·ra·yím`, `bay·yít` when only a positional accent
  (or none) was written. These are segolates, so the stress now goes on
  the patach (`mitz·rá·yim`, `bá·yit`, the dual `ya·dá·yim`).
- **Dangling hyphen from trailing maqaf** (`translit.py`): BSB's tokens keep
  the maqaf (עַל־), which came through as a trailing hyphen in every scheme
  (`al-`, `vay·hi-`). A trailing maqaf is now dropped.
- **Misplaced syllable dot at an internal maqaf** (`translit.py`): compound
  names in lemma headwords split mid-syllable (`be·t-el`, `i·sh-bo·shet`).
  The maqaf is now a word break, giving `bet-el`, `ish-bo·shet`.
- **Wayyiqtol with only a positional accent stressed on the last
  syllable** (`translit.py`): `vay·yi·vén` for וַיִּבֶן֩. A wayyiqtol pulls
  its stress back onto an open penult when the last syllable is closed:
  `vay·yí·ven`, `vay·yá·qom`, `vay·yó·mar`, Niphal `vay·yish·shá·va`. Not
  for 1cs, forms with a pronominal suffix, a hateph penult, or a jussive
  without the waw (`is_retracting_wayyiqtol`). An ordinary accent still
  decides on its own. 43 words (81 occurrences) in WLC.
- **Sheva after a silent aleph read as silent** (`translit.py`):
  `vay·yom·rú` for וַיֹּאמְרוּ, `yokh·lú`, `rosh·khá`. The sheva rule
  looked only at the letter before it; past a silent aleph it now looks at
  the vowel before that: `vay·yo·mᵉ·rú`, `yo·khᵉ·lú`, `ro·shᵉ·khá`.
  209 words (555 occurrences) in WLC.
- **Wayyiqtol/jussive final qamats read as gadol** (`translit.py`):
  `vay·yá·mat` for וַיָּ֕מָת. With the stress pulled back, a wayyiqtol or
  jussive's closed final qamats is qatan: `vay·yá·mot`, `vay·yá·qom`,
  `vay·yá·shov` (113 words, 391 occurrences). Read from the parsing
  (`is_short_imperfect`); nouns keep the long vowel (`bá·raq`). A final ה,
  mappiq or not, no longer closes a qamats's syllable (`yoh` for יָהּ is
  now `yah`).
- **Qamats before a silent final he/aleph and maqaf read as qatan**
  (`translit.py`): `moh` for מָה־, `at·toh` for אַתָּה־, `vay·yiq·ro`.
  Qamats directly before maqaf is qatan only when a consonant closes its
  syllable (`kol`); a silent ה or א leaves it open: `mah`, `at·tah`,
  `vay·yiq·ra`. 264 words (523 occurrences) in WLC changed, all this.
- **Sheva after a stressed long vowel read as vocal** (`translit.py`):
  `lá·yᵉ·lah` for לָ֑יְלָה. A long vowel leaves the sheva vocal only when
  it is unstressed (`ha·yᵉ·táh`); the stressed vowel closes its syllable:
  `láy·lah`, `ár·tzah`, `mitz·ráy·mah`, `shav`, `vay·yésht`. A stressed
  qamats is also always gadol, which fixes one-syllable words with
  pashta read as qatan: `om` for עָם֙, `shom`, `no`, `loh` are now `am`,
  `sham`, `na`, `lah`.
- **Sheva before the same consonant never vocal** (`translit.py`): the
  check compared the sheva mark instead of its letter, so it never
  matched. Now `hi·nᵉ·ní` (was `hin·ní`), `ha·lᵉ·lu`, `yᵉ·chó·qᵉ·qu`.
- **Hophal prefix read as qamats gadol after a meteg** (`translit.py`):
  `ha·chor·vát`. A Hophal's prefix qamats is now always qatan:
  `ho·chor·vát`, `to·ov·dém`, `hosh·sham·máh`; a hollow-verb Hophal
  (`yu·mát`) is untouched. Checked against every whole word in WLC
  for these three: 1,006 words changed (1,826 occurrences), each one of
  these fixes.
- **Perfect 1cs/2ms/1cp stressed on the ending** (`translit.py`): with
  only a positional accent to go on, `va·khi·tí` for בָ֭כִיתִי. These forms
  are stressed before the ending, and the parsing now says so:
  `va·khí·ti`, `a·cház·ta`, `a·már·nu`. Weqatal 1cs/2ms keep the stress on
  the ending; an ordinary accent still decides on its own. Checked against
  the whole WLC: 340 outputs changed stress, nothing else.
  `hebrew_translit()` and `HebrewTransliterator` now take the parsing tag
  itself (`parsing=`) in place of the `gadol_verb` flag.
- **Qamats qatan missed before a silent sheva** (`translit.py`, verse
  formatters): `cha·khᵉ·máh` for חָכְמָה. A qamats before a sheva is now
  qatan unless a meteg or an accent marks it gadol — `chokh·máh`,
  `oz·né`, `qor·bán`, `ya·rov·ám` — except in verb forms, which are gadol
  whether or not WLC writes the meteg (`ha·yᵉ·táh`); the pointing alone
  can't tell the two apart. The transliterator takes the token's parsing
  (BSB's or macula's tag, via the new `SourceWord.parsing`) for this; the
  Qal infinitive construct and imperative and the Hophal stay qatan
  (`zokh·rah`, `hoq·tál`). Checked against the whole WLC: 1,077 words
  changed, none of them a verb form outside those three.
- **Doubled yod dropped after hiriq** (`translit.py`): a yod with its own
  vowel or a dagesh was treated as a silent vowel letter, losing a whole
  syllable — `a·do·ni·hu` (Adonijah), `tzi·on` (Zion), `chiz·qih`
  (Hezekiah). Now `a·do·niy·yá·hu`, `tziy·yón`, `chiz·qiy·yáh`.
- **Stress from accents with a fixed position** (`translit.py`): pashta,
  segolta, telisha, zarqa, dehi, yetiv and geresh muqdam always sit on a
  word's first or last letter, so they no longer mark their own syllable.
  The stress goes on the last syllable instead (the next-to-last in a
  segolate), or where the accent is written twice, on the first copy:
  `vay·hí` (was unstressed), `at·tém` (was `át·tem`), `yyó·mer`. With two
  ordinary accents, only the last marks stress (`mo·a·dím`). An accent on
  a letter written as nothing (ayin, aleph) now carries over to the next
  vowel (`ye·ó·ru`). Checked against the whole WLC: 21,119 outputs changed
  stress only; 2,772 regained their yod.
- **Meteg marked as stress** (`translit.py`): meteg (secondary stress) got
  the stress mark like a real accent — `há·a·dám`, `váy·hi`. It's now
  ignored, except where U+05BD is silluq (the same character, as the sole
  accent of a verse-final word), which still marks stress: `le·mór`.
- **Quiescent aleph opened the next syllable in `sbl_academic`**
  (`translit.py`): `bə·rē·ʾšît`. The simple schemes drop that aleph, so it
  never showed there; `sbl_academic` writes it as `ʾ`, which now closes the
  syllable: `bə·rēʾ·šît`. An aleph whose vowel is a following holam-vav or
  shureq stays a consonant (`rā·ʾō`). Checked against the whole WLC: 997
  outputs changed.
- **Stress marked on one-syllable words** (`translit.py`): a word with a
  single syllable no longer gets a stress mark (`et`, not `ét`). Checked
  against the whole WLC: 9,969 outputs changed, all of them only that.
- **Final he kept after rafe or extraordinary dots** (`translit.py`): rafe
  and the upper/lower dots counted as vowels, so a silent final he that
  carried one was treated as consonantal — `sbl_simple` gave `hemmah` for
  Num 3:39's dotted הֵׄמָּׄהׄ but `hemma` for plain הֵמָּה. `VOWEL_POINTS`
  (which mixed vowels with dagesh, meteg, rafe, shin/sin dots and more) is
  replaced by `VOWELS` / `FULL_VOWELS`, holding vowel signs only. Checked
  against the whole WLC (89,090 tokens × 4 schemes): only Num 3:39 and
  Num 9:10 changed.
- **BGDKPT doubled after shin/sin with silent sheva** (`translit.py`): the
  shin/sin dot was counted as a vowel, so a following dagesh lene was taken
  for dagesh forte — `mishp·pa·tím` for מִשְׁפָּטִים, `yishb·bᵉ·ru` for
  יִשְׁבְּרוּ (whose vocal sheva was also lost). Now `mish·pa·tím` and
  `yish·bᵉ·ru`; the forte check counts only real vowel signs.
- **`compare_translit.py --all`** compares the whole Old Testament (one
  row per Strong's number, 9,370 rows) instead of Genesis. Tokens followed
  by a maqaf get it back, so maqaf words no longer show a false silluq
  stress (`cháy·to` for חַֽיְתוֹ־).
- **`biblical-transliteration>=0.5.6`** in `requirements.txt` (was
  unpinned): an older install (0.3.1) gave different Greek and
  `bt_phonetic` output, and pip never upgraded it.
- **`flag` column in `compare_translit.py`**: marks rows where
  brill_simple and bt_phonetic disagree on syllable count (`syllables`) or
  on which syllable, counted from the end, is stressed (`stress`), so a
  scan can start from the flagged rows (Genesis: 120 of 1,830).
- **L2 words without a helper line sat a few pixels low** (`verse_formatter/
  intralinear.py`): where L2 suppresses the helper (lemma matches the
  word), the word's top line sat lower than its neighbours', noticeable when
  one English phrase links several Hebrew/Greek words. The helper line had
  only a minimum height, so a real helper's glyphs (`ᵉ`, stressed vowels)
  made those blocks taller, and vertical centring lifted them. The helper
  line now has a fixed height (1.15em), so every block is the same height.
- **BTB-L2 silently built with no helper text** (`utils/import_bsb_table.py`,
  `main.py`): the BSB import recreates `bsb_tables.db` from scratch, dropping
  `strongs_lemma`, and the composer treats a missing table as "no lemmas" —
  so every L2 helper line came out blank with no error. The import now
  rebuilds `strongs_lemma` itself (`--skip-lemmas` to opt out), and an
  L1/L2 build prints a warning when the table is missing or the alignment
  composer (which has no lemma data) is in use.
- **5786 plan's Noach week read Mark 8-12** (`data/parshat.json`): a
  transcription slip copied week 8's NT readings into week 2, so Matthew
  6-10 was never read and Mark 8-12 was read twice. Week 2 now reads
  Matthew 6-10, one chapter a day — exactly the five-chapter gap between
  week 1 (Matthew 1-5) and week 3 (Matthew 11-15).
- **Calendar/day links dead on iOS e-Sword after scrolling** (`.refi`):
  WebKit re-snaps to the last section a touch scroll snapped to, so once
  the reader scrolled by hand, every `#anchor` jump landed for a frame and
  was pulled back — until e-Sword was restarted. Scroll snapping is now
  switched off on iOS only (`@supports (-webkit-touch-callout: none)`);
  Android keeps it. Both confirmed on-device.
- **Leap years silently mis-dated**: running a 51-week plan against a
  55-week cycle didn't raise — `derive_week_saturdays()` just stopped
  after 51 Saturdays, printed a NOTE for every week past the first split
  parsha, and the module ended four weeks early (on Sukkot).
  `check_plan_fits_cycle()` now fails before any dates are assigned.

## [1.1.5] - 2026-08-27

### Added
- **`_letters_only()`** (`verse_formatter/intralinear.py`): BTB-L2's
  secondary-line comparison (is the lemma transliteration genuinely
  different from the word's own, or is there nothing new to show) now
  compares bare letters only, NFKD-normalized, instead of exact strings —
  a trailing bound-form hyphen ("al" vs. "al-"), a stress mark landing on
  a different syllable, or a syllable separator in a different spot no
  longer trigger a helper line with nothing real to add. NFKD specifically
  (not NFD): NFD alone leaves Hebrew's vocal-shva marker (`ᵉ`, MODIFIER
  LETTER SMALL E) untouched, since its mapping to plain `e` is a
  *compatibility* decomposition, not a *canonical* one — confirmed
  `unicodedata.normalize('NFKD', 'bᵉer') == 'beer'` where NFD leaves it as
  `ᵉ` (then silently dropped by the letters-only filter, same as
  punctuation, rather than counted as the `e` it represents). NFKD is a
  strict superset of NFD, so nothing already working (stress-mark
  stripping) is lost.

- **Compound-headword lemma suppression** (`table_composer.py`'s
  `_find_compound_strongs()`): fixes 1 Sam 1:1's "Ramathaim-zophim"
  showing the identical full compound name as the lemma line on both of
  its source tokens — on BTB-L1 that reads as "the same word listed
  twice" (lemma is the only visible line there); on BTB-L2 it reads as a
  mismatch against each token's own, genuinely different, real form.
  Detected automatically each build (one pass over `tokens`, grouped the
  same way `import_bsb_table.py`'s own `vvv`/`. . .` continuation markers
  link them) rather than hand-maintained: a group of 2+ tokens sharing one
  Strong's number is flagged only when `strongs_lemma`'s own dictionary
  transliteration for that number is itself multi-word/hyphenated *and*
  doesn't match any member's own transliteration — the signature of a
  genuinely fused two-root compound headword (Bethel, Beersheba,
  Ben-hadad, Kiriath-jearim, Melchizedek, ...). Flagged Strong's numbers
  are simply dropped from the runtime lemma lookup, so every existing
  `lemma_translit or word_xlit` fallback already in
  `verse_formatter/intralinear.py` shows each token's own real form
  automatically — no rendering-code changes needed. Real data found
  ~150-200 distinct Strong's numbers behind 588 occurrences, confirming
  this needed to be computed from the data rather than hand-picked the
  way the unrelated `LEMMA_SUPPRESSED_STRONGS` list is.

  This went through several ruled-out approaches worth noting since each
  looked plausible at first: merging such tokens into one combined
  annotation block (ruled out by direct comparison against the real BIB+
  app — Gen 36:8's "Esau...Esau" merges to one block, but Num 33:9's
  "Elim...Elim" — same Strong's number, same structural shape — renders
  as two, so block count isn't the right lever, and BIB+'s finer
  per-word English-gloss splits for idioms like "you will surely die"
  rely on alignment data `bsb_tables.tsv` doesn't preserve at all);
  filtering by proper-noun tagging or by distinct source_text (both
  broken by the Esau/Elim counterexample — proper-noun tagging doesn't
  track the real distinction, and cantillation legitimately varies by
  syntactic position regardless of whether a word is repeated). See
  `utils/scan_compound_strongs.py`'s module docstring for the full
  investigation trail.
- **`--test` flag** (`main.py`): restricts a build to Genesis chapter 1
  (known trouble spots from earlier layout testing) and Matthew chapters
  1-5 (5 opens the Sermon on the Mount, exercising the words-of-Christ
  red-letter feature) only, for fast layout/CSS iteration without a
  full-Bible build. Overrides `config.yaml`'s new `books`/`chapters` keys
  in memory only — the file itself is untouched. `chapters` (optional,
  alongside the existing `books` filter) is a `{book: chapter}` dict
  capping each selected book to chapters 1 through that number — a book
  with no entry shows all of its chapters — since different books
  legitimately need different chapters for different reasons, and
  e-Sword's own chapter picker won't let you navigate into a book at all
  if chapter 1 is missing (confirmed on-device — Matthew 5 alone, with no
  1-4, was unreachable). Both `TableComposer` and `AlignmentComposer`
  honor it (`table_composer.py`'s SQL gains a per-book
  `(book = ? AND chapter <= ?)` condition; `composer.py`'s
  `_iter_target_verses()` compares it directly against `verse_id`'s fixed
  `BBCCCVVV` chapter digits, per book number).
- **BTB-L1/L2/L3 — three-tier beginner intralinear modules**, replacing the
  old two-module `BSTB`/`BSXB` pair for both e-Sword and MySword. Every
  tier shares one shape: `ro` is always the primary line — the one a
  reader actually tracks, always populated, always the Strong's link,
  higher contrast — and `rt` is always a lower-contrast secondary helper
  line below it, sometimes omitted when it has nothing to add. Only what
  fills each role changes per tier:
  - **BTB-L1** ("Berean Transliterated Bible - Level 1"): primary = lemma
    transliteration only (e.g. `reshit` instead of `H7225`); no secondary
    line at all. For readers who just want the fastest path to the
    lexicon entry, not pronunciation help.
  - **BTB-L2** ("...Level 2"): primary = the word's own full
    transliteration, always shown, so the line a continuous reader
    actually follows is never in question; the lemma becomes a secondary,
    occasional helper line below, shown only when it differs from the
    primary.
  - **BTB-L3** ("...Level 3"): primary = the original script; secondary =
    the word's own transliteration, always shown (script and
    transliteration never coincide, so there's no "matches, omit it" case
    here). The heaviest tier, unchanged in substance from the retired
    `BSXB`.

  Tapping the primary line always opens the Strong's dictionary entry, at
  every tier — the lemma at L1, the inflected word you're reading at L2,
  the actual Hebrew/Greek word at L3 — rather than a separate reference
  form sitting apart from what's actually being read. All three tiers per
  platform now share one `render_verse()` (`_ESwordBTBFormatter` /
  `_MySwordBTBFormatter`), with each tier supplying only its own
  `_primary_content()`/`_secondary_content()`.

  `main.py --mode intralinear` builds all three tiers together; `--mode
  L1`/`L2`/`L3` builds one alone. `--mode stacked` is retired. MySword's
  formatters were built first since its real inline `<a href="s...">`
  dictionary links made it the simpler platform to validate the redesign
  against; e-Sword has no way to make an inline link directly, so its
  primary line is instead paired with a hidden `<num>` tag, CSS-positioned
  over the visible line, that e-Sword auto-links to the Strong's entry.
- **Strong's lemma transliteration pipeline** powering BTB-L1/L2:
  `utils/import_lemma_table.py` parses `data/HebrewStrong.xml`
  ([openscriptures/HebrewLexicon](https://github.com/openscriptures/HebrewLexicon))
  and `data/strongsgreek.xml`
  ([morphgnt/strongs-dictionary-xml](https://github.com/morphgnt/strongs-dictionary-xml))
  into a new `strongs_lemma` table in `data/bsb_tables.db`, falling back to
  `bsb_tables.db`'s own unprefixed/unsuffixed occurrences to fill any
  remaining coverage holes. `models.SourceToken.lemma_translit` and
  `TableComposer`'s new `_load_lemma_lookup()` thread the lemma's
  transliteration through to the formatters (`AlignmentComposer` doesn't
  populate this field, so that path's L1/L2 output falls back to each
  word's own transliteration).
- **`LEMMA_SUPPRESSED_STRONGS`** (`verse_formatter/intralinear.py`):
  hard-coded exclusion list for the handful of extremely common Greek
  function words whose suppletive paradigms collapse every inflected form
  under one Strong's number (G3588 `ho`/`he`/`to` "the", G1473 `ego`/`mou`
  "I", G4771 `sy`/`sou` "you") — showing a mismatched lemma against the
  actual word was more noise than help, so these fall back to the word's
  own transliteration wherever the lemma would otherwise appear (L1's
  primary line, L2's secondary line).

### Changed
- `ro`/`rt`'s colors and roles are now fixed by tag identity rather than
  by tier: `ro` (primary) is always `COLOR_TRANSLIT` (`#475eaf`, link-blue,
  overridable to `COLOR_UNLINKED` `#666666` via a `class="unlinked"` when
  there's no Strong's number), `rt` (secondary) is always `COLOR_ANCIENT`
  (darkened this version from `#479faf` to `#2f747a` for better contrast —
  ~3.1:1 against white before, ~5.4:1 after, at nearly the same hue).
  Since the mapping no longer varies by tier, both colors now live once in
  the shared base CSS instead of being redeclared per formatter.
- **Constants and class names in `verse_formatter/intralinear.py` renamed
  to describe the current primary/secondary design instead of the retired
  `BSXB`-era "stacked"/"translinear" naming**: `COLOR_TRANSLIT` →
  `COLOR_PRIMARY`, `COLOR_ANCIENT` → `COLOR_HELPER`, `_ESWORD_STACKED_CSS` →
  `_ESWORD_SCRIPT_CSS`, `_MYSWORD_TRANSLINEAR_CSS` → `_MYSWORD_SCRIPT_CSS`,
  `ESwordStackedFormatter` → `ESwordScriptFormatter`,
  `MySwordStackedFormatter` → `MySwordScriptFormatter` (matching L3's own
  primary content — the original script — the same way `Lemma`/
  `LemmaDetail` are named after L1/L2's). Pure rename, no behavior change;
  updated everywhere the old names were imported or referenced
  (`verse_formatter/__init__.py`, `main.py`, `docs/DEVELOPMENT.md`).

### Fixed
- **MJAA reading-plan devotions showing two days side by side on e-Sword
  tablets** (`heb_devotional/esword.py`): `render_devotion_html()` now
  wraps each day's content in `<div class="devotion-day">` with
  `width:100%; display:block; box-sizing:border-box`, so e-Sword's tablet
  layout can no longer lay two days out in the same row.
- **Reading-rhythm break on BTB-L2**, found through real on-device use:
  an earlier version kept the lemma as the always-visible primary line and
  suppressed the word's-own-transliteration secondary line whenever it
  matched the lemma. For anyone using the secondary line as their actual
  reading line (common in Greek, where lemma and inflected form coincide
  often), its intermittent disappearance broke reading rhythm and invited
  "is this word missing from the source?" questions. Promoting the word's
  own transliteration to the always-shown primary line (this version)
  means the line people actually read is never in question, and the lemma
  is free to be genuinely optional underneath it without costing anyone
  their place.
- A related round of layout bugs surfaced by the same on-device testing:
  a secondary line reduced to a bare `''` (rather than a space) for the
  "nothing to add" case collapses to no meaningful height, so `.ilb`'s
  vertical-align:middle centers that one word's shorter box differently
  than its two-line neighbors, riding its primary line down to the
  English baseline alone — fixed by always emitting a space instead, plus
  a `min-height:1em` on the (possibly-space-only) secondary line's CSS
  rule. L3's Hebrew-only `font-size:1.2em` boost on the original-script
  line stays scoped to L3's own CSS block rather than the shared base, so
  it never leaks into L1/L2's transliteration-only primary line.
- **BTB-L1 riding the English baseline instead of its intended raised,
  superscript-like position**, on both platforms — a regression introduced
  by the `ro`/`rt` role swap above and caught in the same on-device round:
  L1 initially omitted `<rt>` entirely rather than emitting it empty,
  since L1 genuinely has no secondary *content*. But the raised appearance
  was never about position, only about box height — a second line's worth
  of reserved height (even invisible) is what shifts `ro`'s vertical
  midpoint up under `.ilb`'s vertical-align:middle. Dropping `<rt>`
  entirely dropped that reserved height too, so `ro` centered like any
  other one-line box: at the baseline. Fixed by having L1's
  `_secondary_content()` return `' '` unconditionally rather than `None`.

## [1.1.4] - 2026-08-07

### Added
- **Hebrew-calendar devotional modules** (`heb_devotional/`, new pipeline, separate from `main.py`): generates an e-Sword Daily Devotional (`.devi`) and a MySword Journal-format reference book (`.bok.mybible`) from `data/parshat.json` (the MJAA "Bible in a Year" reading plan — weekly Torah/Haftarah portions plus daily OT/NT readings, keyed to Simchat Torah through Simchat Torah) and a live Hebcal fetch (real Shabbat/holiday dates, Hebrew dates, and annotations for fasts, Rosh Chodesh, special Shabbatot, and Yom Tov status). `heb_devotional/reading_plan.py` holds the shared, format-agnostic logic; `esword.py` and `mysword.py` each own their format's rendering and SQLite writing. Both take the target Hebrew year as an optional first CLI argument (`python -m heb_devotional.esword 5787`, default 5786). See `docs/DEVELOPMENT.md`'s new Devotional Modules section.
- **`data/parashah_translations.json`**: English translation for each of the 51 parashah names, shown under the Hebrew heading in both devotional formats.
- **`chapters` table** (`utils/import_bsb_table.py`, `data/bsb_tables.db`): precomputed book/chapter → verse-count, needed to fill in real verse ranges for the e-Sword devotional's bare "book chapter" references — e-Sword's `<ref>` tag doesn't resolve one without an explicit range (confirmed against the real app, undocumented). MySword's own bible link needs no such lookup — a bare chapter reference there links with the documented `&w=1` ("show the whole chapter") suffix instead, one link per chapter (a verse-less multi-chapter reference can't safely be one combined link — MySword misreads a `book.chapter-chapter` href's trailing number as a verse range on the first chapter, not a second chapter).
- **MySword devotional structure**: Index → month page (a real Sunday-first calendar table, with prev/next links to adjacent months and CSS classes on holiday/fast days) → day page (with prev/next-day links, skipping any day the reading plan doesn't cover), navigated via MySword's own `#j <id>` journal links, with `details.customcss` styling everything once instead of e-Sword's per-row inline `<style>`.

### Fixed
- **Red-letter (words of Christ) runs in the intralinear modules** (`ESwordIntralinearFormatter`, `MySwordIntralinearFormatter`, and their `Stacked` subclasses via inherited `render_verse()`): each token's English text was wrapped in `red_letter_tags` individually, so a word's trailing punctuation — split off by `_split_trailing_punct()` to land after its ruby/lemma annotation instead of before it — ended up outside the closed `<red>`/`<FR>` tag and rendered unstyled. `render_verse()` now tracks `is_red` run boundaries directly: `red_letter_tags[0]` opens once when a run starts and `red_letter_tags[1]` closes once when the next token isn't red or the verse ends, so punctuation, notes, and the ruby annotation for every token in the run sit inside one open span. Confirmed on-device on both e-Sword and MySword — the ruby elements' own color rules still win by CSS specificity against the enclosing red tag. Also cuts the number of open/close tag pairs emitted for longer red-letter passages.

## [1.1.3] - 2026-07-21

### Fixed
- **Overlong reverse-interlinear lemma rows** (`ESwordReverseInterlinearFormatter`, `MySwordReverseInterlinearFormatter`): an aligned token with many source words under a short English gloss (a multi-word Hebrew number under a numeral like "43,730.") or one long-transliteration word used to either wrap unevenly across sub-rows (e-Sword's CSS) or run the row off the page with no wrap at all (MySword — bad, since swiping is also the chapter-navigation gesture, making the overflow unrecoverable). `_group_source_words()` now builds one length-matched first `<ilb>` row — lemmas added while their cumulative transliteration length stays under the English label's width, floored by the new `VerseFormatter.min_lemma_row_len` so a short gloss still gathers more than one lemma instead of collapsing to a single lemma per row — then breaks every remaining source word out into its own singleton `<ilbc>` continuation block, rather than re-grouping them further. Continuation blocks reuse the same `<trn>`/`<t>` tag with `&nbsp;` so the label's `border-bottom` underline keeps drawing under them, and sit flush against the previous block (`margin-left:0`) so the underline reads as one unbroken line tying the continuation back to its English label.

## [1.1.2] - 2026-07-10

### Added
- **RMAC morphology resolution pipeline** (`utils/import_bsb_table.py`): a new `morph` column on `tokens`, populated by mapping BSB's own `parsing_short` strings onto RMAC codes (`data/rmac.json`, cross-walked via `data/rmac_morph.csv`). Compound values are resolved segment-by-segment into a pipe-delimited code (`_resolve_segment`/`_resolve_morph`); Hebrew/Aramaic verb stems are composed from binyan+conjugation into synthetic verb codes (`_compose_hebrew_verb`, `_BINYAN_VOICE`, `_CONJUGATION_TENSE_MOOD`), validated against real LXX-tagged morphology data; pronominal object suffixes are split into their own linked morpheme (`_compose_object_pronoun`) rather than fused into the stem; directional-he on proper nouns is recognized instead of forced into a fake possessive; paragogic nun and stray variant-suffix characters are dropped; a resolvable stem keeps its code even when an attached suffix has no confident mapping (bracket-fallback). Resolves 99.97%+ of tokens with no guessing.
- **BSRB — reverse interlinear module**, for both e-Sword (`ESwordReverseInterlinearFormatter`) and MySword (`MySwordReverseInterlinearFormatter`): source word on top with transliteration, Strong's number, and the new resolved RMAC morphology code stacked below, each a tappable link into an installed Strong's/RMAC dictionary. Renamed from the working title `BSBri+` to `BSRB` to avoid colliding with Berean's own official `BSIB` e-Sword module (and an unofficial `BSIB+`), matching the existing `BSTB`/`BSXB` naming family. `docs/INSTALL.md` gained a full description, download links, and screenshots for both platforms.
- **`utils/build_rmac_module.py`**: builds the RMAC dictionary module e-Sword/MySword link into from `<num>`/`<tvm>` tags. Must be named exactly `RMAC` — e-Sword's morphology-code linking is a hardcoded lookup by module name, not a generic one, so a module named anything else (e.g. `RMACE`) silently fails to link.
- **Provided-transliteration mode**: setting `transliteration.hebrew`/`.greek` to `null` in `config.yaml` skips scheme-based transliteration and uses BSB's own supplied transliteration column instead (falling back to raw source text where a token has none).
- **`transliteration.syllable_sep`/`.stress_marker` config keys**: override whichever Hebrew scheme's own bundled separator/marker (or supply one when using provided-transliteration mode, which has no scheme to bundle a default), so OT and NT read as one consistent format instead of Greek silently inheriting Hebrew's scheme default, or getting no syllable marking at all under provided mode. `null`/omitted falls back to the scheme's own bundled value; `""` is a distinct, explicit "no marker at all" override.
- **`--zip` names the archive from the actual module abbreviation(s) produced** (e.g. `BSTB_BSRB.zip`) instead of `<translation>_<format>`, via a new `writer_abbreviation()` helper that reads the abbreviation off either a writer's formatter profile or, for `OSISWriter`, the writer itself.

### Fixed
- `HebrewTransliterator.transliterate()` was silently discarding `syllable_sep`/`stress_marker` overrides — it called `hebrew_translit()` with only the scheme name, never the merged overrides dict it had built. `hebrew_translit()` and `HebrewTransliterator.__init__` now both thread `scheme_overrides` through to the actual transliteration call.
- Greek syllable-marker insertion silently did nothing on BSB's real provided transliteration: vowel detection (`_xlit_vowel_spans`) only recognized plain ASCII vowels, missing the precomposed macron vowels (`ē`, `ō`) BSB's data actually uses. Fixed with NFD-normalized base-letter comparison (`_xlit_base_vowel`).
- Multiple e-Sword/MySword layout bugs surfaced by on-device testing (Android/iOS) in the new BSRB module: English gloss crammed over only the first of several lemmas instead of centering across all of them (nested flex group fix); morphology tags widening their container instead of wrapping to a new line (a circular flex-sizing trap — `lm`'s width was derived from its own widest, unwrapped child — fixed by anchoring `lm` to `width:100%` of its row slot, plus `align-items:stretch`); empty `<span class="strong"></span>` collapsing to zero height as a flex item with no content to size against; a stray self-closing `<span/>` (not valid HTML for a non-void element) nesting all following markup inside it and compounding font sizes; e-Sword's native `<ruby>/<rt>` fixing word/transliteration overlap but requiring an explicit line-height override.

## [1.1.1] - 2026-07-05

### Added
- **`--zip` CLI option** (`main.py`): bundles a run's actual output file(s) into `output/<translation>_<format>.zip` — e.g. both e-Sword intralinear + stacked files together, or all six `--format all` targets in one archive. Every writer now exposes `self.output_path` (`OSISWriter`'s was previously private and inconsistent with the SQLite-backed writers) so `main.py` can find what it just wrote.

### Changed
- Module title changed from "BSB Intralinear Bible" to "Berean Standard Transliterated Bible" (`README.md`).
- `docs/INSTALL.md`'s AHLB section expanded: explains the pictograph/root-word approach and where to find the lexicon's introduction on each platform (e-Sword's "Reference" section vs. MySword's entries "01"-"16", searchable as "01").
- `utils/import_bsb_table.py`'s default source path moved from `data/bsb_tables.tsv` to `local/bsb_tables.tsv`.

### Fixed
- Trailing punctuation in the Intralinear layouts (e-Sword/MySword) was rendering directly after the English word, ahead of its transliteration/source-word annotation, instead of after it. `_split_trailing_punct()` now splits it off the raw English before `transform_english()` runs and re-appends it after the source-word markup. (Along the way, fixed a regression this introduced: the trailing-punctuation character class briefly included `]`, splitting supplied-word brackets like `"[Jesus]"` into an unbalanced `"[Jesus"` + `"]"` before the bracket-stripping regex ever saw them.)
- Hebrew *paseq* (U+05C0, `׀`) — a real Masoretic cantillation mark that looks like an ASCII `|` — was rendering at 1.5-2x the surrounding Hebrew's size in both e-Sword and MySword (a target-font/glyph issue with no known fix). Now stripped from displayed source text only; the stored `tokens.source_text` column keeps the authentic character untouched.
- Letter-suffixed Strong's numbers (`0871a`, `2050b`, etc.) from macula-hebrew/macula-greek were being stripped to their bare digits and linked anyway — reversing v1.0.1's original fix, which turns out to have been wrong. The trailing letter marks a grammatical morpheme (preposition/article/conjunction) tagged with a pseudo-Strong's slot borrowed from an unrelated real entry's number, not a genuine sense-disambiguated Strong's number: confirmed against the classic Strong's dictionary, `0871a` (the bare preposition *bet*) strips to H871, which is really "Atharim" (Num 21:1); `2050b` (the conjunction *waw*) strips to H2050, which is really "imagine mischief" (Ps 62:3). `composer.py` (`AlignmentComposer`'s live path) and `table_composer.py` now suppress the number entirely instead of resolving it to the wrong dictionary entry. e-Sword/MySword intralinear formatters mark the resulting unlinked word with `<rt class="unlinked">` (a dimmer, grayish-blue) instead of leaving a dead `<num>`/`<a href>` behind, so it reads as "known unavailable" rather than a broken link.
- README.md's screenshot reference pointed at a doubled `bsxb_ot2_mysword.jpg.jpg` filename instead of the real `bsxb_ot2_mysword.jpg`.

## [1.1.0] - 2026-07-04

### Added
- **`TableComposer` pipeline** (`table_composer.py`, `utils/import_bsb_table.py`, `data/bsb_tables.db`): an alternative to `AlignmentComposer`'s live macula-hebrew/macula-greek/Alignments join — parses the full BSB interlinear export (`bsb_tables.tsv`, from berean.bible/downloads.htm) into a normalized SQLite `tokens`/`verses` database once, then reads it directly. No external repos to clone (85MB vs. the ~4.5GB `macula-hebrew` alone), and now the recommended starting point. `composer` in `config.yaml` (or `--composer`) selects it explicitly; when not set, it's auto-detected from whether `table_db` exists on disk, so a built database is picked up with zero config changes.
- **`data/books.db`** (`utils/build_books_table.py`): replaces `bible_books.py` with a real book-metadata table (osis_id, display_abbrev, usfm_number, testament, canon_order) derived from `biblelib`, fixing a latent fragility in `composer.py` that sliced biblelib's raw iteration order at magic-number positions to separate OT/NT.
- **`VerseFormatter.render_header()` / `parse_headers()`**: parses the raw `Hdg` column's `<p class=|hdg|>...` wrapper into `(class, text)` segments. e-Sword skips the main `hdg`/`suphdg` section headings — its own built-in pericope display already shows them, and rendering both would double them up — rendering only `acrostic`/`ihdg`/`subhdg` inline; MySword renders every class via its own `<TS>...<Ts>` title tag instead.
- **`VerseFormatter.transform_english()` / `bracket_replacement` / `brace_replacement`**: independently strip, keep, or restyle the BSB text's two distinct translator-supplied-word markers — `[brackets]` (broadly supplied words: pronouns, articles, referents) and `{braces}` (English auxiliary/modal verbs implied by the source verb's own tense/mood, e.g. `{will}`, `{do}`, `{let}` — a separate, narrower category from brackets).
- **`Par`-column paragraph styling** (`AlignedToken.par_class`): Psalm superscriptions (`pshdg`), quoted inscriptions (`inscrip`), and liturgical refrains (`selah`) now render their English in italics, without touching the adjacent source-word/transliteration markup. Tracked as forward state across the whole verse stream, since these paragraphs routinely span more than one verse.
- **Cross-references for `TableComposer`**: `verses.crossref`'s raw HTML is converted at import time into the same plain `"Joh 1:1-5; Heb 11:1-3"` shape `AlignmentComposer`'s `bsb_xrefs.json` already used. New `Reference` dataclass, `parse_reference()`, `transform_reference()`, `render_crossref()` replace the old ad hoc xref-marker helpers; whole-chapter-range and book-span references (no single verse target) anchor to the range's first chapter where the format supports a separate label/target (MySword's `RX` tag), or fall back to plain non-linked text (e-Sword's `ref` tag).
- **Opt-in red-letter (words of Christ)**: `output.red_letter` in `config.yaml` (off by default — the source data doesn't mark God's direct OT speech the same way, so red-letter here is NT-only by construction). Tracked on `AlignedToken.is_red`, independently of `par_class` since it can ride along with any paragraph type. Renders using each app's own native markup — e-Sword's `<red>...</red>`, MySword's `<FR>...<Fr>` — so the reader's own display-setting toggle controls visibility, not a fixed CSS color.
- **`sample_{format}_{abbrev}.html`** preview files: CSS + the first verse from each testament, written next to each build's output and reported once by path — replaces the old `xml.etree`-based console pretty-printer, which choked on most real output (our HTML isn't well-formed XML) and dumped a parse error plus raw markup to console for nearly every build.
- **`docs/TABLE_COMPOSER_STATUS.md`** and **`docs/BSB_TABLES_SOURCE_ERRORS.md`**: living status/known-issues tracker for the new pipeline, and a report of confirmed data-entry errors in `bsb_tables.tsv` itself worth flagging upstream.

### Changed
- `BibleComposer` renamed to `AlignmentComposer`; extracted a `Composer` ABC so `TableComposer` and `AlignmentComposer` are interchangeable from the writers'/formatters' point of view.
- MySword note ids remapped to small numbers that reset each chapter (matching e-Sword's existing convention) instead of leaking `TableComposer`'s raw, large `bsb_sort`-based ids straight into `<RF q=...>`.
- MySword now renders section headers by default (previously skipped, matching e-Sword's doubling workaround — which MySword doesn't actually need).

### Fixed
- Bare-ellipsis misdetection in `utils/import_bsb_table.py`: a normalization-ordering bug was collapsing the real `. . .` continuation marker's own internal spacing before the ellipsis-artifact check could see it, making 11 rows look like an unrelated bug.
- 116 rows had berean.bible's own inline verse-number-anchor HTML leaking into the `BegQ` column instead of a real quote mark (e.g. Psalm 121:1 rendering literal `<span class=|reftext|>...` right before "I lift up").
- `par_class`/`is_red` paragraph state was incorrectly reset every verse instead of persisting across verse boundaries — a paragraph (red-letter passages especially) routinely spans more than one verse. Red-letter token count across the full Bible went from 15,373 (buggy) to 28,999 (fixed) once verses stopped losing track of state they'd already entered.

## [1.0.2] - 2026-07-02

### Added
- **BSB parallel-passage cross-references** (`utils/extract_bsb_xrefs.py`, `data/bsb_xrefs.json`): replaces the ~500,000-entry TSK cross-reference set with a much smaller, more useful set extracted directly from BSB USX source files' `<para style="r">` section references. Each is attached to the next verse encountered after it in the file.
- **`bible_books.py`**: canonical USX-code / display-abbreviation / book-number (1-66) table shared by the extraction script and the verse formatters, so the abbreviation scheme is defined once and book numbers are derived from `biblelib` rather than hand-counted.
- **MySword cross-reference rendering**: cross-references now render as real, tappable links using MySword's `<RX b.c.v[-v]>` tag, with each verse's group of references nested inside one `<RF q=R{key}>...<Rf>` popup (plus the reference's own display text, since bare `RX` tags have no visible label of their own).
- **MySword lemma rendering reworked to match e-Sword**: both now emit `<span class="ilb"><ruby>...` markup directly (previously MySword emitted `<lemma sn="...">` tags transformed by a VerseRules regex at render time).

### Changed
- Config key `tsk` renamed to the generic `crossrefs`, now pointing at `data/bsb_xrefs.json` by default.
- `output.xref` defaults to `1` (cross-references shown at the start of the verse) instead of `0`.

### Fixed
- MySword builds were silently dropping cross-references entirely: `MySwordWriter` never forwarded `xref_placement` to the renderer, and none of the MySword formatters referenced their `xrefs` parameter at all.
- `textwrap.dedent()` was a no-op on the MySword CSS blocks because one line was tab-indented while its siblings used spaces, so the dedent call found no common prefix to strip.
- MySword cross-reference popups rendered blank on-device: the popup content was nothing but bare `<RX>` milestone tags with no accompanying visible text for the popup to display.

## [1.0.1] - 2026-06-25

### Added
- **Greek syllabification and stress markers**: `add_greek_syllable_markers()` function maps Greek nuclei (vowels, diphthongs, iota subscript) to the bt transliteration output and inserts `ꞏ` syllable separators and combining-acute stress markers derived from original Greek diacritics. Activated automatically for any Hebrew scheme that defines `syllable_sep`/`stress_marker` (e.g. `phonetic_dot`).
- **Regression test suite** (`tests/test_translit.py`): 50 tests covering qamats gadol/qatan, pe/samekh paragraph markers, doubled-consonant separator, and Greek syllabification.
- **e-Sword reverse interlinear** (`.bbli`): English on top, source script / transliteration / Strong's / morphology below each word, using custom `<qi>`, `<e>`, `<lem>` tags styled via the `Mods` CSS table
- **MySword interlinear stacked** variant: original script stacked under transliteration using `<ruby>/<rt>` tags with `inline-flex; flex-direction: column-reverse` — works for both Hebrew and Greek
- **Verse preview**: first verse of each testament is pretty-printed during processing; MySword also applies VerseRules transforms and shows both intralinear and stacked output
- **Transliteration Comparison** - (`utils\compare_translit.py`) transliterates all words in Genesis/Matthew in several schemes and outputs to tsv file for comparison.
- **Reorganized and refactored** - cleaned up code structure.

### Fixed
- Strong's suffixes (e.g. `H871a`) stripped before normalization so dictionary links resolve correctly
- Strong's corrected to for Aramaic words 
- Doubled tail text in verse preview (ET.tostring already includes tail)
- Monosyllabic qamats qatan over-firing: qamats in a monosyllabic word is always gadol (ā); added cantillation/meteg guard in `is_qamats_qatan` to prevent it from returning `True` in an inherently accented syllable.
- Pe/Samekh paragraph-marker false positives: ס and פ inside real words were incorrectly skipped as section markers. The skip now only fires when the token contains no other Hebrew consonants.
- Greek digraph splits: φ→ph, χ→ch, θ→th etc. were split across syllable boundaries (e.g. `taphꞏro` instead of `taꞏphro`). Fixed by using Greek consonant count + `_gk_onset_length()` + atomic digraph walk.
- Iota subscript phantom syllables: ᾳ/ῃ/ῳ were counted as single-vowel nuclei, producing an extra syllable. Fixed by detecting the combining ypogegrammeni (U+0345) and marking the nucleus as consuming 2 xlit vowels.

