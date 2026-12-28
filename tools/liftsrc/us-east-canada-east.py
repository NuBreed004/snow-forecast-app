# Eastern and midwestern USA, eastern Canada (lane us-east-canada-east).
# Runs inside tools/lift_status.py (see README.md here): fetch, clean, kind_of, NONE, SOURCES, PROVIDERS are in scope.

US_KIND = {"conveyor": "Magic carpet", "carpet": "Magic carpet", "tow": "Rope tow", "rope tow": "Rope tow", "handle tow": "Rope tow",
           "t-bar": "Drag lift", "j-bar": "Drag lift", "platter": "Drag lift", "gondola": "Gondola", "tram": "Cable car",
           "double": "Chairlift", "triple": "Chairlift", "quad": "Chairlift", "six": "Chairlift", "eight": "Chairlift",
           "express quad": "Detachable chairlift", "high speed quad": "Detachable chairlift", "high-speed quad": "Detachable chairlift",
           "express six": "Detachable chairlift", "bubble": "Detachable chairlift"}
US_LEVEL = {"green": "green", "beginner": "green", "easier": "green", "blue": "blue", "intermediate": "blue", "more difficult": "blue",
            "black": "black", "doubleblack": "black", "double black": "black", "advanced": "black", "expert": "black",
            "most difficult": "black", "experts only": "black", "extreme": "black"}


def us_kind(typ, name=""):
    t = (typ or "").strip().lower()
    k = US_KIND.get(t) or kind_of(t)
    if k == "Lift":
        k = US_KIND.get((name or "").strip().lower()) or kind_of(name)
    if k == "Lift" and re.search(r"\btow\b", f"{t} {name}", re.I):
        k = "Rope tow"
    if k == "Lift" and re.search(r"\bchondola\b", f"{t} {name}", re.I):
        k = "Gondola"
    if k == "Chairlift" and re.search(r"express|high.speed|bubble|detach|hsq", f"{t} {name}", re.I):
        k = "Detachable chairlift"
    return k


def us_level(text):
    return US_LEVEL.get(re.sub(r"[\s_-]+", " ", (text or "").strip().lower()).replace("double black", "doubleblack").replace("doubleblack", "double black")) \
        or US_LEVEL.get((text or "").strip().lower().replace(" ", ""))


# ---------- Vail Resorts: every resort site embeds the terrain report in its own page as FR.TerrainStatusFeed ----------
VAIL_STATUS = {"open": "OPEN", "closed": "CLOSED", "onhold": "HOLD", "hold": "HOLD", "scheduled": "IN_PREVISION", "delayed": "HOLD"}


def p_vail(src):
    """A Vail Resorts site's lift and terrain status page: the page carries the feed as `FR.TerrainStatusFeed = {...};`
    (twice: a first copy with numeric codes, then the one with names, which is read here)."""
    page = fetch(src["url"])
    marks = list(re.finditer(r"FR\.TerrainStatusFeed\s*=\s*", page))
    if not marks:
        raise ValueError("no TerrainStatusFeed in the page")
    feed, _ = json.JSONDecoder().raw_decode(page, marks[-1].end())
    lifts, runs = [], []
    for area in feed.get("GroomingAreas") or []:
        sector = clean(area.get("Name"))
        if "summer" in sector.lower():
            continue
        for l in area.get("Lifts") or []:
            st = VAIL_STATUS.get(str(l.get("Status", "")).lower().replace(" ", ""), "UNKNOWN")
            entry = {"name": clean(l.get("Name")), "sector": clean(l.get("Mountain")) or sector, "kind": us_kind(l.get("Type"), l.get("Name")), "status": st}
            if l.get("WaitTimeInMinutes") is not None and st == "OPEN":
                entry["wait"] = l["WaitTimeInMinutes"]
            lifts.append(entry)
        for r in area.get("Trails") or []:
            diff = str(r.get("Difficulty") or "")
            runs.append({"name": clean(r.get("Name")), "sector": sector,
                         "level": None if diff.lower() == "terrainpark" else us_level(diff),
                         "status": "OPEN" if r.get("IsOpen") else "CLOSED"})
    if not lifts and feed.get("Lifts"):
        for l in feed["Lifts"]:
            lifts.append({"name": clean(l.get("Name")), "sector": clean(l.get("Mountain")), "kind": us_kind(l.get("Type"), l.get("Name")),
                          "status": VAIL_STATUS.get(str(l.get("Status", "")).lower(), "UNKNOWN")})
    # feed["Date"] is when the page was rendered, not a report time: left out so the file changes only with the status.
    return lifts, runs or NONE, None, None


