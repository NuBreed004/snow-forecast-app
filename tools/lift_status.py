#!/usr/bin/env python3
"""Fetch lift and run status from resort operators' own public pages and write status/<id>.json.

Run by .github/workflows/lift-status.yml every 20 minutes. Standard library only.
Each source is read only in its own ski hours (07:00-19:30 in the resort's time zone),
one request at a time, a few seconds apart. `--all` reads every source now; `--only id,id` some.

Every provider gives the same shape:
  lifts: [{name, sector, kind, status, wait?}]   runs: [{name, sector, level, status}]
  status: OPEN | CLOSED | HOLD (stopped for now) | IN_PREVISION (opening soon) | OUT_OF_PERIOD | UNKNOWN
  level: green | blue | red | black | route | None
A section the resort withholds right now is null. A source that never lists runs leaves "runs" out.
A file is rewritten only when the status changes, so the repo gets a commit only then.
If a page cannot be read or parsed, the last good file stays and the run fails loudly.
"""
import argparse
import datetime as dt
import gzip
import html
import json
import pathlib
import re
import sys
import time
import urllib.request
from zoneinfo import ZoneInfo

import lift_history

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "status"
UA = "Mozilla/5.0 (compatible; snow-forecast-status/1.0)"
NONE = "none"  # the source has no list of this kind


def npy(slug, name):
    return {"resort": name, "provider": "npy", "operator": "N'PY", "url": f"https://www.n-py.com/fr/{slug}/infos-neige"}


