#!/usr/bin/env python3
"""Self-test of ci/spec_coverage.py on the fixture in ci/tests/spec_fixture. Run by check.yml on every push.

    python ci/tests/test_spec_coverage.py

Every list item in spec_fixture/docs/specs/*.md is one case; this script knows what the checker must say about
each, runs it the way a mod's CI does (from the mod's root, as a separate process) and checks the exit codes,
the report, the GitHub annotations and the step summary. The fixture is also a small mod (modDesc.xml, an English
l10n file, a README) for the American English check (ci/american_english.py). It also checks that ci/spec-template
parses cleanly and is in American English.
"""
import importlib.util
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CI = os.path.dirname(HERE)
SCRIPT = os.path.join(CI, "spec_coverage.py")
ENGLISH = os.path.join(CI, "american_english.py")
FIXTURE = os.path.join(HERE, "spec_fixture")
TEMPLATE = os.path.join(CI, "spec-template")

failures = []


def check(ok, message):
    print(("ok    " if ok else "FAIL  ") + message)
    if not ok:
        failures.append(message)


def load():
    spec = importlib.util.spec_from_file_location("spec_coverage", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["spec_coverage"] = module   # dataclasses look the module up by name
    spec.loader.exec_module(module)
    return module


def run(*args, cwd=FIXTURE, script=SCRIPT):
    p = subprocess.run([sys.executable, script] + list(args), cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return p.returncode, p.stdout, p.stderr


def statuses(report):
    return {r.id: r.status for a in report.areas for r in a.active()}


def problem_with(report, *parts):
    return [p for p in report.problems if all(part in f"{p.file}:{p.line} {p.text}" for part in parts)]


def main():
    sc = load()
    old = os.getcwd()
    os.chdir(FIXTURE)
    try:
        report = sc.analyse("docs/specs", "tests", root=".")
    finally:
        os.chdir(old)
    st = statuses(report)

    # each case in the fixture
    for rid in ("PLAN-001", "PLAN-002", "PLAN-003"):
        check(st.get(rid) == "covered", f"SPEC-020 {rid} is covered by a test (got {st.get(rid)})")
    check(st.get("PLAN-004") == "covered", "SPEC-024 a [manual] requirement that a test names counts as covered")
    check(st.get("STORE-010") == "covered", "SPEC-020 a requirement cited in a comment is covered")
    check(st.get("PLAN-046") == "covered", "SPEC-020 test_PLAN_046 (an underscore for the dash) covers PLAN-046")
    check(st.get("PLAN-040") == "manual", "SPEC-014 SPEC-024 [manual] without a test is manual")
    check(st.get("PLAN-047") == "manual", "SPEC-014 [manual] at the end of a line")
    check(st.get("PLAN-044") == "manual", "SPEC-014 SPEC-015 a [manual] tag at the end of a continuation line counts")
    check(st.get("PLAN-041") == "todo", "SPEC-014 SPEC-024 [todo] is todo")
    check(st.get("PLAN-042") == "todo", "SPEC-024 [todo] stays todo when a test names it")
    for rid in ("PLAN-043", "PLAN-045", "PLAN-034", "STORE-011", "PLAN-050"):
        check(st.get(rid) == "untested", f"SPEC-024 SPEC-015 {rid} is untested (got {st.get(rid)})")
    check("PLAN-012" not in st and "PLAN-013" not in st, "SPEC-016 retired requirements aren't counted")
    check(report.retired() == 2, f"SPEC-016 2 retired requirements (got {report.retired()})")
    check(not ({"PLAN-077", "PLAN-078"} & set(st)), "SPEC-017 code blocks and HTML comments are skipped")
    check(len(st) == 16, f"SPEC-010 SPEC-013 16 active requirements (got {len(st)}: {sorted(st)})")
    check("OLD-001" not in st and any("old/notes.md is in a subfolder" in n for n in report.notes),
          "SPEC-003 an .md file in a subfolder isn't read, and the report notes it")
    plan = report.areas[0]
    check((plan.name, plan.prefix) == ("Crop plan", "PLAN"), f"SPEC-005 area title parsed (got {plan.name!r}, {plan.prefix!r})")

    check(problem_with(report, "plan.md:26", "PLAN-31 isn't an ID"), "SPEC-011 **PLAN-31** is reported (too few digits)")
    check(problem_with(report, "plan.md:27", "must be bold"), "SPEC-011 an ID without bold is reported")
    check(problem_with(report, "plan.md:28", "must be bold"), "SPEC-011 bold over the whole text is reported")
    check(problem_with(report, "plan.md:29", "unknown tag [manaul]"), "SPEC-014 an unknown tag is reported")
    check(problem_with(report, "plan.md:30", "isn't a list item"), "SPEC-011 a requirement outside a list is reported")
    check(problem_with(report, "store.md:6", "STORE-010 is defined twice", "store.md:5"), "SPEC-013 a duplicate ID is reported")
    check(problem_with(report, "test_plan.py:9", "PLAN-013", "retired"), "SPEC-016 a test citing a retired ID is reported")
    check(problem_with(report, "plan_test.lua:4", "PLAN-099", "no spec defines", "1 more"),
          "SPEC-022 a test citing an unknown ID is reported once, with its other places counted")
    check(not problem_with(report, "SHA-256") and not problem_with(report, "ISO-8601"),
          "SPEC-021 IDs with a prefix no spec uses (SHA-256) are no citations")
    check(problem_with(report, "store.md:8", "PLAN-050", "isn't this area's (STORE)"),
          "SPEC-012 a requirement whose prefix isn't its area's is reported")
    check(problem_with(report, "plan_test.lua:6", "PALN-043", "did you mean PLAN-043"),
          "SPEC-023 a cited prefix one letter off a real one is reported as a typo")
    check(not problem_with(report, "PLAY"), "SPEC-023 PLAY_100 in code (underscore, unknown prefix) is no typo")
    check(not problem_with(report, "the index doesn't name"), "SPEC-002 the fixture's index names both area files")
    # American English, in the specs and the mod's English texts
    check(problem_with(report, "docs/specs/plan.md:45", "'colour' is British English", "'color'"),
          "SPEC-034 ENG-001 a British spelling in a spec is a problem")
    check(problem_with(report, "modDesc.xml:9", "'catch crop'", "'cover crop'"),
          "SPEC-034 ENG-002 ENG-010 ENG-014 a British term in the modDesc description, on its own line of the description")
    check(problem_with(report, "translations/translation_en.xml:4", "'colour'"),
          "ENG-010 a British spelling in an English l10n value")
    check(len(problem_with(report, "translation_en.xml")) == 1, "ENG-010 l10n keys (ui_colour) aren't checked")
    check(problem_with(report, "README.md:3", "'Organise'", "'Organize'"), "ENG-003 ENG-010 a British spelling in the README, case kept")
    check(not problem_with(report, "plough") and len(problem_with(report, "README.md:")) == 1,
          "ENG-011 markdown code (spans and fenced blocks) isn't checked")
    check(report.british == 4, f"SPEC-034 4 British words (got {report.british})")
    check(len(report.problems) == 14, f"SPEC-030 14 problems (got {len(report.problems)})")
    lines = [(p.file, p.line) for p in report.problems if p.file.startswith("docs/")]
    check(lines == sorted(lines), "SPEC-030 the specs' problems come in file and line order")

    # the command line, as CI runs it
    code, out, err = run()
    check(code == 0, f"SPEC-031 without --strict untested and problems are a report: exit 0 (got {code}) {err}")
    check("5 untested, 14 problem(s)" in out, "SPEC-030 the report ends with the totals")
    check("todo, but a test names it (drop [todo]?): PLAN-042" in out, "SPEC-024 a todo that a test names is a hint")
    check("untested: PLAN-043, PLAN-045, PLAN-034" in out, "SPEC-030 the report lists the untested IDs per area")
    code, out, err = run("--strict")
    check(code == 1, f"SPEC-031 --strict fails on untested requirements and problems: exit 1 (got {code})")
    code, out, err = run("--github")
    check(out.count("::warning file=") == 19, "SPEC-032 --github: one ::warning per untested requirement and problem")
    check("::warning file=docs/specs/plan.md,line=14,title=Untested requirement::PLAN-043" in out,
          "SPEC-032 an annotation points at the requirement's file and line")
    check("::warning file=modDesc.xml,line=9,title=American English::'catch crop'" in out,
          "SPEC-034 a British word gets an 'American English' annotation")
    code, out, err = run("--github", "--strict")
    check(out.count("::error file=") == 19 and "::warning" not in out, "SPEC-032 --github --strict: ::error instead")
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, "out"))
        summary = os.path.join(tmp, "out", "summary.md")   # not in the mod's root: its .md files are checked
        with open(summary, "w", encoding="utf-8") as fh:
            fh.write("before\n")
        run("--summary", summary)
        with open(summary, encoding="utf-8") as fh:
            text = fh.read()
        check(text.startswith("before\n"), "SPEC-033 --summary appends")
        check("| Crop plan (PLAN) `plan.md` | 13 | 5 | 3 | 2 | 3 |" in text, "SPEC-033 summary table row per area")
        check("| **Total** | **16** | **6** | **3** | **2** | **5** |" in text, "SPEC-033 summary total row")
        check("**Todo, but a test names it** (drop `[todo]`?): `PLAN-042`" in text, "SPEC-033 summary todo hint")

        code, out, err = run(cwd=tmp)
        check(code == 2 and "no specs folder" in err, f"SPEC-031 no specs folder: exit 2 (got {code})")
        code, out, err = run("--no-such-option")
        check(code == 2, f"SPEC-031 bad arguments: exit 2 (got {code})")

        # an area file without its title, and an empty specs folder
        specs = os.path.join(tmp, "docs", "specs")
        os.makedirs(specs)
        code, out, err = run("--strict", cwd=tmp)
        check(code == 1 and "no area files" in out, "SPEC-004 a specs folder without area files is a problem")
        check("no README.md" in out, "SPEC-002 a specs folder without README.md is a problem")
        with open(os.path.join(specs, "README.md"), "w", encoding="utf-8") as fh:
            fh.write("# Specs\n\n- [other.md](other.md): OTHER\n")
        with open(os.path.join(specs, "misc.md"), "w", encoding="utf-8") as fh:
            fh.write("# Misc\n\n- **MISC-001** Something. [manual]\n")
        code, out, err = run("--strict", cwd=tmp)
        check(code == 1 and "misc.md:1: the title must be" in out, "SPEC-005 a title without (PREFIX) is a problem")
        check("no tests folder" in out, "SPEC-035 a missing tests folder is a note")
        check("README.md: the index doesn't name the area file misc.md" in out, "SPEC-002 an area missing from the index")
        for named, ok in (("- [data_misc.md](data_misc.md)", False), ("- [old-misc.md](old-misc.md)", False),
                          ("- `xmisc.md` and misc.mdx", False), ("- [misc.md](misc.md): MISC", True),
                          ("- `misc.md`", True), ("- docs/specs/misc.md.", True)):
            with open(os.path.join(specs, "README.md"), "w", encoding="utf-8") as fh:
                fh.write(f"# Specs\n\n{named}\n")
            code, out, err = run("--strict", cwd=tmp)
            missing = "README.md: the index doesn't name the area file misc.md" in out
            check(missing != ok, f"SPEC-006 the index {named!r} {'names' if ok else 'does not name'} misc.md")
        with open(os.path.join(specs, "README.md"), "w", encoding="utf-8") as fh:
            fh.write("# Specs\n\n- [misc.md](misc.md): MISC\n")
        with open(os.path.join(specs, "misc.md"), "w", encoding="utf-8") as fh:
            fh.write("# Misc (MISC)\n\n- **MISC-001** Something. [manual]\n")
        code, out, err = run("--strict", cwd=tmp)
        check(code == 0 and "OK:" in out, f"SPEC-030 SPEC-031 everything manual and no problem passes --strict (got {code})")
        with open(os.path.join(specs, "misc.md"), "a", encoding="utf-8") as fh:
            fh.write("- **MISC-002** Something without a test.\n")
        code, out, err = run("--strict", cwd=tmp)
        check(code == 1 and "1 untested, 0 problem(s): fails --strict" in out,
              f"SPEC-031 --strict fails on an untested requirement alone, without any problem (got {code})")
        code, out, err = run(cwd=tmp)
        check(code == 0 and "a report only (--strict would fail)" in out,
              f"SPEC-031 without --strict the same is a report: exit 0 (got {code})")
        with open(os.path.join(specs, "misc.md"), "w", encoding="utf-8") as fh:
            fh.write("# Misc (MISC)\n\n- **MISC-001** Something. [manual]\n")

        # other folders, a file without any heading, and what the citation scan skips
        other = os.path.join(tmp, "elsewhere")
        os.makedirs(os.path.join(other, "reqs"))
        with open(os.path.join(other, "reqs", "README.md"), "w", encoding="utf-8") as fh:
            fh.write("- [zone.md](zone.md)\n- [bare.md](bare.md)\n")
        with open(os.path.join(other, "reqs", "zone.md"), "w", encoding="utf-8") as fh:
            fh.write("# Zone (ZONE)\n\n- **ZONE-001** Cited in a text file.\n- **ZONE-002** Cited only in a binary file.\n"
                     "- **ZONE-003** Cited only under __pycache__.\n- **ZONE-004** Cited only under node_modules.\n"
                     "- **ZONE-005** Cited only in a dot folder.\n")
        with open(os.path.join(other, "reqs", "bare.md"), "w", encoding="utf-8") as fh:
            fh.write("No heading at all.\n")
        checks = os.path.join(other, "checks")
        for rel, data in (("a.txt", b"ZONE_001 in a name"), ("b.bin", b"\0\0binary ZONE-002"),
                          ("__pycache__/c.txt", b"ZONE-003"), ("node_modules/d.txt", b"ZONE-004"),
                          (".hidden/e.txt", b"ZONE-005")):
            os.makedirs(os.path.dirname(os.path.join(checks, rel)), exist_ok=True)
            with open(os.path.join(checks, rel), "wb") as fh:
                fh.write(data)
        code, out, err = run("--specs", "elsewhere/reqs", "--tests", "elsewhere/checks", cwd=tmp)
        check("Specs: elsewhere/reqs (2 area file(s)), tests: elsewhere/checks (1 file(s))" in out,
              f"SPEC-001 --specs and --tests name the folders, relative to the current folder ({out[:200]!r})")
        check("1 covered" in out and "untested: ZONE-002, ZONE-003, ZONE-004, ZONE-005" in out,
              "SPEC-020 binary files, __pycache__, node_modules and dot folders aren't read")
        check("elsewhere/reqs/bare.md:1: no title: the file must start with '# Area name (PREFIX)'" in out,
              "SPEC-005 an area file without any heading is a problem")

    # the template mods copy from
    template = sc.analyse(TEMPLATE, os.path.join(TEMPLATE, "no-tests"))
    check(template.areas and not template.problems,
          "SPEC-036 ci/spec-template parses without problems: " + "; ".join(p.text for p in template.problems))
    check(template.requirements() > 0, "SPEC-036 ci/spec-template has example requirements")

    # american_english.py on its own
    code, out, err = run("--mod", ".", script=ENGLISH)
    check(code == 1 and "4 British spelling(s) or term(s)" in out, f"ENG-020 american_english.py --mod: 4 hits, exit 1 ({code})")
    code, out, err = run(os.path.join(TEMPLATE, "README.md"), os.path.join(TEMPLATE, "settings.md"), script=ENGLISH)
    check(code == 0, f"SPEC-036 ENG-020 american_english.py on the template: nothing, exit 0 ({code}) {out}")
    en = sys.modules.get("american_english")
    found = {uk: us for _, uk, us in en.find(
        "Colours, CENTRE, fertiliser, analysed, travelled, maize, Catch-crop, oilseed rape. "
        "Same in both: analyses, exercise, promise, advertise, acre, parameter, spelt, ui_colour, ColourPicker")}
    check(found == {"Colours": "Colors", "CENTRE": "CENTER", "fertiliser": "fertilizer", "analysed": "analyzed",
                    "travelled": "traveled", "maize": "corn", "Catch-crop": "Cover crop", "oilseed rape": "canola"},
          f"ENG-001 ENG-002 ENG-003 ENG-004 the word list finds UK words, keeps their case and leaves the shared ones alone (got {found})")

    print(f"\n{len(failures)} failure(s)" if failures else "\nAll spec_coverage checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