def vail(rid, name, domain, page="lift-and-terrain-status", tz="America/New_York"):
    SOURCES[rid] = {"resort": name, "provider": "vail", "operator": f"{name} (Vail Resorts)", "tz": tz,
                    "url": f"https://www.{domain}/the-mountain/mountain-conditions/{page}.aspx"}


# Vail Resorts' sites block automated reading (Akamai), so these stay off until that changes.
# vail("okemo", "Okemo Mountain", "okemo.com")
# vail("afton-alps", "Afton Alps", "aftonalps.com", tz="America/Chicago")
# vail("mount-snow", "Mount Snow", "mountsnow.com")
# vail("seven-springs", "Seven Springs Mountain Resort", "7springs.com")
# vail("stowe", "Stowe Mountain Resort", "stowe.com", page="terrain-and-lift-status")
# vail("wilmot", "Wilmot Mountain", "wilmotmountain.com", tz="America/Chicago")
# vail("mount-sunapee", "Mount Sunapee", "mountsunapee.com")
# vail("mad-river-mountain", "Mad River Mountain", "skimadriver.com")
# vail("mt-brighton", "Mt Brighton", "mtbrighton.com", tz="America/Detroit")
# vail("hunter", "Hunter Mountain", "huntermtn.com")
# vail("attitash", "Attitash Mountain Resort", "attitash.com")
# vail("wildcat", "Wildcat Mountain", "skiwildcat.com")
PROVIDERS["vail"] = p_vail


# ---------- Killington and Pico (POWDR): server-rendered lift and trail cards, one section per area ----------
def p_killington(src):
    page = re.sub(r"<svg.*?</svg>", "", fetch(src["url"]), flags=re.S)
    lifts, runs, area = {}, [], None
    status = {"open": "OPEN", "closed": "CLOSED", "hold": "HOLD", "on_hold": "HOLD", "scheduled": "IN_PREVISION", "expected": "IN_PREVISION"}
    for m in re.finditer(r'<span class="area-toggle-text">(.*?)</span>|<div class="item (lift|trail)-card[^"]*"([^>]*)>(.*?)(?=<div class="item (?:lift|trail)-card|<div class="area-section"|$)', page, re.S):
        if m.group(1) is not None:
            area = clean(m.group(1))
            continue
        attrs, body = m.group(3), m.group(4)
        a = dict(re.findall(r'data-([a-z-]+)="([^"]*)"', attrs))
        if m.group(2) == "lift":
            name = re.search(r'class="lift-name">(.*?)</div>', body, re.S)
            if not name:
                continue
            n = clean(name.group(1))
            st = status.get(a.get("lift-status", ""), "UNKNOWN")
            if n not in lifts or area:
                lifts[n] = {"name": n, "sector": area, "kind": us_kind(a.get("lift-type"), n), "status": st}
        else:
            if a.get("type") == "uphill_trail":
                continue
            name = re.search(r'class="trail-name">(.*?)(?:<button|</span>)', body, re.S)
            if not name:
                continue
            st = status.get(a.get("trail-status", ""), "UNKNOWN")
            if st == "CLOSED" and a.get("forecasted") == "1":
                st = "IN_PREVISION"
            runs.append({"name": clean(name.group(1)), "sector": area,
                         "level": None if a.get("type") == "terrain_park_trail" else us_level(a.get("difficulty")), "status": st})
    return list(lifts.values()), runs or NONE, None, None


SOURCES["killington"] = {"resort": "Killington Resort", "provider": "killington", "operator": "Killington Resort (POWDR)",
                         "url": "https://killington.com/lifts-and-trails-status", "tz": "America/New_York"}
SOURCES["pico"] = {"resort": "Pico Mountain Resort", "provider": "killington", "operator": "Pico Mountain (POWDR)",
                   "url": "https://picomountain.com/lifts-and-trails-status", "tz": "America/New_York"}
PROVIDERS["killington"] = p_killington


