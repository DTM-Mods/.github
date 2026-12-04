# GIANTS ModHub rules (HUB)
What GIANTS' TestRunner (ModHub's check on every upload) and GIANTS' "ModHub Guidelines - Farming Simulator 25"
reject a mod for, as far as `ci/fs25_mod.py check` and `build` can tell from the files. All of them are skipped
with `--no-modhub` (`modhub: false` in a mod's `build.yml`, for the forks that never go to ModHub).

## TestRunner rules
- **HUB-001** `descVersion` must be 116; any other value is an error (a missing one is CHK-003).
- **HUB-002** The version must be exactly four numbers `a.b.c.d`, a at least 1; anything else is an error:
  `0.9.0.0`, `1.0.0`, `1.0.0.0.5` and `1.0.0.0-beta` are.
- **HUB-003** At version 1.0.0.0, a description in any language that mentions a changelog is an error.
- **HUB-004** A missing or empty English or German description (`<description><en>`, `<de>`) is an error, one per
  language.
- **HUB-005** For an update (a version other than 1, 1.0, 1.0.0 or 1.0.0.0), every description language without
  the word "changelog" gets a warning.
- **HUB-006** A title translated to exactly the English title is a warning naming those languages.
- **HUB-007** The mod icon (`iconFilename`) given as a `.png` is an error; the shipped icon `.dds` (the `.png` name
  with `.dds`) must be DXT1, have no mipmaps (at most one level) and be 512x512, each an error otherwise.
- **HUB-008** Every shipped file type must be one ModHub accepts (`.xml .lua .dds .i3d .shapes .anim .ogg .wav
  .gls .ogv .gdm .grle .cache`); any other is an error, and for `.png`, `.tga` and `.jpg` the message says to
  export it as `.dds`.
- **HUB-009** Every shipped `.dds` must be a valid DDS file, compressed as DXT1, DXT5, ATI1, ATI2, BC4U, BC5U, BC5S
  or with a DX10 header; an uncompressed or other one is an error.
- **HUB-010** A call of `pcall` or `xpcall` in shipped Lua code is an error with the file and line; the words in
  comments, in strings, as part of a longer name or as a field or method (`x.pcall`, `x:pcall`) don't count.
  Under GitHub Actions the error is an annotation on that file and line.
- **HUB-011** A shipped Lua file with lines over 200 characters gets one warning with their number and the first
  such line.

## GIANTS' FS25 ModHub guidelines
- **HUB-020** The zip name (`--name`, else `MOD_NAME`, else the folder name) must be `FS25_` followed only by
  English letters, digits and `_`; a name with a version number in it (`_1_2`, `_v2`, `_V1`) is an error too.
- **HUB-021** A store item whose `storeData/brand` is a brand the mod defines itself (`<brand name=...>` in
  modDesc, any case) is an error: GIANTS allows no fantasy brands.
- **HUB-022** A brand icon the mod defines (`<brand image=...>`, `.png` read as `.dds`) must be 512x256, BC3 (DXT5)
  or BC7 (a DX10 header), without mipmaps.
- **HUB-023** Every `<image>` in a shipped XML file (a shop image, `$moddir$` stripped, `.png` read as `.dds`) that
  ships must be 512x512, BC3 (DXT5) or BC7 (a DX10 header), without mipmaps. A shop image that is the mod icon
  file is an error.
- **HUB-024** The mod must have a description in every language its own texts come in: the `_xx.xml` files of its
  l10n prefix and the languages in modDesc's `<l10n><text>` entries. The missing ones are listed in one error.
- **HUB-025** The description follows GIANTS' template for the mod's kind; a label missing from the start of every
  line (after any non-word characters) is an error. A mod with a store item whose XML root is `<placeable>`:
  English `Category:` `Price:` `Monthly upkeep:`, German `Kategorie:` (or `Shopkategorie:`, `Category:`) `Preis:`
  `Monatliche Unterhaltskosten:`. Any other store item is a vehicle: English `Category:` `Price:`, German
  `Shopkategorie:` (or `Kategorie:`) `Preis:`. A mod without store items is a script mod: with `<action>`s in
  modDesc it needs `Hotkeys:` and `Tastenkombinationen:`, without any it needs no labels.
- **HUB-026** ModHub screenshots in `modhub/screenshots/` (`.jpg`, `.jpeg`, `.png`): none is a warning, fewer than
  3 is an error, and each must be 1600x900 (checked when Pillow is installed).
- **HUB-027** The screenshots are checked whatever modDesc holds: a mod without a `<description>` gets HUB-004's
  errors and the screenshot checks too.
- **HUB-028** A screenshot Pillow can't read (a broken file, or another file type with a `.jpg` or `.png` name) is
  an error naming it (`modhub/screenshots/x.jpg isn't an image Pillow can read`), not a crash; the other
  screenshots are still checked.

## Turning them off
- **HUB-030** With `--no-modhub` none of the rules in this file runs: a mod that breaks TestRunner's rules and
  GIANTS' guidelines (descVersion, version, descriptions, icon, file types, DDS formats, `pcall`, the zip name, brands,
  shop images, templates, screenshots) gets no error or warning from them, and the basic checks
  ([checks.md](checks.md)) still run.
