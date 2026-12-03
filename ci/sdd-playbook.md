# Putting a mod on specs (the SDD playbook)

How a DTM mod gets onto spec-driven development, step by step. It is written for whoever does it, a person or an
agent. Every DTM mod follows it: once a mod is on specs, every change starts as a spec change (see
[README.md, "Working this way"](README.md#working-this-way)).

The goal: every behavior the mod has is a numbered requirement in `docs/specs/`. Each requirement is checked by an
offline test that names its ID, or is tagged `[manual]` when only the running game can show it. Everything the
player reads is in American English. The mod's CI enforces all of it with `spec-check: strict`. When you are done,
this passes from the mod's root:

    python ../.github/ci/spec_coverage.py --strict        ->  "OK: every requirement is covered, manual or todo."

Examples of mods already on specs: `FS25_ReactiveMarkets` (a script mod; Lua tests from scratch),
`FS25_MonthlyExpenseSheet` (a script mod with older tests), `FS25_Brandt_Landroller_591_Pro` (a vehicle: XML data
plus one script). Read the one closest to your mod before you start.

## Read first
- [README.md](README.md), the sections **Specs** and **American English**. The format is fixed; follow it exactly.
- [spec-template/](spec-template/) (README.md index, settings.md example area).
- The whole mod: README.md, PATCH_NOTES.md, modDesc.xml, every Lua script, every XML file it ships, the l10n
  files, its tests and `.github/workflows/build.yml`. Specs describe what the code DOES, so read the code, not only
  the docs. `python ../.github/ci/fs25_mod.py files` lists what ships.

## Hard rules
- Work only inside your mod's folder.
- **Don't change behavior.** The only edits to shipped files are English text fixes (see section 3). If the code
  has a bug, or a README promises something the code doesn't do: write the requirement for what the code does,
  narrowed if needed, and list the bug in your report. Don't fix it.
- **Never change `<version>`**, never tag, never release.
- Lua 5.1 only; no pcall/xpcall in shipped code.
- Never rename l10n keys, XML/savegame keys, setting names, Lua identifiers, file names or the zip name, even when
  they hold a British spelling (`ui_colour`, a `GREY` constant): saves, settings and other code use them.
- No Claude attribution anywhere.

## 1. Specs: `docs/specs/`
- `README.md`: the index, in the template's form (columns File | Area | IDs, the tags line, the American English
  line).
- One area file per part of the mod. A small mod has one to three areas; a big one has many. The prefix is 2 to 8
  capitals (`MKT`, `HUD`, `STORE`). The title is `# Area name (PREFIX)`, followed by a 2-3 sentence intro and `##`
  sections, with one requirement per list item: `- **MKT-010** <one observable, testable statement>`.
- **Numbering:** sections start at multiples of ten (first section MKT-001..., then MKT-010, MKT-020...), and items
  count up by one inside a section. Never reuse a number.
- A requirement says what the player, the server or the savegame sees, precisely enough for a test to check it:
  values, limits, defaults, what is saved, what syncs in multiplayer, what each setting, key or console command
  does, and the edge cases the code handles (nil fields, no farm, server vs client). Never write "works correctly".
- **Cover the whole mod.** Walk every Lua function and every shipped XML file, and make sure what each does is in a
  requirement.
- **Numbers in the docs:** when the README or the modDesc description states a number (a price, a percentage, a
  default), add a requirement that ties it to the code or XML. Then the docs can't drift from the mod.
- **Vehicles and placeables:** cover the store data (name, brand, category, price, upkeep, lifetime), every
  configuration and its values, capacities, working width and speed, the specializations, fill types and every
  script behavior. Give one requirement per block the player notices: mass, hitch, hoses, lights, wheels, work
  areas, folding, AI, wear. Don't spec every sound or animation parameter. Add a requirement and test that every
  i3dMapping resolves to its node in the i3d.
- **A requirement that belongs to two areas** goes into one of them, with "(see MP-020)" pointing to the other.
- **`[manual]`** only for what an offline test really can't check: how it looks, sounds or feels, real-game timing,
  GIANTS engine behavior. Split the visual part from the logic. Colors that carry meaning (red = loss) and sizes are
  testable by recording the draw calls (`drawFilledRect`, `setTextColor`, `renderText`), so they get tests; only
  layout and look stay `[manual]`.
- **`[todo]`** only for something the README or PATCH_NOTES promise that isn't built (and say so in your report).
- Don't end a requirement's text with something in square brackets: the checker reads it as a tag.
- American English throughout.

## 2. Tests: `tests/`
- They run offline, in CI on Python 3.12 with `lupa` and `pillow`, standard library otherwise. Keep the existing
  tests: put the IDs they really check at the front of their check messages, then add tests for every requirement
  not tagged `[manual]` or `[todo]`.
- **Citations must be honest.** A test names a requirement's ID in the message of an assertion that checks it,
  `check(price == 45000, "STORE-010 the store price is 45,000")`, or in a comment directly above it. One assertion
  may cite several IDs when it really checks all of them. **Never cite an ID without an assertion that fails when
  that behavior breaks.** Citations inside a `.lua` file that your Python runner executes are fine.
- **Lua:** load the mod's real scripts, in modDesc order, with `import lupa.lua51` (real Lua 5.1, part of lupa 2.x;
  fall back to `lupa.LuaRuntime` only if it is missing). Add small stubs for the engine globals the scripts use
  (g_currentMission, g_i18n, Class, InitEventClass, network streams, XML files...). Record what is drawn and sent,
  so tests can check real texts, sizes and stream order. `continue` (GIANTS Lua) doesn't parse in lupa: turn it
  into `do end` in the copy you load, as `fs25_mod.py` does in its Lua check. Never edit a shipped file to make a
  test work. lupa tip: with `unpack_returned_tuples=True`, a successful `loadstring` returns one value, so load
  through a small Lua wrapper.