# ---------- MountainNews-style report feed (facilities.areas.area[].lifts.lift[] / trails.trail[]) ----------
# Boyne Resorts' sites load it as /api/reportpal?resortName=<code>&useReportPal=true; the same shape is what
# MountainNews (mtnpowder) feeds give other resorts.
MN_STATUS = {"open": "OPEN", "closed": "CLOSED", "on hold": "HOLD", "hold": "HOLD", "wind hold": "HOLD", "delayed": "HOLD",
             "expected": "IN_PREVISION", "scheduled": "IN_PREVISION", "opening soon": "IN_PREVISION", "anticipated": "IN_PREVISION",
             "scenic only": "OPEN", "uphill only": "CLOSED", "groomed": "OPEN", "out of season": "OUT_OF_PERIOD"}
MN_LEVEL = {"novice": "green", "beginner": "green", "easier": "green", "green": "green", "intermediate": "blue", "blue": "blue",
            "advanced": "black", "black": "black", "expert": "black", "double black": "black", "doubleblack": "black", "extreme": "black"}


def _mn_list(node, key):
    x = (node or {}).get(key)
    if isinstance(x, dict):
        x = x.get(key[:-1]) if key.endswith("s") else None
    return x if isinstance(x, list) else ([x] if isinstance(x, dict) else [])


def mn_report(d):
    lifts, runs = [], []
    for area in (d.get("facilities") or {}).get("areas", {}).get("area") or []:
        sector = clean(area.get("name"))
        if "uphill" in sector.lower():
            continue
        for l in _mn_list(area, "lifts"):
            st = MN_STATUS.get(str(l.get("status") or "").strip().lower(), "UNKNOWN")
            entry = {"name": clean(l.get("name")), "sector": sector, "kind": us_kind(l.get("type"), l.get("name")), "status": st}
            if st == "OPEN" and isinstance(l.get("skierWaitTime"), (int, float)):
                entry["wait"] = l["skierWaitTime"]
            lifts.append(entry)
        for t in _mn_list(area, "trails"):
            if t.get("uphill"):
                continue
            runs.append({"name": clean(t.get("name")), "sector": sector, "level": MN_LEVEL.get(str(t.get("difficulty") or "").lower()),
                         "status": MN_STATUS.get(str(t.get("status") or "").strip().lower(), "UNKNOWN")})
    ops = d.get("operations") or {}
    station = None
    if ops.get("resortStatus"):
        hours = "–".join(x for x in (ops.get("openTime"), ops.get("closeTime")) if x) or None
        station = {"open": str(ops["resortStatus"]).upper() == "OPEN", "hours": hours}
    updated = d.get("liftsUpdated") or d.get("updated")
    return lifts, runs or NONE, updated, station


def p_reportpal(src):
    return mn_report(json.loads(fetch(src["api"])))


def boyne(rid, name, domain, code, tz="America/New_York"):
    SOURCES[rid] = {"resort": name, "provider": "reportpal", "operator": f"{name} (Boyne Resorts)", "tz": tz,
                    "url": f"https://www.{domain}/mountain-report", "api": f"https://www.{domain}/api/reportpal?resortName={code}&useReportPal=true"}


boyne("sunday-river", "Sunday River", "sundayriver.com", "sr")
boyne("sugarloaf", "Sugarloaf", "sugarloaf.com", "sl")
boyne("loon", "Loon Mountain Resort", "loonmtn.com", "lm")
boyne("boyne-mountain", "Boyne Mountain", "boynemountain.com", "bm", tz="America/Detroit")
PROVIDERS["reportpal"] = p_reportpal


# ---------- Nashoba Valley: its own WordPress trail-map plugin, one <template data-info> per trail or lift ----------
def p_nashoba(src):
    page = fetch(src["url"])
    lifts, runs, seen = [], [], set()
    for tid, body in re.findall(r'<template data-info="([^"]+)">(.*?)</template>', page, re.S):
        if tid in seen:
            continue
        seen.add(tid)
        name = re.search(r"<h3>(.*?)</h3>", body, re.S)
        st = re.search(r"<strong>(.*?)</strong>", body, re.S)
        if not name or not st:
            continue
        n, status = clean(name.group(1)), MN_STATUS.get(clean(st.group(1)).lower(), "UNKNOWN")
        if "tubing" in n.lower():
            continue
        lt = re.search(r"Lift type:\s*([^<]+)", body)
        if lt:
            lifts.append({"name": n, "sector": None, "kind": us_kind(lt.group(1), n), "status": status})
        else:
            lv = re.search(r"Difficulty:\s*([^<]+)", body)
            runs.append({"name": n, "sector": None, "level": MN_LEVEL.get(lv.group(1).strip().lower()) if lv else None, "status": status})
    up = re.search(r"Last updated:\s*([A-Z][a-z]+ \d{1,2}, \d{4} \d{1,2}:\d{2} [ap]m)", page)
    updated = None
    if up:
        t = dt.datetime.strptime(up.group(1), "%B %d, %Y %I:%M %p")
        updated = t.replace(tzinfo=ZoneInfo(src["tz"])).isoformat()
    return lifts, runs or NONE, updated, None


