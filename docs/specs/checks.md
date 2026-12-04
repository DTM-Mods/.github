# Mod checks (CHK)
The basic checks `ci/fs25_mod.py check` and `build` run on every mod, with or without the GIANTS ModHub rules
(those are in [modhub.md](modhub.md)). Errors fail the build; warnings are only reported.

## modDesc.xml
- **CHK-001** A missing `modDesc.xml` in the root is an error (`modDesc.xml is missing in the repository root`),
  and so is one that doesn't parse (`modDesc.xml doesn't parse: ...`).
- **CHK-002** A modDesc without `<version>` (or an empty one) is an error; a version that isn't four numbers
  `X.Y.Z.W` is a warning.
- **CHK-003** A modDesc without the `descVersion` attribute is an error.
- **CHK-004** A modDesc without an English title (`<title><en>`) is a warning.
- **CHK-005** `<l10n filenamePrefix="P">` in modDesc needs `P_en.xml` in the zip; without it, an error.
- **CHK-006** A prefix written with backslashes (`l10n\l10n`) is read with `/` (`l10n/l10n_en.xml`), as the
  ModHub language check (HUB-024) and the American English check read it.

## Shipped files
- **CHK-010** Every shipped `.xml` and `.i3d` must parse; one that doesn't is an error naming the file and the
  parser's message.
- **CHK-011** In a shipped `.i3d`, every attribute value or short element text (under 260 characters, no child
  elements) that names a file (it ends in `.xml .lua .i3d .shapes .anim .dds .png .ogg .wav .gdm .grle .txt`,
  any case) must be in the zip; a missing one is an error. The `name` attribute is never a reference.
- **CHK-012** In `modDesc.xml`, a missing file named by `iconFilename`, `sourceFile`, `specialization`, `type`,
  `storeItem` or `filename` is an error; a missing file named by any other element is a warning.
- **CHK-013** In any other shipped XML file, a missing file whose path has a folder in it is a warning; a bare file
  name (a vehicle in a configuration list) isn't checked.
- **CHK-014** A reference that matches a shipped file only when the case is ignored is an error in every XML and
  i3d file, naming the file's real path (`case must match on the server`).
- **CHK-015** References resolve against the referencing file's folder or the mod root; `$moddir$` points at the
  root. A reference to a `.png` is satisfied by the `.dds` of the same name. References that leave the mod
  (`..` above the root), into the game (`$data...`, `data/`, `datas/`) or to the web (`http...`) aren't checked.
- **CHK-016** A shipped `.lua` over 512 KB is an error (GIANTS' limit).
- **CHK-017** A shipped `.lua` that no other shipped `.xml` or `.lua` names is a warning: probably never loaded.
  Named means its file name appears in that file, or (in another Lua file) its name without `.lua` stands after a
  quote or `/` and before a quote or `.` (`source(dir .. "Helper" .. ".lua")`). The first five get a
  warning each; the rest share one warning that counts and lists them.
- **CHK-018** More than `--max-files` (default 128, GIANTS ModHub's limit) shipped files is an error;
  `--max-files 0` turns the limit off.

## Tag, output and exit code
- **CHK-020** With `--tag`, the tag must be `v<modDesc version>`; any other tag is an error.
- **CHK-021** `check` and `build` exit 1 when there is an error and 0 otherwise, and end with
  `N error(s), M warning(s)`. `check` never writes a zip.
- **CHK-022** Under GitHub Actions (`GITHUB_ACTIONS` set) errors print as `::error::` and warnings as
  `::warning::` annotations; otherwise as `ERROR:` and `warning:` lines.
- **CHK-023** With `GITHUB_STEP_SUMMARY` set, the run appends to that file: `## <name> <version>`, the number of
  files in the zip (`of N allowed` when there is a limit), the number left out, the zip's name, size and SHA-256
  when one was built, and `### Warnings` and `### Errors` lists when there are any.
