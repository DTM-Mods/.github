#!/usr/bin/env python3
"""Spec coverage: lists the numbered requirements in a mod's specs that no offline test names.

    python spec_coverage.py [--specs docs/specs] [--tests tests] [--strict] [--summary FILE] [--github]

Run it from the mod's root: the paths are relative to the current folder. Python 3.8+, standard library only.

The specs (the format is in ci/README.md, section "Specs")
  docs/specs/README.md is the index: it must name every area file. Every other .md file in docs/specs is an
  area (files in subfolders aren't read; the report notes them):
  '# Area name (PREFIX)', then one requirement per list item:
      - **PLAN-031** Apply puts only the selected suggestion into the plan.
      - **PLAN-040** The list scrolls with the mouse wheel. [manual]
      - **PLAN-041** Suggestions can be sorted by profit per hour. [todo]
      - ~~**PLAN-012**~~ Retired in 1.3.3.1, replaced by PLAN-031.
  An ID is PREFIX-NNN: 2 to 8 capital letters or digits starting with a letter, a dash, three or more digits.
  Its prefix is the one in the area's title.
  Tags at the end of the item: [manual] = only checkable in the game, [todo] = planned, not built.
  Indented lines under an item belong to it (its tags may also stand at the end of its last line).
  Fenced code blocks and <!-- comments --> are skipped.

The tests
  A requirement is covered when any file under the tests folder contains its ID as text: in a check message,
  a comment, a test name. PLAN_031 counts as PLAN-031 (a Lua or Python name can't have a dash). Only IDs with a
  prefix the specs use count as citations, so SHA-256 or ISO-8601 in a test is no citation; but PALN-031, one
  letter off a prefix of 3 or more letters, is reported as a typo.

What it reports
  Per area: requirements, covered, manual (no test needed), todo, untested (with their IDs), retired.
  Problems: an ID defined twice, an ID whose prefix isn't its area's, a test citing an ID that no spec defines
  (a typo, or retired) or a prefix one letter off a real one, list items that look like requirements but don't
  parse (**PLAN-31**, no bold, bold over the whole text), unknown tags, an area file without its
  '# Area name (PREFIX)' title or missing from README.md, no README.md, a specs folder without area files.
  A requirement tagged [todo] counts as todo even when a test names it (listed as a hint: is the tag stale?);
  [manual] with a test counts as covered.

American English
  Every DTM mod is written in American English (color, center, plow, organize; cover crop, not catch crop).
  The spec check reports British spellings and terms as problems: in the specs, and in the mod's English
  texts (modDesc.xml <en>, the English l10n file's values, the .md files in the mod's root and under docs/).
  The word list and the rules are in american_english.py (next to this script), which also runs on its own.

Options
  --strict      exit 1 when a requirement is untested or there is a problem (without it both are a report)
  --summary F   append a markdown table to F (in GitHub Actions: --summary "$GITHUB_STEP_SUMMARY")
  --github      also print every untested requirement and problem as a GitHub annotation
                (::warning, or ::error with --strict) on its file and line

Exit codes: 0 fine, 1 --strict and something untested or a problem, 2 no specs folder or bad arguments.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass, field

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import american_english  # noqa: E402  (next to this script)

PREFIX = r"[A-Z][A-Z0-9]{1,7}"
ID = PREFIX + r"-[0-9]{3,}"
KNOWN_TAGS = ("manual", "todo")

TITLE_RE = re.compile(r"^#\s+(.*?)\s*\((" + PREFIX + r")\)\s*$")
H1_RE = re.compile(r"^#\s")
LIST_RE = re.compile(r"^([ \t]*)(?:[-*+]|[0-9]+[.)])[ \t]+(.*)$")
REQ_RE = re.compile(r"^\*\*(" + ID + r")\*\*(?!\*)")
RETIRED_RE = re.compile(r"^~~\*\*(" + ID + r")\*\*")
# the start of a list item that was meant to be a requirement: an ID-like word (bold, or capitals without bold)
LOOKS_RE = re.compile(r"^(?:~~)?(\*\*|__|\*|_|`)?([A-Za-z][A-Za-z0-9]*-[0-9]+)")
# a line outside a list that starts with a bold ID
LOOSE_RE = re.compile(r"^(?:~~)?\*\*[A-Za-z][A-Za-z0-9]*-[0-9]+")
TAGS_END_RE = re.compile(r"((?:[ \t]*\[[A-Za-z][A-Za-z -]*\])+)[ \t]*$")
TAG_RE = re.compile(r"\[([A-Za-z][A-Za-z -]*)\]")
CITE_RE = re.compile(r"(?<![A-Za-z0-9])(" + PREFIX + r")([-_])([0-9]{3,})(?![0-9])")
SKIP_DIRS = {"__pycache__", "node_modules"}


@dataclass
class Requirement:
    id: str
    file: str        # shown path of the area file
    line: int
    retired: bool = False
    duplicate: bool = False   # a second definition of an ID: only the first counts
    tags: set = field(default_factory=set)
    first: str = ""  # text of the item's first line
    last: str = ""   # text of its last continuation line
    status: str = ""


@dataclass
class Area:
    file: str
    name: str
    prefix: str
    requirements: list = field(default_factory=list)

    def active(self):
        return [r for r in self.requirements if not r.retired and not r.duplicate]

    def count(self, status):
        return sum(1 for r in self.active() if r.status == status)

    def ids(self, status):
        return [r.id for r in self.active() if r.status == status]


@dataclass
class Problem:
    file: str
    line: int
    text: str
    title: str = "Spec problem"


@dataclass
class Report:
    specs: str
    tests: str
    areas: list = field(default_factory=list)
    problems: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    test_files: int = 0
    british: int = 0                                  # problems from the American English check
    citations: dict = field(default_factory=dict)   # ID -> [(file, line)]
    near: dict = field(default_factory=dict)        # cited ID, prefix one letter off -> (prefix, [(file, line)])

    def total(self, status):
        return sum(a.count(status) for a in self.areas)

    def requirements(self):
        return sum(len(a.active()) for a in self.areas)

    def retired(self):
        return sum(1 for a in self.areas for r in a.requirements if r.retired and not r.duplicate)


def shown(path):
    """A path as the report shows it: relative to the current folder, with forward slashes."""
    try:
        path = os.path.relpath(path)
    except ValueError:   # another drive on Windows
        pass
    return path.replace(os.sep, "/")


def read_text(path):
    with open(path, "rb") as fh:
        return fh.read().decode("utf-8-sig", errors="replace")


def bad_item_reason(body):
    """Why a list item that starts like a requirement isn't one (None when it doesn't look like one)."""
    m = LOOKS_RE.match(body)
    if not m:
        return None
    wrap, word = m.group(1), m.group(2)
    if not wrap and not re.match(r"[A-Z][A-Z0-9]*-", word):
        return None   # an ordinary item like "- e-3 ..."
    if not re.fullmatch(ID, word):
        return (f"{word} isn't an ID: PREFIX-NNN, 2 to 8 capitals or digits starting with a letter, "
                f"a dash, three or more digits")
    return f"the ID must be bold on its own right after the dash: `- **{word}** text`"


def item_tags(req, problems):
    tags = set()
    for text in {req.first, req.last}:
        m = TAGS_END_RE.search(text)
        if not m:
            continue
        for tag in TAG_RE.findall(m.group(1)):
            if tag in KNOWN_TAGS:
                tags.add(tag)
            else:
                problems.append(Problem(req.file, req.line,
                                        f"{req.id}: unknown tag [{tag}] (known: [manual], [todo])"))
    return tags


def parse_area(path, all_problems):
    problems = []
    file = shown(path)
    base = os.path.splitext(os.path.basename(path))[0]
    area = Area(file, base, "")
    title_seen = False
    in_fence = in_comment = False
    current = None
    for no, raw in enumerate(read_text(path).splitlines(), 1):
        stripped = raw.strip()
        if in_comment:
            in_comment = "-->" not in raw
            continue
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence, current = not in_fence, None
            continue
        if in_fence:
            continue
        if stripped.startswith("<!--"):
            in_comment = "-->" not in stripped
            continue
        if not title_seen and H1_RE.match(raw):
            title_seen = True
            m = TITLE_RE.match(stripped)
            if m:
                area.name, area.prefix = m.group(1) or base, m.group(2)
            else:
                problems.append(Problem(file, no, "the title must be '# Area name (PREFIX)', e.g. '# Crop plan (PLAN)'"))
            continue
        m = LIST_RE.match(raw)
        if m:
            indent, body = m.group(1), m.group(2).rstrip()
            r = RETIRED_RE.match(body)
            if r:
                area.requirements.append(Requirement(r.group(1), file, no, retired=True))
                current = None
                continue
            r = REQ_RE.match(body)
            if r:
                current = Requirement(r.group(1), file, no, first=body, last=body)
                area.requirements.append(current)
                continue
            why = bad_item_reason(body)
            if why:
                problems.append(Problem(file, no, f"looks like a requirement but doesn't parse: {why}"))
                current = None
            elif current and indent:
                current.last = body   # an ordinary list item inside a requirement
            else:
                current = None
            continue
        if not stripped:
            continue
        if current and raw[:1] in (" ", "\t"):
            current.last = stripped
            continue
        current = None
        if LOOSE_RE.match(stripped):
            problems.append(Problem(file, no, "looks like a requirement but isn't a list item: start the line with `- `"))
    if not title_seen:
        problems.append(Problem(file, 1, "no title: the file must start with '# Area name (PREFIX)'"))
    for req in area.requirements:
        if not req.retired:
            req.tags = item_tags(req, problems)
            prefix = req.id.split("-")[0]
            if area.prefix and prefix != area.prefix:
                problems.append(Problem(file, req.line, f"{req.id}: the prefix isn't this area's ({area.prefix}); "
                                                        f"a {prefix} requirement goes into the {prefix} area file"))
    all_problems.extend(sorted(problems, key=lambda p: p.line))
    return area


def one_edit(a, b):
    """True when b is a with one letter changed, added or left out, or two neighbors swapped."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        return len(diff) == 1 or (len(diff) == 2 and diff[1] == diff[0] + 1
                                  and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])
    if len(a) > len(b):
        a, b = b, a
    return any(b[:i] + b[i + 1:] == a for i in range(len(b)))


