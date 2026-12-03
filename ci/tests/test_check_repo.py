#!/usr/bin/env python3
"""ci/check_repo.py, the check of this repository itself (docs/specs/repo_check.md, REPO-001 to REPO-009), and
the test runner ci/tests/run_all.py (REPO-030).

    python ci/tests/test_check_repo.py

check_repo.py checks the repository it sits in, so each case copies it into a small repository in a temporary
folder. For --online a wrapper replaces urllib's urlopen with a recorded answer: nothing goes to the network.
"""
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testlib import CI, HERE, TempDir, check, done, py, write  # noqa: E402

SCRIPT = os.path.join(CI, "check_repo.py")
FS25 = ["FS25_Alpha", "FS25_Beta", "FS25_AutoDrive"]


def png(w=256, h=256):
    return b"\x89PNG\r\n\x1a\n" + (13).to_bytes(4, "big") + b"IHDR" + w.to_bytes(4, "big") + h.to_bytes(4, "big") + b"\0" * 9


def repo(root, itch=None, kingmods=None, modhub=None, icons=None, profile=None):
    os.makedirs(os.path.join(root, "ci"))
    shutil.copy(SCRIPT, os.path.join(root, "ci"))
    write(root, "ci/ok.py", "x = 1\n")
    write(root, "profile/README.md", profile if profile is not None else
          "".join(f"- [{m}](https://github.com/DTM-Mods/{m})\n" for m in FS25))
    lists = {"itch": itch if itch is not None else {"user": "someone", "mods": {"FS25_Alpha": {"project": "alpha-mod"},
                                                                               "FS25_AutoDrive": {"project": "ad"}}},
             "kingmods": kingmods if kingmods is not None else {"mods": {"FS25_Beta": {
                 "id": 42, "url": "https://www.kingmods.net/en/fs25/mods/42/beta"}}},
             "modhub": modhub if modhub is not None else {"mods": {"FS25_Alpha": {}}}}
    for name, data in lists.items():
        write(root, f"ci/{name}.json", data if isinstance(data, str) else json.dumps(data))
    for m, data in (icons if icons is not None else {m: png() for m in FS25}).items():
        write(root, f"assets/icons/{m}.png", data)
    write(root, ".github/workflows/a.yml", "name: a\non: push\n")
    write(root, "workflow-templates/b.yml", "name: b\n")
    return root


def run(root, *args, extra_env=None):
    code, out, err = py(os.path.join(root, "ci", "check_repo.py"), *args, extra_env=extra_env)
    lines = (out + err).splitlines()
    return code, lines, [l[7:] for l in lines if l.startswith("ERROR: ")], [l[9:] for l in lines if l.startswith("warning: ")]


ONLINE = '''
import json, sys, urllib.error, urllib.request
sys.path.insert(0, sys.argv[1])
answers = json.loads(sys.argv[2])
seen = []
def urlopen(req, timeout=None):
    url = req.full_url
    seen.append([url, req.get_header("User-agent")])
    a = answers.get(url, 200)
    if a == "down":
        raise OSError("no route")
    if a != 200:
        raise urllib.error.HTTPError(url, a, "x", {}, None)
    class R:
        def close(self): pass
    return R()
urllib.request.urlopen = urlopen
import check_repo
sys.argv = ["check_repo.py"] + sys.argv[3:]
code = check_repo.main()
print("SEEN " + json.dumps(seen))
sys.exit(code)
'''


def online(root, answers, *args):
    wrapper = write(root, "online_wrapper.py", ONLINE)
    code, out, err = py(wrapper, os.path.join(root, "ci"), json.dumps(answers), *args)
    lines = (out + err).splitlines()
    seen = json.loads([l for l in lines if l.startswith("SEEN ")][0][5:])
    return code, lines, [l[7:] for l in lines if l.startswith("ERROR: ")], \
        [l[9:] for l in lines if l.startswith("warning: ")], seen


