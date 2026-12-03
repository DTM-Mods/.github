#!/usr/bin/env python3
"""ci/push_checked.ps1, the only way to push to main here (docs/specs/push.md).

    python ci/tests/test_push_checked.py

Runs the real script in PowerShell (pwsh) with `git`, `gh` and `Start-Sleep` replaced by functions that record
each call and answer as the case wants (a function comes before a program of the same name in PowerShell). So
nothing is fetched or pushed, no GitHub run is read, and the waits take no time.
"""
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testlib import CI, REPO, TempDir, check, done, run, write  # noqa: E402

SCRIPT = os.path.join(CI, "push_checked.ps1")
HEAD = "abcdef1234567890abcdef1234567890abcdef12"
OTHER = "0000000999999999999999999999999999999999"

HARNESS = r'''
$ErrorActionPreference = 'Stop'
$sc = Get-Content -Raw $env:SCENARIO | ConvertFrom-Json
$global:calls = [System.Collections.Generic.List[string]]::new()
$global:lists = 0
$global:sleeps = [System.Collections.Generic.List[int]]::new()
function global:git {
    $a = ($args | ForEach-Object { if ($_ -is [array]) { $_ -join ',' } else { $_ } }) -join ' '
    $global:calls.Add("git $a @ $((Get-Location).Path)")
    $global:LASTEXITCODE = 0
    switch ($a) {
        'rev-parse HEAD' { return $sc.head }
        'rev-parse origin/main' { return $sc.origin }
        'fetch origin main --quiet' { return }
        'merge-base --is-ancestor origin/main HEAD' { $global:LASTEXITCODE = $sc.ancestor; return }
        'push origin HEAD:refs/heads/next --force' { $global:LASTEXITCODE = $sc.pushNext; return }
        'push origin HEAD:main' { $global:LASTEXITCODE = $sc.pushMain; return }
        'push origin --delete next --quiet' { return }
    }
    throw "unexpected: git $a"
}
function global:gh {
    # a program gets a, b, c as one argument 'a,b,c'; a function gets an array
    $a = ($args | ForEach-Object { if ($_ -is [array]) { $_ -join ',' } else { $_ } }) -join ' '
    $global:calls.Add("gh $a")
    $global:LASTEXITCODE = 0
    if ($a -like 'run list *') {
        $global:lists++
        if ($sc.found -gt 0 -and $global:lists -ge $sc.found) { return $sc.runs }
        return $sc.early
    }
    if ($a -like 'run watch *') { $global:LASTEXITCODE = $sc.watch; return }
    throw "unexpected: gh $a"
}
function global:Start-Sleep { param([int]$Seconds) $global:sleeps.Add($Seconds) }
Set-Location $env:START
& $env:TARGET
"RESULT " + (@{ calls = @($global:calls); sleeps = @($global:sleeps); where = (Get-Location).Path } | ConvertTo-Json -Compress)
'''


def runs(*items):
    return json.dumps([{"databaseId": i, "status": "completed", "conclusion": "success", "headSha": sha,
                        "headBranch": branch} for i, sha, branch in items])


def push(start, **scenario):
    sc = {"head": HEAD, "origin": OTHER, "ancestor": 0, "pushNext": 0, "pushMain": 0, "watch": 0, "found": 1,
          "runs": runs((11, OTHER, "next"), (12, HEAD, "main"), (13, HEAD, "next")), "early": "[]"}
    sc.update(scenario)
    write(start, "scenario.json", json.dumps(sc))
    harness = write(start, "harness.ps1", HARNESS)
    code, out, err = run(["pwsh", "-NoProfile", "-NonInteractive", "-File", harness],
                         extra_env={"SCENARIO": os.path.join(start, "scenario.json"), "TARGET": SCRIPT, "START": start})
    lines = out.splitlines()
    result = [l for l in lines if l.startswith("RESULT ")]
    if not result:
        print(out, err)
        return code, out, {"calls": [], "sleeps": [], "where": None}
    return code, "\n".join(l for l in lines if not l.startswith("RESULT ")), json.loads(result[0][7:])


def calls(r, prefix):
    return [c.split(" @ ")[0] for c in r["calls"] if c.startswith(prefix)]


