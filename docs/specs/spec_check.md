# Spec coverage check (SPEC)
`ci/spec_coverage.py`, the check behind `spec-check` in every mod's build: it reads a mod's numbered requirements
and its offline tests and lists what no test covers. The format rules below are the ones `ci/README.md` gives
in its section "Specs" (The format, How tests cite requirements, Running the checker); this file numbers them.

## Where it reads
- **SPEC-001** It runs from the mod's root: the specs are `docs/specs` and the tests `tests`, both relative to the
  current folder; `--specs DIR` and `--tests DIR` change them.
- **SPEC-002** `README.md` in the specs folder is the index: an area file the index doesn't name is a problem, and
  so is a specs folder without `README.md`.
- **SPEC-006** The index names an area file only with its whole file name: `data.md` or `old-a.md` in the index
  doesn't name `a.md`; `[a.md](a.md)`, `` `a.md` `` and `specs/a.md` do.
- **SPEC-003** Every other `.md` file directly in the specs folder is an area file. `.md` files in subfolders
  aren't read; the report notes each one.
- **SPEC-004** A specs folder without area files is a problem.
- **SPEC-005** An area file starts with the title `# Area name (PREFIX)`; a first heading without `(PREFIX)`, or
  no heading at all, is a problem.

## Requirements
- **SPEC-010** A requirement is a list item that starts with its ID in bold: `- **PLAN-031** text`. An ID is
  `PREFIX-NNN`: 2 to 8 capital letters or digits starting with a letter, a dash, three or more digits.
- **SPEC-011** A list item that starts like a requirement but doesn't parse is a problem saying why: an ID with
  too few digits (`**PLAN-31**`), an ID without bold, bold over the whole text. So is a line starting with a bold
  ID that isn't a list item.
- **SPEC-012** A requirement's prefix must be its area's (the one in the title); another prefix is a problem.
- **SPEC-013** An ID defined twice is a problem pointing at both places; only the first definition counts.
- **SPEC-014** Tags stand at the end of the requirement's first line or of its last continuation line: `[manual]`
  (only checkable in the game) and `[todo]` (planned, not built). Any other tag is a problem.
- **SPEC-015** Indented lines under a requirement, including an ordinary list nested in it, belong to it.
- **SPEC-016** A retired requirement (`- ~~**PLAN-012**~~ Retired ...`) isn't counted; a test that still names it
  is a problem.
- **SPEC-017** Fenced code blocks and `<!-- comments -->` in an area file are skipped.

## Citations
- **SPEC-020** A requirement is covered when any file under the tests folder contains its ID as text: a check
  message, a comment, a name, in any file type. `PLAN_031` counts as `PLAN-031`. Binary files and the folders
  `__pycache__`, `node_modules` and those starting with `.` aren't read.
- **SPEC-021** Only IDs whose prefix the specs use count as citations: `SHA-256` or `ISO-8601` in a test is none.
- **SPEC-022** A test naming an ID with a known prefix that no spec defines is a problem, reported once at its
  first place with the number of other places.
- **SPEC-023** A cited ID whose prefix (written with a dash) is one letter off a prefix of 3 or more letters
  (one changed, added or left out, or two neighbors swapped: `PALN-043`) is a problem asking `did you mean`.
- **SPEC-024** A requirement's status: `[todo]` makes it todo even when a test names it (the report then asks
  whether the tag is stale); otherwise a test naming it makes it covered, also with `[manual]`; otherwise
  `[manual]` makes it manual; otherwise it is untested.

## Report and exit code
- **SPEC-030** The report shows per area file its requirements, covered, manual, todo, untested and retired
  counts, the untested, manual and todo IDs, then the totals and every problem with its file and line (the specs'
  problems first, in file and line order). With nothing untested and no problem it ends with
  `OK: every requirement is covered, manual or todo.`
- **SPEC-031** Exit codes: 0 for a report, also with untested requirements and problems; with `--strict`, 1 when
  anything is untested or there is a problem; 2 when the specs folder is missing or the arguments are wrong.
- **SPEC-032** `--github` also prints every untested requirement and problem as a GitHub annotation on its file and
  line: `::warning`, or `::error` with `--strict`.
- **SPEC-033** `--summary FILE` appends a markdown table (one row per area and a total row), the untested IDs, the
  todo IDs a test names, and the problems to FILE.
- **SPEC-034** Every British spelling or term in the specs and the mod's English texts (see
  [english.md](english.md)) is a problem titled `American English` on its file and line.
- **SPEC-035** No tests folder is a note in the report: then every requirement without `[manual]` or `[todo]` is
  untested.
- **SPEC-036** `ci/spec-template/`, the specs a mod starts from, parses without problems, has example
  requirements and is in American English.
