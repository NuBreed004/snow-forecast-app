#!/usr/bin/env python3
"""When each lift was last seen running: status/lift-history.json.

No source keeps this history; each gives only the state now. So every reading of a resort
taken while its lifts run (by its hours, in its own time) adds today's date to each lift
the resort reports OPEN. The app then shows how long a closed lift has been closed.

A reading counts only when it shows today's state:
- the clock at the resort is inside its lift hours (the hours the resort reports, else
  08:00-18:00, 21:00 in Japan for night skiing);
- the resort does not report itself closed, and the report is not a plan for a later day;
- the report, when it carries a time, was issued today.

    status/lift-history.json = {"<resort id>": {"since": "YYYY-MM-DD",
                                                "lifts": {"<lift key>": ["YYYY-MM-DD", ...]}}}

Dates are the resort's local dates, the last KEEP of them per lift.

    python3 tools/lift_history.py --backfill   rebuild the file from the status files' git history
"""
import datetime as dt
import json
import pathlib
import re
import subprocess
import sys
import unicodedata
from zoneinfo import ZoneInfo

PATH = pathlib.Path("status/lift-history.json")
KEEP = 30


def window(doc):
    """The lift hours in minutes after midnight, from the report or a default."""
    spans = re.findall(r"(\d{1,2})[:h.](\d{2})\s*[–-]\s*(\d{1,2})[:h.](\d{2})", str((doc.get("station") or {}).get("hours") or ""))
    if spans:
        return min(int(a) * 60 + int(b) for a, b, _, _ in spans), max(int(c) * 60 + int(d) for _, _, c, d in spans)
    return 480, (1260 if str(doc.get("tz", "")).startswith("Asia/Tokyo") else 1080)


def live(doc, now, tz):
    """True when this reading, taken at `now`, shows the lifts as they run today."""
    if doc.get("plan_for") or (doc.get("station") or {}).get("open") is False:
        return False
    local = now.astimezone(ZoneInfo(tz))
    start, end = window(doc)
    if not start <= local.hour * 60 + local.minute <= end:
        return False
    if doc.get("updated"):
        issued = dt.datetime.fromisoformat(doc["updated"]).astimezone(ZoneInfo(tz))
        if issued.date() != local.date():
            return False
    return True


def norm(text):
    t = unicodedata.normalize("NFD", str(text or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


def keys(lifts):
    """A lift's key is its name, case and accents ignored; with the sector added only where two
    lifts of the resort share a name. Resorts rename sectors (Gourette, 23 Dec 2026), not lifts.
    The app builds the same keys (liftKeys in index.html)."""
    names = [norm(x["name"]) for x in lifts]
    return [n if names.count(n) == 1 else f"{n}|{norm(x.get('sector'))}" for n, x in zip(names, lifts)]


def update(hist, rid, doc, now, tz):
    """Adds today to each lift open in this reading. Returns True when the history changed."""
    today = now.astimezone(ZoneInfo(tz)).date().isoformat()
    entry = hist.setdefault(rid, {"since": today, "lifts": {}})
    changed = entry["since"] == today and not entry["lifts"]
    lifts = doc.get("lifts") or []
    for lift, k in zip(lifts, keys(lifts)):
        days = entry["lifts"].setdefault(k, [])
        if lift.get("status") == "OPEN" and live(doc, now, tz) and today not in days:
            days.append(today)
            del days[:-KEEP]
            changed = True
    return changed


def load():
    return json.loads(PATH.read_text()) if PATH.exists() else {}


def save(hist):
    PATH.write_text(json.dumps(dict(sorted(hist.items())), ensure_ascii=False, indent=1) + "\n")


def merge(a, b):
    """Union of two histories: the earlier 'since', every date either one saw."""
    out = json.loads(json.dumps(a))
    for rid, e in b.items():
        o = out.setdefault(rid, {"since": e["since"], "lifts": {}})
        o["since"] = min(o["since"], e["since"])
        for k, days in e["lifts"].items():
            o["lifts"][k] = sorted(set(o["lifts"].get(k, [])) | set(days))[-KEEP:]
    return out


def backfill():
    """Replays every reading recorded in git: status/checked.json gives the time each resort
    was read (from 20 Dec 2026 20:16 UTC), and before that the status file's own 'checked'."""
    sys.path.insert(0, str(pathlib.Path(__file__).parent))
    from lift_status import SOURCES
    git = lambda *a: subprocess.run(["git", *a], check=True, capture_output=True, text=True).stdout
    commits = git("log", "--reverse", "--format=%H", "--", "status").split()
    hist, docs, reads = {}, {}, {}
    for c in commits:
        files = git("diff-tree", "--no-commit-id", "--name-only", "-r", "--root", c, "--", "status").split()
        for f in files:
            rid = pathlib.Path(f).stem
            if rid in SOURCES:
                try:
                    docs[rid] = json.loads(git("show", f"{c}:{f}"))
                except (subprocess.CalledProcessError, json.JSONDecodeError):
                    continue
                if "checked.json" not in " ".join(files) and docs[rid].get("checked"):
                    reads.setdefault(rid, set()).add((docs[rid]["checked"], c))
        if "status/checked.json" in files:
            for rid, t in json.loads(git("show", f"{c}:status/checked.json")).items():
                reads.setdefault(rid, set()).add((t, c))
        for rid in list(reads):
            for t, rc in sorted(reads.pop(rid)):
                if rid in docs and rid in SOURCES:
                    update(hist, rid, docs[rid], dt.datetime.fromisoformat(t), SOURCES[rid].get("tz", "Europe/Paris"))
    save(merge(load(), hist))
    print(f"backfilled {len(hist)} resorts from {len(commits)} commits")


if __name__ == "__main__":
    if "--backfill" in sys.argv:
        backfill()