def main():
    if not shutil.which("pwsh"):
        check(False, "PowerShell (pwsh) is needed for the push_checked.ps1 tests")
        return done("push_checked.ps1")
    with TempDir() as start:
        start = os.path.realpath(start)
        repo = os.path.realpath(REPO)
        same = os.path.normcase

        code, out, r = push(start)
        check(r["where"] and same(r["where"]) == same(start), "PUSH-001 the shell is back in its folder afterwards")
        places = {same(c.split(" @ ")[1]) for c in r["calls"] if c.startswith("git ")}
        check(places == {same(repo)}, f"PUSH-001 git runs in the repository's root ({places})")
        check(calls(r, "git")[:2] == ["git rev-parse HEAD", "git fetch origin main --quiet"],
              "PUSH-002 it fetches origin/main first")
        check(calls(r, "git push") == ["git push origin HEAD:refs/heads/next --force", "git push origin HEAD:main",
                                       "git push origin --delete next --quiet"],
              f"PUSH-010 PUSH-013 next first (forced), main after a green Check, then next is deleted ({calls(r, 'git push')})")
        lists = calls(r, "gh run list")
        check(lists == ["gh run list -R DTM-Mods/.github --workflow check.yml --limit 20 --json "
                        "databaseId,status,conclusion,headSha,headBranch"],
              f"PUSH-011 it looks the run up in the unfiltered list ({lists})")
        check(calls(r, "gh run watch") == ["gh run watch 13 -R DTM-Mods/.github --exit-status --interval 10"],
              "PUSH-011 PUSH-012 it watches the run of exactly that commit on next")
        check("main is at abcdef1, checked." in out and "Waiting for Check on abcdef1..." in out,
              "PUSH-013 it says main is at the commit, checked")

        code, out, r = push(start, ancestor=1)
        check("origin/main has commits you don't have: git pull --rebase first." in out and not calls(r, "git push")
              and not calls(r, "gh"), "PUSH-002 origin/main ahead: it says pull --rebase and pushes nothing")
        check(r["where"] and same(r["where"]) == same(start), "PUSH-001 back in its folder also when it stops early")

        code, out, r = push(start, origin=HEAD)
        check("main is at abcdef1 already." in out and not calls(r, "git push"),
              "PUSH-003 main at HEAD already: it says so and pushes nothing")

        code, out, r = push(start, pushNext=1)
        check(calls(r, "git push") == ["git push origin HEAD:refs/heads/next --force"] and not calls(r, "gh"),
              "PUSH-010 a failed push to next stops there")

        code, out, r = push(start, found=0)
        check(len(calls(r, "gh run list")) == 60 and r["sleeps"] == [5] * 60,
              f"PUSH-011 up to 60 lookups, 5 seconds apart ({len(calls(r, 'gh run list'))}, {r['sleeps'][:3]})")
        check("Check didn't start within a few minutes: look at the Actions tab." in out
              and calls(r, "git push") == ["git push origin HEAD:refs/heads/next --force"] and not calls(r, "gh run watch"),
              "PUSH-011 no run: it says so and leaves main alone")

        code, out, r = push(start, found=3, early=runs((11, OTHER, "next"), (12, HEAD, "main")))
        check(len(calls(r, "gh run list")) == 3 and r["sleeps"] == [5, 5, 5]
              and calls(r, "gh run watch") == ["gh run watch 13 -R DTM-Mods/.github --exit-status --interval 10"],
              "PUSH-011 runs of other commits or branches don't count: it keeps looking until its own shows up")

        code, out, r = push(start, watch=1)
        check("Check failed: main is unchanged. See: gh run view 13 -R DTM-Mods/.github --log-failed" in out
              and calls(r, "git push") == ["git push origin HEAD:refs/heads/next --force"],
              "PUSH-012 a red Check: it says so with the log command and doesn't push main")

        code, out, r = push(start, pushMain=1)
        check(calls(r, "git push") == ["git push origin HEAD:refs/heads/next --force", "git push origin HEAD:main"]
              and "checked." not in out, "PUSH-013 a failed push to main stops without deleting next")
    return done("push_checked.ps1")


if __name__ == "__main__":
    sys.exit(main())