# id -> source. index.html's LIVE table maps the app's resort names to these ids.
SOURCES = {
    "cauterets": npy("cauterets", "Cauterets"),
    "gourette": npy("gourette", "Gourette"),
    "grand-tourmalet": npy("grand-tourmalet", "Grand Tourmalet"),
    "luz-ardiden": npy("luz-ardiden", "Luz Ardiden"),
    "piau-engaly": npy("piau-engaly", "Piau-Engaly"),
    "peyragudes": npy("peyragudes", "Peyragudes"),
    "pierre-saint-martin": npy("pierre-saint-martin", "La Pierre Saint-Martin"),
    # Georgia: the state Mountain Trails Agency runs all five
    "gudauri": {"resort": "Gudauri", "provider": "mta", "operator": "Mountain Trails Agency", "url": "https://mta.ski/en/resorts/gudauri-kobi", "tz": "Asia/Tbilisi"},
    "bakuriani": {"resort": "Bakuriani", "provider": "mta", "operator": "Mountain Trails Agency", "url": "https://mta.ski/en/resorts/bakuriani", "tz": "Asia/Tbilisi"},
    "goderdzi": {"resort": "Goderdzi", "provider": "mta", "operator": "Mountain Trails Agency", "url": "https://mta.ski/en/resorts/goderdzi", "tz": "Asia/Tbilisi"},
    "hatsvali": {"resort": "Hatsvali", "provider": "mta", "operator": "Mountain Trails Agency", "url": "https://mta.ski/en/resorts/mestia", "area": "hatsvali", "tz": "Asia/Tbilisi"},
    "tetnuldi": {"resort": "Tetnuldi", "provider": "mta", "operator": "Mountain Trails Agency", "url": "https://mta.ski/en/resorts/mestia", "area": "tetnuldi", "tz": "Asia/Tbilisi"},
    "flachau": {"resort": "Snow Space Salzburg", "provider": "snowspace", "operator": "Snow Space Salzburg", "url": "https://www.snow-space.com/openlifts", "tz": "Europe/Vienna"},
    "st-anton": {"resort": "St. Anton am Arlberg", "provider": "arlberg", "operator": "Ski Arlberg", "url": "https://www.skiarlberg.at/de/st-anton/live-infos/anlagen", "region": 164, "tz": "Europe/Vienna"},
    "krvavec": {"resort": "Krvavec", "provider": "krvavec", "operator": "RTC Krvavec", "url": "https://www.rtc-krvavec.si/krvavec-live", "tz": "Europe/Ljubljana"},
    "zermatt": {"resort": "Zermatt", "provider": "zermatt", "operator": "Zermatt Bergbahnen", "url": "https://www.matterhornparadise.ch/en/information/lifts-and-pistes", "tz": "Europe/Zurich",
                "tabs": {"3000416": "Glacier Paradise – Schwarzsee", "3000415": "Sunnegga – Rothorn", "3000412": "Gornergrat", "3000414": "Breuil-Cervinia", "3000413": "Valtournenche"}},
    # Since 23 Dec 2026 the resort's lift page embeds a gelandemap.com map fed by yukiyama (ski area 229).
    "hakuba-happo": {"resort": "Hakuba Happo-one", "provider": "yukiyama", "operator": "Happo-one", "url": "https://www.happo-one.jp/en/gelande/lift-report/", "tz": "Asia/Tokyo",
                     "areas": {"229": None}},
    "niseko": {"resort": "Niseko United", "provider": "yukiyama", "operator": "Niseko United", "url": "https://www.niseko.ne.jp/en/niseko-lift-status/", "tz": "Asia/Tokyo",
               "areas": {"390": "Grand Hirafu", "379": "Hanazono", "394": "Niseko Village", "393": "Annupuri"}},
    # French Alps: Lumiplan's public interactive map, the one the resorts' own sites embed
    "val-d-isere": {"resort": "Val d'Isère", "provider": "lumiplay", "operator": "Val d'Isère (Lumiplan)", "url": "https://www.valdisere.com/live/plan-des-pistes/", "map": "Val-d-isere-Tignes", "area": "Val d'Isère", "tz": "Europe/Paris"},
    "tignes": {"resort": "Tignes", "provider": "lumiplay", "operator": "Tignes (Lumiplan)", "url": "https://www.tignes.net/live/ouverture-pistes-remontees", "map": "Val-d-isere-Tignes", "area": "Tignes", "tz": "Europe/Paris"},
    "les-arcs": {"resort": "Les Arcs", "provider": "lumiplay", "operator": "Les Arcs (Lumiplan)", "url": "https://www.lesarcs.com/fr/les-arcs-en-direct", "map": "Paradiski", "area": "Les Arcs", "tz": "Europe/Paris"},
    "la-plagne": {"resort": "La Plagne", "provider": "lumiplay", "operator": "La Plagne (Lumiplan)", "url": "https://www.la-plagne.com/", "map": "Paradiski", "area": "La Plagne", "tz": "Europe/Paris"},
    "megeve": {"resort": "Megève", "provider": "lumiplay", "operator": "Megève (Lumiplan)", "url": "https://www.megeve-tourisme.fr/", "map": "evasion-mont-blanc", "area": "Megève", "tz": "Europe/Paris"},
    "la-clusaz": {"resort": "La Clusaz", "provider": "lumiplay", "operator": "La Clusaz (Lumiplan)", "url": "https://www.laclusaz.com/", "map": "La-Clusaz-Manigod", "area": "La Clusaz", "tz": "Europe/Paris"},
    "saint-gervais": {"resort": "Saint-Gervais", "provider": "lumiplay", "operator": "Saint-Gervais (Lumiplan)", "url": "https://www.saintgervais.com/je-minforme/infos-station/plans-des-pistes/", "map": "evasion-mont-blanc", "area": "Saint Gervais", "tz": "Europe/Paris"},
    # Les Contamines' own page (lescontamines.net) has no Lumiplan embed; its tourist office site uses Lumiplan data, and the
    # Évasion Mont-Blanc map that Saint-Gervais and Megève embed carries it as an area.
    "les-contamines": {"resort": "Les Contamines", "provider": "lumiplay", "operator": "Les Contamines (Lumiplan)", "url": "https://www.lescontamines.net/ouverture.html", "map": "evasion-mont-blanc", "area": "Les Contamines", "tz": "Europe/Paris"},
    # Combloux embeds the Portes du Mont-Blanc map by id (Combloux, La Giettaz, Cordon); its sectors are just "lifts" and "runs".
    "combloux": {"resort": "Combloux", "provider": "lumiplay", "operator": "Portes du Mont-Blanc (Lumiplan)", "url": "https://www.combloux.com/profiter/ski/plan-pistes/", "map_id": "8bec5ac4-892a-4efc-8b18-49bd109b50ab", "sector": "Portes du Mont-Blanc", "tz": "Europe/Paris"},
    "le-grand-bornand": {"resort": "Le Grand-Bornand", "provider": "lumiplay", "operator": "Le Grand-Bornand (Lumiplan)", "url": "https://www.legrandbornand.com/ouvertures-des-pistes-et-remontees-mecaniques/", "map": "le-grand-bornand", "area": "Le Grand-Bornand", "tz": "Europe/Paris"},
    "les-saisies": {"resort": "Les Saisies", "provider": "lumiplan_bulletin", "operator": "Les Saisies (Lumiplan)", "url": "https://www.lessaisies.com/infos-live/", "station": "les-saisies", "tz": "Europe/Paris",
                    "sectors": ["Remontées Mécaniques", "Domaine Alpin"]},  # not the Nordic area's rope tow
    "valloire": {"resort": "Valloire", "provider": "lumiplay", "operator": "Valloire (Lumiplan)", "url": "https://www.valloire.net/profiter-de-valloire/le-ski/sur-les-pistes/ouverture-des-pistes/", "map": "valmeinier-valloire", "area": "Valloire", "tz": "Europe/Paris"},
    "valmeinier": {"resort": "Valmeinier", "provider": "lumiplay", "operator": "Valmeinier (Lumiplan)", "url": "https://www.valmeinier.com/pratique/plan-pistes/", "map_id": "7faeba8c-3285-422a-86b0-0f8d37c81c2e", "area": "Valmeinier", "tz": "Europe/Paris"},
    "les-sybelles": {"resort": "Les Sybelles", "provider": "lumiplay", "operator": "Les Sybelles (Lumiplan)", "url": "https://www.le-corbier.com/ouverture-enneigement-pistes/", "map": "les-sybelles", "tz": "Europe/Paris"},
    "puy-saint-vincent": {"resort": "Puy-Saint-Vincent", "provider": "lumiplay", "operator": "Puy-Saint-Vincent (Lumiplan)", "url": "https://www.puysaintvincent.com/conditions-de-ski-a-puy-saint-vincent/", "map": "Puy-Saint-Vincent", "sector": "Puy-Saint-Vincent", "tz": "Europe/Paris"},
    "le-devoluy": {"resort": "Le Dévoluy", "provider": "lumiplan_bulletin", "operator": "Le Dévoluy (Lumiplan)", "url": "https://www.ledevoluy.com/hiver/en-live/info-live/", "station": "super-devoluy", "tz": "Europe/Paris"},
    # Lumiplan's "report" page (lumiplay.link/report/<uuid>) that the resorts embed
    "flaine": {"resort": "Flaine", "provider": "lumiplay_report", "operator": "Flaine (Lumiplan)", "url": "https://www.flaine.com/meteo-ouverture/", "report": "0be0573e-cc49-441e-ad62-63f11ba5a4e6", "tz": "Europe/Paris"},
    "courmayeur": {"resort": "Courmayeur", "provider": "lumiplay_report", "operator": "Courmayeur Mont Blanc (Lumiplan)", "url": "https://www.courmayeur-montblanc.com/piste-impianti/situazione-live/", "report": "8fc5b81c-4c03-4c9b-8af8-a475e6a990ab", "locale": "it_IT", "tz": "Europe/Rome"},
    "courchevel": {"resort": "Courchevel", "provider": "3v", "operator": "Les 3 Vallées", "url": "https://www.les3vallees.com/fr/live/ouverture-des-pistes-et-remontees", "valley": "Vallée de Courchevel", "tz": "Europe/Paris"},
    "meribel": {"resort": "Méribel", "provider": "3v", "operator": "Les 3 Vallées", "url": "https://www.les3vallees.com/fr/live/ouverture-des-pistes-et-remontees", "valley": "Vallée de Méribel", "tz": "Europe/Paris"},
    "les-menuires": {"resort": "Les Menuires", "provider": "3v", "operator": "Les 3 Vallées", "url": "https://www.les3vallees.com/fr/live/ouverture-des-pistes-et-remontees", "valley": "Les Menuires - Saint-Martin", "tz": "Europe/Paris"},
    "val-thorens": {"resort": "Val Thorens", "provider": "3v", "operator": "Les 3 Vallées", "url": "https://www.les3vallees.com/fr/live/ouverture-des-pistes-et-remontees", "valley": "Val Thorens - Orelle", "tz": "Europe/Paris"},
    "montgenevre": {"resort": "Montgenèvre", "provider": "montgenevre", "operator": "Montgenèvre", "url": "https://montgenevre.com/hiver/en-direct/infos-neige", "sector": "MONTGENEVRE", "tz": "Europe/Paris"},
    "saint-lary": {"resort": "Saint-Lary", "provider": "altiservice", "operator": "Altiservice", "url": "https://www.altiservice.com/saint-lary/info-pistes", "tz": "Europe/Paris"},
    "font-romeu": {"resort": "Font-Romeu Pyrénées 2000", "provider": "altiservice", "operator": "Altiservice", "url": "https://www.altiservice.com/font-romeu-pyrenees-2000/info-pistes", "tz": "Europe/Paris"},
    "grandvalira": {"resort": "Grandvalira", "provider": "nevasa", "operator": "Grandvalira", "url": "https://www.grandvalira.com/ca/estacio/estat-de-pistes", "tz": "Europe/Andorra"},
    "pal-arinsal": {"resort": "Pal Arinsal", "provider": "nevasa", "operator": "Pal Arinsal", "url": "https://www.palarinsal.com/ca/estacio/comunicat-neu", "tz": "Europe/Andorra", "sectors": ["Pal", "Arinsal"]},
    "formigal": {"resort": "Formigal", "provider": "aramon", "operator": "Aramón", "url": "https://www.aramon.com/formigal-panticosa/partes/parteNieve", "tz": "Europe/Madrid",
                 # The report covers Formigal-Panticosa; Sabocos and Petrosos are Panticosa's sectors.
                 "sectors": ["Sextas-Tres Hombres", "Izas - Sarrios", "Anayet", "Portalet"]},
    "panticosa": {"resort": "Panticosa", "provider": "aramon", "operator": "Aramón", "url": "https://www.aramon.com/formigal-panticosa/partes/parteNieve", "tz": "Europe/Madrid",
                  "sectors": ["Sabocos", "Petrosos"]},
    "ordino-arcalis": {"resort": "Ordino Arcalís", "provider": "nevasa", "operator": "Ordino Arcalís", "url": "https://www.ordinoarcalis.com/ca/estacio/estat-de-pistes", "tz": "Europe/Andorra", "sectors": ["Ordino Arcalís"]},
}