SOURCES["nashoba"] = {"resort": "Nashoba Valley Ski Area", "provider": "nashoba", "operator": "Nashoba Valley Ski Area",
                      "url": "https://skinashoba.com/snow_report/", "tz": "America/New_York"}
PROVIDERS["nashoba"] = p_nashoba


# ---------- Holiday Valley: server-rendered snow report, one accordion per lift list / difficulty ----------
def p_holidayvalley(src):
    page = fetch(src["url"])
    icon = {"open": "OPEN", "groomed": "OPEN", "closed": "CLOSED", "hold": "HOLD", "onhold": "HOLD"}
    level = {"easiest": "green", "more difficult": "blue", "most difficult": "black", "expert": "black", "gladed": None, "terrain park": None}
    lifts, runs = [], []
    for part in re.split(r'class="label-accord">', page)[1:]:
        label = clean(part[:part.find("<")]).lower()
        if label.startswith("uphill"):
            continue
        for st, name in re.findall(r'<div class="grid-item">\s*<img class="status-icon" src="/Icons/sr-icons/(\w+)\.png"\s*/?>\s*([^<]+?)\s*(?:<img[^>]*>\s*)*</div>', part):
            n = clean(name)
            if label == "lifts":
                lifts.append({"name": n, "sector": None, "kind": us_kind("", n), "status": icon.get(st.lower(), "UNKNOWN")})
            elif not re.search(r"walking|cross country", n, re.I):
                runs.append({"name": n, "sector": None, "level": level.get(label), "status": icon.get(st.lower(), "UNKNOWN")})
    return lifts, runs or NONE, None, None


SOURCES["holiday-valley"] = {"resort": "Holiday Valley", "provider": "holidayvalley", "operator": "Holiday Valley",
                             "url": "https://www.holidayvalley.com/snow-report/", "tz": "America/New_York"}
PROVIDERS["holidayvalley"] = p_holidayvalley


# ---------- Pacific Group Resorts' WordPress theme (pgri): lift and run tables with data-title cells ----------
def p_pgri(src):
    page = re.sub(r"<noscript>.*?</noscript>", "", fetch(src["url"]), flags=re.S)
    icon = {"green": "green", "blue": "blue", "black": "black", "doubleblack": "black", "double-black": "black", "expert": "black"}
    lifts, runs, sector = [], [], None
    for m in re.finditer(r"<h5[^>]*>(.*?)</h5>|<tr>(.*?)</tr>", page, re.S):
        if m.group(1) is not None:
            sector = clean(m.group(1))
            continue
        row = m.group(2)
        cell = dict((k, v) for k, v in re.findall(r'<td data-title="([^"]*)"[^>]*>(.*?)</td>', row, re.S))
        stc = re.search(r'<td data-title="Status" class="([a-z -]+)"', row)
        st = {"open": "OPEN", "closed": "CLOSED", "hold": "HOLD", "on-hold": "HOLD", "scheduled": "IN_PREVISION"}.get((stc.group(1) if stc else "").strip(), "UNKNOWN")
        if "Lift Name" in cell:
            n = clean(cell["Lift Name"])
            lifts.append({"name": n, "sector": None, "kind": us_kind(clean(cell.get("Occupancy", "")) if not clean(cell.get("Occupancy", "")).isdigit() else "chair", n), "status": st})
        elif "Run Name" in cell and not re.search(r"mountain park|tubing", sector or "", re.I):
            lv = re.search(r"images/([a-z-]+)\.svg", cell.get("", ""))
            runs.append({"name": clean(cell["Run Name"]), "sector": sector, "level": icon.get(lv.group(1)) if lv else None, "status": st})
    up = re.search(r"Updated ([A-Z][a-z]+ \d{1,2}, \d{4} \d{1,2}:\d{2} [AP]M)", page)
    updated = dt.datetime.strptime(up.group(1), "%B %d, %Y %I:%M %p").replace(tzinfo=ZoneInfo(src["tz"])).isoformat() if up else None
    return lifts, runs or NONE, updated, None


