# Operations

How the data jobs are started, where their log is, and the tokens they depend on.

## What starts the lift and avalanche job

The job is `.github/workflows/lift-status.yml`.

| Trigger | When | Name in the Actions list | `trigger` in the log |
|---|---|---|---|
| cron-job.org | `7,27,47 * * * *` (every 20 min) | Lift status · cron-job.org | `cron-job.org` |
| GitHub schedule (backup) | `37 * * * *` (hourly, often late or skipped) | Lift status · GitHub schedule (backup) | `github-schedule` |
| By hand | Actions > Lift status > Run workflow | Lift status · manual | `manual` |

The cron-job.org job sends:

- `POST https://api.github.com/repos/NuBreed004/snow-forecast-app/actions/workflows/lift-status.yml/dispatches`
- Headers: `Accept: application/vnd.github+json`, `Authorization: Bearer <token>`,
  `X-GitHub-Api-Version: 2022-11-28`, `Content-Type: application/json`
- Body: `{"ref":"main","inputs":{"source":"cron-job.org"}}`

The `inputs.source` field is what marks a run as started by cron-job.org. Without it the
run is logged as `manual`, and the watchdog reports that cron-job.org is not running.

GitHub answers a correct request with **204 No Content**. A 401 means a bad or expired
token. A 404 means the token cannot see the repository or lacks Actions: write. A 422
means a wrong body or input name.

## The log

- **`logs/runs.jsonl`** has one line per run, the last 1000 (about two weeks). Each line
  holds the start time (UTC), what started the run, how the lift and avalanche steps
  ended, the sources that failed and, on backup runs, the watchdog's finding.
- Each run in the Actions tab has a summary that says the same.
- cron-job.org has its own history of each call and GitHub's answer. Turn on "Save
  responses in job history" to see the body of an error.

## Alerts

A failed run shows red in Actions, and GitHub emails the owner. A run fails only when
something needs attention:

- **A source keeps failing.** The run fails when the same resort or bulletin has not been
  read 3 runs in a row (about an hour), and again after each further 72 failed runs in a row
  (about a day). A single failure, such as a timeout or a DNS hiccup, is only written to the
  log and shown as a warning in the run (`tools/alert.py`).
- **Many sources fail at once.** The run fails when 5 or more sources fail in the same run,
  which usually means a network problem or a broken script.
- Avalanche bulletins count by service, not by resort: when ICGC has not published, the eight
  Catalan resorts are one failed source. Each service's bulletin is read once per run, a failed
  read included, so a missing bulletin does not make the host refuse the rest.
- **The commit fails.**

- **Watchdog.** `tools/watchdog.py` runs on every hourly backup run. It fails the run,
  and GitHub emails the repository owner, when:
  - cron-job.org has not started the job for 90 minutes. Likely causes are an expired
    or revoked token, or a disabled cron job.
  - the trigger token expires within 14 days. This alert comes once a day, on the
    08:37 UTC run.
- **cron-job.org.** Turn on Notifications > "on failure" on the cron job, so that a
  failed call emails you straight away.

## Token registry

This records the tokens only, never their values. A value lives only where it is used.

| Token | Type and scope | Used by | Created | Expires | Owner |
|---|---|---|---|---|---|
| `cron-job.org lift status` | Fine-grained PAT. Only `snow-forecast-app`; Actions: read and write, Metadata: read | Authorization header of the cron-job.org job | 2026-12-21 | 2027-12-20 | NuBreed004 |

To renew the token:

1. On GitHub, regenerate the token, or make a new one with the same scope.
2. Paste it into the cron-job.org job's Authorization header (`Bearer <token>`), then
   run Test run and expect 204.
3. In the table above and in `TRIGGER_TOKEN_EXPIRES` in the workflow, set the new
   expiry date.
4. Delete the old token on GitHub.

The job also uses the `GITHUB_TOKEN` that GitHub gives each run. That token needs no
upkeep.
