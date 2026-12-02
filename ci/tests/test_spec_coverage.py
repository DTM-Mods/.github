#!/usr/bin/env python3
"""Self-test of ci/spec_coverage.py on the fixture in ci/tests/spec_fixture. Run by check.yml on every push.

    python ci/tests/test_spec_coverage.py

Every list item in spec_fixture/docs/specs/*.md is one case; this script knows what the checker must say about
each, runs it the way a mod's CI does (from the mod's root, as a separate process) and checks the exit codes,
the report, the GitHub annotations and the step summary. It also checks that ci/spec-template parses cleanly.
"""
import importlib.util
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CI = os.path.dirname(HERE)
SCRIPT = os.path.join(CI, "spec_coverage.py")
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


def run(*args, cwd=FIXTURE):
    p = subprocess.run([sys.executable, SCRIPT] + list(args), cwd=cwd, capture_output=True, text=True,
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
        report = sc.analyse("docs/specs", "tests")
    finally:
        os.chdir(old)
    st = statuses(report)

    # each case in the fixture
    for rid in ("PLAN-001", "PLAN-002", "PLAN-003"):
        check(st.get(rid) == "covered", f"{rid} is covered by a test (got {st.get(rid)})")
    check(st.get("PLAN-004") == "covered", "a [manual] requirement that a test names counts as covered")
    check(st.get("STORE-010") == "covered", "a requirement cited in a comment is covered")
    check(st.get("PLAN-040") == "manual", "[manual] without a test is manual")
    check(st.get("PLAN-044") == "manual", "a [manual] tag at the end of a continuation line counts")
    check(st.get("PLAN-041") == "todo", "[todo] is todo")
    check(st.get("PLAN-042") == "todo", "[todo] stays todo when a test names it")
    for rid in ("PLAN-043", "PLAN-045", "PLAN-034", "STORE-011"):
        check(st.get(rid) == "untested", f"{rid} is untested (got {st.get(rid)})")
    check("PLAN-012" not in st and "PLAN-013" not in st, "retired requirements aren't counted")
    check(report.retired() == 2, f"2 retired requirements (got {report.retired()})")
    check(not ({"PLAN-077", "PLAN-078"} & set(st)), "code blocks and HTML comments are skipped")
    check(len(st) == 13, f"13 active requirements (got {len(st)}: {sorted(st)})")
    plan = report.areas[0]
    check((plan.name, plan.prefix) == ("Crop plan", "PLAN"), f"area title parsed (got {plan.name!r}, {plan.prefix!r})")

    check(problem_with(report, "plan.md:26", "PLAN-31 isn't an ID"), "**PLAN-31** is reported (too few digits)")
    check(problem_with(report, "plan.md:27", "must be bold"), "an ID without bold is reported")
    check(problem_with(report, "plan.md:28", "must be bold"), "bold over the whole text is reported")
    check(problem_with(report, "plan.md:29", "unknown tag [manaul]"), "an unknown tag is reported")
    check(problem_with(report, "plan.md:30", "isn't a list item"), "a requirement outside a list is reported")
    check(problem_with(report, "store.md:6", "STORE-010 is defined twice", "store.md:5"), "a duplicate ID is reported")
    check(problem_with(report, "test_plan.py:9", "PLAN-013", "retired"), "a test citing a retired ID is reported")
    check(problem_with(report, "plan_test.lua:4", "PLAN-099", "no spec defines", "1 more"),
          "a test citing an unknown ID is reported once, with its other places counted")
    check(not problem_with(report, "SHA-256") and not problem_with(report, "ISO-8601"),
          "IDs with a prefix no spec uses (SHA-256) are no citations")
    check(len(report.problems) == 8, f"8 problems (got {len(report.problems)})")

    # the command line, as CI runs it
    code, out, err = run()
    check(code == 0, f"without --strict untested and problems are a report: exit 0 (got {code}) {err}")
    check("4 untested, 8 problem(s)" in out, "the report ends with the totals")
    check("untested: PLAN-043, PLAN-045, PLAN-034" in out, "the report lists the untested IDs per area")
    code, out, err = run("--strict")
    check(code == 1, f"--strict fails on untested requirements and problems: exit 1 (got {code})")
    code, out, err = run("--github")
    check(out.count("::warning file=") == 12, "--github: one ::warning per untested requirement and problem")
    check("::warning file=docs/specs/plan.md,line=14,title=Untested requirement::PLAN-043" in out,
          "an annotation points at the requirement's file and line")
    code, out, err = run("--github", "--strict")
    check(out.count("::error file=") == 12 and "::warning" not in out, "--github --strict: ::error instead")
    with tempfile.TemporaryDirectory() as tmp:
        summary = os.path.join(tmp, "summary.md")
        with open(summary, "w", encoding="utf-8") as fh:
            fh.write("before\n")
        run("--summary", summary)
        with open(summary, encoding="utf-8") as fh:
            text = fh.read()
        check(text.startswith("before\n"), "--summary appends")
        check("| Crop plan (PLAN) `plan.md` | 11 | 4 | 2 | 2 | 3 |" in text, "summary table row per area")
        check("| **Total** | **13** | **5** | **2** | **2** | **4** |" in text, "summary total row")

        code, out, err = run(cwd=tmp)
        check(code == 2 and "no specs folder" in err, f"no specs folder: exit 2 (got {code})")
        code, out, err = run("--no-such-option")
        check(code == 2, f"bad arguments: exit 2 (got {code})")

        # an area file without its title, and an empty specs folder
        specs = os.path.join(tmp, "docs", "specs")
        os.makedirs(specs)
        code, out, err = run("--strict", cwd=tmp)
        check(code == 1 and "no area files" in out, "a specs folder without area files is a problem")
        with open(os.path.join(specs, "misc.md"), "w", encoding="utf-8") as fh:
            fh.write("# Misc\n\n- **MISC-001** Something. [manual]\n")
        code, out, err = run("--strict", cwd=tmp)
        check(code == 1 and "misc.md:1: the title must be" in out, "a title without (PREFIX) is a problem")
        check("no tests folder" in out, "a missing tests folder is a note")
        with open(os.path.join(specs, "misc.md"), "w", encoding="utf-8") as fh:
            fh.write("# Misc (MISC)\n\n- **MISC-001** Something. [manual]\n")
        code, out, err = run("--strict", cwd=tmp)
        check(code == 0 and "OK:" in out, f"everything manual and no problem passes --strict (got {code})")

    # the template mods copy from
    template = sc.analyse(TEMPLATE, os.path.join(TEMPLATE, "no-tests"))
    check(template.areas and not template.problems,
          "ci/spec-template parses without problems: " + "; ".join(p.text for p in template.problems))
    check(template.requirements() > 0, "ci/spec-template has example requirements")

    print(f"\n{len(failures)} failure(s)" if failures else "\nAll spec_coverage checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