# ---------- helpers ----------
_cache = {}


def fetch(url, data=None, headers=None, raw=False):
    if data is None and (url, raw) in _cache:
        return _cache[(url, raw)]
    body = _fetch(url, data, headers, raw)
    if data is None:
        _cache[(url, raw)] = body
    return body


def _fetch(url, data=None, headers=None, raw=False):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, **(headers or {})}, method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read()
    if body[:2] == b"\x1f\x8b":
        body = gzip.decompress(body)
    return body if raw else body.decode("utf-8", "replace")


def clean(name):
    name = html.unescape(re.sub(r"<[^>]+>", " ", name or ""))
    name = re.sub(r"\s+", " ", re.sub(r"'{2,}", "'", name)).strip()
    return nice_case(name) if name.isupper() and len(name) > 3 else name


SMALL = {"de", "du", "des", "la", "le", "les", "en", "et", "d", "l", "di", "del"}
CODES = {"TK", "TS", "TSF", "TSD", "TC", "TPH", "TR", "TB", "TCD", "TD", "TSDB"}


def nice_case(text):
    """'TSF4 COL DE LA LOZE' -> 'TSF4 Col de la Loze': lift-type codes stay, small words lower, the rest Capitalized."""
    out = []
    for n, w in enumerate(re.split(r"([\s/'’-]+)", text)):
        if not w or re.fullmatch(r"[\s/'’-]+", w):
            out.append(w)
        elif w in CODES or re.search(r"\d", w) or re.fullmatch(r"[IVX]+", w):
            out.append(w)
        elif n and w.lower() in SMALL:
            out.append(w.lower())
        else:
            out.append(w[:1] + w[1:].lower())
    return "".join(out)


def hhmm(text):
    """'8h-18h // Station 9h-17h30' -> '08:00–18:00 · Station 09:00–17:30'"""
    t = re.sub(r"\b(\d{1,2})h(\d{2})?", lambda h: f"{int(h.group(1)):02d}:{h.group(2) or '00'}", text.strip())
    return re.sub(r"\s*-\s*", "–", t).replace("//", "·") or None


def kind_of(text):
    """A lift kind from a type word or a lift's name, in any of the languages seen."""
    t = (text or "").lower()
    code = re.match(r"(tph|tsd|tsf|tcd|tc|ts|tk|tr|fun)\d*\b", t)
    if code:
        return {"tph": "Cable car", "tsd": "Detachable chairlift", "tsf": "Chairlift", "ts": "Chairlift", "tc": "Gondola", "tcd": "Gondola",
                "tk": "Drag lift", "tr": "Cable car", "fun": "Train"}[code.group(1)]
    for words, kind in [(("funitel", "3s", "téléphérique", "cable car", "cableway", "pendelbahn", "seilbahn", "tram", "aerial"), "Cable car"),
                        (("funicular", "funiculaire", "standseilbahn", "zahnrad", "railway", "train", "bahn gornergrat"), "Train"),
                        (("gondola", "télécabine", "telecabine", "gondel", "kabin", "ゴンドラ", "cabin"), "Gondola"),
                        (("detachable", "débrayable", "express quad", "6er", "8er", "šestsed", "kuppelbar"), "Detachable chairlift"),
                        (("chair", "télésiège", "sessel", "sedežnica", "quad", "pair", "triple", "クワッド", "ペア", "トリプル", "リフト"), "Chairlift"),
                        (("magic", "carpet", "tapis", "förderband", "trak", "conveyor"), "Magic carpet"),
                        (("rope", "fil neige"), "Rope tow"),
                        (("drag", "téléski", "skilift", "schlepp", "vlečnica", "t-bar", "platter", "poma", "button"), "Drag lift")]:
        if any(w in t for w in words):
            return kind
    return "Lift"


def local_iso(y, mo, d, h, mi, tz):
    return dt.datetime(int(y), int(mo), int(d), int(h), int(mi), tzinfo=ZoneInfo(tz)).isoformat()


# ---------- providers: each returns (lifts, runs, updated, station) ----------
def p_npy(src):
    page = fetch(src["url"], headers={"Accept-Language": "fr"})
    types = {"GONDOLA": "Gondola", "CABLE_CAR": "Cable car", "TRAM": "Cable car", "DETACHABLE_CHAIRLIFT": "Detachable chairlift",
             "CHAIRLIFT": "Chairlift", "SKI_LIFT": "Drag lift", "ROPE_TOW": "Rope tow", "MAGIC_CARPET": "Magic carpet"}
    status = {"OPEN": "OPEN", "CLOSED": "CLOSED", "DELAYED": "HOLD", "OUT_OF_PERIOD": "OUT_OF_PERIOD", "IN_PREVISION": "IN_PREVISION"}
    item = re.compile(r'\{"name":"[^"{}]+"(?:,"[A-Za-z]+":(?:"[^"{}]*"|-?\d+(?:\.\d+)?|null|true|false))*\}')
    lifts, runs, seen = [], [], set()
    for m in item.finditer(page.replace('\\"', '"')):
        o = json.loads(m.group(0))
        key = (o.get("name"), o.get("sector"), o.get("type"))
        if key in seen or o.get("status") not in status:
            continue
        seen.add(key)
        if o.get("type") in types:
            lift = {"name": clean(o["name"]), "sector": clean(o.get("sector")), "kind": types[o["type"]], "status": status[o["status"]]}
            if isinstance(o.get("waitingTimeInMinutes"), (int, float)):
                lift["wait"] = o["waitingTimeInMinutes"]
            lifts.append(lift)
        elif o.get("type") == "DOWNHILL":
            runs.append({"name": clean(o["name"]), "sector": clean(o.get("sector")), "level": (o.get("difficulty") or "").lower() or None,
                         "status": status[o["status"]]})
    text = html.unescape(re.sub(r"<[^>]+>", " ", page))
    months = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
    updated = None
    m = re.search(r"Dernière mise à jour le (\d{1,2}) (\w+) (\d{4}) à (\d{1,2}):(\d{2})", text)
    if m and m.group(2).lower() in months:
        updated = local_iso(m.group(3), months.index(m.group(2).lower()) + 1, m.group(1), m.group(4), m.group(5), "Europe/Paris")
    station = None
    m = re.search(r"Station</strong>.{0,300}?>(Ouverte|Fermée)</span></span><span[^>]*>([^<]*)<", page, re.S)
    if m:
        station = {"open": m.group(1) == "Ouverte", "hours": hhmm(m.group(2))}
    # A section the resort withholds shows "Info non disponible" in place of its heading.
    i = text.find("Remontées et pistes ouvertes")
    block = re.sub(r"\s+", " ", text[i:i + 6000]) if i >= 0 else ""
    blank = "Info non disponible" in block
    if not lifts and blank and "Remontées mécaniques" not in block:
        lifts = None
    if not runs and blank and "Piste de ski alpin" not in block:
        runs = None
    return lifts, runs, updated, station