- **XML data:** parse the shipped XML with ElementTree and assert the values the spec states.
- **One entry point** runs everything and exits non-zero on any failure: the existing runner, or `tests/run_all.py`.
  Set `sys.dont_write_bytecode = True` in it, or make sure `.gitignore` has `__pycache__/`.
- **Mutation check (required):** make 10 to 20 small changes in a scratch copy of the shipped Lua and XML (outside
  the repo): a changed constant, a flipped comparison, a skipped branch, a wrong default, a swapped stream order.
  Run the tests against each copy; every change must make a test fail. Tighten the tests until they all do.
  First run the tests on an unchanged copy: they must pass there, or every mutation looks "caught" (a missing file
  or package fails the tests too). Put your copies in a scratch folder with a unique name (your repo's name plus a
  random suffix): other agents may be working in the same scratch area, so never delete a folder you didn't create.
  Say in your report how many mutations you ran and how many were caught.
- No game, no network, no files outside the repo.

## 3. American English
- `python ../.github/ci/american_english.py --mod .` must find nothing. It reads modDesc's `<en>`, the English l10n
  values, the `.md` files in the root, `docs/` and `modhub/`.
- It doesn't read everything the player reads. Also check, and fix, these:
  - player-facing English in shipped XML: vehicle and placeable XML (`storeData/name`, `specs`, configuration
    `title=`/`name=` shown in the shop, `l10n`-less texts), comments in settings files that players edit (e.g.
    `settings.xml`);
  - English strings hard-coded in Lua (mods without an l10n file keep all their text there);
  - Lua comments (harmless to fix; identifiers stay as they are);
  - `README.txt`, `screenshots/captions.json`, other text files.
  Run `american_english.py` on those files, or grep for the British words.
- Leave other languages alone. A British word quoted on purpose goes in a markdown code span.

## 4. CI: `.github/workflows/build.yml`
- Under `with:`, set `test-command:` to the entry point (`python tests/run_all.py`; drop any `pip install lupa &&`,
  because CI installs lupa) and `spec-check: strict`. Forks (AutoDrive, Courseplay, Better Contracts) use
  `spec-check: report`. Leave everything else in the file as it is.
- A repo without `build.yml` gets no CI: keep the specs and tests, add no workflow, and say so in your report.

