# American English check (ENG)
`ci/american_english.py` finds British spellings and terms in a mod's English texts, with the American word to
use instead. The spec check runs it on every mod with `spec-check` (see SPEC-034); it also runs on its own.

## Words
- **ENG-001** It reports British spellings with their American form: the `-our` words with their endings (`colour`,
  `colours`, `coloured`, `favourite`), the `-ise` words (`organise`, `organisation`, `fertiliser`), the `-yse`
  words (`analysed`), the `-re` words (`centre`, `metres`), and a list of others (`travelled`, `tyre`, `plough`,
  `grey`, `licence`, `whilst`).
- **ENG-002** It reports British terms with the American one: `maize` (corn), `rapeseed` and `oilseed rape`
  (canola), `lorry` (truck), `petrol` (gasoline), `catch crop` or `catch-crop` (cover crop), `muck spreader`
  (manure spreader), `silage clamp` (bunker silo), `car park` (parking lot), plurals kept.
- **ENG-003** The suggestion keeps the word's case: all capitals stay capitals, a capital first letter stays.
- **ENG-004** Words spelled the same in both (`analyses`, `exercise`, `promise`, `advertise`, `acre`,
  `parameter`, `spelt`) aren't reported, and neither is a word inside a name (`ui_colour`, `ColourPicker`,
  `colour2`).

## What it reads
- **ENG-010** `--mod DIR` reads the mod's English texts: every `<en>` element in `modDesc.xml` (with everything
  under it), the values of the English l10n file (`<l10n filenamePrefix="P">` gives `P_en.xml`: the `text`
  attribute and the content of `<text>` elements, and the `v` attribute of `<e>`), never its keys, and the
  `.md` files in the mod's root and anywhere under `docs/` and `modhub/` (folders starting with `.` skipped).
- **ENG-011** In markdown, fenced code blocks, code spans, link targets and web addresses are skipped.
- **ENG-012** Given files instead of `--mod`, it reads each: a file named `modDesc.xml` as a modDesc (only its
  `<en>` texts), a `.md` file as markdown, any other as plain text.
- **ENG-013** An XML file that doesn't parse gives no hits (the build reports the broken XML).
- **ENG-014** Every hit is reported on the line it is on in the file, also inside a description of several lines.

## Output
- **ENG-020** Each hit prints as `<file>:<line>: '<british>' is British English: write '<american>' (DTM mods use
  American English)`, then the count; it exits 1. With nothing found it prints `American English: nothing
  British found` and exits 0.
- **ENG-021** Without arguments it prints its help and exits 2; with `-h` or `--help` it prints its help and exits
  0; `--mod` without an existing folder is a usage error (exit 2).
