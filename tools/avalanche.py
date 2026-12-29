#!/usr/bin/env python3
"""Fetch the official avalanche bulletin for each resort and write status/avalanche.json.

Run by .github/workflows/lift-status.yml after the lift status. Standard library only.
Sources, all official and keyless:
  - EAWS bulletins as re-published by avalanche.report (CAAML v6), one file per warning service and day:
    Meteo-France (FR), Andorra (AD), Lauegi / Val d'Aran (ES-CT-L), ICGC Catalonia (ES-CT), Aludes Aragón (ES-AR), Salzburg (AT-05), Tyrol (AT-07), Vorarlberg (AT-08),
    Lombardy (IT-25), Trentino (IT-32-TN), AINEVA Valle d'Aosta (IT-23), ARSO Slovenia (SI)
  - SLF, Switzerland (its own CAAML v6 API)
  - Avalanche Canada (point forecast API)
  - Japan Avalanche Network (its public list page; level and link only: the text is theirs)
The region of each resort was found once from the EAWS micro-region polygons and the resort's coordinates.
Resorts not listed here have no official bulletin we can use; the app says so.

Output per resort:
  {level 0-5 (highest today), ratings: [{level, above?, below?, period}], bands?: [{name, level}],
   problems: [{type, above?, below?, aspects?}], published, from, until, provider, link, kind: forecast|current}
"""
import datetime as dt
import gzip
import html
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "status" / "avalanche.json"
UA = "Mozilla/5.0 (compatible; snow-forecast-status/1.0)"
EAWS = "https://static.avalanche.report/eaws_bulletins/{d}/{d}-{p}.json"

