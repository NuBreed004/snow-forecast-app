#!/usr/bin/env python3
"""Makes the log line of a lift-status run (for logs/runs.jsonl) and writes the run's summary.

Each line says when the run started, what started it (cron-job.org, the GitHub backup
schedule or a manual run), how each step ended, which sources failed and the watchdog's
finding. The file keeps the last KEEP lines (about two weeks).
"""
import argparse
import datetime as dt
import json
import os
import pathlib
import re

LOG = pathlib.Path("logs/runs.jsonl")
KEEP = 1000


def failed(path):
    p = pathlib.Path(path)
    if not p.exists():
        return []
    m = re.findall(r"^failed: (.+)$", p.read_text(errors="replace"), re.M)
    return [x.strip() for x in m[-1].split(",")] if m else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trigger", required=True)
    ap.add_argument("--run", required=True, help="URL of the Actions run")
    ap.add_argument("--lift", required=True, help="outcome of the lift step")
    ap.add_argument("--ava", required=True, help="outcome of the avalanche step")
    ap.add_argument("--lift-log", default="")
    ap.add_argument("--ava-log", default="")
    ap.add_argument("--watchdog", default="", help="file the watchdog wrote, if it ran")
    ap.add_argument("--out", default="", help="write the line to this file for tools/publish.py instead of appending it")
    a = ap.parse_args()
    entry = {
        "at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "trigger": a.trigger,
        "lifts": a.lift, "lifts_failed": failed(a.lift_log),
        "avalanche": "not due" if "not due" in (open(a.ava_log).read() if a.ava_log and os.path.exists(a.ava_log) else "") else a.ava,
        "avalanche_failed": failed(a.ava_log),
        "run": a.run,
    }
    w = pathlib.Path(a.watchdog) if a.watchdog else None
    if w and w.exists():
        entry["watchdog"] = json.loads(w.read_text())
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(entry, ensure_ascii=False) + "\n")
    else:
        LOG.parent.mkdir(exist_ok=True)
        lines = LOG.read_text().splitlines() if LOG.exists() else []
        lines = (lines + [json.dumps(entry, ensure_ascii=False)])[-KEEP:]
        LOG.write_text("\n".join(lines) + "\n")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(f"**Started by:** {entry['trigger']}\n\n"
                    f"- Lifts: {entry['lifts']}" + (f", failed: {', '.join(entry['lifts_failed'])}" if entry["lifts_failed"] else "") + "\n"
                    f"- Avalanche: {entry['avalanche']}" + (f", failed: {', '.join(entry['avalanche_failed'])}" if entry["avalanche_failed"] else "") + "\n")
            if "watchdog" in entry:
                wd = entry["watchdog"]
                f.write(f"- Trigger watchdog: {'OK' if wd['ok'] else 'PROBLEM'}; " + "; ".join(wd["problems"] + wd["notes"]) + "\n")


if __name__ == "__main__":
    main()