def near_prefix(prefix, prefixes):
    """The known prefix that prefix is a typo of (one letter off, both 3+ long), or None."""
    if len(prefix) < 3:
        return None
    for known in sorted(prefixes):
        if len(known) >= 3 and one_edit(prefix, known):
            return known
    return None


def scan_tests(tests_dir, prefixes):
    """IDs with a known prefix cited in any text file under tests_dir.
    Returns {ID: [(file, line)]}, {ID with a prefix one letter off: (known prefix, [(file, line)])}, file count."""
    cites, near, count = {}, {}, 0
    for dirpath, dirnames, filenames in os.walk(tests_dir):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d not in SKIP_DIRS)
        for name in sorted(filenames):
            path = os.path.join(dirpath, name)
            try:
                with open(path, "rb") as fh:
                    data = fh.read()
            except OSError:
                continue
            if b"\0" in data[:8192]:
                continue   # binary
            count += 1
            for no, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
                for m in CITE_RE.finditer(line):
                    prefix, dash, number = m.groups()
                    rid = f"{prefix}-{number}"
                    if prefix in prefixes:
                        cites.setdefault(rid, []).append((shown(path), no))
                    elif dash == "-":   # PLAY_100 in code is no typo of PLAN-100
                        known = near_prefix(prefix, prefixes)
                        if known:
                            near.setdefault(rid, (known, []))[1].append((shown(path), no))
    return cites, near, count


