#!/usr/bin/env python3
"""Checks that the external trigger (cron-job.org) still starts the lift-status job.

Runs on the hourly GitHub backup schedule. It fails the job, so GitHub emails the repo
owner, when cron-job.org has not started a run for TRIGGER_GRACE_MIN minutes (usually an
expired or revoked token, or a disabled cron job), and once a day from 14 days before the
trigger token's expiry date. It writes its finding to the file given as argv[1] for the run log.
"""
import datetime as dt
import json
import os
import sys
import urllib.request

REPO = os.environ["GITHUB_REPOSITORY"]
GRACE = int(os.environ.get("TRIGGER_GRACE_MIN", "90"))
EXPIRES = os.environ.get("TRIGGER_TOKEN_EXPIRES", "")


def runs():
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/actions/workflows/lift-status.yml/runs?event=workflow_dispatch&per_page=100",
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["workflow_runs"]


def main():
    now = dt.datetime.now(dt.timezone.utc)
    problems, notes = [], []
    ext = [r for r in runs() if "cron-job.org" in (r.get("display_title") or "")]
    if not ext:
        problems.append("cron-job.org has never started this job: check the cron job and its request body")
    else:
        last = dt.datetime.fromisoformat(ext[0]["created_at"].replace("Z", "+00:00"))
        mins = int((now - last).total_seconds() // 60)
        notes.append(f"last cron-job.org run {mins} min ago")
        if mins > GRACE:
            problems.append(f"cron-job.org has not started this job for {mins} min (limit {GRACE}): "
                            "the token may have expired or been revoked, or the cron job is disabled")
    if EXPIRES:
        left = (dt.date.fromisoformat(EXPIRES) - now.date()).days
        notes.append(f"trigger token expires {EXPIRES} ({left} days)")
        if left <= 14 and now.hour == 8:
            problems.append(f"the cron-job.org token expires on {EXPIRES} ({left} days): make a new one, see OPERATIONS.md")
        elif left <= 30:
            print(f"::warning::cron-job.org token expires on {EXPIRES} ({left} days)")
    for p in problems:
        print(f"::error::{p}")
    print("; ".join(notes))
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w") as f:
            json.dump({"ok": not problems, "problems": problems, "notes": notes}, f)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
