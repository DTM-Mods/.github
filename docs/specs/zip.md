# Zip contents and build (ZIP)
Which of a mod repository's files go into its zip, and how `ci/fs25_mod.py build` writes the zip. Every DTM mod
ships what this selects, so a file left out here is missing in the game, and a file let in is a ModHub problem.

## What ships
- **ZIP-001** Only files tracked by git ship (`git ls-files` in `--root`, default the current folder): untracked
  and ignored files never do. When the root isn't a git repository (or git is missing), every file under it
  except those in `.git/` counts as tracked.
- **ZIP-002** A tracked file that is deleted in the working tree doesn't ship and isn't reported.
- **ZIP-003** Nothing in a top-level development folder ships: `.github`, `.vscode`, `.idea`, `source`, `sources`,
  `reference`, `references`, `tools`, `tests`, `test`, `docs`, `doc`, `previews`, `preview`, `screenshots`,
  `chat_history`, `releases`, `release`, `build`, `dist`, `dev`, `node_modules`, `bracket_information`,
  `.dtm-ci`, `modhub` (the folder name in any case). Only the top level counts: `xml/docs/a.xml` ships.
- **ZIP-004** Only game file types ship: `.xml .lua .i3d .shapes .anim .dds .png .ogg .wav .gls .gdm .grle .txt`,
  the extension in any case; `x.i3d.shapes` and `x.i3d.anim` count as `.shapes` and `.anim`. `README.md`, a
  `LICENSE` without extension or a `.blend` never ship.
- **ZIP-005** A `.png` doesn't ship when a `.dds` of the same path and name ships (the game loads the `.dds`).
- **ZIP-006** A `.modignore` file in the root leaves out more: one glob per line (case sensitive), blank lines and
  `#` comments skipped, a leading or trailing `/` ignored; a pattern matches a path, or every file under a folder
  of that name (`notes` leaves out `notes/a.xml`).
- **ZIP-007** A `.modignore` line starting with `!` puts matching files back in, even from a development folder,
  with a non-game type, a `.modignore` pattern, or a `.png` next to its `.dds`.

## Commands and log
- **ZIP-010** `files` prints the shipped files, one path per line in sorted order, with forward slashes;
  `--ext .lua` prints only that extension (given in any case). It exits 0.
- **ZIP-011** `check` and `build` print `N files go into the zip, M left out`, then list every left-out file with
  its reason: `development folder`, `not a game file type`, `.modignore` or `a .dds of the same name ships
  instead`.

## The zip
- **ZIP-020** `build` writes `<out>/<name>.zip`: `--out` (default `dist`, created when missing); the name is
  `--name`, else the environment variable `MOD_NAME`, else the root folder's name. Every shipped file is in it,
  under its path in the repository, and nothing else.
- **ZIP-021** Same commit, same zip: the entries are in sorted order, deflated at level 9, with permissions 0644,
  and all carry one timestamp: `SOURCE_DATE_EPOCH` when set, else the last commit's time, else the current time;
  never before 1980-01-01 (the earliest a zip can store). Two builds of the same files are byte for byte the same.
- **ZIP-022** Next to the zip, `build` writes `<name>.zip.sha256`: the zip's SHA-256, two spaces and
  `<name>.zip`, with an LF line end. It prints `Built <zip> (<size> MB), SHA-256 <digest>`.
- **ZIP-023** When the checks found an error, `build` writes no zip (and no `.sha256`) and exits 1.