def analyse(specs_dir, tests_dir, root=None):
    """The report for specs_dir and tests_dir; root: the mod's folder, for the American English check of its
    English texts (None: only the specs are checked)."""
    report = Report(shown(specs_dir), shown(tests_dir))
    names = sorted(n for n in os.listdir(specs_dir)
                   if n.lower().endswith(".md") and n.lower() != "readme.md"
                   and os.path.isfile(os.path.join(specs_dir, n)))
    for name in names:
        report.areas.append(parse_area(os.path.join(specs_dir, name), report.problems))
    if not names:
        report.problems.append(Problem(report.specs, 0, "no area files (*.md besides README.md) in the specs folder"))
    readme = [n for n in os.listdir(specs_dir) if n.lower() == "readme.md"]
    if not readme:
        report.problems.append(Problem(report.specs, 0, "no README.md: the index naming every area file"))
    else:
        index = read_text(os.path.join(specs_dir, readme[0]))
        for name in names:
            # the whole file name: data.md in the index doesn't name a.md
            if not re.search(r"(?<![\w.-])" + re.escape(name) + r"(?![\w-])", index):
                report.problems.append(Problem(shown(os.path.join(specs_dir, readme[0])), 0,
                                               f"the index doesn't name the area file {name}"))
    for dirpath, dirnames, filenames in os.walk(specs_dir):
        dirnames.sort()
        if os.path.normpath(dirpath) != os.path.normpath(specs_dir):
            for name in sorted(filenames):
                if name.lower().endswith(".md"):
                    report.notes.append(f"{shown(os.path.join(dirpath, name))} is in a subfolder: not read")

    defined = {}
    for area in report.areas:
        for req in area.requirements:
            if req.id in defined:
                first = defined[req.id]
                report.problems.append(Problem(req.file, req.line,
                                               f"{req.id} is defined twice: also {first.file}:{first.line}"))
                req.duplicate = True
                continue
            defined[req.id] = req

    prefixes = {a.prefix for a in report.areas if a.prefix} | {i.split("-")[0] for i in defined}
    if os.path.isdir(tests_dir):
        report.citations, report.near, report.test_files = scan_tests(tests_dir, prefixes)
    else:
        report.notes.append(f"no tests folder {report.tests}: every requirement without [manual] or [todo] is untested")

    for req in defined.values():
        if req.retired:
            continue
        if "todo" in req.tags:
            req.status = "todo"
        elif req.id in report.citations:
            req.status = "covered"
        elif "manual" in req.tags:
            req.status = "manual"
        else:
            req.status = "untested"

    for rid, where in sorted(report.citations.items()):
        req = defined.get(rid)
        if req and not req.retired:
            continue
        file, line = where[0]
        more = f" (and {len(where) - 1} more place(s))" if len(where) > 1 else ""
        if req:
            text = f"cites {rid}, which is retired ({req.file}:{req.line}){more}"
        else:
            text = f"cites {rid}, which no spec defines (a typo?){more}"
        report.problems.append(Problem(file, line, text))
    for rid, (known, where) in sorted(report.near.items()):
        file, line = where[0]
        prefix, number = rid.split("-")
        more = f" (and {len(where) - 1} more place(s))" if len(where) > 1 else ""
        report.problems.append(Problem(file, line, f"cites {rid}: no spec uses the prefix {prefix}, "
                                                   f"did you mean {known}-{number}?{more}"))
    for hit in american_english.scan_mod(root, extra_dirs=(specs_dir,)):
        report.problems.append(Problem(hit.file, hit.line, hit.message(), "American English"))
    report.british = sum(1 for p in report.problems if p.title == "American English")
    # the specs' problems first, by file and line; then the tests' and the mod's texts
    report.problems.sort(key=lambda p: (not p.file.startswith(report.specs), p.file, p.line))
    return report