# app resort name -> (source, region)
RESORTS = {
    "Chamonix": ("FR", "FR-03"), "Megève": ("FR", "FR-03"), "La Clusaz": ("FR", "FR-02"), "Flaine": ("FR", "FR-01"),
    "Les Gets": ("FR", "FR-01"), "Morzine": ("FR", "FR-01"), "Avoriaz": ("FR", "FR-01"),
    "Val d'Isère": ("FR", "FR-06"), "Tignes": ("FR", "FR-06"), "Les Arcs": ("FR", "FR-06"), "La Rosière": ("FR", "FR-06"),
    "Sainte-Foy-Tarentaise": ("FR", "FR-06"), "La Plagne": ("FR", "FR-10"), "Courchevel": ("FR", "FR-10"), "Méribel": ("FR", "FR-10"),
    "Les Menuires": ("FR", "FR-10"), "Val Thorens": ("FR", "FR-10"), "Valmorel": ("FR", "FR-10"),
    "Alpe d'Huez": ("FR", "FR-12"), "Les Deux Alpes": ("FR", "FR-15"), "Serre Chevalier": ("FR", "FR-16"),
    "Montgenèvre": ("FR", "FR-13"), "Vars": ("FR", "FR-20"), "Isola 2000": ("FR", "FR-23"),
    "Saint-Gervais": ("FR", "FR-03"), "Les Contamines": ("FR", "FR-03"), "Combloux": ("FR", "FR-02"), "Le Grand-Bornand": ("FR", "FR-02"),
    "Les Saisies": ("FR", "FR-05"), "Valloire": ("FR", "FR-09"), "Valmeinier": ("FR", "FR-09"), "Les Sybelles": ("FR", "FR-09"),
    "Puy-Saint-Vincent": ("FR", "FR-16"), "Le Dévoluy": ("FR", "FR-18"),
    "Courmayeur": ("IT-23", "IT-23-AO-22"),  # Val Veny: Plan and Col Checrouit, AINEVA Valle d'Aosta
    "La Pierre Saint-Martin": ("FR", "FR-64"), "Gourette": ("FR", "FR-65"), "Cauterets": ("FR", "FR-66"), "Luz Ardiden": ("FR", "FR-66"),
    "Grand Tourmalet (La Mongie)": ("FR", "FR-66"), "Piau-Engaly": ("FR", "FR-66"), "Saint-Lary-Soulan": ("FR", "FR-67"),
    "Peyragudes": ("FR", "FR-67"), "Superbagnères": ("FR", "FR-68"), "Ax 3 Domaines": ("FR", "FR-70"),
    "Les Angles": ("FR", "FR-73"), "Font-Romeu Pyrénées 2000": ("FR", "FR-73"),
    "Artouste": ("FR", "FR-65"), "Gavarnie-Gèdre": ("FR", "FR-66"), "Hautacam": ("FR", "FR-66"), "Val Louron": ("FR", "FR-67"),
    "Bourg d'Oueil": ("FR", "FR-68"), "Le Mourtis": ("FR", "FR-69"), "Guzet": ("FR", "FR-69"), "Goulier": ("FR", "FR-70"),
    "Monts d'Olmes": ("FR", "FR-72"), "Ascou-Pailhères": ("FR", "FR-72"), "Mijanès-Donezan": ("FR", "FR-72"), "Camurac": ("FR", "FR-72"),
    "Formiguères": ("FR", "FR-73"), "Porté-Puymorens": ("FR", "FR-73"), "Cambre d'Aze": ("FR", "FR-74"),
    "Grandvalira": ("AD", "AD-01"), "Ordino Arcalís": ("AD", "AD-01"), "Pal Arinsal": ("AD", "AD-02"),
    "Baqueira Beret": ("ES-CT-L", "ES-CT-L-01"),
    "Formigal": ("ES-AR", "ES-AR-05"),  # Canfranc-Formigal, Aludes Aragón
    "Panticosa": ("ES-AR", "ES-AR-08"),  # Balneario de Panticosa-Bachimaña: the ski area's own region
    "Cerler": ("ES-AR", "ES-AR-19"), "Candanchú": ("ES-AR", "ES-AR-03"), "Astún": ("ES-AR", "ES-AR-03"),
    # ICGC, Catalonia (the Val d'Aran is Lauegi's, ES-CT-L above)
    "La Molina": ("ES-CT", "ES-CT-VN"), "Masella": ("ES-CT", "ES-CT-VN"), "Vall de Núria": ("ES-CT", "ES-CT-TF"),
    "Vallter": ("ES-CT", "ES-CT-TF"), "Espot": ("ES-CT", "ES-CT-PA"), "Port Ainé": ("ES-CT", "ES-CT-PA"),
    "Boí Taüll": ("ES-CT", "ES-CT-RF"), "Port del Comte": ("ES-CT", "ES-CT-PR"),
    "Flachau": ("AT-05", "AT-05-08"), "St. Anton am Arlberg": ("AT-07", "AT-07-07"), "Krvavec": ("SI", "SI-3"),
    "Zermatt": ("SLF", "CH-4222"),
    "Verbier (4 Vallées)": ("SLF", "CH-4115"), "Saas-Fee": ("SLF", "CH-4223"), "Davos Klosters": ("SLF", "CH-5123"),
    "St. Moritz (Corviglia)": ("SLF", "CH-7114"),
    "Lech Zürs": ("AT-08", "AT-08-03-01"), "Saalbach Hinterglemm": ("AT-05", "AT-05-14"),
    "Sölden": ("AT-07", "AT-07-20"), "Obergurgl-Hochgurgl": ("AT-07", "AT-07-21"),
    "Livigno": ("IT-25", "IT-25-SO-03"), "Bormio": ("IT-25", "IT-25-SO-03"), "Madonna di Campiglio": ("IT-32-TN", "IT-32-TN-04"),
    "Whistler Blackcomb": ("AVCAN", (50.06, -122.95)),
    "Niseko": ("JAN", 6), "Hakuba (Happo-one)": ("JAN", 2),
}
# The resorts added from OpenSkiMap, mapped by position: EAWS micro-region polygons (regions.avalanches.org),
# avalanche.org forecast zones (US), Avalanche Canada's point forecast, and Japan Avalanche Network areas within 20 km.
RESORTS.update({k: tuple(v) for k, v in json.loads((pathlib.Path(__file__).with_name("avalanche_more.json")).read_text(encoding="utf-8")).items()})

LINKS = {  # the service's own bulletin page, when the feed's link is only a home page
    "FR": "https://meteofrance.com/meteo-montagne", "AT-07": "https://avalanche.report/bulletin/latest",
    "SLF": "https://www.slf.ch/en/avalanche-bulletin-and-snow-situation/", "ES-CT": "https://bpa.icgc.cat/",
}
LEVEL = {"low": 1, "moderate": 2, "considerable": 3, "high": 4, "very_high": 5}


DOWN = set()  # hosts that did not answer this run: not asked again until the next run


def fetch(url):
    host = urllib.parse.urlsplit(url).hostname
    if host in DOWN:
        raise urllib.error.URLError(f"{host} did not answer earlier in this run")
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    for attempt in (1, 2):  # a slow answer to GitHub's runners is common: one more try before giving up on the host
        try:
            r = urllib.request.urlopen(req, timeout=40)
            break
        except urllib.error.HTTPError:
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == 2:
                DOWN.add(host)
                raise
            time.sleep(10)
    with r:
        body = r.read()
        if body[:2] == b"\x1f\x8b":
            body = gzip.decompress(body)
    return body.decode("utf-8", "replace")


