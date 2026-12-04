#!/usr/bin/env python3
"""The weekly download stats post, .github/workflows/weekly-downloads.yml (docs/specs/downloads.md).

    python ci/tests/test_weekly_downloads.py

Runs the workflow's own Python (the heredoc in its step "Count downloads and post to Discord") in a temporary
folder, with urllib's urlopen replaced by a stand-in that answers the GitHub API from a table and records the
Discord post instead of sending it. Nothing goes to the network: an address the table doesn't know fails the run.
The `uses:` steps (the cache) and the shell around the Python are checked from the workflow's settings.
"""
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testlib import CI, REPO, TempDir, check, done, write  # noqa: E402
from testlib import run as run_cmd  # noqa: E402

import yaml  # noqa: E402

WORKFLOW = os.path.join(REPO, ".github", "workflows", "weekly-downloads.yml")
HOOK = "https://discord.invalid/api/webhooks/1/x"
API = "https://api.github.com/"


def load():
    with open(WORKFLOW, encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if True in data:   # YAML 1.1 reads the key `on` as true
        data["on"] = data.pop(True)
    return data


def step(wf, name):
    return [s for s in wf["jobs"]["stats"]["steps"] if s.get("name") == name][0]


def inline_python(wf):
    run = step(wf, "Count downloads and post to Discord")["run"]
    start = run.index("python3 - <<'EOF'\n") + len("python3 - <<'EOF'\n")
    return run[start:run.index("\nEOF", start)] + "\n"


# Runs the workflow's Python with a stand-in urlopen. argv: the Python file, the answers (JSON file).
WRAPPER = r'''
import io, json, sys, urllib.request
answers = json.load(open(sys.argv[2], encoding="utf-8"))
seen = []
class Answer(io.BytesIO):
    status = 200
def urlopen(req, timeout=None):
    url = req.full_url
    body = req.data.decode() if req.data else None
    seen.append({"url": url, "auth": req.get_header("Authorization"), "body": body,
                 "type": req.get_header("Content-type")})
    if body is not None:
        return Answer(b"{}")
    if url not in answers:
        raise OSError("not in the test's table: " + url)
    return Answer(json.dumps(answers[url]).encode())
urllib.request.urlopen = urlopen
code = 0
try:
    exec(compile(open(sys.argv[1], encoding="utf-8").read(), "weekly-downloads", "exec"), {"__name__": "__main__"})
except SystemExit as e:
    code = e.code if isinstance(e.code, int) else 1
    if not isinstance(e.code, int):
        print("EXIT " + str(e.code))
print("SEEN " + json.dumps(seen))
sys.exit(code)
'''


def rel(tag, downloads, pre=False, draft=False):
    return {"tag_name": tag, "prerelease": pre, "draft": draft,
            "assets": [{"download_count": d} for d in downloads]}


def pages(path, items):
    """The API's answers for a list: pages of 100 (an empty page when the last one is full)."""
    out, page = {}, 1
    sep = "&" if "?" in path else "?"
    while True:
        chunk = items[(page - 1) * 100:page * 100]
        out[f"{API}{path}{sep}per_page=100&page={page}"] = chunk
        if len(chunk) < 100:
            return out
        page += 1


def org(repos):
    return pages("orgs/DTM-Mods/repos?type=public", repos)


def repo(name, archived=False, private=False):
    return {"full_name": f"DTM-Mods/{name}", "name": name, "archived": archived, "private": private}


class Result:
    def __init__(self, code, out, seen, state):
        self.code, self.out, self.seen, self.state = code, out, seen, state
        posts = [s for s in seen if s["body"] is not None]
        self.post = json.loads(posts[0]["body"]) if posts else None
        self.post_call = posts[0] if posts else None
        self.text = self.post["embeds"][0]["description"] if self.post else ""


def run(work, answers, event="schedule", old=None, webhook=HOOK, emojis=True):
    """Runs the workflow's Python in work (a fresh folder per run); returns a Result."""
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    temp = os.path.join(work, "runner-temp")
    os.makedirs(temp)
    if emojis:
        shutil.copy(os.path.join(CI, "discord_emojis.py"), temp)
    if old is not None:
        write(work, ".download-stats/state.json", json.dumps(old))
    script = write(work, "weekly.py", inline_python(load()))
    wrapper = write(work, "wrapper.py", WRAPPER)
    table = write(work, "answers.json", json.dumps(answers))
    env = {"GH_TOKEN": "test-token", "WEBHOOK": webhook, "EVENT": event, "RUNNER_TEMP": temp}
    code, out, err = run_cmd([sys.executable, wrapper, script, table], cwd=work, extra_env=env)
    lines = out.splitlines()
    seen = [json.loads(l[5:]) for l in lines if l.startswith("SEEN ")]
    state_path = os.path.join(work, ".download-stats", "state.json")
    state = json.load(open(state_path, encoding="utf-8")) if os.path.exists(state_path) else None
    if not seen:
        print(out, err)
    return Result(code, out + err, seen[0] if seen else [], state)


def emoji(kind):
    sys.path.insert(0, CI)
    import discord_emojis
    return discord_emojis.get(kind)


def test_schedule():
    wf = load()
    on = wf["on"]
    check(on["schedule"] == [{"cron": "0 13 * * 1"}] and "workflow_dispatch" in on and set(on) == {"schedule",
                                                                                                    "workflow_dispatch"},
          "DL-001 every Monday at 13:00 UTC and by hand")
    check(wf["permissions"] == {"contents": "read", "actions": "write"} and wf["concurrency"]["group"],
          "DL-001 read access to contents, write to actions, one run at a time")
    keep = step(wf, "Keep the schedule alive")
    check(keep["if"].replace(" ", "") == "${{github.event_name=='schedule'}}"
          and keep["run"] == 'gh api -X PUT "repos/${{ github.repository }}/actions/workflows/weekly-downloads.yml/enable"',
          "DL-002 a scheduled run enables the workflow again; a run by hand doesn't")
    steps = wf["jobs"]["stats"]["steps"]
    check(steps[-1] is keep, "DL-002 ... as its last step")
    restore, save = steps[0], step(wf, "Save this week's totals")
    check(restore["uses"].startswith("actions/cache/restore@") and restore["with"]["path"] == ".download-stats"
          and restore["with"]["restore-keys"] == "download-stats-"
          and restore["with"]["key"] == "download-stats-${{ github.run_id }}",
          "DL-012 last week's totals come from the newest download-stats- cache")
    check(save["uses"].startswith("actions/cache/save@") and save["with"]["path"] == ".download-stats"
          and save["with"]["key"] == "download-stats-${{ github.run_id }}"
          and save["if"].replace(" ", "") == "${{hashFiles('.download-stats/state.json')!=''}}",
          "DL-031 the totals are saved under a new key per run, only when state.json exists")
    post = step(wf, "Count downloads and post to Discord")
    check(post["env"]["WEBHOOK"] == "${{ secrets.DISCORD_STAFF_WEBHOOK }}" and post["env"]["GH_TOKEN"] == "${{ github.token }}"
          and post["env"]["EVENT"] == "${{ github.event_name }}",
          "DL-023 DL-010 the webhook from the secret DISCORD_STAFF_WEBHOOK, the run's token")
    shell = post["run"].split("python3 - <<'EOF'")[0]
    check("https://raw.githubusercontent.com/DTM-Mods/.github/main/ci/discord_emojis.py" in shell
          and '-o "$RUNNER_TEMP/discord_emojis.py"' in shell
          and '|| echo "::warning::discord_emojis.py not downloaded, posting without emojis"' in shell,
          "DL-024 discord_emojis.py comes from main here; a failed download is a warning")


def test_counting():
    repos = [repo("FS25_Alpha"), repo("FS25_Beta_Tool"), repo(".github"), repo("FS25_Old", archived=True),
             repo("FS25_Secret", private=True), repo("FS25_Gamma"), repo("dtm-zeta")]
    answers = org(repos)
    answers.update(pages("repos/DTM-Mods/FS25_Alpha/releases",
                         [rel("v1.1.0.0", [5, 5], pre=True), rel("v1.0.0.0", [1000, 200]),
                          rel("v1.2.0.0", [999], draft=True)]))
    answers.update(pages("repos/DTM-Mods/FS25_Beta_Tool/releases",
                         [rel(f"v1.0.{i}.0", [1], pre=True) for i in range(150)]))
    answers.update(pages("repos/DTM-Mods/FS25_Gamma/releases", []))
    answers.update(pages("repos/DTM-Mods/dtm-zeta/releases", [rel("v2", [7])]))
    answers.update(pages("repos/chrisdfennell/FS25_CourseCorrect/releases", [rel("v1.0.0.0", [3])]))
    with TempDir() as tmp:
        work = os.path.join(tmp, "w")
        r = run(work, answers, old={"DTM-Mods/FS25_Alpha": 1100, "DTM-Mods/FS25_Beta_Tool": 150,
                                    "DTM-Mods/dtm-zeta": 9, "DTM-Mods/Gone": 50})
        check(r.code == 0 and r.post is not None, f"the run posts ({r.code})") or print(r.out[-3000:])
        gets = [s["url"] for s in r.seen if s["body"] is None]
        check(not [u for u in gets if "FS25_Old" in u or "FS25_Secret" in u or "/.github/" in u]
              and f"{API}repos/chrisdfennell/FS25_CourseCorrect/releases?per_page=100&page=1" in gets
              and len([u for u in gets if "/releases?" in u]) == 6,
              f"DL-010 the public, unarchived DTM-Mods repositories without .github, plus FS25_CourseCorrect ({gets})")
        check(f"{API}repos/DTM-Mods/FS25_Beta_Tool/releases?per_page=100&page=2" in gets
              and f"{API}repos/DTM-Mods/FS25_Beta_Tool/releases?per_page=100&page=3" not in gets
              and f"{API}orgs/DTM-Mods/repos?type=public&per_page=100&page=1" in gets,
              "DL-010 lists are read 100 at a time until a page has fewer")
        check(all(s["auth"] == "Bearer test-token" for s in r.seen if s["body"] is None),
              "DL-010 every API call carries the run's token")
        lines = r.text.split("\n\n", 1)[1].split("\n")
        check(lines[0] == "[Alpha](https://github.com/DTM-Mods/FS25_Alpha/releases) v1.0.0.0: 1,210 (**+110** this week)",
              f"DL-011 drafts don't count, pre-releases do; the version is the newest full release; DL-020 the line, "
              f"the total with thousands separators, the change ({lines[0]!r})")
        beta = [l for l in lines if "Beta Tool" in l]
        check(beta == ["[Beta Tool](https://github.com/DTM-Mods/FS25_Beta_Tool/releases) v1.0.0.0: 150 "
                       "(no new this week)"],
              f"DL-011 only pre-releases: the newest one's tag, every page counted; DL-020 a change of 0 ({beta})")
        check("[Gamma](https://github.com/DTM-Mods/FS25_Gamma/releases) no release: 0" in lines
              and "[CourseCorrect](https://github.com/chrisdfennell/FS25_CourseCorrect/releases) v1.0.0.0: 3" in lines,
              "DL-011 no release; DL-012 DL-020 a mod that wasn't there last week has no change")
        check("[dtm-zeta](https://github.com/DTM-Mods/dtm-zeta/releases) v2: 7 (no new this week)" in lines,
              "DL-020 a change below 0 says no new this week; a name without FS25_ stays")
        check(lines == [
            "[Alpha](https://github.com/DTM-Mods/FS25_Alpha/releases) v1.0.0.0: 1,210 (**+110** this week)",
            "[Beta Tool](https://github.com/DTM-Mods/FS25_Beta_Tool/releases) v1.0.0.0: 150 (no new this week)",
            "[CourseCorrect](https://github.com/chrisdfennell/FS25_CourseCorrect/releases) v1.0.0.0: 3",
            "[Gamma](https://github.com/DTM-Mods/FS25_Gamma/releases) no release: 0",
            "[dtm-zeta](https://github.com/DTM-Mods/dtm-zeta/releases) v2: 7 (no new this week)",
        ], f"DL-021 sorted by the change (none as 0, below 0 last), then the total ({lines})")
        head = r.text.split("\n\n", 1)[0]
        check(head == emoji("dtm") + " **1,370** downloads in total, **+111** this week.",
              f"DL-022 the total of all mods and their change since last week (a new mod counts in full); DL-024 the "
              f"dtm emoji ({head!r})")
        check(r.state == {"DTM-Mods/FS25_Alpha": 1210, "DTM-Mods/FS25_Beta_Tool": 150, "DTM-Mods/FS25_Gamma": 0,
                          "DTM-Mods/dtm-zeta": 7, "chrisdfennell/FS25_CourseCorrect": 3},
              f"DL-030 a scheduled run saves this week's totals ({r.state})")

        tie = org([repo("FS25_b"), repo("FS25_A"), repo("FS25_C")])
        for name, n in (("FS25_b", 10), ("FS25_A", 10), ("FS25_C", 11)):
            tie.update(pages(f"repos/DTM-Mods/{name}/releases", [rel("v1", [n])]))
        tie.update(pages("repos/chrisdfennell/FS25_CourseCorrect/releases", []))
        r = run(work, tie)
        names = [l.split("]")[0][1:] for l in r.text.split("\n\n", 1)[1].split("\n")]
        check(names == ["C", "A", "b", "CourseCorrect"], f"DL-021 the same change: by total, then by name in any case "
                                                          f"({names})")


def test_post():
    answers = org([repo("FS25_Alpha")])
    answers.update(pages("repos/DTM-Mods/FS25_Alpha/releases", [rel("v1.0.0.0", [12345])]))
    answers.update(pages("repos/chrisdfennell/FS25_CourseCorrect/releases", []))
    with TempDir() as tmp:
        work = os.path.join(tmp, "w")
        r = run(work, answers, event="workflow_dispatch", emojis=False)
        p = r.post
        check(r.post_call and r.post_call["url"] == HOOK + "?wait=true"
              and r.post_call["type"] == "application/json",
              "DL-023 the post goes to the webhook with ?wait=true, as JSON")
        check(p["username"] == "DTM GitHub" and p["allowed_mentions"] == {"parse": []} and len(p["embeds"]) == 1
              and set(p) == {"username", "allowed_mentions", "embeds"}, "DL-023 as DTM GitHub, without mentions, one embed")
        e = p["embeds"][0]
        check(e["title"] == "Weekly downloads" and e["color"] == 0xD9A441
              and e["thumbnail"] == {"url": "https://raw.githubusercontent.com/DTM-Mods/.github/main/assets/dtm-emblem.png"}
              and e["footer"] == {"text": "GitHub release downloads only (not ModHub or other sites)"},
              f"DL-023 the embed: title, color, the DTM emblem, the footer ({e})")
        check(r.text == "**12,345** downloads in total. Weekly changes start next week.\n\n"
                        "[Alpha](https://github.com/DTM-Mods/FS25_Alpha/releases) v1.0.0.0: 12,345\n"
                        "[CourseCorrect](https://github.com/chrisdfennell/FS25_CourseCorrect/releases) no release: 0",
              f"DL-022 without last week's totals: weekly changes start next week; DL-024 without discord_emojis.py, "
              f"no emoji ({r.text!r})")
        check(r.out.index('"username": "DTM GitHub"') < r.out.index("Posted to Discord, HTTP 200"),
              "DL-025 the run prints the post before sending it")
        check(r.state == {"DTM-Mods/FS25_Alpha": 12345, "chrisdfennell/FS25_CourseCorrect": 0},
              "DL-030 a run by hand without last week's totals saves them")

        r = run(work, answers, event="workflow_dispatch", old={"DTM-Mods/FS25_Alpha": 345})
        check(r.post is not None and "**+12,000** this week." in r.text and r.state == {"DTM-Mods/FS25_Alpha": 345},
              f"DL-030 a run by hand with last week's totals is a preview: it posts but leaves them ({r.state})")

        r = run(work, answers, event="workflow_dispatch", old={"DTM-Mods/FS25_Alpha": 12350}, emojis=False)
        head = r.text.split("\n\n", 1)[0]
        check(head == "**12,345** downloads in total, **-5** this week.",
              f"DL-026 a change of all mods below 0 shows with a minus, not +- ({head!r})")
        r = run(work, answers, event="workflow_dispatch", old={"DTM-Mods/FS25_Alpha": 12345})
        check("**+0** this week." in r.text, f"DL-026 a change of 0 is +0 ({r.text[:80]!r})")

        r = run(work, answers, event="workflow_dispatch", old={}, emojis=False)
        check(r.text.startswith("**12,345** downloads in total. Weekly changes start next week.\n\n")
              and "this week" not in r.text.split("\n\n", 1)[1],
              f"DL-032 empty saved totals count as none: no changes ({r.text[:120]!r})")
        check(r.state == {"DTM-Mods/FS25_Alpha": 12345, "chrisdfennell/FS25_CourseCorrect": 0},
              f"DL-032 a run by hand replaces empty saved totals ({r.state})")

        r = run(work, answers, webhook="")
        check(r.code != 0 and "The DISCORD_STAFF_WEBHOOK secret is not set" in r.out and r.post is None
              and r.state is None and '"title": "Weekly downloads"' in r.out,
              "DL-025 without the secret: the post is printed, nothing is sent or saved, the run fails")

        many = org([repo(f"FS25_Mod_{i:03}") for i in range(80)])
        for i in range(80):
            many.update(pages(f"repos/DTM-Mods/FS25_Mod_{i:03}/releases", [rel("v1.0.0.0", [i])]))
        many.update(pages("repos/chrisdfennell/FS25_CourseCorrect/releases", []))
        r = run(work, many)
        check(len(r.text) == 4000, f"DL-022 the text is cut at 4,000 characters ({len(r.text)})")


def main():
    test_schedule()
    test_counting()
    test_post()
    return done("weekly-downloads.yml")


if __name__ == "__main__":
    sys.exit(main())
