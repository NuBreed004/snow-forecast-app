#!/usr/bin/env python3
"""Which sources fail on GitHub's runners, before they trigger an alert.

Reads logs/runs.jsonl (what the scheduled job saw, not a local run: some sites block only the
runners) and lists, for the last HOURS hours, each lift source and avalanche service that failed,
with its share of runs and its current streak. A source that fails now and then is a site that
is slow; one with a streak of 3 or more, or failing in a third of the runs, needs a look before
alert.py sends an email.

    python3 tools/health.py [HOURS]
"""
import collections
import datetime as dt
import json
import pathlib
import sys

HOURS = int(sys.argv[1]) if len(sys.argv) > 1 else 24
runs = [json.loads(l) for l in pathlib.Path("logs/runs.jsonl").read_text().splitlines() if l.strip()]
since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=HOURS)
runs = [r for r in runs if dt.datetime.fromisoformat(r["at"]) >= since]
print(f"{len(runs)} runs in the last {HOURS} h; lift step failed in {sum(r['lifts'] == 'failure' for r in runs)}")
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import avalanche  # noqa: E402

service = {name: src for name, (src, _) in avalanche.RESORTS.items()}
bad = []
read = [r for r in runs if r.get("avalanche") != "not due"]
for field, label, base, key in (("lifts_failed", "lift", runs, lambda s: s),
                                ("avalanche_failed", "avalanche", read, lambda s: service.get(s, s))):
    seq = [sorted({key(s) for s in r.get(field, [])}) for r in base]
    c = collections.Counter(s for r in seq for s in r)
    for s, n in c.most_common():
        streak = 0
        for r in reversed(seq):
            if s not in r:
                break
            streak += 1
        flag = streak >= 3 or (label == "lift" and n >= len(base) / 3)
        if flag:
            bad.append(s)
        if flag or n > 2:
            print(f"{'!!' if flag else '  '} {label:9} {s:28} failed {n}/{len(base)}, streak {streak}")

# What the app shows: bulletins whose validity has ended (the app says "Bulletin expired").
now = dt.datetime.now(dt.timezone.utc)
stale = collections.defaultdict(list)
for k, b in json.loads(pathlib.Path("status/avalanche.json").read_text())["regions"].items():
    u = b.get("until")
    if u:
        t = dt.datetime.fromisoformat(u.replace("Z", "+00:00"))
        t = t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
        if t < now - dt.timedelta(hours=6):
            stale[k.split(":")[0]].append(f"{b.get('region', k)} (until {u[:10]})")
for src, regions in sorted(stale.items()):
    print(f"!! expired   {src:28} {', '.join(regions)}")
print("needs a look:", len(bad) + len(stale))
sys.exit(1 if bad or stale else 0)