def when(s):
    if not s:
        return None
    t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)  # a few services leave the zone out


def bound(e, key):
    v = (e or {}).get(key)
    return int(v) if v and str(v).isdigit() else None  # "treeline" and the like are left out


def caaml(b, provider_key):
    """One CAAML v6 bulletin -> our shape."""
    ratings = [{"level": LEVEL.get(r.get("mainValue"), 0), "above": bound(r.get("elevation"), "lowerBound"),
                "below": bound(r.get("elevation"), "upperBound"), "period": r.get("validTimePeriod", "all_day")}
               for r in b.get("dangerRatings", [])]
    problems = [{"type": p.get("problemType"), "above": bound(p.get("elevation"), "lowerBound"),
                 "below": bound(p.get("elevation"), "upperBound"), "aspects": p.get("aspects")}
                for p in b.get("avalancheProblems", []) if p.get("problemType")]
    prov = (b.get("source") or {}).get("provider") or {}
    return {"level": max([r["level"] for r in ratings] or [0]), "ratings": ratings, "problems": problems,
            "published": b.get("publicationTime"), "from": b["validTime"]["startTime"], "until": b["validTime"]["endTime"],
            "provider": prov.get("name") or {"SLF": "SLF"}.get(provider_key), "link": LINKS.get(provider_key) or prov.get("website"), "kind": "forecast"}


def pick(bulletins, region, now):
    """The bulletin for this region valid now; else the next one to start; else the latest."""
    # A region split into sub-regions (IT-32-BZ-18 -> IT-32-BZ-18-01) takes its first sub-region's bulletin.
    mine = [b for b in bulletins if any(r.get("regionID") == region for r in b.get("regions", []))] or \
        [b for b in bulletins if any((r.get("regionID") or "").startswith(region + "-") for r in b.get("regions", []))]
    if not mine:
        return None
    valid = [b for b in mine if when(b["validTime"]["startTime"]) <= now <= when(b["validTime"]["endTime"])]
    if valid:
        return max(valid, key=lambda b: when(b["validTime"]["startTime"]))
    future = [b for b in mine if when(b["validTime"]["startTime"]) > now]
    if future:
        return min(future, key=lambda b: when(b["validTime"]["startTime"]))
    return max(mine, key=lambda b: when(b["validTime"]["endTime"]))


def eaws(provider, now):
    """Today's and tomorrow's files: tomorrow's appears in the afternoon and is valid from then."""
    out = []
    for day in (now.date(), now.date() + dt.timedelta(days=1)):
        try:
            out += json.loads(fetch(EAWS.format(d=day.isoformat(), p=provider)))["bulletins"]
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
        time.sleep(2)
    if not out:
        raise ValueError(f"no {provider} bulletin for today or tomorrow")
    return out


def avcan(lat, lon):
    d = json.loads(fetch(f"https://api.avalanche.ca/forecasts/en/products/point?lat={lat}&long={lon}"))
    r = d["report"]
    today = (r.get("dangerRatings") or [{}])[0].get("ratings", {})
    bands = [{"name": v["display"], "level": LEVEL.get(v["rating"]["value"], 0)} for k, v in today.items()]
    return {"level": max([x["level"] for x in bands] or [0]), "ratings": [], "bands": bands,
            "problems": [{"type": p["type"]["value"]} for p in r.get("problems", [])],
            "published": r.get("dateIssued"), "from": r.get("dateIssued"), "until": r.get("validUntil"),
            "provider": "Avalanche Canada", "link": d.get("url"), "kind": "forecast"}


def jan(area, now):
    page = fetch(f"https://data.nadare.jp/avalanche_informations?area_id={area}")
    row = re.search(r'href="(/avalanche_informations/\d+)">\s*(\d{4})/(\d\d)/(\d\d) (\d\d):(\d\d)\s*</a>.*?</tr>', page, re.S)
    if not row:
        raise ValueError("no JAN bulletin row")
    alts = re.findall(r'<img alt="([A-Za-z ]+)"', row.group(0))
    bands = [{"name": n, "level": LEVEL.get(a.strip().lower().replace(" ", "_"), 0)} for n, a in zip(("Alpine", "Treeline", "Below treeline"), alts)]
    y, mo, d, h, mi = map(int, row.groups()[1:])
    published = dt.datetime(y, mo, d, h, mi, tzinfo=dt.timezone(dt.timedelta(hours=9)))
    return {"level": max([b["level"] for b in bands] or [0]), "ratings": [], "bands": bands, "problems": [],
            "published": published.isoformat(), "from": published.isoformat(),
            "until": (published + dt.timedelta(days=1)).isoformat(),  # issued daily; the app flags an old one
            "provider": "Japan Avalanche Network", "link": "https://data.nadare.jp" + row.group(1), "kind": "current"}


