# This repository's own check (REPO)
Every DTM mod builds with the scripts and the workflow on `main` here, so a mistake in them breaks every build at
once. `ci/check_repo.py` checks the repository's files, `.github/workflows/check.yml` runs it with the tests and a
few real mod builds, and `main` only takes a commit that passed (see [push.md](push.md)).

## check_repo.py
- **REPO-001** Every Python file in `ci/` must compile; one that doesn't is an error naming it.
- **REPO-002** Every `.yml` file under `.github/` and `workflow-templates/` must be valid YAML (an error naming the
  file otherwise); without PyYAML installed, that check is skipped with a warning.
- **REPO-003** The mods of the org profile are the `github.com/DTM-Mods/FS25_...` links in `profile/README.md`;
  none is an error.
- **REPO-004** `ci/itch.json`, `ci/kingmods.json` and `ci/modhub.json` must parse and have `mods`; every mod they
  list must be a mod of the profile (an error names the file and the mod otherwise).
- **REPO-005** The forks `FS25_AutoDrive`, `FS25_BetterContracts` and `FS25_Courseplay` must not be in
  `kingmods.json` or `modhub.json`; `itch.json` may list them.
- **REPO-006** An `itch.json` mod needs a `project` of lowercase letters, digits and dashes (its page's address);
  a `kingmods.json` mod needs a whole-number `id` and a `url` containing `/mods/<id>/`.
- **REPO-007** Every profile mod needs `assets/icons/<repo>.png` (an error); an icon without a profile mod is a
  warning; every icon must be a 256x256 PNG.
- **REPO-008** With `--online` it opens `https://<user>.itch.io/<project>` for every `itch.json` mod (`user` from
  `itch.json`, default `dtmmods`): a 404 is an error (the hourly upload would fail on it); another HTTP error or
  no answer is a warning. Without `--online` it opens nothing.
- **REPO-009** It prints the warnings and errors (`::warning::` and `::error::` with `--github`, `warning:` and
  `ERROR:` without), then one line with the number of mods, icons, list entries, errors and warnings, and exits 1
  when there is an error.

## check.yml
- **REPO-020** Check runs on every push to any branch, on pull requests, every Wednesday at 12:00 UTC (a mod's build
  breaking for outside reasons) and by hand; with read-only access, and a newer run on the same branch cancels the
  older one.
- **REPO-021** The job "Scripts, lists and icons" sets up Python 3.12, installs PyYAML and the tests' packages
  (lupa, Pillow), runs `ci/check_repo.py --online --github`, `ci/discord_emojis.py`, the tests
  (`ci/tests/run_all.py`), and the spec check `ci/spec_coverage.py --strict --github --tests ci/tests` with its
  table on the run's summary page.
- **REPO-022** The job "Build" checks and builds four real mods with this commit's `fs25_mod.py`, the way the
  shared workflow does: `FS25_F1Toggle`, `FS25_PRX9000`, `FS25_PX150XL` and the fork `FS25_BetterContracts`
  (with `--no-modhub`). For each it runs the Lua check, reads the version, builds with `--max-files 128`, checks
  the zip isn't empty and writes the release notes; one failing mod doesn't stop the others.
- **REPO-023** The job "Check passed", the one result the `main` ruleset asks for, always runs after the two
  others and succeeds only when both succeeded.
- **REPO-024** The ruleset "Checked before main" on GitHub refuses a push to `main` whose commit has no green
  "Check passed". [manual]

## The tests
- **REPO-030** `ci/tests/run_all.py` runs every `test_*.py` in `ci/tests` (or in the folder it is given), each as
  its own process, prints which passed and failed, and exits 1 when any failed or there is none (0 otherwise). It
  writes no `__pycache__`.
