#!/usr/bin/env python3
"""Fails the run (so GitHub emails the owner) only for failures worth a message.

A single source that fails once (a timeout, a DNS hiccup) is only logged. The run fails when
- the same source failed REPEAT runs in a row in logs/runs.jsonl (then again every DAILY
  failed runs in a row, about once a day, not on every run while it stays broken), or
- MANY or more sources failed in this run (a network problem on the runner, or a broken script).
The watchdog of the cron-job.org trigger fails its own step and is not handled here.
"""
import json
import pathlib
import sys

LOG, REPEAT, MANY, DAILY = pathlib.Path("logs/runs.jsonl"), 3, 5, 72


def streak(runs, field, source):
    n = 0
    for r in reversed(runs):
        if source not in r.get(field, []):
            break
        n += 1
    return n


def main():
    if not LOG.exists():
        return 0
    runs = [json.loads(l) for l in LOG.read_text().splitlines() if l.strip()]
    if not runs:
        return 0
    problems = []
    for kind, field in (("lift status", "lifts_failed"), ("avalanche bulletin", "avalanche_failed")):
        now = runs[-1].get(field, [])
        if len(now) >= MANY:
            problems.append(f"{len(now)} {kind} sources failed in this run: {', '.join(now)}")
        for src in now:
            n = streak(runs, field, src)
            if n == REPEAT or (n > REPEAT and (n - REPEAT) % DAILY == 0):
                problems.append(f"{kind} for {src} failed {n} runs in a row")
        for s in now:
            print(f"::warning::{kind} not read this run: {s}")
    for p in problems:
        print(f"::error::{p}")
    if not problems:
        print("No repeated or widespread failures")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