def area_line(area):
    parts = [f"{len(area.active())} requirements", f"{area.count('covered')} covered", f"{area.count('manual')} manual",
             f"{area.count('todo')} todo", f"{area.count('untested')} untested"]
    retired = sum(1 for r in area.requirements if r.retired and not r.duplicate)
    if retired:
        parts.append(f"{retired} retired")
    return ", ".join(parts)


def print_report(report, strict):
    print(f"Specs: {report.specs} ({len(report.areas)} area file(s)), tests: {report.tests} ({report.test_files} file(s))")
    for note in report.notes:
        print(f"Note: {note}")
    for area in report.areas:
        name = f"{area.name} ({area.prefix})" if area.prefix else area.name
        print(f"\n{area.file}  {name}")
        print(f"  {area_line(area)}")
        for status in ("untested", "manual", "todo"):
            ids = area.ids(status)
            if ids:
                print(f"  {status + ':':10}{', '.join(ids)}")
        stale = todo_with_tests(area, report)
        if stale:
            print(f"  todo, but a test names it (drop [todo]?): {', '.join(stale)}")
    total = Area("", "", "", [r for a in report.areas for r in a.requirements])
    print(f"\nTotal: {area_line(total)}")
    if report.problems:
        print(f"\nProblems ({len(report.problems)}):")
        for p in report.problems:
            where = f"{p.file}:{p.line}" if p.line else p.file
            print(f"  {where}: {p.text}")
    untested = report.total("untested")
    if not untested and not report.problems:
        print("\nOK: every requirement is covered, manual or todo.")
    else:
        verdict = "fails --strict" if strict else "a report only (--strict would fail)"
        print(f"\n{untested} untested, {len(report.problems)} problem(s): {verdict}")