SOURCES["wisp"] = {"resort": "Wisp Resort", "provider": "pgri_wisp", "operator": "Wisp Resort", "url": "https://www.wispresort.com/mountain-report-cams/", "tz": "America/New_York"}
PROVIDERS["pgri_wisp"] = p_pgri


# ---------- Cannon Mountain (NH state park): the report page's __NEXT_DATA__ carries lifts and trails ----------
def p_cannon(src):
    page = fetch(src["url"])
    d = json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S).group(1))["props"]["pageProps"]["data"]
    lifts = [{"name": clean(l.get("title")), "sector": None, "kind": us_kind("", l.get("title")),
              "status": MN_STATUS.get(str(l.get("liftStatus") or "").lower(), "UNKNOWN")}
             for e in d.get("trailsLiftsEntries") or [] for l in e.get("lifts") or []]
    level = {"greencircle": "green", "bluesquare": "blue", "blackdiamond": "black", "doubleblackdiamond": "black"}
    names = {"upper": "Upper Mountain", "tuckerbrook": "Tuckerbrook", "midMountain": "Mid Mountain", "front": "Front Five",
             "mittersill": "Mittersill", "glades": "Glades"}
    runs = []
    for key, entries in d.items():
        m = re.fullmatch(r"(\w+)TrailsFieldEntries", key)
        if not m:
            continue
        for t in entries or []:
            st = [s.lower() for s in t.get("trailStatus") or []]
            runs.append({"name": clean(t.get("title")), "sector": names.get(m.group(1), m.group(1)),
                         "level": level.get(str(t.get("difficulty") or "").lower()),
                         "status": "OPEN" if "open" in st else "HOLD" if "hold" in st else "CLOSED"})
    rep = (d.get("mountainReportEntries") or [{}])[0]
    return lifts, runs or NONE, rep.get("dateUpdated"), None


SOURCES["cannon"] = {"resort": "Cannon Mountain", "provider": "cannon", "operator": "Cannon Mountain (New Hampshire State Parks)",
                     "url": "https://www.cannonmt.com/mountain-report", "tz": "America/New_York"}
PROVIDERS["cannon"] = p_cannon


# ---------- Le Massif de Charlevoix: Drupal "remontées, pistes et damage" page, one <article> per lift or trail ----------
FR_STATUS = {"ouvert": "OPEN", "ouverte": "OPEN", "fermé": "CLOSED", "fermée": "CLOSED", "ferme": "CLOSED", "en attente": "HOLD",
             "arrêt temporaire": "HOLD", "ouverture prévue": "IN_PREVISION", "ouverture graduelle": "IN_PREVISION"}


def p_lemassif(src):
    page = fetch(src["url"])
    level = {"16": "green", "17": "blue", "18": "black", "19": "black"}
    lifts, runs, sector = [], [], None
    for m in re.finditer(r'<summary[^>]*>([^<]*)</summary>|<article[^>]*node--type-(lift|trail)[^>]*>(.*?)</article>', page, re.S):
        if m.group(1) is not None:
            sector = clean(m.group(1))
            continue
        body = m.group(3)
        name = re.search(r'<div class="m-t-0">(.*?)</div>', body, re.S)
        st = re.search(r'class="cell d-flex jc-center status[^"]*">\s*<div class="icon" title="([^"]+)"', body)
        if not name:
            continue
        status = FR_STATUS.get(clean(st.group(1)).lower(), "UNKNOWN") if st else "UNKNOWN"
        if m.group(2) == "lift":
            lifts.append({"name": clean(name.group(1)), "sector": None, "kind": us_kind("", name.group(1)), "status": status})
        elif sector and not re.search(r"randonn", sector, re.I):
            lv = re.search(r'level level-(\d+)"', body)
            runs.append({"name": clean(name.group(1)), "sector": sector, "level": level.get(lv.group(1)) if lv else None, "status": status})
    return lifts, runs or NONE, None, None


