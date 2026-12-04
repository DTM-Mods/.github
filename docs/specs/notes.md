# Version and release notes (NOTES)
`ci/fs25_mod.py version` and `notes`: the version the shared workflow releases, and the text of its release
page. They read the mod's files only; they never check or build.

## Version
- **NOTES-001** `version` prints the trimmed `<version>` of `modDesc.xml` and exits 0; without a readable
  modDesc it reports the error, prints an empty line and exits 1.

## Release notes
- **NOTES-010** `notes VERSION` prints the section for VERSION from the first of `PATCH_NOTES.md`,
  `RELEASE_NOTES.md`, `CHANGELOG.md` and `README.md` that has one: a markdown heading with VERSION in it, not
  followed by another letter, digit or `_` (`## 1.2.0.0 (May)` and `## v1.2.0.0` count, `## 1.2.0.01` doesn't;
  see also NOTES-016).
- **NOTES-011** A section runs until a heading of the same or a higher level, a `---` line, or a line starting
  with `<p `, `<!--` or `<details` (README footers and banners); deeper headings stay in it. Leading and trailing
  blank lines are dropped.
- **NOTES-012** An empty section doesn't count: the search goes on to the next heading and the next file.
- **NOTES-013** Without a section, the notes are the `Changelog VERSION:` block of the English modDesc
  description (`Changelog v1.2.0.0` works too, any case), up to the next blank line.
- **NOTES-014** Without that, `VERSION - text` lines in the English description (a dash, an en dash or a colon with
  spaces around it) become a list of `- text` lines.
- **NOTES-015** Without any of these the output is empty and the exit code 0. `notes` without a version is a usage
  error (exit 2).
- **NOTES-016** In a heading, VERSION must be a whole version: right after a digit or a `.`, or followed by a `.`
  and a digit, it is part of another version and the heading isn't its section (for `1.2.0.0`, `## 11.2.0.0`
  isn't; for `1.2.0`, `## 1.2.0.1` isn't). `## 1.2.0.0.` at the end of a sentence still counts.
