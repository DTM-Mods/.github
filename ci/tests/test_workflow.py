#!/usr/bin/env python3
"""The shared build workflow .github/workflows/fs25-mod.yml, the mods' build.yml template and this repository's
check.yml (docs/specs/workflow.md, repo_check.md).

    python ci/tests/test_workflow.py

Runs the build job of fs25-mod.yml offline, step by step, the way GitHub Actions does: it evaluates the `${{ }}`
expressions and `if:` conditions, runs each `run:` script in bash with the step's environment, and carries
GITHUB_ENV and GITHUB_OUTPUT from step to step. The mod is a small one in a temporary folder and the CI scripts are
this repository's; only `git ls-remote` (which tags exist) and `gh` (releases, the Discord post) are stand-ins that
record what they were asked. `uses:` steps don't run; the tests read their settings instead.
Needs PyYAML and bash (Git for Windows' bash on Windows).
"""
import os
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testlib import CI, REPO, TempDir, base_mod, check, done, moddesc, write  # noqa: E402

import yaml  # noqa: E402

WORKFLOW = os.path.join(REPO, ".github", "workflows", "fs25-mod.yml")
CHECK = os.path.join(REPO, ".github", "workflows", "check.yml")
TEMPLATE = os.path.join(REPO, "workflow-templates", "fs25-mod.yml")
SHA = "0123456789abcdef0123456789abcdef01234567"