SOURCES["le-massif"] = {"resort": "Le Massif", "provider": "lemassif", "operator": "Le Massif de Charlevoix",
                        "url": "https://www.lemassif.com/fr/montagne/hiver/remontees-pistes-et-damage", "tz": "America/Toronto"}
PROVIDERS["lemassif"] = p_lemassif


# ---------- Smugglers' Notch: "facility-report" tables, one per mountain for lifts and for trails ----------
def p_smuggs(src):
    page = re.sub(r"<svg.*?</svg>", "", fetch(src["url"]), flags=re.S)
    lifts, runs = [], []
    for cap, table in re.findall(r"<caption>([^<]*)</caption>(.*?)</table>", page, re.S):
        cap = clean(cap)
        if "uphill" in cap.lower():
            continue
        sector = re.sub(r"\s+(Lifts|Trails)$", "", cap)
        for row in re.findall(r'<tr class="facility-report_item"[^>]*>(.*?)</tr>', table, re.S):
            name = re.search(r'facility-report_title">(.*?)</span>', row, re.S)
            st = re.search(r"--status --([a-z-]+)", row)
            if not name:
                continue
            status = {"open": "OPEN", "closed": "CLOSED", "hold": "HOLD", "on-hold": "HOLD", "expected": "IN_PREVISION", "scheduled": "IN_PREVISION"}.get(st.group(1) if st else "", "UNKNOWN")
            if cap.endswith("Lifts"):
                lifts.append({"name": clean(name.group(1)), "sector": sector, "kind": us_kind("", name.group(1)), "status": status})
            else:
                lv = re.search(r"--difficulty --([a-z-]+)", row)
                runs.append({"name": clean(name.group(1)), "sector": sector, "status": status,
                             "level": {"easy": "green", "intermediate": "blue", "advanced": "black", "expert": "black", "extreme": "black"}.get(lv.group(1) if lv else "")})
    return lifts, runs or NONE, None, None


SOURCES["smuggs"] = {"resort": "Smugglers' Notch Resort", "provider": "smuggs", "operator": "Smugglers' Notch Resort",
                     "url": "https://www.smuggs.com/conditions/winter-report/", "tz": "America/New_York"}
PROVIDERS["smuggs"] = p_smuggs


# ---------- Mad River Glen: snow report tables, green tick = open, cross = closed ----------
def p_madriverglen(src):
    page = fetch(src["url"])
    lifts, runs = [], []
    i, j = page.find("<h4>LIFTS</h4>"), page.find("<h4>TRAILS</h4>")
    if i < 0 or j < 0:
        raise ValueError("no LIFTS/TRAILS sections")
    tick = lambda row: "OPEN" if "green-thik" in row else "CLOSED" if "cros" in row else "UNKNOWN"
    for row in re.findall(r"<tr>(.*?)</tr>", page[i:j], re.S):
        cells = re.findall(r"<td>(.*?)</td>", row, re.S)
        if len(cells) >= 2 and clean(cells[0]):
            lifts.append({"name": clean(cells[0]), "sector": None, "kind": us_kind("", clean(cells[0])), "status": tick(cells[1])})
    sector = None
    level = {"greencircle": "green", "bluesquare": "blue", "blackdiamond": "black", "doubleblack": "black", "doubleblackdiamond": "black"}
    for m in re.finditer(r'<th style="border-top:none;">([^<]+)</th>|<tr>\s*<td>\s*(?:<img src="[^"]*/images/(\w+)\.gif"\s*/?>)?\s*([^<]+)</td>\s*<td>(.*?)</td>\s*</tr>', page[j:], re.S):
        if m.group(1):
            sector = clean(m.group(1))
        elif m.group(3) and clean(m.group(3)):
            runs.append({"name": clean(m.group(3)), "sector": sector, "level": level.get((m.group(2) or "").lower()), "status": tick(m.group(4))})
    return lifts, runs or NONE, None, None


# Mad River Glen: its report page changed layout on 28 Dec 2026; source off until the parser is fixed.
# SOURCES["mad-river-glen"] = {"resort": "Mad River Glen", "provider": "madriverglen", "operator": "Mad River Glen Cooperative",
#                              "url": "https://www.madriverglen.com/conditions/", "tz": "America/New_York"}
PROVIDERS["madriverglen"] = p_madriverglen