def todo_with_tests(area, report):
    return [r.id for r in area.active() if r.status == "todo" and r.id in report.citations]


def md_cell(text):
    return str(text).replace("|", "\\|")


def write_summary(report, path):
    lines = ["## Spec coverage", "",
             "| Area | Requirements | Covered | Manual | Todo | Untested |",
             "|------|-------------:|--------:|-------:|-----:|---------:|"]
    for a in report.areas:
        name = f"{a.name} ({a.prefix})" if a.prefix else a.name
        lines.append(f"| {md_cell(name)} `{md_cell(os.path.basename(a.file))}` | {len(a.active())} | "
                     f"{a.count('covered')} | {a.count('manual')} | {a.count('todo')} | {a.count('untested')} |")
    lines.append(f"| **Total** | **{report.requirements()}** | **{report.total('covered')}** | "
                 f"**{report.total('manual')}** | **{report.total('todo')}** | **{report.total('untested')}** |")
    untested = [r for a in report.areas for r in a.active() if r.status == "untested"]
    if untested:
        lines += ["", "**Untested:** " + ", ".join(f"`{r.id}`" for r in untested)]
    stale = [i for a in report.areas for i in todo_with_tests(a, report)]
    if stale:
        lines += ["", "**Todo, but a test names it** (drop `[todo]`?): " + ", ".join(f"`{i}`" for i in stale)]
    if report.problems:
        lines += ["", "### Problems", ""]
        lines += [f"- `{p.file}:{p.line}` {md_cell(p.text)}" if p.line else f"- `{p.file}` {p.text}"
                  for p in report.problems]
    for note in report.notes:
        lines += ["", f"_{note}_"]
    with open(path, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n\n")


def gh_escape(text, prop=False):
    text = str(text).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return text.replace(":", "%3A").replace(",", "%2C") if prop else text


def print_annotations(report, strict):
    kind = "error" if strict else "warning"

    def emit(file, line, title, text):
        where = f"file={gh_escape(file, True)}" + (f",line={line}" if line else "")
        print(f"::{kind} {where},title={gh_escape(title, True)}::{gh_escape(text)}")

    for a in report.areas:
        for r in a.active():
            if r.status == "untested":
                emit(r.file, r.line, "Untested requirement",
                     f"{r.id} has no test: no file under {report.tests} names it")
    for p in report.problems:
        emit(p.file, p.line, p.title, p.text)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--specs", default="docs/specs", help="the specs folder (default docs/specs)")
    ap.add_argument("--tests", default="tests", help="the tests folder (default tests)")
    ap.add_argument("--strict", action="store_true", help="exit 1 on an untested requirement or a problem")
    ap.add_argument("--summary", metavar="FILE", help="append a markdown table to FILE")
    ap.add_argument("--github", action="store_true", help="also print GitHub annotations")
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except AttributeError:
            pass
    if not os.path.isdir(a.specs):
        msg = f"no specs folder {shown(a.specs)} (run from the mod's root, or give --specs)"
        kind = "error" if a.strict else "warning"
        print(f"::{kind}::{msg}" if a.github else f"ERROR: {msg}", file=sys.stderr)
        return 2
    report = analyse(a.specs, a.tests, root=".")
    print_report(report, a.strict)
    if a.github:
        print_annotations(report, a.strict)
    if a.summary:
        write_summary(report, a.summary)
    if a.strict and (report.total("untested") or report.problems):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
