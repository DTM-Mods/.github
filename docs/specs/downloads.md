# Weekly download stats (DL)
`.github/workflows/weekly-downloads.yml`: once a week it counts the GitHub release downloads of every DTM mod and
posts them to the staff channel of the DTM Discord, with the change since last week. It only counts the downloads
of release files on GitHub, never ModHub or other sites.

## When it runs
- **DL-001** It runs every Monday at 13:00 UTC and by hand, never two at once (one concurrency group), with read
  access to the contents and write access to actions.
- **DL-002** A scheduled run ends by enabling the workflow again (`gh api -X PUT` on its `enable` address), so GitHub
  doesn't switch a scheduled workflow off after 60 quiet days; a run by hand doesn't.

## What it counts
- **DL-010** The mods are the public repositories of `DTM-Mods` that aren't archived, except `.github`, plus
  `chrisdfennell/FS25_CourseCorrect`. Every GitHub API list is read 100 at a time, page after page, until a page
  has fewer than 100, with the run's token.
- **DL-011** A mod's total is the download count of every file of every release that isn't a draft; pre-releases
  count. Its version is the tag of the newest release that isn't a pre-release, else of the newest release, else
  `no release`.
- **DL-012** Last week's totals come from the Actions cache (`.download-stats/state.json`, restored from the newest
  `download-stats-` key). A mod's change this week is its total minus last week's; a mod that wasn't there last week,
  or a run without last week's totals, has no change.

## The post
- **DL-020** One line per mod: `[Name](https://github.com/<repo>/releases) <version>: <total>`, the name being the
  repository's without `FS25_` and with spaces for `_`, the total with thousands separators. A change above 0 adds
  ` (**+N** this week)`, 0 or less ` (no new this week)`, no change nothing.
- **DL-021** The lines are sorted by the change this week (none counts as 0), largest first, then by the total,
  largest first, then by the repository's name in any case.
- **DL-022** The text starts with `**<total of all mods>** downloads in total`, then `, **<change>** this week.`
  (the change of all mods: their totals minus last week's totals of the same mods, so a mod that is new this week
  counts with all its downloads), or without last week's totals
  `. Weekly changes start next week.`; then a blank line and the mod lines. It is cut at 4,000 characters.
- **DL-023** The post goes to the Discord webhook in the secret `DISCORD_STAFF_WEBHOOK` (with `?wait=true`), as
  `DTM GitHub`, without any mentions, as one embed: the title `Weekly downloads`, the text, the color `0xD9A441`,
  the DTM emblem as thumbnail and the footer `GitHub release downloads only (not ModHub or other sites)`.
- **DL-026** The change of all mods in the header carries its sign: `**+111**`, `**+0**`, and below 0 (a release
  deleted) `**-5**`, never `**+-5**`.
- **DL-024** The post's header gets the DTM Discord's `dtm` emoji from `ci/discord_emojis.py`, which the run
  downloads from `main` here (see [emojis.md](emojis.md)). When that download fails, a warning says so and the post
  goes without emojis.
- **DL-025** The run prints the post first. Without the webhook secret, it then fails with `The DISCORD_STAFF_WEBHOOK
  secret is not set`: nothing is posted and no totals are saved.

## Last week's totals
- **DL-030** After the post, a scheduled run saves this week's totals to `.download-stats/state.json`; a run by hand
  is a preview and leaves last week's totals as they are, unless there were none yet.
- **DL-032** Saved totals that are empty (`{}`) count as none, everywhere: no change per mod or in the header
  (`. Weekly changes start next week.`), and a run by hand replaces them.
- **DL-031** The totals go back into the Actions cache under a new key for every run (`download-stats-<run id>`),
  only when `.download-stats/state.json` exists.
