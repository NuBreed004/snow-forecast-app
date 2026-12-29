#!/usr/bin/env python3
"""Fails the run (so GitHub emails the owner) only for failures worth a message.

A single source that fails once (a timeout, a DNS hiccup) is only logged. The run fails when
- the same source failed REPEAT runs in a row in logs/runs.jsonl (then again every DAILY
  failed runs in a row, about once a day, not on every run while it stays broken); a lift source
  only after LIFT_REPEAT runs (3 hours): with 460 resort sites, one that is down for an hour is
  common and not worth a message, or
- MANY or more sources failed in this run (a network problem on the runner, or a broken script); for lift
  status, MANY or a tenth of all lift sources, whichever is more.
Avalanche failures are counted by bulletin service, not by resort: one service that has not
published yet (eight Catalan resorts share ICGC's) is one source, not eight.
The watchdog of the cron-job.org trigger fails its own step and is not handled here.
"""
import json
import pathlib
import sys

LOG, REPEAT, LIFT_REPEAT, MANY, DAILY = pathlib.Path("logs/runs.jsonl"), 3, 9, 5, 72


def services():
    """resort name -> the avalanche service it is read from (tools/avalanche.py RESORTS)."""
    try:
        sys.path.insert(0, str(pathlib.Path(__file__).parent))
        import avalanche
        # The EAWS services are files on one host: when it does not answer, that is one failure, not thirty.
        own = {"SLF", "AVCAN", "JAN", "AVORG"}
        return {name: src if src in own else "EAWS (static.avalanche.report)" for name, (src, _) in avalanche.RESORTS.items()}
    except Exception:
        return {}


def lift_many():
    try:
        sys.path.insert(0, str(pathlib.Path(__file__).parent))
        import lift_status
        return max(MANY, len(lift_status.SOURCES) // 10)
    except Exception:
        return MANY


def by_service(runs, field, svc):
    """The same runs with each avalanche failure list turned into the services that failed."""
    out = []
    for r in runs:
        r = dict(r)
        r[field] = sorted({svc.get(n, n) for n in r.get(field, [])})
        out.append(r)
    return out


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
    problems, svc, runs_all = [], services(), runs
    for kind, field in (("lift status", "lifts_failed"), ("avalanche bulletin service", "avalanche_failed")):
        for s in runs[-1].get(field, []):
            print(f"::warning::{kind.replace(' service', '')} not read this run: {s}")
        if field == "avalanche_failed":
            # Runs that did not read the bulletins (read once an hour) neither break nor extend a streak.
            runs = [r for r in by_service(runs, field, svc) if r.get("avalanche") != "not due"] or runs[-1:]
            if runs_all[-1].get("avalanche") == "not due":
                continue
        now = runs[-1].get(field, [])
        if len(now) >= (lift_many() if field == "lifts_failed" else MANY):
            problems.append(f"{len(now)} {kind}{'s' if kind.endswith('service') else ' sources'} failed in this run: {', '.join(now)}")
        for src in now:
            n, first = streak(runs, field, src), (LIFT_REPEAT if field == "lifts_failed" else REPEAT)
            if n == first or (n > first and (n - first) % DAILY == 0):
                problems.append(f"{kind} for {src} failed {n} runs in a row")
    for p in problems:
        print(f"::error::{p}")
    if not problems:
        print("No repeated or widespread failures")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