def avorg(zone, cache):
    """avalanche.org: every US center's danger rating today, one map layer for all of them."""
    if "AVORG" not in cache:
        try:
            cache["AVORG"] = {f["id"]: f["properties"] for f in json.loads(fetch("https://api.avalanche.org/v2/public/products/map-layer"))["features"]}
        except Exception as e:
            cache["AVORG"] = e
    if isinstance(cache["AVORG"], Exception):
        raise cache["AVORG"]
    p = cache["AVORG"].get(zone)
    if not p:
        raise ValueError(f"zone {zone} not on the avalanche.org map")
    tz = ZoneInfo(p.get("timezone") or "America/Denver")
    iso = lambda s: dt.datetime.fromisoformat(s).replace(tzinfo=tz).isoformat() if s else None
    level = p.get("danger_level") if isinstance(p.get("danger_level"), int) and p["danger_level"] > 0 else 0
    return {"level": level, "ratings": [{"level": level, "above": None, "below": None, "period": "all_day"}], "problems": [],
            "published": iso(p.get("start_date")), "from": iso(p.get("start_date")), "until": iso(p.get("end_date")),
            "provider": p.get("center") or "avalanche.org", "link": p.get("link") or "https://avalanche.org/", "kind": "forecast"}


def main():
    now = dt.datetime.now(dt.timezone.utc)
    # Services publish a few times a day: once an hour is enough, and it keeps the shared EAWS host from refusing us.
    if OUT.exists() and "--now" not in sys.argv:
        last = json.loads(OUT.read_text()).get("read")
        if last and now - dt.datetime.fromisoformat(last) < dt.timedelta(minutes=55):
            print("avalanche: read less than an hour ago, not due")
            return 0
    cache, out, failed = {}, {}, []
    for name, (src, region) in RESORTS.items():
        try:
            if src == "AVCAN":
                out[name] = avcan(*region)
                time.sleep(1)
            elif src == "JAN":
                out[name] = jan(region, now)
                time.sleep(1)
            elif src == "AVORG":
                out[name] = avorg(region, cache)
            else:
                # One read per service, a failure included: the eight Catalan resorts asking again for a
                # missing ES-CT bulletin got the host to refuse every later request (26 Dec 2026).
                if src not in cache:
                    try:
                        cache[src] = (json.loads(fetch("https://aws.slf.ch/api/bulletin/caaml/en/json"))["bulletins"]
                                      if src == "SLF" else eaws(src, now))
                    except Exception as e:
                        cache[src] = e
                    time.sleep(6)  # one service after another, gently: the shared host refuses a quick burst
                if isinstance(cache[src], Exception):
                    raise cache[src]
                b = pick(cache[src], region, now)
                if not b:
                    raise ValueError(f"region {region} not in the {src} bulletin")
                out[name] = caaml(b, src)
            out[name]["region"] = region if isinstance(region, str) else None
        except Exception as e:
            print(f"{name}: {type(e).__name__}: {e}", file=sys.stderr)
            failed.append(name)
    old = json.loads(OUT.read_text()) if OUT.exists() else {"resorts": {}}
    oldr = {n: old.get("regions", {}).get(b) if isinstance(b, str) else b for n, b in old["resorts"].items()}
    for name in failed:  # keep the last good bulletin; the app shows its validity time
        if oldr.get(name):
            out[name] = oldr[name]
    if out == oldr:
        old["read"] = now.replace(microsecond=0).isoformat()  # when the services were last asked
        OUT.write_text(json.dumps(old, ensure_ascii=False, indent=1) + "\n")
        print("avalanche: no change")
    else:
        # Resorts in one region share its bulletin: "resorts" names the key in "regions".
        regions, resorts = {}, {}
        for name, b in out.items():
            key = f"{RESORTS[name][0]}:{json.dumps(RESORTS[name][1])}"
            regions[key], resorts[name] = b, key
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_text(json.dumps({"checked": now.replace(microsecond=0).isoformat(), "read": now.replace(microsecond=0).isoformat(),
                                   "regions": regions, "resorts": resorts}, ensure_ascii=False, indent=1) + "\n")
        print(f"avalanche: {len(out)} resorts, {len(regions)} bulletins")
    if failed:
        print("failed: " + ", ".join(failed), file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
