#!/usr/bin/env python3
"""Commits this run's status files and its log line on top of the latest main, and pushes.

Two runs can overlap (cron-job.org, the backup schedule, a manual run): the later one then
starts from an older commit, and a plain rebase conflicts on status/*.json. So this keeps
only the files the run itself changed, moves to the latest origin/main, writes them back
(status/checked.json merged: the later check time of each resort wins; status/lift-history.json
merged: every date either run saw), appends the run's
log line and pushes, trying again if another run pushed in between.
"""
import json
import pathlib
import subprocess
import sys
import time

LOG, KEEP, CHECKED, HISTORY = pathlib.Path("logs/runs.jsonl"), 1000, "status/checked.json", "status/lift-history.json"


def git(*a, check=True):
    return subprocess.run(["git", *a], check=check, capture_output=True, text=True)


def main():
    entry = sys.argv[1] if len(sys.argv) > 1 else ""
    line = pathlib.Path(entry).read_text().strip() if entry and pathlib.Path(entry).exists() else ""
    changed = [l[3:] for l in git("status", "--porcelain", "--untracked-files=all", "status").stdout.splitlines()]
    saved = {p: pathlib.Path(p).read_text() for p in changed if pathlib.Path(p).exists()}
    for attempt in range(4):
        git("fetch", "-q", "origin", "main")
        git("reset", "-q", "--hard", "origin/main")
        for p, text in saved.items():
            if p == CHECKED and pathlib.Path(p).exists():
                theirs, ours = json.loads(pathlib.Path(p).read_text()), json.loads(text)
                text = json.dumps(dict(sorted({k: max(theirs.get(k, ""), ours.get(k, "")) for k in theirs.keys() | ours.keys()}.items())), indent=1) + "\n"
            elif p == HISTORY and pathlib.Path(p).exists():
                sys.path.insert(0, str(pathlib.Path(__file__).parent))
                import lift_history
                text = json.dumps(dict(sorted(lift_history.merge(json.loads(pathlib.Path(p).read_text()), json.loads(text)).items())),
                                  ensure_ascii=False, indent=1) + "\n"
            pathlib.Path(p).write_text(text)
        if line:
            LOG.parent.mkdir(exist_ok=True)
            lines = (LOG.read_text().splitlines() if LOG.exists() else []) + [line]
            LOG.write_text("\n".join(lines[-KEEP:]) + "\n")
        git("add", "status", "logs")
        if git("diff", "--cached", "--quiet", check=False).returncode == 0:
            print("No change")
            return 0
        git("-c", "user.name=lift-status bot", "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
            "commit", "-q", "-m", "Update lift status and avalanche bulletins")
        push = git("push", "-q", "origin", "HEAD:main", check=False)
        if push.returncode == 0:
            print(f"Pushed {len(saved)} status file(s)" + (" and the log line" if line else ""))
            return 0
        print(f"Push rejected (attempt {attempt + 1}): {push.stderr.strip()}", file=sys.stderr)
        time.sleep(5 * (attempt + 1))
    print("::error::could not push after 4 attempts", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
