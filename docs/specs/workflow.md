# Shared build workflow (WF)
`.github/workflows/fs25-mod.yml`, the reusable workflow every mod's `build.yml` calls on every push and pull
request: it checks and builds the mod, runs its tests, and decides when a release happens. Also the `build.yml`
that new mod repositories start from (`workflow-templates/fs25-mod.yml`).

## Inputs and setup
- **WF-001** The workflow is called with `workflow_call` and takes these optional inputs, with these defaults:
  `zip-name` "", `max-files` 128, `test-command` "", `spec-check` "", `spec-dir` `docs/specs`, `spec-tests`
  `tests`, `build-command` "", `zips` "", `version-suffix` "", `notes-command` "", `install-note` "", `modhub`
  true, `auto-release` true, `prerelease` true, `test-tag` "".
- **WF-002** Its one job runs on `ubuntu-latest` for at most 20 minutes, with write access to the repository's
  contents (releases) and actions (the Discord post).
- **WF-003** The mod is checked out with its full history and tags when the run is for a tag, for a `test-tag`, or
  for the default branch; otherwise with only the last commit.
- **WF-004** The CI scripts come from the `ci` folder of `DTM-Mods/.github` at `main`, into `.dtm-ci`. Python 3.12
  is set up, lupa and Pillow are installed, and the Lua check (`fs25_mod.py lua`) runs before anything else.
- **WF-005** The zip name `MOD_NAME` is `zip-name`, else the repository's name; the release's zips `ZIPS` are
  `zips`, else `zip-name`, else the repository's name. `modhub: false` passes `--no-modhub` to the checks.

## When a release happens
- **WF-010** A pushed tag is the release tag and is published. A `test-tag` on a run that isn't for a tag is
  checked, built and written up as that release, but nothing is published.
- **WF-011** A push to the default branch releases a new version by itself: when `auto-release` is on, there is
  no `version-suffix`, no tag was given and the modDesc version isn't empty, and `origin` has no tag
  `v<version>`, the release tag is `v<version>`, it is published, marked as an automatic tag, and a notice says
  `releasing it as v<version>`.
- **WF-012** When `v<version>` exists already, a push to the default branch releases nothing and says
  `raise <version> in modDesc.xml for a new release`.
- **WF-013** A push to another branch, a pull request, `auto-release: false` or a `version-suffix` never releases
  by itself.
- **WF-014** The release tag must be `v` + the modDesc version (dots literal) + whatever `version-suffix`
  matches, and nothing more; otherwise the run fails with an error saying so, before anything is built.
- **WF-015** The step's outputs: `version` is the tag without its `v` (without a tag, the modDesc version);
  `build_version` is the same, except without a tag and with a `version-suffix`, where it is
  `<version>-dev.<first 7 characters of the commit>`; `title` is the English modDesc title.

## Build and tests
- **WF-020** Without `build-command`, the zip is built with `fs25_mod.py build --out dist --name <MOD_NAME>
  --max-files <max-files>`, plus `--no-modhub` when `modhub` is false and `--tag <tag>` when there is a release
  tag and no `version-suffix`.
- **WF-021** With `build-command`, the mod is checked with `fs25_mod.py check --max-files <max-files>` (and
  `--no-modhub`), then the command runs with `BUILD_VERSION` set to `build_version`; when it didn't write
  `dist/<name>.zip` for every name in `ZIPS`, the run fails (`The build didn't write ...`).
- **WF-022** Every zip in `ZIPS` gets `dist/<name>.zip.sha256` (sha256sum's format), and `release-files.txt`
  lists each zip and its `.sha256`: the files a release carries.
- **WF-023** `test-command` runs after the build when it is set.
- **WF-024** The spec check runs after the tests, only when `spec-check` is set:
  `spec_coverage.py --specs <spec-dir> --tests <spec-tests> --summary <step summary> --github`. `strict` adds
  `--strict` and fails the run when it fails; `report` never fails the run (when the checker itself fails, a
  warning says so); any other value is an error that fails the run.
- **WF-025** The zips and their `.sha256` files are kept on the run's page for 14 days as
  `<MOD_NAME>-<build_version>-<commit>`; a failed upload doesn't fail the run.

## The release
- **WF-030** The release notes are `fs25_mod.py notes <version>` (see [notes.md](notes.md)). With
  `notes-command`, that command writes them instead, with `VERSION` set, and only when there is a release tag.
  Empty notes give a warning `No release notes for <version>` on every run (except a run where `notes-command`
  wasn't run).
- **WF-031** With a release tag, the release page is the "What's new" banner image, the notes and the install
  line. By default that line says to put `<MOD_NAME>.zip` into `Documents/My Games/FarmingSimulator2025/mods`
  without unzipping or renaming it, and that everyone in multiplayer needs the same version; `install-note`
  replaces it, and `install-note: none` leaves it out.
  When nothing is published, a notice says `Test release for <tag>: built and checked, nothing published.`
- **WF-032** Publishing creates the GitHub release `<title or MOD_NAME> <version>` with the files in
  `release-files.txt` and the release page as its notes: a pre-release unless `prerelease` is false, with
  GitHub's generated notes added when the notes are empty. An automatic release tags the built commit; a tag
  pushed by hand must exist (`--verify-tag`). A pre-release ends with a notice on how to put it live (untick
  `Set as a pre-release`).
- **WF-033** When the release exists already: an automatic release leaves it as it is and posts nothing to
  Discord (another push released it in the meantime); a tag pushed by hand (a re-run) replaces its files.
- **WF-034** After publishing, the repository's `discord-release.yml` is started with the tag, only when the
  repository has that workflow and the release wasn't left as it was.

## The mods' build.yml
- **WF-040** `workflow-templates/fs25-mod.yml` runs on pushes to any branch, on `v*` tags, on pull requests and
  by hand with a `test-tag` input; it gives write access to contents and actions and calls
  `DTM-Mods/.github/.github/workflows/fs25-mod.yml@main` with that `test-tag`.