def test_offline():
    with TempDir() as root:
        repo(root)
        code, lines, errors, warnings = run(root)
        check(code == 0 and not errors and not warnings, f"REPO-009 a clean repository: exit 0 ({errors}, {warnings})")
        check(lines[-1] == "3 mods in the profile, 3 icons, 2 in itch.json, 1 in kingmods.json, 1 in modhub.json: "
                           "0 error(s), 0 warning(s)", f"REPO-009 the last line counts everything ({lines[-1]!r})")
        check(not any("itch.io" in l for l in lines), "REPO-008 without --online nothing is opened")

        write(root, "ci/broken.py", "def x(:\n")
        write(root, "ci/sub/ignored.py", "def y(:\n")
        write(root, ".github/workflows/bad.yml", "a: [1, 2\n")
        write(root, "workflow-templates/sub/bad2.yml", "b: {\n")
        write(root, "other/bad3.yml", "c: [\n")
        code, lines, errors, warnings = run(root)
        check(code == 1 and [e for e in errors if e.startswith("ci/broken.py") or e.startswith("ci\\broken.py")]
              and not [e for e in errors if "ignored.py" in e], "REPO-001 a Python file in ci/ that doesn't compile")
        bad = sorted(e.split(":")[0].replace("\\", "/") for e in errors if "not valid YAML" in e)
        check(bad == [".github/workflows/bad.yml", "workflow-templates/sub/bad2.yml"],
              f"REPO-002 invalid YAML under .github/ and workflow-templates/ is an error ({bad})")
        noyaml = os.path.join(root, "noyaml")
        write(noyaml, "yaml/__init__.py", "raise ImportError('no yaml')\n")
        code, lines, errors, warnings = run(root, extra_env={"PYTHONPATH": noyaml})
        check(warnings == ["PyYAML isn't installed: the YAML files weren't checked"]
              and not [e for e in errors if "YAML" in e], "REPO-002 without PyYAML: a warning, no YAML check")

    with TempDir() as root:
        repo(root, profile="no mods here\n", icons={})
        code, lines, errors, warnings = run(root)
        check("profile/README.md: no mods found" in errors, "REPO-003 a profile without mods is an error")

    with TempDir() as root:
        repo(root, itch={"mods": {"FS25_Gamma": {"project": "gamma"}}}, kingmods="{not json",
             modhub={"other": {}})
        code, lines, errors, warnings = run(root)
        check(code == 1 and "ci/itch.json: FS25_Gamma isn't a mod in profile/README.md (renamed or misspelled?)" in errors,
              "REPO-004 a listed mod that isn't in the profile is an error")
        check(any(e.startswith("ci/kingmods.json: JSONDecodeError") for e in errors)
              and "ci/modhub.json: KeyError('mods')" in errors, f"REPO-004 a list that doesn't parse or has no mods ({errors})")

    with TempDir() as root:
        repo(root, kingmods={"mods": {"FS25_AutoDrive": {"id": 1, "url": "https://x/mods/1/"}}},
             modhub={"mods": {"FS25_AutoDrive": {}}})
        code, lines, errors, warnings = run(root)
        check("ci/kingmods.json: FS25_AutoDrive is a fork of another team's mod; it never goes there" in errors
              and "ci/modhub.json: FS25_AutoDrive is a fork of another team's mod; it never goes there" in errors,
              "REPO-005 a fork in kingmods.json or modhub.json is an error")
        check(not [e for e in errors if e.startswith("ci/itch.json")], "REPO-005 itch.json may list a fork")
        for fork in ("FS25_BetterContracts", "FS25_Courseplay"):
            with TempDir() as r2:
                repo(r2, profile=f"https://github.com/DTM-Mods/{fork}\n", icons={fork: png()},
                     itch={"mods": {}}, kingmods={"mods": {}}, modhub={"mods": {fork: {}}})
                code, lines, errors, warnings = run(r2)
                check(f"ci/modhub.json: {fork} is a fork of another team's mod; it never goes there" in errors,
                      f"REPO-005 {fork} is a fork")

    with TempDir() as root:
        repo(root, itch={"mods": {"FS25_Alpha": {"project": "Alpha_Mod"}, "FS25_Beta": {}}},
             kingmods={"mods": {"FS25_Alpha": {"id": "42", "url": "https://k/mods/42/"},
                                "FS25_Beta": {"id": 7, "url": "https://k/mods/8/"}}})
        code, lines, errors, warnings = run(root)
        check('ci/itch.json: FS25_Alpha needs "project": the page\'s address on itch.io' in errors
              and 'ci/itch.json: FS25_Beta needs "project": the page\'s address on itch.io' in errors,
              "REPO-006 an itch.json mod needs a project of lowercase letters, digits and dashes")
        check('ci/kingmods.json: FS25_Alpha needs "id" and a "url" with that id' in errors
              and 'ci/kingmods.json: FS25_Beta needs "id" and a "url" with that id' in errors,
              "REPO-006 a kingmods.json mod needs a whole-number id and a url with /mods/<id>/")

    with TempDir() as root:
        repo(root, icons={"FS25_Alpha": png(), "FS25_Beta": png(128, 128), "FS25_Extra": png(),
                          "FS25_AutoDrive": b"GIF89a" + b"\0" * 30})
        code, lines, errors, warnings = run(root, "--github")
        check(code == 1 and "::error::assets/icons/FS25_Beta.png is 128x128, not 256x256" in lines
              and "::error::assets/icons/FS25_AutoDrive.png is not a PNG, not 256x256" in lines,
              "REPO-007 every icon must be a 256x256 PNG; REPO-009 --github prints ::error::")
        check("::warning::assets/icons/FS25_Extra.png: no mod of that name in profile/README.md" in lines,
              "REPO-007 an icon without a mod is a warning; REPO-009 --github prints ::warning::")
        os.remove(os.path.join(root, "assets", "icons", "FS25_Alpha.png"))
        code, lines, errors, warnings = run(root)
        check("assets/icons/FS25_Alpha.png is missing (the README tables and the Discord posts use it)" in errors,
              "REPO-007 a profile mod without an icon is an error")