## 5. Verify (all from the mod's root; all must pass before you commit)
    python ../.github/ci/spec_coverage.py --strict              -> exit 0, "OK"
    python ../.github/ci/american_english.py --mod .            -> nothing British
    <the test-command>                                          -> passes
    the mutation check                                          -> every mutation caught
    python ../.github/ci/fs25_mod.py lua                        -> no errors
    git add -A; python ../.github/ci/fs25_mod.py build --out <scratch dir outside the repo> --name <zip name>
                                                                -> 0 errors; docs/ and tests/ are "left out"
      (fs25_mod.py only sees git-tracked files, so stage first. The zip name is build.yml's zip-name if set,
       otherwise the folder name; add --no-modhub for forks)
    git diff --cached --stat                                    -> shipped files: text changes only

Line endings: these repos use `core.autocrlf=true`, and LF files from tools only cause warnings. Don't convert them.

## 6. Commit and push
1. `v=$(python ../.github/ci/fs25_mod.py version)`, then `git ls-remote --tags origin "v$v"` must show the tag.
   **If the current version has no tag, don't push** (the build would publish it as a release): commit, and report.
2. Commit, in the repo's style, e.g. `Specs: docs/specs with N requirements, tests cite them, spec-check strict;
   American English`.
3. `git pull --rebase`, then `git push origin main`.
4. Watch the commit's Build run:
   - `gh run list -R DTM-Mods/<repo> --limit 5 --json databaseId,headSha,status,conclusion` (pick yours by headSha;
     the `--commit` filter can lag);
   - `gh run watch <id> -R DTM-Mods/<repo> --exit-status`.

   It must be green. If it fails, read `gh run view <id> -R DTM-Mods/<repo> --log-failed`, fix, and push again.

## Repositories that aren't mods

The same rules apply to DTM's other code: `dtm-server` (the server's PowerShell scripts), `.github` (the shared
build), `_tools` (DTM-Mods/dtm-tools: release, promote and upload tools), `dtm-launcher` (the players' launcher) and
the build scripts of `dtmmods.com`. Sections 1 to 7 hold, with these differences:
- **What to spec:** what each script does, as its users see it: what it reads, what it writes or sends and when, the
  decisions it makes (which build goes live, which mods a player must download), its safety rules (what it must
  never do, what it checks first) and how it fails. For dtmmods.com, spec the build scripts and what the built site
  contains, not the design.
- **Tests stay offline.** Never run anything against the real server, SFTP, Discord webhooks, GitHub releases, the
  live website or a player's game. Stub them (a fake SFTP client, a temp folder for `C:\DTM`, a recorded webhook).
  Never run a setup, deploy or update script for real. Keep the repo's own test runner and add to it; citations work
  in any file type (`.ps1` included).
- **CI:** add a step to the repo's own check workflow (`shell: bash` on Windows runners) that fetches the checker
  from this repository and runs it strictly:

  ```yaml
      - name: Spec coverage
        shell: bash
        run: |
          mkdir -p .dtm-ci
          for f in spec_coverage.py american_english.py; do
            curl -fsSL "https://raw.githubusercontent.com/DTM-Mods/.github/main/ci/$f" -o ".dtm-ci/$f"
          done
          python .dtm-ci/spec_coverage.py --strict --github --summary "$GITHUB_STEP_SUMMARY"
  ```

  In `.github` itself, `check.yml` runs `python3 ci/spec_coverage.py --strict --github --tests ci/tests` directly
  (its tests are in `ci/tests`, not `tests`).
- **American English** in everything people read: READMEs, the website's texts (`content/*.json`, the HTML), the
  launcher's windows and messages, the Discord posts the scripts send.
- **Pushing:** there is no version or tag rule, but:
  - **dtmmods.com:** a push to `main` deploys the live site. Build it locally the way its README says and look at
    the result before you push.
  - **.github:** push only with `ci/push_checked.ps1`. Every mod builds with this repository.
  - **A repo checked out on another branch:** do your work on `main` and leave the branch and its pull request alone.
    Switch back to that branch when you're done.

## 7. Report
- Requirements: total, covered, manual, todo, per area; the tests; the test command; the mutation check result.
- British words fixed (count, examples).
- Bugs and discrepancies you noticed but didn't fix: file:line and what happens.
- Anything in this playbook that was unclear or that you had to work around.
- The pushed commit and its CI result, or why you didn't push.
