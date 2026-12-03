# Specs

What the shared build of every DTM mod must do, as numbered requirements: `ci/fs25_mod.py` (the checks, the zip,
the release notes), the reusable workflow `.github/workflows/fs25-mod.yml` (when a release happens), the spec and
American English checks, this repository's own check (`ci/check_repo.py`, `check.yml`), the Discord emoji table,
the weekly download post (`weekly-downloads.yml`) and `ci/push_checked.ps1`. The offline tests in `ci/tests/` name
the IDs they check; `ci/spec_coverage.py` lists the requirements no test covers (`ci/README.md`, section "Specs"; the format there is itself specified in
[spec_check.md](spec_check.md)).

New work starts here: change the spec first, then the code and the tests. A requirement that is dropped is
struck through and stays (`~~**ZIP-012**~~ Retired, replaced by ZIP-016.`); its number is never used again.

| File | Area | IDs |
|------|------|-----|
| [zip.md](zip.md) | What goes into a mod's zip, and the zip itself (`fs25_mod.py files` and `build`) | `ZIP-` |
| [checks.md](checks.md) | The basic mod checks of `fs25_mod.py check` and `build` | `CHK-` |
| [modhub.md](modhub.md) | GIANTS ModHub rules (TestRunner) and GIANTS' FS25 ModHub guidelines | `HUB-` |
| [lua.md](lua.md) | The Lua 5.1 syntax check (`fs25_mod.py lua`) | `LUA-` |
| [notes.md](notes.md) | The modDesc version and the release notes (`fs25_mod.py version` and `notes`) | `NOTES-` |
| [workflow.md](workflow.md) | The shared build workflow `fs25-mod.yml` and the mods' `build.yml` template | `WF-` |
| [spec_check.md](spec_check.md) | The spec coverage check `spec_coverage.py` and the specs format | `SPEC-` |
| [english.md](english.md) | The American English check `american_english.py` | `ENG-` |
| [repo_check.md](repo_check.md) | This repository's own check: `check_repo.py`, `check.yml`, the test runner | `REPO-` |
| [emojis.md](emojis.md) | The Discord emoji table `discord_emojis.py` | `EMO-` |
| [downloads.md](downloads.md) | The weekly download stats post `weekly-downloads.yml` | `DL-` |
| [push.md](push.md) | Pushing to `main` here: `push_checked.ps1` | `PUSH-` |

Tags at the end of a requirement: `[manual]` only checkable on GitHub itself (no offline test), `[todo]` planned,
not built.

Run from the repository root (this repository keeps its tests in `ci/tests`, not `tests`):

    python ci/tests/run_all.py
    python ci/spec_coverage.py --strict --tests ci/tests

Written in American English, like everything people read here (color, center, plow; cover crop, not
`catch crop`): the spec check reports British spellings and terms.
