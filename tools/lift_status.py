#!/usr/bin/env python3
"""Fetch lift and run status from resort operators' public pages and write status/<id>.json.

Run by .github/workflows/lift-status.yml on a schedule. Standard library only.

Source today: N'PY, the operator of Cauterets (and of Gourette, Grand Tourmalet, Piau,
Luz Ardiden, Peyragudes, La Pierre Saint-Martin). Its "infos neige" page is rendered on
the server and carries every lift and run with its status in the page's embedded data.

A section the resort does not report right now is null.
A file is rewritten only when the status itself changes, so the repo gets a commit only then.
If a page cannot be read or parsed, the last good file stays and the run fails loudly.
"""
import datetime as dt
import html
import json
import pathlib
import re
import sys
import time
import urllib.request
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "status"
UA = "Mozilla/5.0 (compatible; snow-forecast-status/1.0)"

# id -> operator page. The id is what RESORTS[].live names in index.html.
SOURCES = {
    "cauterets": {"resort": "Cauterets", "url": "https://www.n-py.com/fr/cauterets/infos-neige", "operator": "N'PY"},
    "gourette": {"resort": "Gourette", "url": "https://www.n-py.com/fr/gourette/infos-neige", "operator": "N'PY"},
    "grand-tourmalet": {"resort": "Grand Tourmalet", "url": "https://www.n-py.com/fr/grand-tourmalet/infos-neige", "operator": "N'PY"},
    "luz-ardiden": {"resort": "Luz Ardiden", "url": "https://www.n-py.com/fr/luz-ardiden/infos-neige", "operator": "N'PY"},
    "piau-engaly": {"resort": "Piau-Engaly", "url": "https://www.n-py.com/fr/piau-engaly/infos-neige", "operator": "N'PY"},
    "peyragudes": {"resort": "Peyragudes", "url": "https://www.n-py.com/fr/peyragudes/infos-neige", "operator": "N'PY"},
    "pierre-saint-martin": {"resort": "La Pierre Saint-Martin", "url": "https://www.n-py.com/fr/pierre-saint-martin/infos-neige", "operator": "N'PY"},
}

LIFT_TYPES = {"GONDOLA": "Gondola", "CABLE_CAR": "Cable car", "TRAM": "Cable car", "DETACHABLE_CHAIRLIFT": "Detachable chairlift",
              "CHAIRLIFT": "Chairlift", "SKI_LIFT": "Drag lift", "ROPE_TOW": "Rope tow", "MAGIC_CARPET": "Magic carpet"}
RUN_TYPES = {"DOWNHILL"}
STATUSES = {"OPEN", "CLOSED", "DELAYED", "OUT_OF_PERIOD", "IN_PREVISION"}
MONTHS = {m: i + 1 for i, m in enumerate(["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
                                          "août", "septembre", "octobre", "novembre", "décembre"])}
ITEM = re.compile(r'\{"name":"[^"{}]+"(?:,"[A-Za-z]+":(?:"[^"{}]*"|-?\d+(?:\.\d+)?|null|true|false))*\}')


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "fr"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def clean(name):
    name = re.sub(r"'{2,}", "'", name or "").strip()
    return name.capitalize() if name.isupper() and len(name) > 3 else name


def parse_npy(page):
    data = page.replace('\\"', '"')
    lifts, runs, seen = [], [], set()
    for m in ITEM.finditer(data):
        o = json.loads(m.group(0))
        key = (o.get("name"), o.get("sector"), o.get("type"))
        if key in seen or o.get("status") not in STATUSES:
            continue
        seen.add(key)
        if o.get("type") in LIFT_TYPES:
            lift = {"name": clean(o["name"]), "sector": clean(o.get("sector")), "kind": LIFT_TYPES[o["type"]], "status": o["status"]}
            if isinstance(o.get("waitingTimeInMinutes"), (int, float)):
                lift["wait"] = o["waitingTimeInMinutes"]
            lifts.append(lift)
        elif o.get("type") in RUN_TYPES:
            runs.append({"name": clean(o["name"]), "sector": clean(o.get("sector")), "level": (o.get("difficulty") or "").lower() or None,
                         "status": o["status"]})
    text = html.unescape(re.sub(r"<[^>]+>", " ", page))
    updated = None
    m = re.search(r"Dernière mise à jour le (\d{1,2}) (\w+) (\d{4}) à (\d{1,2}):(\d{2})", text)
    if m and m.group(2).lower() in MONTHS:
        d = dt.datetime(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)), int(m.group(4)), int(m.group(5)),
                        tzinfo=ZoneInfo("Europe/Paris"))
        updated = d.isoformat()
    station = None
    m = re.search(r"Station</strong>.{0,300}?>(Ouverte|Fermée)</span></span><span[^>]*>([^<]*)<", page, re.S)
    if m:
        hours = re.sub(r"\b(\d{1,2})h(\d{2})?", lambda h: f"{int(h.group(1)):02d}:{h.group(2) or '00'}", m.group(2).strip())
        station = {"open": m.group(1) == "Ouverte", "hours": re.sub(r"\s*-\s*", "–", hours).replace("//", "·") or None}
    # Which sections the resort withholds right now: its block shows "Info non disponible" in place of the
    # section's heading. Anything else that comes back empty means the page changed.
    i = text.find("Remontées et pistes ouvertes")
    block = re.sub(r"\s+", " ", text[i:i + 6000]) if i >= 0 else ""
    blank = "Info non disponible" in block
    withheld = {"lifts": blank and "Remontées mécaniques" not in block, "runs": blank and "Piste de ski alpin" not in block}
    return lifts, runs, updated, station, withheld


def main():
    OUT.mkdir(exist_ok=True)
    failed = []
    for n, (rid, src) in enumerate(SOURCES.items()):
        if n:
            time.sleep(3)  # one page at a time, gently
        try:
            page = fetch(src["url"])
            lifts, runs, updated, station, withheld = parse_npy(page)
            # A section the resort withholds is null, not an empty list. An empty section that the page
            # does not say is withheld means the page changed: then the last good file stays.
            if (not lifts and not withheld["lifts"]) or (not runs and not withheld["runs"]):
                raise ValueError(f"{len(lifts)} lifts and {len(runs)} runs found: the page changed")
            lifts, runs = lifts or None, runs or None
        except Exception as e:  # keep the last good file
            print(f"{rid}: {e}", file=sys.stderr)
            failed.append(rid)
            continue
        doc = {"resort": src["resort"], "operator": src["operator"], "source": src["url"], "updated": updated,
               "station": station, "lifts": lifts, "runs": runs}
        path = OUT / f"{rid}.json"
        old = json.loads(path.read_text()) if path.exists() else None
        if old and {k: v for k, v in old.items() if k != "checked"} == doc:
            print(f"{rid}: no change")
            continue
        doc["checked"] = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
        said = lambda a, what: f"{sum(x['status'] == 'OPEN' for x in a)}/{len(a)} {what}" if a else f"no {what} report"
        print(f"{rid}: {said(lifts, 'lifts')}, {said(runs, 'runs')} open, updated {updated}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