# ---------- Mount St. Louis Moonstone: "availability_list" tables, day tab only ----------
def p_mountstlouis(src):
    page = fetch(src["url"])
    lifts, runs = [], []
    level = {"easy": "green", "more difficult": "blue", "most difficult": "black", "expert": "black"}
    for tab in ("day-runs", "day-lifts"):
        i = page.find(f'<div id="{tab}"')
        if i < 0:
            raise ValueError(f"no {tab} tab")
        part = page[i:page.find('<div id="night-', i)]
        for label, table in re.findall(r"<h4>([^<]*)</h4>\s*<table[^>]*>(.*?)</table>", part, re.S):
            sector = re.sub(r"\s+(Slopes|Lifts)$", "", clean(label))
            for row in re.findall(r"<tr class\s*=\s*\"[^\"]*\">(.*?)</tr>", table, re.S):
                name = re.search(r'class\s*=\s*"title">(.*?)(?:<i |<span|</td>)', row, re.S)
                st = re.search(r'class\s*=\s*"status">([^<]*)<', row)
                if not name:
                    continue
                status = MN_STATUS.get(clean(st.group(1)).lower(), "UNKNOWN") if st else "UNKNOWN"
                if tab == "day-lifts":
                    lifts.append({"name": clean(name.group(1)), "sector": sector, "kind": us_kind("", name.group(1)), "status": status})
                else:
                    lv = re.search(r'<span class="sr-only">([^<]*)</span>\s*</td>\s*$', row.strip(), re.S)
                    runs.append({"name": clean(name.group(1)), "sector": sector, "level": level.get(clean(lv.group(1)).lower()) if lv else None, "status": status})
    return lifts, runs or NONE, None, None


SOURCES["mount-st-louis"] = {"resort": "Mount St. Louis Moonstone", "provider": "mountstlouis", "operator": "Mount St. Louis Moonstone",
                             "url": "https://www.mountstlouis.com/status/", "tz": "America/Toronto"}
PROVIDERS["mountstlouis"] = p_mountstlouis


# ---------- Saddleback: the report page loads the operator's own Netlify function, a Lumiplan-shaped JSON ----------
LUMI_STATUS = {"OPEN": "OPEN", "CLOSED": "CLOSED", "FORECAST": "IN_PREVISION", "DELAYED": "HOLD", "OUT_OF_PERIOD": "OUT_OF_PERIOD"}
LUMI_KIND = {"CHAIRLIFT": "Chairlift", "DETACHABLE_CHAIRLIFT": "Detachable chairlift", "SURFACE_LIFT": "Surface lift",
             "MAGIC_CARPET": "Magic carpet", "GONDOLA": "Gondola", "T_BAR": "T-bar", "ROPE_TOW": "Rope tow"}
LUMI_LEVEL = {"GREEN_CIRCLE": "green", "BLUE_SQUARE": "blue", "BLACK_DIAMOND": "black", "DOUBLE_BLACK_DIAMOND": "black"}


def p_saddleback(src):
    d = json.loads(fetch(src["api"]))["data"]
    stamps = []
    lifts = []
    for l in (d.get("lifts") or {}).values():
        stamps.append(l.get("lastModified") or "")
        lifts.append({"name": clean(l.get("name")), "sector": None,
                      "kind": LUMI_KIND.get(l.get("liftType")) or us_kind("", l.get("name")),
                      "status": LUMI_STATUS.get(l.get("openingStatus"), "UNKNOWN")})
    runs = []
    for group, items in (d.get("trailsSorted") or {}).items():
        if group == "uphill":
            continue
        for t in items or []:
            stamps.append(t.get("lastModified") or "")
            runs.append({"name": clean(t.get("name")), "sector": None, "level": LUMI_LEVEL.get(t.get("trailLevel")),
                         "status": LUMI_STATUS.get(t.get("openingStatus"), "UNKNOWN")})
    updated = max((s for s in stamps if s), default=None)
    return lifts, runs or NONE, updated, None


SOURCES["saddleback"] = {"resort": "Saddleback Mountain", "provider": "saddleback", "operator": "Saddleback Mountain",
                         "url": "https://www.saddlebackmaine.com/mountain-report/",
                         "api": "https://saddlebackapi.netlify.app/.netlify/functions/getAll", "tz": "America/New_York"}
PROVIDERS["saddleback"] = p_saddleback

# Off for now: answers 403 to GitHub's runners (Smugglers' Notch), 28 Dec 2026
for _k in ('smuggs',):
    SOURCES.pop(_k, None)
