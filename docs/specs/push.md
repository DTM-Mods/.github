# Pushing to main (PUSH)
`ci/push_checked.ps1` is the only way to push to `main` here: `main` only takes a commit that passed Check
(see REPO-023), because every DTM mod builds with this repository. It pushes to the branch `next` first, waits
for Check and moves `main` up only when Check is green.

## Before pushing
- **PUSH-001** It works in this repository's root, wherever it is started from, and puts the shell back in the
  folder it was in afterwards, also when it stops early.
- **PUSH-002** It fetches `origin/main` first. When `origin/main` has commits that `HEAD` doesn't, it says `git pull
  --rebase first` and pushes nothing.
- **PUSH-003** When `origin/main` is `HEAD` already, it says `main is at <commit> already` and pushes nothing.

## Pushing
- **PUSH-010** It force-pushes `HEAD` to the branch `next`; when that push fails, it stops there.
- **PUSH-011** It then waits for the Check run (`check.yml`) of exactly that commit on `next`, looking it up in
  the unfiltered run list every 5 seconds, up to 60 times. When none shows up, it says so and leaves `main` alone.
- **PUSH-012** It watches that run. When Check fails, it says `Check failed: main is unchanged` with the command
  that shows the failed log, and doesn't push `main`.
- **PUSH-013** When Check is green, it pushes `HEAD` to `main`, deletes the branch `next` and says
  `main is at <commit>, checked.`; when the push to `main` fails, it stops without deleting `next`.