def load(path):
    with open(path, encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if True in data:   # YAML 1.1 reads the key `on` as true
        data["on"] = data.pop(True)
    return data


# ---------------------------------------------------------------- GitHub expressions
TOKEN_RE = re.compile(r"\s*(?:('(?:[^']|'')*')|(&&|\|\||==|!=|!|\(|\)|,)|(\d+)|([A-Za-z_][\w-]*(?:\.[A-Za-z_][\w-]*)*))")


def evaluate(expr, ctx):
    """A GitHub Actions expression (the subset the workflows use) evaluated against ctx."""
    out, pos = [], 0
    expr = expr.strip()
    while pos < len(expr):
        m = TOKEN_RE.match(expr, pos)
        if not m or m.end() == pos:
            raise ValueError(f"can't read the expression {expr!r} at {pos}")
        pos = m.end()
        string, op, number, name = m.groups()
        if string:
            out.append(repr(string[1:-1].replace("''", "'")))
        elif op:
            out.append({"&&": " and ", "||": " or ", "!": " not "}.get(op, f" {op} "))
        elif number:
            out.append(number)
        elif name in ("true", "false", "null"):
            out.append({"true": "True", "false": "False", "null": "None"}[name])
        elif expr[pos:pos + 1] == "(":
            out.append(f"FN[{name!r}]")
        else:
            out.append(f"L({name!r})")

    def lookup(path):
        value = ctx
        for part in path.split("."):
            value = value.get(part, "") if isinstance(value, dict) else ""
        return value

    fns = {"format": lambda f, *a: re.sub(r"\{(\d+)\}", lambda m: str(a[int(m.group(1))]), f),
           "hashFiles": lambda *p: "hash" if any(os.path.exists(os.path.join(ctx["_dir"], x)) for x in p) else "",
           "always": lambda: True}
    return eval("".join(out), {"__builtins__": {}}, {"L": lookup, "FN": fns})


def text(value):
    if value is True:
        return "true"
    if value is False:
        return "false"
    return "" if value is None else str(value)


def render(s, ctx):
    if not isinstance(s, str):
        return text(s)
    return re.sub(r"\$\{\{(.*?)\}\}", lambda m: text(evaluate(m.group(1), ctx)), s)


def condition(s, ctx):
    s = s.strip()
    if s.startswith("${{"):
        s = s[3:-2]
    return bool(evaluate(s, ctx))


# ---------------------------------------------------------------- running the job
def find_bash():
    if os.name == "nt":
        git = shutil.which("git")
        if git:
            # usr/bin/bash.exe keeps PATH as given (bin/bash.exe puts Git's own folders first)
            for rel in ("../usr/bin/bash.exe", "../../usr/bin/bash.exe", "../bin/bash.exe"):
                cand = os.path.normpath(os.path.join(os.path.dirname(git), rel))
                if os.path.isfile(cand):
                    return cand
    return shutil.which("bash")


BASH = find_bash()


def stubs(bin_dir):
    """python3, and stand-ins for `git ls-remote` and `gh` that write what they're asked to $CALLS."""
    real_git = shutil.which("git").replace("\\", "/")
    py = sys.executable.replace("\\", "/")
    files = {
        "python3": f'#!/bin/bash\nexec "{py}" "$@"\n',
        "git": "\n".join([
            "#!/bin/bash",
            'if [ "$1" = "ls-remote" ]; then',
            '  echo "git $*" >> "$CALLS"',
            '  for t in $FAKE_TAGS; do [ "${@: -1}" = "refs/tags/$t" ] && exit 0; done',
            "  exit 2",
            "fi",
            f'exec "{real_git}" "$@"', ""]),
        "gh": "\n".join([
            "#!/bin/bash",
            'printf "gh" >> "$CALLS"; for a in "$@"; do printf " [%s]" "$a" >> "$CALLS"; done; echo >> "$CALLS"',
            'if [ "$1 $2" = "release view" ]; then [ "$FAKE_RELEASE" = "yes" ]; exit $?; fi',
            "exit 0", ""]),
    }
    for name, body in files.items():
        path = os.path.join(bin_dir, name)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(body)
        os.chmod(path, 0o755)


class Run:
    def __init__(self):
        self.steps = []        # (name, ran, exit code)
        self.log = ""
        self.env = {}
        self.outputs = {}
        self.calls = []
        self.failed = None
        self.summary = ""

    def ran(self, prefix):
        return any(n.startswith(prefix) and r for n, r, _ in self.steps)


def run_job(mod, inputs=None, github=None, tags=(), release_exists=False, wf=None):
    """Runs fs25-mod.yml's build job on the mod folder; returns a Run."""
    wf = wf or load(WORKFLOW)
    job = wf["jobs"]["build"]
    defaults = {k: v.get("default") for k, v in wf["on"]["workflow_call"]["inputs"].items()}
    gh = {"ref_type": "branch", "ref_name": "feature", "ref": "refs/heads/feature", "event_name": "push",
          "sha": SHA, "repository": "DTM-Mods/FS25_Test",
          "event": {"repository": {"name": "FS25_Test", "default_branch": "main"}}}
    gh.update(github or {})
    ctx = {"inputs": dict(defaults, **(inputs or {})), "github": gh, "env": {}, "steps": {}, "_dir": mod}
    result = Run()
    ctx["env"] = result.env
    for k, v in job.get("env", {}).items():
        result.env[k] = render(v, ctx)
    # a fresh checkout: nothing from an earlier run
    for left in ("release-files.txt", "notes.md", "release.md", "dist"):
        path = os.path.join(mod, left)
        shutil.rmtree(path) if os.path.isdir(path) else os.remove(path) if os.path.exists(path) else None
    work = mod + "-runner"
    os.makedirs(work, exist_ok=True)
    stubs(work)
    calls = os.path.join(work, "calls.txt")
    open(calls, "w").close()
    for i, step in enumerate(job["steps"]):
        name = render(step.get("name", step.get("uses", "")), ctx)
        if "uses" in step:
            result.steps.append((name, False, None))
            continue
        if "pip install" in step.get("run", "") or ("if" in step and not condition(str(step["if"]), ctx)):
            result.steps.append((name, False, None))
            continue
        script = os.path.join(work, f"step{i}.sh")
        with open(script, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(render(step["run"], ctx))
        genv = os.path.join(work, f"env{i}")
        gout = os.path.join(work, f"out{i}")
        for p in (genv, gout):
            open(p, "w").close()
        env = dict(os.environ)
        for k in ("GITHUB_ACTIONS", "GITHUB_STEP_SUMMARY", "MOD_NAME", "SOURCE_DATE_EPOCH"):
            env.pop(k, None)
        env.update(result.env)
        env.update({k: render(v, ctx) for k, v in step.get("env", {}).items()})
        env.update({"GITHUB_ENV": genv, "GITHUB_OUTPUT": gout, "GITHUB_STEP_SUMMARY": os.path.join(work, "summary"),
                    "GITHUB_SHA": SHA, "GITHUB_ACTIONS": "true", "CALLS": calls, "FAKE_TAGS": " ".join(tags),
                    "FAKE_RELEASE": "yes" if release_exists else "no", "PYTHONDONTWRITEBYTECODE": "1",
                    "GH_CONFIG_DIR": os.path.join(work, "no-gh-login"),   # even a real gh would have no login
                    "PATH": os.pathsep.join([work, os.path.dirname(BASH), env.get("PATH", "")])})
        p = subprocess.run([BASH, "--noprofile", "--norc", "-eo", "pipefail", script], cwd=mod, env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        result.log += f"--- {name}\n{p.stdout}{p.stderr}"
        result.steps.append((name, True, p.returncode))
        for line in open(genv, encoding="utf-8").read().splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                result.env[k] = v
        if "id" in step:
            outs = dict(l.split("=", 1) for l in open(gout, encoding="utf-8").read().splitlines() if "=" in l)
            ctx["steps"][step["id"]] = {"outputs": outs}
            result.outputs.update(outs)
        if p.returncode != 0:
            result.failed = name
            break
    result.calls = open(calls, encoding="utf-8").read().splitlines()
    summary = os.path.join(work, "summary")
    result.summary = open(summary, encoding="utf-8").read() if os.path.exists(summary) else ""
    shutil.rmtree(work)
    return result


def make_mod(root, version="1.2.0.0", notes=True, discord=True, **kw):
    mod = os.path.join(root, "FS25_Test")
    os.makedirs(mod, exist_ok=True)
    base_mod(mod, version=version, **kw)
    if notes:
        write(mod, "PATCH_NOTES.md", f"# Patch notes\n\n## {version}\n\n- the fix\n")
    if discord:
        write(mod, ".github/workflows/discord-release.yml", "name: x\n")
    ci = os.path.join(mod, ".dtm-ci", "ci")
    os.makedirs(ci)
    for f in ("fs25_mod.py", "spec_coverage.py", "american_english.py"):
        shutil.copy(os.path.join(CI, f), ci)
    return mod


DEFAULT_PUSH = {"ref": "refs/heads/main", "ref_name": "main"}


def job_ok(run, what):
    if not check(run.failed is None, f"{what} (failed: {run.failed})"):
        print(run.log[-3000:])


def gh_calls(run, prefix):
    return [c for c in run.calls if c.startswith(prefix)]


# ---------------------------------------------------------------- the tests
def test_inputs_and_setup():
    wf = load(WORKFLOW)
    inputs = wf["on"]["workflow_call"]["inputs"]
    want = {"zip-name": "", "max-files": 128, "test-command": "", "spec-check": "", "spec-dir": "docs/specs",
            "spec-tests": "tests", "build-command": "", "zips": "", "version-suffix": "", "notes-command": "",
            "install-note": "", "modhub": True, "auto-release": True, "prerelease": True, "test-tag": ""}
    got = {k: v.get("default") for k, v in inputs.items()}
    check(got == want and list(wf["on"]) == ["workflow_call"],
          f"WF-001 called with workflow_call; the inputs and their defaults ({got})")
    check(all(not v.get("required") for v in inputs.values()), "WF-001 every input is optional")
    job = wf["jobs"]["build"]
    check(job["runs-on"] == "ubuntu-latest" and job["timeout-minutes"] == 20
          and job["permissions"] == {"contents": "write", "actions": "write"},
          "WF-002 ubuntu-latest, 20 minutes, write access to contents and actions")
    steps = job["steps"]
    depth = steps[0]["with"]["fetch-depth"]
    base = {"inputs": {"test-tag": ""}, "github": {"ref_type": "branch", "ref": "refs/heads/feature",
                                                   "event": {"repository": {"default_branch": "main"}}}}

    def depth_for(**change):
        ctx = {"inputs": dict(base["inputs"]), "github": dict(base["github"])}
        for k, v in change.items():
            (ctx["inputs"] if k == "test_tag" else ctx["github"])[k.replace("test_tag", "test-tag")] = v
        return render(depth, ctx)
    check(steps[0]["uses"].startswith("actions/checkout@") and depth_for() == "1"
          and depth_for(ref_type="tag") == "0" and depth_for(test_tag="v1.0.0.0") == "0"
          and depth_for(ref="refs/heads/main") == "0",
          "WF-003 full history for a tag, a test-tag or the default branch; else the last commit only")
    ci = steps[1]
    check(ci["uses"].startswith("actions/checkout@") and ci["with"] == {
        "repository": "DTM-Mods/.github", "ref": "main", "path": ".dtm-ci", "sparse-checkout": "ci"}
        and job["env"]["CI_PY"] == ".dtm-ci/ci/fs25_mod.py",
        "WF-004 the CI scripts: ci/ of DTM-Mods/.github at main, into .dtm-ci")
    check(steps[2]["uses"].startswith("actions/setup-python@") and steps[2]["with"]["python-version"] == "3.12",
          "WF-004 Python 3.12")
    runs = [s for s in steps if "run" in s]
    check("pip install" in runs[0]["run"] and "lupa" in runs[0]["run"] and "pillow" in runs[0]["run"]
          and runs[1]["run"].strip() == 'python3 "$CI_PY" lua',
          "WF-004 lupa and Pillow are installed, then the Lua check runs before any other check")
    up = [s for s in steps if str(s.get("uses", "")).startswith("actions/upload-artifact@")][0]
    ctx = {"env": {"MOD_NAME": "FS25_X"}, "steps": {"mod": {"outputs": {"build_version": "1.2.0.0"}}},
           "github": {"sha": SHA}}
    check(render(up["with"]["name"], ctx) == f"FS25_X-1.2.0.0-{SHA}" and up["with"]["path"] == "dist/*.zip*"
          and up["with"]["retention-days"] == 14 and up.get("continue-on-error") is True,
          "WF-025 the zips and .sha256 files stay on the run's page for 14 days; a failed upload doesn't fail the run")
    names = {"MOD_NAME": job["env"]["MOD_NAME"], "ZIPS": job["env"]["ZIPS"], "NO": job["env"]["NO_MODHUB"]}

    def names_for(**inp):
        ctx = {"inputs": dict({"zip-name": "", "zips": "", "modhub": True}, **inp),
               "github": {"event": {"repository": {"name": "FS25_Repo"}}}}
        return tuple(render(v, ctx) for v in names.values())
    check(names_for() == ("FS25_Repo", "FS25_Repo", "") and names_for(**{"zip-name": "FS25_Z"}) == ("FS25_Z", "FS25_Z", "")
          and names_for(**{"zip-name": "FS25_Z", "zips": "FS25_A FS25_B"}) == ("FS25_Z", "FS25_A FS25_B", "")
          and names_for(modhub=False)[2] == "--no-modhub",
          "WF-005 MOD_NAME, ZIPS and --no-modhub from the inputs")


def test_branch_push():
    with TempDir() as root:
        mod = make_mod(root, notes=False, discord=True)
        r = run_job(mod)
        job_ok(r, "the job passes on a branch push")
        check(r.env.get("TAG") == "" and r.env.get("PUBLISH") == "false" and not r.ran("Release page")
              and not gh_calls(r, "gh"), "WF-013 a push to another branch releases nothing")
        check(not gh_calls(r, "git ls-remote"), "WF-013 ... and doesn't even look for the tag")
        check(os.path.isfile(os.path.join(mod, "dist", "FS25_Test.zip")), "WF-020 the zip is built into dist/")
        check("::warning title=No release notes for 1.2.0.0::Add a '## 1.2.0.0' section to PATCH_NOTES.md" in r.log,
              "WF-030 empty notes give a warning on every run")
        check(r.outputs == {"version": "1.2.0.0", "build_version": "1.2.0.0", "title": "Test Mod"},
              f"WF-015 the outputs: version, build_version, title ({r.outputs})")
        line = open(os.path.join(mod, "dist", "FS25_Test.zip.sha256"), encoding="utf-8").read()
        check(re.fullmatch(r"[0-9a-f]{64} [ *]FS25_Test\.zip\n", line) is not None
              and open(os.path.join(mod, "release-files.txt")).read() == "dist/FS25_Test.zip\ndist/FS25_Test.zip.sha256\n",
              f"WF-022 dist/<zip>.sha256 in sha256sum's format, and release-files.txt lists the zip and its .sha256 ({line!r})")

        r = run_job(mod, github={"event_name": "pull_request", "ref": "refs/pull/1/merge"})
        check(r.failed is None and r.env.get("TAG") == "" and not gh_calls(r, "gh"),
              "WF-013 a pull request releases nothing")


def test_auto_release():
    with TempDir() as root:
        mod = make_mod(root)
        r = run_job(mod, github=DEFAULT_PUSH)
        job_ok(r, "the job passes on an automatic release")
        check(r.env.get("TAG") == "v1.2.0.0" and r.env.get("PUBLISH") == "true" and r.env.get("AUTO_TAG") == "true",
              f"WF-011 a new version on the default branch releases itself as v<version> ({r.env})")
        check(gh_calls(r, "git ls-remote") == ["git ls-remote --exit-code --tags origin refs/tags/v1.2.0.0"],
              "WF-011 it asks origin whether the tag v<version> exists")
        check("::notice title=New version 1.2.0.0::modDesc.xml has a new version: releasing it as v1.2.0.0." in r.log,
              "WF-011 a notice says so")
        build_log = r.log.split("--- Check and build")[1].split("\n--- ")[0]
        check("0 error(s)" in build_log, "WF-020 the build step ran fs25_mod.py build")
        create = gh_calls(r, "gh [release] [create]")
        check(len(create) == 1 and f"[--target] [{SHA}]" in create[0] and "--verify-tag" not in create[0]
              and "[dist/FS25_Test.zip] [dist/FS25_Test.zip.sha256]" in create[0]
              and "[--title] [Test Mod 1.2.0.0]" in create[0] and "[--notes-file] [release.md]" in create[0]
              and "[--prerelease]" in create[0] and "--generate-notes" not in create[0],
              f"WF-032 an automatic release tags the built commit: a pre-release titled '<title> <version>' with the "
              f"zip and .sha256 ({create})")
        check("::notice title=Test build v1.2.0.0::Published as a pre-release." in r.log,
              "WF-032 a notice says how to put the pre-release live")
        check(gh_calls(r, "gh [workflow]") == ["gh [workflow] [run] [discord-release.yml] [-f] [tag=v1.2.0.0]"],
              "WF-034 after publishing, discord-release.yml is started with the tag")
        page = open(os.path.join(mod, "release.md"), encoding="utf-8").read()
        check(page.startswith('<p align="center"><img src="https://raw.githubusercontent.com/DTM-Mods/.github/main/'
                              'assets/whats-new.jpg"') and "\n- the fix\n" in page
              and "**Install:** put `FS25_Test.zip` into `Documents/My Games/FarmingSimulator2025/mods` without "
                  "unzipping or renaming it. In multiplayer everyone needs this same version." in page,
              f"WF-031 the release page: banner, notes, the standard install line ({page!r})")
        check("Test release" not in r.log, "WF-031 a published release gets no 'Test release' notice")
        check("Release notes for 1.2.0.0:\n- the fix" in r.log and "No release notes" not in r.log,
              "WF-030 the notes come from fs25_mod.py notes")

        r = run_job(mod, github=DEFAULT_PUSH, release_exists=True)
        check(r.failed is None and not gh_calls(r, "gh [release] [create]") and not gh_calls(r, "gh [release] [upload]")
              and "was released in the meantime (another push); leaving it as it is." in r.log
              and r.env.get("SKIP_POST") == "true" and not gh_calls(r, "gh [workflow]"),
              "WF-033 an automatic release that exists already is left as it is, and nothing is posted")

        r = run_job(mod, github=DEFAULT_PUSH, tags=("v1.2.0.0",))
        check(r.failed is None and r.env.get("TAG") == "" and r.env.get("PUBLISH") == "false"
              and "v1.2.0.0 is released already; raise <version> in modDesc.xml for a new release." in r.log
              and not gh_calls(r, "gh"), "WF-012 when v<version> exists, nothing is released")

        os.remove(os.path.join(mod, ".github", "workflows", "discord-release.yml"))
        r = run_job(mod, github=DEFAULT_PUSH, inputs={"prerelease": False})
        create = gh_calls(r, "gh [release] [create]")
        check(len(create) == 1 and "--prerelease" not in create[0] and "Published as a pre-release" not in r.log,
              "WF-032 prerelease: false publishes a full release")
        check(not gh_calls(r, "gh [workflow]"), "WF-034 no discord-release.yml in the repository: no post")

        for inputs, why in (({"auto-release": False}, "auto-release: false"),
                            ({"version-suffix": r"-od\.[0-9]+"}, "a version-suffix")):
            r = run_job(mod, github=DEFAULT_PUSH, inputs=inputs)
            check(r.failed is None and r.env.get("TAG") == "" and not gh_calls(r, "gh"),
                  f"WF-013 {why} never releases by itself")
        check(r.outputs.get("build_version") == "1.2.0.0-dev.0123456",
              f"WF-015 with a version-suffix and no tag, build_version is <version>-dev.<commit> ({r.outputs})")
        r = run_job(mod, github=dict(DEFAULT_PUSH, event_name="workflow_dispatch"))
        check(r.env.get("TAG") == "" and not gh_calls(r, "gh"), "WF-013 only a push releases by itself")


def test_tags():
    with TempDir() as root:
        mod = make_mod(root, notes=False)
        tag = {"ref_type": "tag", "ref_name": "v1.2.0.0", "ref": "refs/tags/v1.2.0.0"}
        r = run_job(mod, github=tag, inputs={"prerelease": False})
        create = gh_calls(r, "gh [release] [create]")
        check(r.failed is None and r.env.get("TAG") == "v1.2.0.0" and r.env.get("PUBLISH") == "true"
              and r.env.get("AUTO_TAG") == "false", f"WF-010 a pushed tag is released and published ({r.env})")
        check(len(create) == 1 and "[--verify-tag]" in create[0] and "--target" not in create[0],
              "WF-032 a tag pushed by hand must exist (--verify-tag)")
        check("[--generate-notes]" in create[0], "WF-032 empty notes: GitHub's generated notes are added")
        r = run_job(mod, github=tag, release_exists=True)
        check(gh_calls(r, "gh [release] [upload]") == ["gh [release] [upload] [v1.2.0.0] [dist/FS25_Test.zip] "
                                                         "[dist/FS25_Test.zip.sha256] [--clobber]"]
              and not gh_calls(r, "gh [release] [create]") and gh_calls(r, "gh [workflow]"),
              "WF-033 a hand-pushed tag whose release exists (a re-run): its files are replaced, and it is posted")

        bad = {"ref_type": "tag", "ref_name": "v1.2.0.1", "ref": "refs/tags/v1.2.0.1"}
        r = run_job(mod, github=bad)
        check(r.failed == "Read the version" and not os.path.exists(os.path.join(mod, "dist", "FS25_Test.zip.sha256"))
              and "::error::Tag v1.2.0.1 doesn't match the version in modDesc.xml (1.2.0.0)." in r.log,
              "WF-014 a tag that isn't v<version> fails the run before anything is built")
        shutil.rmtree(os.path.join(mod, "dist"), ignore_errors=True)
        for t in ("v1x2x0x0", "v1.2.0.0.1", "1.2.0.0"):
            r = run_job(mod, github={"ref_type": "tag", "ref_name": t, "ref": "refs/tags/" + t})
            check(r.failed == "Read the version", f"WF-014 tag {t} doesn't match 1.2.0.0 (dots literal, nothing more)")

        suffix = {"version-suffix": r"-od\.[0-9]+"}
        r = run_job(mod, github={"ref_type": "tag", "ref_name": "v1.2.0.0-od.57", "ref": "refs/tags/v1.2.0.0-od.57"},
                    inputs=suffix)
        check(r.failed is None and r.outputs.get("version") == "1.2.0.0-od.57"
              and r.outputs.get("build_version") == "1.2.0.0-od.57",
              f"WF-014 WF-015 a tag with the version-suffix's build number; version is the tag without v ({r.outputs})")
        check("tag v1.2.0.0-od.57 doesn't match" not in r.log, "WF-020 with a version-suffix, no --tag goes to the build")
        r = run_job(mod, github={"ref_type": "tag", "ref_name": "v1.2.0.0-od.x", "ref": "refs/tags/v1.2.0.0-od.x"},
                    inputs=suffix)
        check(r.failed == "Read the version", "WF-014 a tag the version-suffix doesn't match fails")

        r = run_job(mod, inputs={"test-tag": "v1.2.0.0"})
        check(r.failed is None and r.env.get("TAG") == "v1.2.0.0" and r.env.get("PUBLISH") == "false"
              and not gh_calls(r, "gh"), "WF-010 a test-tag is checked and built as that release, nothing published")
        check(r.ran("Release page") and "::notice::Test release for v1.2.0.0: built and checked, nothing published." in r.log
              and os.path.isfile(os.path.join(mod, "release.md")),
              "WF-031 the release page is written for a test-tag, with a notice that nothing was published")
        r = run_job(mod, inputs={"test-tag": "v9.9.9.9"})
        check(r.failed == "Read the version", "WF-014 a test-tag is checked against the version too")


def test_build_options():
    with TempDir() as root:
        mod = make_mod(root, desc_version="115")
        r = run_job(mod)
        check(r.failed and r.failed.startswith("Check and build"), "WF-005 a ModHub error fails the build by default")
        r = run_job(mod, inputs={"modhub": False})
        check(r.failed is None, "WF-005 WF-020 modhub: false passes --no-modhub to the build")
        r = run_job(mod, inputs={"modhub": False, "zip-name": "FS25_Other"})
        check(r.failed is None and os.path.isfile(os.path.join(mod, "dist", "FS25_Other.zip"))
              and "dist/FS25_Other.zip" in open(os.path.join(mod, "release-files.txt")).read(),
              "WF-005 WF-020 zip-name names the zip")
        for i in range(3):
            write(mod, f"xml/x{i}.xml", "<a/>")
        r = run_job(mod, inputs={"modhub": False, "max-files": 4})
        check(r.failed and r.failed.startswith("Check and build") and "allows at most 4" in r.log,
              "WF-020 max-files goes to the build")

    with TempDir() as root:   # the tag goes to the build: a modDesc changed between the version step and the build
        mod = make_mod(root)
        wf = load(WORKFLOW)
        steps = wf["jobs"]["build"]["steps"]
        i = [s.get("name", "") for s in steps].index("Read the version")
        steps.insert(i + 1, {"name": "Change the version", "run": "sed -i 's/1.2.0.0</1.2.0.9</' modDesc.xml"})
        r = run_job(mod, github=DEFAULT_PUSH, wf=wf)
        check(r.failed and r.failed.startswith("Check and build") and "tag v1.2.0.0 doesn't match" in r.log,
              "WF-020 with a release tag (and no version-suffix) the build gets --tag")

    with TempDir() as root:
        mod = make_mod(root)
        cmd = 'echo "$BUILD_VERSION" > built.out && cp modDesc.xml dist/FS25_A.zip && cp modDesc.xml dist/FS25_B.zip'
        r = run_job(mod, inputs={"build-command": cmd, "zips": "FS25_A FS25_B"})
        check(r.failed is None and open(os.path.join(mod, "built.out")).read() == "1.2.0.0\n",
              f"WF-021 build-command runs with BUILD_VERSION ({r.failed})")
        check(not os.path.exists(os.path.join(mod, "dist", "FS25_Test.zip")) and r.ran("Check the mod")
              and "0 error(s)" in r.log.split("--- Check the mod")[1], "WF-021 the mod is checked, not zipped")
        check(open(os.path.join(mod, "release-files.txt")).read() == "dist/FS25_A.zip\ndist/FS25_A.zip.sha256\n"
                                                                     "dist/FS25_B.zip\ndist/FS25_B.zip.sha256\n"
              and os.path.isfile(os.path.join(mod, "dist", "FS25_B.zip.sha256")),
              "WF-022 every zip in ZIPS gets its .sha256 and is in release-files.txt")
        r = run_job(mod, inputs={"build-command": "cp modDesc.xml dist/FS25_A.zip", "zips": "FS25_A FS25_C"})
        check(r.failed == "Build FS25_A FS25_C" and "::error::The build didn't write dist/FS25_C.zip" in r.log,
              "WF-021 a zip the build didn't write fails the run")
        write(mod, "modDesc.xml", moddesc(version="1.2.0.0", desc_version="115", en="Description: x\nChangelog 1.2.0.0:"
                                                                                    "\n- y", de="Beschreibung: x"))
        r = run_job(mod, inputs={"build-command": "touch dist/FS25_Test.zip"})
        check(r.failed == "Check the mod", "WF-021 a failing check stops a build-command build")
        r = run_job(mod, inputs={"build-command": "touch dist/FS25_Test.zip", "modhub": False})
        check(r.failed is None, "WF-021 ... with --no-modhub when modhub is false")
        r = run_job(mod, inputs={"build-command": "touch dist/FS25_Test.zip", "modhub": False, "max-files": 2})
        check(r.failed == "Check the mod" and "allows at most 2" in r.log, "WF-021 ... and with max-files")


def test_tests_and_spec_check():
    with TempDir() as root:
        mod = make_mod(root)
        r = run_job(mod, inputs={"test-command": "echo tested > tested.out"})
        check(r.failed is None and os.path.isfile(os.path.join(mod, "tested.out"))
              and r.steps.index(("Extra tests", True, 0)) > [n for n, _, _ in r.steps].index("SHA-256 of the zips"),
              "WF-023 test-command runs after the build")
        r = run_job(mod, inputs={"test-command": "exit 3"})
        check(r.failed == "Extra tests", "WF-023 a failing test-command fails the run")
        r = run_job(mod)
        check(not r.ran("Extra tests") and not r.ran("Spec coverage"), "WF-023 WF-024 both are off by default")

        write(mod, "docs/specs/README.md", "# Specs\n\n- [a.md](a.md)\n")
        write(mod, "docs/specs/a.md", "# Area (AREA)\n\n- **AREA-001** Something.\n")
        r = run_job(mod, inputs={"spec-check": "report"})
        check(r.failed is None and "::warning file=docs/specs/a.md,line=3,title=Untested requirement::AREA-001" in r.log
              and "## Spec coverage" in r.summary, "WF-024 report: untested requirements are warnings, the table goes to "
                                                   "the step summary, the run passes")
        r = run_job(mod, inputs={"spec-check": "strict"})
        check(r.failed == "Spec coverage" and "::error file=docs/specs/a.md,line=3" in r.log,
              "WF-024 strict: --strict fails the run")
        write(mod, "checks/AREA.md", "AREA-001 checked")
        r = run_job(mod, inputs={"spec-check": "strict", "spec-tests": "checks"})
        check(r.failed is None and "OK: every requirement is covered" in r.log, "WF-024 spec-tests names the tests folder")
        r = run_job(mod, inputs={"spec-check": "report", "spec-dir": "no/specs"})
        check(r.failed is None and "::warning title=Spec coverage::The spec check couldn't run (exit 2)" in r.log,
              "WF-024 report never fails the run: a checker that can't run is a warning")
        r = run_job(mod, inputs={"spec-check": "Strict"})
        check(r.failed == "Spec coverage" and "::error::spec-check must be 'report' or 'strict', not 'Strict'" in r.log,
              "WF-024 any other value is an error")
        wf = load(WORKFLOW)
        step = [s for s in wf["jobs"]["build"]["steps"] if s.get("name") == "Spec coverage"][0]
        check('--summary "$GITHUB_STEP_SUMMARY" --github' in step["run"] and step["if"] == "inputs.spec-check != ''",
              "WF-024 the check writes its table to the step summary, with annotations")
        names = [s.get("name", "") for s in wf["jobs"]["build"]["steps"]]
        check(names.index("Spec coverage") == names.index("Extra tests") + 1, "WF-024 the spec check runs after the tests")


def test_notes_and_page():
    with TempDir() as root:
        mod = make_mod(root, notes=False)
        cmd = 'echo "notes for $VERSION"; touch notes-ran.out'
        r = run_job(mod, inputs={"notes-command": cmd})
        check(r.failed is None and not os.path.exists(os.path.join(mod, "notes-ran.out"))
              and "Release notes come from: " in r.log and "No release notes" not in r.log,
              "WF-030 notes-command runs only for a release; without one there's no warning")
        r = run_job(mod, inputs={"notes-command": cmd, "test-tag": "v1.2.0.0"})
        page = open(os.path.join(mod, "release.md"), encoding="utf-8").read()
        check(os.path.exists(os.path.join(mod, "notes-ran.out")) and "\nnotes for 1.2.0.0\n" in page,
              "WF-030 with a release tag, notes-command writes the notes, with VERSION set")
        r = run_job(mod, inputs={"notes-command": "true", "test-tag": "v1.2.0.0"})
        check("::warning title=No release notes for 1.2.0.0::" in r.log, "WF-030 empty notes from notes-command: warning")

        r = run_job(mod, inputs={"test-tag": "v1.2.0.0", "install-note": "Take **FS25_A.zip**."})
        page = open(os.path.join(mod, "release.md"), encoding="utf-8").read()
        check(page.rstrip().endswith("Take **FS25_A.zip**.") and "**Install:**" not in page,
              "WF-031 install-note replaces the install line")
        r = run_job(mod, inputs={"test-tag": "v1.2.0.0", "install-note": "none"})
        page = open(os.path.join(mod, "release.md"), encoding="utf-8").read()
        check("**Install:**" not in page and "none" not in page, "WF-031 install-note: none leaves it out")


def test_template():
    t = load(TEMPLATE)
    on = t["on"]
    check(on["push"] == {"branches": ["**"], "tags": ["v*"]} and "pull_request" in on
          and on["workflow_dispatch"]["inputs"]["test-tag"]["default"] == ""
          and t["permissions"] == {"contents": "write", "actions": "write"},
          "WF-040 the template runs on every branch, v* tags, pull requests and by hand with test-tag")
    job = t["jobs"]["mod"]
    check(job["uses"] == "DTM-Mods/.github/.github/workflows/fs25-mod.yml@main"
          and job["with"] == {"test-tag": "${{ inputs.test-tag || '' }}"},
          "WF-040 it calls fs25-mod.yml@main with the test-tag")


def test_check_yml():
    c = load(CHECK)
    on = c["on"]
    check(on["push"] == {"branches": ["**"]} and "pull_request" in on and on["schedule"] == [{"cron": "0 12 * * 3"}]
          and "workflow_dispatch" in on, "REPO-020 Check runs on every push, pull requests, Wednesdays 12:00 UTC, by hand")
    check(c["permissions"] == {"contents": "read"} and c["concurrency"]["cancel-in-progress"] is True
          and "github.ref" in c["concurrency"]["group"], "REPO-020 read-only; a newer run on the branch cancels the older")
    repo = c["jobs"]["repo"]
    runs = [s.get("run", "") for s in repo["steps"]]
    setup = [s for s in repo["steps"] if str(s.get("uses", "")).startswith("actions/setup-python@")]
    install = [r for r in runs if "pip install" in r]
    check(repo["name"] == "Scripts, lists and icons" and setup and setup[0]["with"]["python-version"] == "3.12"
          and install and all(p in install[0] for p in ("pyyaml", "lupa", "pillow")),
          "REPO-021 Python 3.12 with PyYAML, lupa and Pillow")
    want = ["python3 ci/check_repo.py --online --github", "python3 ci/discord_emojis.py", "python3 ci/tests/run_all.py"]
    check(all(w in runs for w in want), f"REPO-021 it runs check_repo --online --github, the emoji table and the tests")
    spec = [r for r in runs if "spec_coverage.py" in r]
    check(spec and "python3 ci/spec_coverage.py --strict --github --tests ci/tests" in spec[0]
          and '--summary "$GITHUB_STEP_SUMMARY"' in spec[0], "REPO-021 the spec check runs strictly with its table")
    mods = c["jobs"]["mods"]
    matrix = mods["strategy"]["matrix"]["include"]
    check([m["mod"] for m in matrix] == ["FS25_F1Toggle", "FS25_PRX9000", "FS25_PX150XL", "FS25_BetterContracts"]
          and [m.get("flags", "") for m in matrix] == ["", "", "", "--no-modhub"]
          and mods["strategy"]["fail-fast"] is False, "REPO-022 four real mods, the fork with --no-modhub, no fail-fast")
    mruns = "\n".join(s.get("run", "") for s in mods["steps"])
    get = [s for s in mods["steps"] if s.get("with", {}).get("repository") == "DTM-Mods/${{ matrix.mod }}"]
    check(get and get[0]["with"]["path"] == "mod" and "python3 ci/fs25_mod.py lua --root mod" in mruns
          and "ci/fs25_mod.py version --root mod" in mruns
          and 'build --root mod --out dist --name "${{ matrix.mod }}" --max-files 128 ${{ matrix.flags }}' in mruns
          and 'test -s "dist/${{ matrix.mod }}.zip"' in mruns and 'ci/fs25_mod.py notes "$version" --root mod' in mruns,
          "REPO-022 each mod: Lua check, version, build with --max-files 128, a non-empty zip, the notes")
    passed = c["jobs"]["passed"]
    check(passed["name"] == "Check passed" and passed["if"] == "always()" and passed["needs"] == ["repo", "mods"],
          "REPO-023 'Check passed' always runs, after both jobs")
    script = passed["steps"][0]["run"]
    with TempDir() as tmp:
        results = {}
        for a in ("success", "failure", "cancelled", "skipped"):
            for b in ("success", "failure", "skipped"):
                path = os.path.join(tmp, "s.sh")
                with open(path, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(render(script, {"needs": {"repo": {"result": a}, "mods": {"result": b}}}))
                results[(a, b)] = subprocess.run([BASH, "--noprofile", "--norc", "-eo", "pipefail", path],
                                                 capture_output=True).returncode == 0
    check([k for k, v in results.items() if v] == [("success", "success")],
          f"REPO-023 it succeeds only when both jobs succeeded ({results})")


def main():
    if not BASH:
        check(False, "bash is needed for the workflow tests")
        return done("workflow")
    test_inputs_and_setup()
    test_template()
    test_check_yml()
    test_branch_push()
    test_auto_release()
    test_tags()
    test_build_options()
    test_tests_and_spec_check()
    test_notes_and_page()
    return done("workflow")


if __name__ == "__main__":
    sys.exit(main())