def p_mta(src):
    page = fetch(src["url"])
    txt = "".join(json.loads(c) for c in re.findall(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)', page))
    key = '"operationalInventory":'
    inv, _ = json.JSONDecoder().raw_decode(txt[txt.index(key) + len(key):])
    levels = {"easy": "green", "medium": "blue", "difficult": "red", "black": "black", "ski-way": "route"}
    status = {"OPEN": "OPEN", "CLOSED": "CLOSED", "PAUSED": "HOLD", "ON_HOLD": "HOLD", "HOLD": "HOLD", "SUSPENDED": "HOLD"}
    lifts, runs, stamps = [], [], []
    for a in inv.get("assets", []):
        if src.get("area") and a.get("area") != src["area"]:
            continue
        st = status.get((a.get("effectiveStatus") or "").upper(), "UNKNOWN")
        sector = clean(a.get("area") or "").title() or None
        if a.get("lastVerifiedAt"):
            stamps.append(a["lastVerifiedAt"])
        if a.get("type") == "lift":
            lifts.append({"name": clean(a["name"]).title() if a["name"].isupper() else clean(a["name"]), "sector": sector,
                          "kind": kind_of(a.get("liftType")), "status": st})
        elif a.get("type") == "trail":
            runs.append({"name": clean(a["name"]), "sector": sector, "level": levels.get(a.get("difficulty")), "status": st})
    updated = max(stamps) if stamps else None
    if updated:
        updated = dt.datetime.fromisoformat(updated).isoformat()
    return lifts, runs, updated, None


def p_snowspace(src):
    page = fetch(src["url"])
    names = {m.group(1): clean(m.group(2)) for m in re.finditer(r'(?:href|aria-controls)="#?tab-pane-(\d+)"[^>]*>(.*?)</', page, re.S)}
    panes = [(m.start(), m.group(1)) for m in re.finditer(r'<div[^>]*class="[^"]*tab-pane[^"]*"[^>]*id="tab-pane-(\d+)"', page)]
    status = {"open": "OPEN", "closed": "CLOSED", "in_preparation": "IN_PREVISION"}
    levels = {"blue": "blue", "red": "red", "black": "black", "skiroute": "route"}
    lifts, runs = [], []
    for n, (start, pid) in enumerate(panes):
        part = page[start:panes[n + 1][0] if n + 1 < len(panes) else len(page)]
        heads = [(m.start(), clean(m.group(1))) for m in re.finditer(r"<h\d[^>]*>(.*?)</h\d>", part, re.S)]
        for m in re.finditer(r'lift-table-row">(.*?)(?=<div class="row[^"]*lift-table-row"|</section|$)', part, re.S):
            row = m.group(1)
            st = re.search(r"lift-status--([a-z_]+)", row)
            name = re.search(r'<div class="col(?:-md)?-5[^"]*">(.*?)</div>', row, re.S)
            if not st or not name:
                continue
            head = next((h for p, h in reversed(heads) if p < m.start()), "")
            item = {"name": clean(name.group(1)), "sector": names.get(pid), "status": status.get(st.group(1), "UNKNOWN")}
            if head.startswith("Lift"):
                item["kind"] = kind_of(item["name"])
                lifts.append(item)
            elif head.startswith("Piste"):
                lv = re.search(r"slope-type--([a-z]+)", row)
                item["level"] = levels.get(lv.group(1)) if lv else None
                runs.append(item)
    return lifts, runs, None, None


def p_arlberg(src):
    base = "https://www.skiarlberg.at/de/live-info/table/"
    hdr = {"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"}
    rows = lambda what, q: re.findall(r"<tr>\s*<td headers=\"liveInfoTable-name\">(.*?)</tr>",
                                      json.loads(fetch(f"{base}{what}?regionId={src['region']}&loadMore=1&orderState=ASC{q}", data=b"", headers=hdr))["html"], re.S)
    cell = lambda row, h: (re.search(rf'headers="liveInfoTable-{h}"[^>]*>(.*?)</td>', row, re.S) or [None, ""])[1]
    status = lambda t: {"offen": "OPEN", "geöffnet": "OPEN", "geschlossen": "CLOSED", "in vorbereitung": "IN_PREVISION"}.get(clean(t).lower(), "UNKNOWN")
    lifts = []
    for row in rows("lifts", ""):
        lifts.append({"name": clean(row.split("</td>")[0]), "sector": None, "kind": kind_of(clean(cell(row, "type"))), "status": status(cell(row, "state"))})
    time.sleep(2)
    levels = {"easy": "blue", "medium": "red", "hard": "black", "route": "route"}
    runs = []
    for row in rows("slopes", "&orderDifficulty=ASC"):
        lv = re.search(r"live-info-table__difficulty--([a-z]+)", row)
        runs.append({"name": clean(row.split("</td>")[0]), "sector": None, "level": levels.get(lv.group(1)) if lv else None, "status": status(cell(row, "state"))})
    return lifts, runs, None, None


def p_krvavec(src):
    data = {e["selector"]: e["values"] for e in json.loads(fetch("https://www.rtc-krvavec.si/krvavec-data.json"))}
    pick = lambda n, col: data.get(f"#progeinnaprave .faq-container .faq-item:nth-of-type({n}) .list-offer .list-offer-{col}", [])
    status = lambda v: "CLOSED" if "zaprto" in v.lower() or "close.png" in v else "OPEN" if "open.png" in v or re.search(r"\d:\d\d", v) else "UNKNOWN"
    levels = {"blue": "blue", "red": "red", "black": "black"}
    lifts = [{"name": clean(re.sub(r"<span.*?</span>", "", n, flags=re.S)), "sector": None, "kind": kind_of(clean(n)), "status": status(v)}
             for n, v in zip(pick(1, "first"), pick(1, "third:not(.th-right)"))]
    runs = []
    for n, v in zip(pick(2, "first"), pick(2, "third:not(.th-right)")):
        lv = re.search(r'class="(\w+)-circle"', n)
        num = re.search(r"<p>([^<]*)</p>", n)
        runs.append({"name": clean((num.group(1) + " " if num else "") + re.sub(r"<span.*?</span>", "", n, flags=re.S)), "sector": None,
                     "level": levels.get(lv.group(1)) if lv else None, "status": status(v)})
    updated = None
    note = " ".join(data.get(".live-header-note i span", []))
    m = re.search(r"(\d{1,2})\.\s*(\w+)\.?\s*(\d{4}),?\s*(\d{1,2}):(\d{2})", note)
    months = ["jan", "feb", "mar", "apr", "maj", "jun", "jul", "avg", "sep", "okt", "nov", "dec"]
    if m and m.group(2)[:3].lower() in months:
        updated = local_iso(m.group(3), months.index(m.group(2)[:3].lower()) + 1, m.group(1), m.group(4), m.group(5), src["tz"])
    return lifts, runs, updated, None


def p_zermatt(src):
    lifts, runs, stamps = [], [], []
    icons = {"9": "Gondola", "281": "Cable car", "3": "Chairlift"}
    by_name = {"Zermatt - Sunnegga": "Train", "Leisee-Shuttle": "Train", "Zermatt - Riffelalp": "Train", "Riffelalp - Riffelberg": "Train",
               "Riffelberg - Rotenboden": "Train", "Rotenboden - Gornergrat": "Train", "Sunnegga - Blauherd": "Gondola",
               "Blauherd - Rothorn": "Cable car", "Gant - Hohtälli": "Cable car", "Breuil-Cervinia - Plan Maison": "Gondola",
               "Cime Bianche Laghi - Plateau Rosa": "Cable car"}
    levels = {"text-primary": "blue", "text-danger": "red", "text-dark": "black", "text-black": "black", "text-warning": "route"}
    for n, (tab, sector) in enumerate(src["tabs"].items()):
        if n:
            time.sleep(2)
        frag = json.loads(fetch(f"https://www.matterhornparadise.ch/en/facility-tab?tab={tab}&date="))["html"]
        for block in frag.split("facilities-collapse-item__header d-none d-md-grid")[1:]:
            name, text = re.search(r'item__name">(.*?)</span>', block, re.S), re.search(r'item__text">(.*?)</span>', block[:2000], re.S)
            icon = re.search(r"icon-facilities-(\d+)", block[:600])
            if not name:
                continue
            name = clean(name.group(1))
            lifts.append({"name": name, "sector": sector, "kind": icons.get(icon.group(1) if icon else "") or by_name.get(name) or kind_of(name),
                          "status": {"open": "OPEN", "closed": "CLOSED"}.get(clean(text.group(1)).lower() if text else "", "UNKNOWN")})
        for m in re.finditer(r'<li class="facilities-pist-item[^"]*">(.*?)</li>', frag, re.S):
            li = m.group(1)
            spans = [clean(s) for s in re.findall(r'<span class="(?:pe-2 text-nowrap|font-default-bold pe-2)">(.*?)</span>', li, re.S)]
            st = re.search(r'facilities-collapse-item__text[^"]*">(.*?)</span>', li, re.S)
            col = re.search(r"icon-slope (text-[a-z]+)", li)
            word = clean((re.search(r'hyphenate">(.*?)</span>', li, re.S) or [None, ""])[1]).lower()
            level = "black" if "difficult slope" in word and "medium" not in word else levels.get(col.group(1)) if col else None
            if "freeride" in word or "itinerary" in word or "route" in word:
                level = "route"
            runs.append({"name": " ".join(spans), "sector": sector, "level": level,
                         "status": {"open": "OPEN", "closed": "CLOSED"}.get(clean(st.group(1)).lower() if st else "", "UNKNOWN")})
        m = re.search(r"Last update:?\s*(?:<[^>]+>\s*)*(\d{2})\.(\d{2})\.(\d{4})\s*-\s*(\d{1,2}):(\d{2})", frag)
        if m:
            stamps.append(local_iso(m.group(3), m.group(2), m.group(1), m.group(4), m.group(5), src["tz"]))
    return lifts, runs, max(stamps) if stamps else None, None


def p_yukiyama(src):
    lifts, stamps = [], []
    status = {"OPERATING": "OPEN", "OPEN": "OPEN", "RUNNING": "OPEN", "TODAY_CLOSED": "CLOSED", "CLOSED": "CLOSED",
              "SUSPENDED": "HOLD", "STOPPED": "HOLD", "PREPARING": "IN_PREVISION", "OUT_OF_SEASON": "OUT_OF_PERIOD"}
    for n, (area, sector) in enumerate(src["areas"].items()):
        if n:
            time.sleep(2)
        body = fetch(f"https://web-api.yukiyama.biz/web-api/latest-facility/backward?facilityType=lift&lang=en&skiareaId={area}", raw=True)
        data = json.loads(gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body)
        for r in data["results"]:
            st = status.get(r.get("status"), "UNKNOWN")
            # A lift left "suspended" for more than a day is not running at all, not briefly held.
            if st == "HOLD" and r.get("updateDate") and dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(r["updateDate"].replace("Z", "+00:00")) > dt.timedelta(days=1):
                st = "CLOSED"
            if st == "UNKNOWN":
                print(f"  yukiyama: unseen status {r.get('status')!r}", file=sys.stderr)
            lifts.append({"name": clean(r["name"]), "sector": sector, "kind": kind_of(r["name"]), "status": st})
            if r.get("updateDate"):
                stamps.append(r["updateDate"])
    updated = max(stamps) if stamps else None
    if updated:
        updated = dt.datetime.fromisoformat(updated.replace("Z", "+00:00")).replace(microsecond=0).isoformat()
    return lifts, NONE, updated, None


LP_STATUS = {"OPEN": "OPEN", "CLOSED": "CLOSED", "CLOSED_CONTEST": "CLOSED", "FORECAST": "IN_PREVISION", "DELAYED": "HOLD", "OUT_OF_PERIOD": "OUT_OF_PERIOD"}
LP_KIND = {"GONDOLA": "Gondola", "CABRIOLET_GONDOLA": "Gondola", "TRAM": "Cable car", "FUNITEL": "Cable car", "FUNICULAR": "Train", "TRAIN": "Train",
           "DETACHABLE_CHAIRLIFT": "Detachable chairlift", "DETACHABLE_BUBBLE_CHAIRLIFT": "Detachable chairlift", "CHAIRLIFT": "Chairlift",
           "MAGIC_CARPET": "Magic carpet", "ROPE_TOW": "Rope tow", "SURFACE_LIFT": "Drag lift"}


def p_lumiplay(src):
    """Lumiplan's interactive map. `map` is its name, or `map_id` the id a resort embeds
    (lumiplay.link/application/interactive_map/<id>). `area` picks one resort of the map, a list
    picks several, none takes them all; `sector` puts every item under that one heading."""
    base = "https://public.lumiplay.link/interactive-map/v1/map/"
    mid = src.get("map_id") or json.loads(fetch(base + "name/" + src["map"]))["id"]
    static = json.loads(fetch(f"{base}{mid}/staticPoiData?lang=en"))
    time.sleep(2)
    dyn = {i["id"]: i for i in json.loads(fetch(f"{base}{mid}/dynamicPoiData?lang=en"))["items"]}
    area = src.get("area")
    areas = [area] if isinstance(area, str) else area
    picked = [r for r in static["resorts"] if not areas or (r.get("name") or "").strip() in areas]
    if not picked:
        raise ValueError(f"no resort {area!r} on the map")
    sector = {}
    for resort in picked:
        for sec in resort["sectors"]:
            for i in sec["itemIds"]:
                sector.setdefault(str(i), src.get("sector") or nice_case(clean(sec["name"]).upper()).rstrip(". "))
    lifts, runs = [], []
    for it in static["items"]:
        d = it.get("data") or {}
        if str(d.get("id")) not in sector:
            continue
        item = {"name": clean(d["name"]), "sector": sector[str(d["id"])],
                "status": LP_STATUS.get((dyn.get(d["id"]) or {}).get("openingStatus"), "UNKNOWN")}
        if d.get("type") == "LIFT":
            item["kind"] = LP_KIND.get(d.get("liftType")) or kind_of(item["name"])
            lifts.append(item)
        elif d.get("type") == "TRAIL" and d.get("trailType") == "DOWNHILL_SKIING":
            item["level"] = {"GREEN": "green", "BLUE": "blue", "RED": "red", "BLACK": "black"}.get(d.get("trailLevel"))
            runs.append(item)
    return lifts, runs, None, None

LB_KIND = {**LP_KIND, "COMBINED_CHAIR_GONDOLA_LIFT": "Gondola", "CHAIR_GONDOLA": "Gondola", "CABLE_CAR": "Cable car"}
LB_STATUS = {"opened": "OPEN", "closed": "CLOSED", "delayed": "DELAYED", "on_hold": "HOLD", "scheduled": "IN_PREVISION",
             "out_period": "OUT_OF_PERIOD"}
LB_LEVEL = {"GREEN": "green", "BLUE": "blue", "RED": "red", "BLACK": "black"}


def p_lumiplan_bulletin(src):
    """Lumiplan's snow bulletin (bulletinv3.lumiplan.pro), the HTML page resorts embed in an iframe.
    Cards per sector, each with "Remontées Mécaniques" and "Pistes et activités" lists; every item has a
    type icon (image/type/CHAIRLIFT.svg, DOWNHILL_SKIING_RED.svg...), its hours and a state icon
    (image/etats/lp_runway_trail_<state>.svg). Its "Mis à jour" line is the page's render time: no update time."""
    url = src.get("bulletin") or f"https://bulletinv3.lumiplan.pro/bulletin.php?station={src['station']}&lang=fr&isSoir=false"
    page = fetch(url)
    lifts, runs, spans = [], [], []
    for card in page.split('<div class="meteo_card">')[1:]:
        head = re.search(r'bloc_title_text">(.*?)</h2>', card, re.S)
        sector = clean(head.group(1)) if head else None
        if src.get("sectors") and sector not in src["sectors"]:
            continue
        for block in card.split('<div class="POI_title">')[1:]:
            title = clean(re.search(r'class="title">(.*?)</div>', block, re.S).group(1)) if 'class="title">' in block else ""
            if not (title.startswith("Remontées") or title.startswith("Pistes")):
                continue
            for item in block.split('<div class="POI_info">')[1:]:
                typ = re.search(r'image/type/([A-Z_]+)\.svg" class="img_type"', item)
                name = re.search(r'<span class="nom">(.*?)</span>', item, re.S)
                st = re.search(r'lp_runway_trail_([a-z_]+)\.svg', item)
                if not (typ and name and st):
                    continue
                entry = {"name": clean(name.group(1)), "sector": sector, "status": LB_STATUS.get(st.group(1), "UNKNOWN")}
                typ = typ.group(1)
                if title.startswith("Remontées"):
                    entry["kind"] = LB_KIND.get(typ) or kind_of(entry["name"])
                    lifts.append(entry)
                    hours = re.search(r'<div class="heure">(.*?)</div>', item, re.S)
                    if hours and entry["status"] != "OUT_OF_PERIOD":
                        spans += re.findall(r"(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})", clean(hours.group(1)))
                elif typ.startswith("DOWNHILL_SKIING"):
                    entry["level"] = LB_LEVEL.get(typ.rsplit("_", 1)[-1])
                    runs.append(entry)
    station = None
    if lifts:
        # No resort-level state on the page: in season while any lift is not out of period; hours from the lifts'.
        station = {"open": any(x["status"] != "OUT_OF_PERIOD" for x in lifts), "hours": None}
        if spans:
            lo = min(int(a) * 60 + int(b) for a, b, _, _ in spans)
            hi = max(int(c) * 60 + int(d) for _, _, c, d in spans)
            station["hours"] = f"{lo // 60:02d}:{lo % 60:02d}–{hi // 60:02d}:{hi % 60:02d}"
    return lifts, runs, None, station


def p_3v(src):
    page = fetch(src["url"])
    page = page[page.find("prl__state-title"):]
    tok = re.compile(r'class="prl__state-action-name"[^>]*>(?P<v>.*?)</|class="prl__state-table-action-name"[^>]*>(?P<c>.*?)</span>'
                     r'|<div class="prl__state-track-item">(?P<i>.*?)</div>', re.S)
    status = {"success": "OPEN", "error": "CLOSED", "warning": "IN_PREVISION", "disabled": "OUT_OF_PERIOD"}
    colours = {"#32A071": "green", "#00A0FF": "blue", "#D71B0D": "red", "#000": "black", "#000000": "black"}
    valley = cat = None
    lifts, runs = [], []
    for m in tok.finditer(page):
        if m.group("v") is not None:
            valley = clean(re.sub(r"<svg.*?</svg>", "", m.group("v"), flags=re.S))
            continue
        if m.group("c") is not None:
            cat = clean(m.group("c"))
            continue
        if valley != src["valley"] or not cat or not (cat.startswith("Remontées") or cat.startswith("Pistes ski")):
            continue
        b = m.group("i")
        name = re.search(r'label-container">\s*<span>(.*?)</span>', b, re.S)
        st = re.search(r'class="tag tag--(\w+)"', b)
        if not name:
            continue
        item = {"name": clean(name.group(1)).rstrip("."), "sector": None, "status": status.get(st.group(1) if st else "", "UNKNOWN")}
        if cat.startswith("Remontées"):
            item["kind"] = kind_of(item["name"])
            lifts.append(item)
        else:
            col = re.search(r'<circle[^>]*fill="(#[0-9A-Fa-f]+)"', b)
            item["level"] = colours.get(col.group(1).upper() if col else "")
            runs.append(item)
    return lifts, runs, None, None


def p_montgenevre(src):
    page = fetch(src["url"])
    start = next(m.end() for m in re.finditer(r"<summary>(.*?)</summary>", page) if clean(m.group(1)).upper() == src["sector"])
    end = page.find("<summary>", start)
    part = page[start:end]
    status = {"ouvert": "OPEN", "fermé": "CLOSED", "devrait ouvrir": "IN_PREVISION", "hors période": "OUT_OF_PERIOD"}
    word = lambda b: status.get(clean(re.sub(r"<svg.*?</svg>", "", re.search(r'class="status">(.*?)</div>', b, re.S).group(1), flags=re.S)).lower(), "UNKNOWN")
    sector = src["resort"]
    lifts = [{"name": clean(m.group(2)), "sector": sector, "kind": kind_of(m.group(2)), "status": word(m.group(1))}
             for m in re.finditer(r'<li class="lift-infos">(.*?lift-name">(.*?)</div>.*?)</li>', part, re.S)]
    runs = [{"name": clean(m.group(3)), "sector": sector, "level": {"v": "green", "b": "blue", "r": "red", "n": "black"}.get(m.group(2)), "status": word(m.group(1))}
            for m in re.finditer(r'<li class="slopes-infos">(.*?difficulty-(\w).*?slope-name">(.*?)</div>.*?)</li>', part, re.S)]
    t = re.search(r'last-update-value">(\d+)/(\d+)/(\d+) (\d+)h(\d*)', page)
    updated = local_iso(2000 + int(t.group(3)) % 100, int(t.group(2)), int(t.group(1)), int(t.group(4)), int(t.group(5) or 0), src["tz"]) if t else None
    return lifts, runs, updated, None


def p_altiservice(src):
    page = fetch(src["url"])
    colours = {"#3AAA35": "green", "#0000FF": "blue", "#E30613": "red", "#000000": "black", "#000": "black"}
    status = {"open": "OPEN", "closed": "CLOSED", "opening": "IN_PREVISION", "should-open": "IN_PREVISION"}
    lifts, runs = [], []
    for block in page.split('<div class="selector-item">')[1:]:
        sector = clean(re.search(r"<h2>(.*?)</h2>", block, re.S).group(1))
        if re.search(r"nordi|piéton|pieton|fond|givr|luge|rando|glisse", sector, re.I):
            continue
        left, _, right = block.partition('class="right-section"')
        for part, out in ((left, runs), (right, lifts)):
            for w in part.split('class="result-wrapper')[1:]:
                name, st = re.search(r'class="name">(.*?)</div>', w, re.S), re.search(r'class="status ([\w-]+)"', w)
                if not name:
                    continue
                item = {"name": clean(name.group(1)).rstrip("."), "sector": sector, "status": status.get(st.group(1) if st else "", "UNKNOWN")}
                if out is lifts:
                    item["kind"] = kind_of(item["name"])
                else:
                    fill = re.search(r'fill="(#[0-9A-Fa-f]+)"', w)
                    item["level"] = colours.get(fill.group(1).upper() if fill else "")
                out.append(item)
    t = re.search(r"Dernière mise à jour</label>\s*<p>(\d+)/(\d+)/(\d+) (\d+):(\d+)", page)
    updated = local_iso(int(t.group(3)), int(t.group(2)), int(t.group(1)), int(t.group(4)), int(t.group(5)), src["tz"]) if t else None
    return lifts, runs, updated, None


NV_KIND = {"telecabina": "Gondola", "telecadira": "Chairlift", "telesquí": "Drag lift", "telecorda": "Rope tow", "tapís": "Magic carpet", "telefèric": "Cable car"}
NV_LEVEL = {"verda": "green", "blava": "blue", "vermella": "red", "negra": "black"}


def p_nevasa(src):
    """Grandvalira Resorts' sites (Grandvalira, Pal Arinsal, Ordino Arcalis) share one Drupal template."""
    page = fetch(src["url"])
    marks = [(m.start(), m.group(1)) for m in re.finditer(r'id="facilities-progress_([\w-]+)"', page)]
    if not marks:
        raise ValueError("no sector counters")
    status = {"obert": "OPEN", "parcialment obert": "OPEN", "tancat": "CLOSED", "previsió d'obertura": "IN_PREVISION", "en manteniment": "HOLD"}
    lifts, runs, seen = [], [], set()
    for m in re.finditer(r'<div class="badge [^"]*">\s*<span class="badge__label">(.*?)</span>(.*?)</div>', page[marks[0][0]:], re.S):
        labels = re.findall(r'aria-label="([^"]*)"', m.group(2))
        if not labels or " - " not in labels[-1]:
            continue
        what, st = (x.strip() for x in html.unescape(labels[-1]).split(" - ", 1))
        n = sum(p <= marks[0][0] + m.start() for p, _ in marks) - 1
        sector = src["sectors"][min(n, len(src["sectors"]) - 1)] if src.get("sectors") else marks[n][1].replace("-", " ").title().replace(" De ", " de ").replace(" La ", " la ")
        name = clean(m.group(1))
        item = {"name": name, "sector": sector, "status": status.get(st.lower(), "UNKNOWN")}
        if what.lower().startswith("pista"):
            item["level"] = NV_LEVEL.get(what.split()[-1].lower())
            runs.append(item)
        elif (name, sector) not in seen:
            seen.add((name, sector))
            kind = NV_KIND.get(what.lower()) or kind_of(name)
            item["kind"] = "Detachable chairlift" if kind == "Chairlift" and name.upper().startswith("TSD") else kind
            lifts.append(item)
    t = re.search(r"actualització: [^,]*, (\d+)/(\d+)/(\d+) - (\d+):(\d+)", page)
    updated = local_iso(int(t.group(3)), int(t.group(2)), int(t.group(1)), int(t.group(4)), int(t.group(5)), src["tz"]) if t else None
    return lifts, runs, updated, None


AR_KIND = {"ts": "Chairlift", "tsd": "Detachable chairlift", "tq": "Drag lift", "tc": "Gondola", "tf": "Cable car",
           "ct": "Magic carpet", "tcu": "Rope tow"}
AR_LEVEL = {"verde": "green", "azul": "blue", "roja": "red", "negra": "black", "itinerario": "route"}
AR_STATUS = {"open": "OPEN", "warning": "OPEN", "close": "CLOSED", "process": "IN_PREVISION"}
ES_MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def p_aramon(src):
    """Aramón's snow report (Formigal): sectors, each with a list of runs and a list of lifts."""
    page = fetch(src["url"])
    start = page.find("sectors__content")
    if start < 0:
        raise ValueError("no sectors")
    lifts, runs = [], []
    for part in page[start:].split('<span class="section-faqs__question">')[1:]:
        sector = clean(html.unescape(part[:part.find("<")]))
        if src.get("sectors") and sector not in src["sectors"]:
            continue
        for block in part.split('<p class="score-list__title">')[1:]:
            title = block[:block.find("<")].strip().lower()
            for item in block.split('<div class="score-item">')[1:]:
                m = re.search(r'<span class="score-item__text">([^<]*)</span>\s*<div class="tag-legend tag-legend--(\w+)">.*?'
                              r'<span class="tag-legend__value-text">\s*([^<]*?)\s*</span>', item, re.S)
                if not m:
                    continue
                name, st, what = clean(html.unescape(m.group(1))), m.group(2), m.group(3).strip().lower()
                entry = {"name": name, "sector": sector, "status": AR_STATUS.get(st, "UNKNOWN")}
                if title == "pistas":
                    entry["level"] = AR_LEVEL.get(what)
                    runs.append(entry)
                elif title == "remontes":
                    entry["kind"] = AR_KIND.get(what) or kind_of(name)
                    lifts.append(entry)
    t = re.search(r"Emitido a las (\d{1,2}):(\d{2}) h del (\d{1,2}) de (\w+) de (\d{4})", page)
    updated = local_iso(t.group(5), ES_MONTHS.index(t.group(4).lower()) + 1, t.group(3), t.group(1), t.group(2), src["tz"]) \
        if t and t.group(4).lower() in ES_MONTHS else None
    # After the lifts close the page turns into the opening plan for the next day.
    if updated and re.search(r"Previsi[oó]n de apertura para ma[nñ]ana", page):
        src["_plan_for"] = (dt.date.fromisoformat(updated[:10]) + dt.timedelta(days=1)).isoformat()
    return lifts, runs, updated, None


def p_lumiplay_report(src):
    """Lumiplan's "report" bulletin, the page resorts embed as lumiplay.link/report/<uuid>; its own script
    reads this JSON. POI section: resorts > sectors > pois (SKI_LIFT, TRAIL, LINK) > items with openingStatus.
    Links between areas are left out. No update time in the data."""
    doc = json.loads(fetch(f"https://public.lumiplay.link/bulletin/v1/bulletin/{src['report']}?locale={src.get('locale', 'fr_FR')}"))
    lifts, runs = [], []
    for section in doc.get("sections") or []:
        if section.get("type") != "POI":
            continue
        for resort in section.get("resorts") or []:
            for sec in resort.get("sectors") or []:
                name = nice_case(clean(sec.get("name") or "").upper()).rstrip(". ")
                if src.get("sectors") and name not in src["sectors"]:
                    continue
                for poi in sec.get("pois") or []:
                    for it in poi.get("items") or []:
                        item = {"name": clean(it.get("name")), "sector": name, "status": LP_STATUS.get(it.get("openingStatus"), "UNKNOWN")}
                        if poi.get("type") == "SKI_LIFT":
                            item["kind"] = LB_KIND.get(it.get("liftType")) or kind_of(item["name"])
                            lifts.append(item)
                        elif poi.get("type") == "TRAIL" and it.get("trailType") == "DOWNHILL_SKIING":
                            item["level"] = LB_LEVEL.get(it.get("trailLevel"))
                            runs.append(item)
    return lifts, runs, None, None


PROVIDERS = {"npy": p_npy, "mta": p_mta, "snowspace": p_snowspace, "arlberg": p_arlberg, "krvavec": p_krvavec,
             "zermatt": p_zermatt, "yukiyama": p_yukiyama, "lumiplay": p_lumiplay, "3v": p_3v,
             "montgenevre": p_montgenevre, "altiservice": p_altiservice, "nevasa": p_nevasa,
             "aramon": p_aramon, "lumiplan_bulletin": p_lumiplan_bulletin,
             "lumiplay_report": p_lumiplay_report}


def in_hours(src, now):
    local = now.astimezone(ZoneInfo(src.get("tz", "Europe/Paris")))
    return dt.time(7, 0) <= local.time() <= dt.time(19, 30)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="read every source now, in or out of its ski hours")
    ap.add_argument("--only", help="comma-separated source ids")
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc)
    pick = args.only.split(",") if args.only else list(SOURCES)
    failed, first, seen = [], True, {}
    history, history_changed = lift_history.load(), False
    for rid in pick:
        src, path = SOURCES[rid], OUT / f"{rid}.json"
        if not args.all and not args.only and path.exists() and not in_hours(src, now):
            continue
        if not first:
            time.sleep(3)  # one page at a time, gently
        first = False
        try:
            lifts, runs, updated, station = PROVIDERS[src["provider"]](src)
            # An empty list that the resort does not mark as withheld means the page changed.
            if lifts == [] or runs == []:
                raise ValueError(f"{len(lifts or [])} lifts and {len(runs or []) if runs != NONE else '-'} runs found: the page changed")
        except Exception as e:  # keep the last good file
            print(f"{rid}: {type(e).__name__}: {e}", file=sys.stderr)
            failed.append(rid)
            continue
        doc = {"resort": src["resort"], "operator": src["operator"], "source": src["url"], "updated": updated,
               "station": station, "lifts": lifts, "tz": src.get("tz", "Europe/Paris")}
        if runs != NONE:
            doc["runs"] = runs
        plan = src.pop("_plan_for", None)  # the report is the opening plan for that day, not the state now
        if plan:
            doc["plan_for"] = plan

        seen[rid] = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
        if lift_history.update(history, rid, doc, dt.datetime.now(dt.timezone.utc), doc["tz"]):
            history_changed = True
        old = json.loads(path.read_text()) if path.exists() else None
        if old and {k: v for k, v in old.items() if k != "checked"} == doc:
            print(f"{rid}: no change")
            continue
        # The time we first saw this state: what the app shows when the source gives no time of its own.
        doc["checked"] = now.replace(microsecond=0).isoformat()
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
        said = lambda a, what: f"{sum(x['status'] == 'OPEN' for x in a)}/{len(a)} {what} open" if a else f"no {what} report"
        print(f"{rid}: {said(lifts, 'lifts')}, {said(runs, 'runs') if runs != NONE else 'no run list'}, updated {updated}")
    if history_changed:
        lift_history.save(history)
    # When we last read each source: the app shows it beside the resort's own report time.
    if seen:
        cpath = OUT / "checked.json"
        checked = json.loads(cpath.read_text()) if cpath.exists() else {}
        checked.update(seen)
        cpath.write_text(json.dumps(dict(sorted(checked.items())), indent=1) + "\n")
    if failed:
        print("failed: " + ", ".join(failed), file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