def test_online():
    with TempDir() as root:
        repo(root, itch={"user": "someone", "mods": {"FS25_Alpha": {"project": "alpha-mod"},
                                                     "FS25_Beta": {"project": "beta"},
                                                     "FS25_AutoDrive": {"project": "ad"}}})
        code, lines, errors, warnings, seen = online(root, {"https://someone.itch.io/beta": 404,
                                                            "https://someone.itch.io/ad": 503}, "--online")
        urls = sorted(u for u, _ in seen)
        check(urls == ["https://someone.itch.io/ad", "https://someone.itch.io/alpha-mod", "https://someone.itch.io/beta"],
              f"REPO-008 --online opens https://<user>.itch.io/<project> for every itch.json mod ({urls})")
        check(errors == ["ci/itch.json: FS25_Beta: https://someone.itch.io/beta doesn't exist (create the page, or move "
                         "the line to _to_create); the upload fails on it every hour"] and code == 1,
              f"REPO-008 a 404 is an error ({errors})")
        check(warnings == ["ci/itch.json: FS25_AutoDrive: https://someone.itch.io/ad answered 503, not checked"],
              f"REPO-008 another HTTP error is a warning ({warnings})")
        code, lines, errors, warnings, seen = online(root, {"https://someone.itch.io/beta": "down"}, "--online")
        check(code == 0 and warnings and "https://someone.itch.io/beta not reachable" in warnings[0],
              "REPO-008 no answer is a warning, not an error")
        code, lines, errors, warnings, seen = online(root, {}, )
        check(seen == [], "REPO-008 without --online nothing is opened")

    with TempDir() as root:
        repo(root, itch={"mods": {"FS25_Alpha": {"project": "alpha-mod"}}})
        code, lines, errors, warnings, seen = online(root, {}, "--online")
        check([u for u, _ in seen] == ["https://dtmmods.itch.io/alpha-mod"], "REPO-008 the user defaults to dtmmods")


def test_run_all():
    runner = os.path.join(HERE, "run_all.py")
    with TempDir() as root:
        write(root, "test_a.py", "import os\nopen('a.ran', 'w').close()\n")
        write(root, "test_b.py", "import sys\nsys.exit(0)\n")
        write(root, "helper.py", "raise SystemExit(1)\n")
        code, out, err = py(runner, root)
        check(code == 0 and "2 of 2 test file(s) passed" in out and os.path.exists(os.path.join(root, "a.ran")),
              "REPO-030 run_all.py runs every test_*.py in the folder (not other files): all passed, exit 0")
        check("===== test_a.py: passed" in out, "REPO-030 it prints which passed")
        write(root, "test_c.py", "import sys\nsys.exit(3)\n")
        code, out, err = py(runner, root)
        check(code == 1 and "===== test_c.py: FAILED (exit 3)" in out and "2 of 3 test file(s) passed: failed test_c.py"
              in out, "REPO-030 one failing test file: it says which, exit 1")
        check(not os.path.exists(os.path.join(root, "__pycache__")), "REPO-030 no __pycache__ is written")
        empty = os.path.join(root, "empty")
        os.makedirs(empty)
        code, out, err = py(runner, empty)
        check(code == 1 and "0 of 0" in out, "REPO-030 no tests at all is a failure")
    src = open(runner, encoding="utf-8").read()
    check("sys.dont_write_bytecode = True" in src and "PYTHONDONTWRITEBYTECODE" in src,
          "REPO-030 it and the tests it runs write no bytecode")


def main():
    test_offline()
    test_online()
    test_run_all()
    return done("check_repo.py and run_all.py")


if __name__ == "__main__":
    sys.exit(main())
