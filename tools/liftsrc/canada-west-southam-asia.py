# Lane canada-west-southam-asia: western Canada, South America, Kazakhstan, Kyrgyzstan, Georgia.
# Runs inside tools/lift_status.py (see README.md here): fetch, clean, kind_of, local_iso, NONE and the p_* providers are in scope.

CA_TZ_ABBR = {"PST": "-08:00", "PDT": "-07:00", "MST": "-07:00", "MDT": "-06:00"}
CA_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]


def ca_stamp(text, tz):
    """'December 28th, 2026 8:31 AM MST' (or without the zone) -> ISO time."""
    m = re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})"
                  r"(?:\s+(?:at\s+)?(\d{1,2}):(\d{2})\s*([AaPp])\.?[Mm]\.?\s*([A-Z]{3})?)?", text or "")
    if not m:
        return None
    mo, d, y = CA_MONTHS.index(m.group(1).lower()) + 1, int(m.group(2)), int(m.group(3))
    if not m.group(4):
        return None
    h = int(m.group(4)) % 12 + (12 if m.group(6).lower() == "p" else 0)
    if m.group(7) in CA_TZ_ABBR:
        return f"{y:04d}-{mo:02d}-{d:02d}T{h:02d}:{m.group(5)}:00{CA_TZ_ABBR[m.group(7)]}"
    return local_iso(y, mo, d, h, m.group(5), tz)


# ---------- providers ----------
def p_bigwhite(src):
    """Big White's lift page: one panel per lift, its icon class (open_icon / closed_icon / slow_icon) is the status."""
    page = fetch(src["url"])
    status = {"open_icon": "OPEN", "closed_icon": "CLOSED", "slow_icon": "HOLD"}
    lifts = []
    for cls, name, txt in re.findall(r'<div class="small-12 columns (\w+_icon)">\s*<strong[^>]*>(.*?)</strong>(.*?)</div>', page, re.S):
        note = clean(re.sub(r"<i>.*", "", txt, flags=re.S)).lstrip("- ").strip()
        word = clean((re.search(r"<i>(.*?)</i>", txt, re.S) or [None, ""])[1]).lower()
        st = status.get(cls, "UNKNOWN")
        if st == "CLOSED" and ("opening" in word or "pending" in word):
            st = "IN_PREVISION" if "date to be confirmed" not in word else "CLOSED"
        lifts.append({"name": clean(name), "sector": None, "kind": kind_of(name), "status": st})
    if not lifts:
        raise ValueError("no lifts")
    m = re.search(r"Last Updated:\s*<strong>(.*?)</strong>", page)
    return lifts, NONE, ca_stamp(m.group(1), src["tz"]) if m else None, None


DOR_KIND = {"gondola": "Gondola", "tram": "Cable car", "carpet": "Magic carpet", "surface": "Drag lift", "t_bar": "Drag lift", "t-bar": "Drag lift",
            "rope_tow": "Rope tow", "platter": "Drag lift", "double": "Chairlift", "triple": "Chairlift", "quad": "Chairlift",
            "high_speed_quad": "Detachable chairlift", "six_person": "Detachable chairlift", "eight_person": "Detachable chairlift", "chondola": "Gondola"}
DOR_LEVEL = {"easiest": "green", "more_difficult": "blue", "most_difficult": "black", "extreme": "black", "double_black": "black",
             "freestyle_terrain": None, "N/A": None}
DOR_STATUS = {"open": "OPEN", "closed": "CLOSED", "hold": "HOLD", "on_hold": "HOLD", "wind_hold": "HOLD", "delayed": "HOLD",
              "expected": "IN_PREVISION", "scheduled": "IN_PREVISION", "opening_soon": "IN_PREVISION"}


def p_dor(src):
    """Resort sites built on the 'DOR' (daily operations report) API: api.<site>/api/v1/dor/drupal/lifts and /trails."""
    api = src["api"]
    seasons = {"winter", "all"}
    lifts, stamps = [], []
    for o in json.loads(fetch(api + "/lifts")):
        if o.get("season") not in seasons:
            continue
        stamps.append(o.get("updated") or 0)
        name = clean(o["name"])
        kind = DOR_KIND.get(o.get("type") or "", None) or kind_of(name)
        lifts.append({"name": name, "sector": clean((o.get("sector") or {}).get("name")) or None, "kind": kind,
                      "status": DOR_STATUS.get((o.get("status") or "").lower(), "UNKNOWN")})
    runs = []
    for o in json.loads(fetch(api + "/trails")):
        if o.get("season") not in seasons or o.get("type") != "alpine_trail" or o.get("include") is False:
            continue
        stamps.append(o.get("updated") or 0)
        runs.append({"name": clean(o["name"]), "sector": clean((o.get("sector") or {}).get("name")) or None,
                     "level": DOR_LEVEL.get(o.get("difficulty"), None), "status": DOR_STATUS.get((o.get("status") or "").lower(), "UNKNOWN")})
    if not lifts:
        raise ValueError("no lifts")
    updated = dt.datetime.fromtimestamp(max(stamps), ZoneInfo(src["tz"])).isoformat() if stamps and max(stamps) else None
    return lifts, runs or NONE, updated, None


PROVIDERS.update({"bigwhite": p_bigwhite, "dor": p_dor})

SOURCES.update({
    "big-white": {"resort": "Big White Ski Resort", "provider": "bigwhite", "operator": "Big White Ski Resort", "url": "https://www.bigwhite.com/lift-status-hours",
                  "tz": "America/Vancouver"},
    "silver-star": {"resort": "Silver Star Mountain Resort", "provider": "dor", "operator": "SilverStar Mountain Resort",
                    "url": "https://www.skisilverstar.com/the-mountain/weather-conditions/lift-trail-status/",
                    "api": "https://api.skisilverstar.com/api/v1/dor/drupal", "host": "api.skisilverstar.com", "tz": "America/Vancouver"},
})


def p_skibanff(src):
    """Banff Sunshine's lifts & trails report: Drupal 'node--type-lift' / 'node--type-trail' rows, the status in a visually-hidden span."""
    page = fetch(src["url"])
    status = {"open": "OPEN", "closed": "CLOSED", "standby": "HOLD", "on hold": "HOLD", "delayed": "HOLD", "scheduled": "IN_PREVISION", "expected": "IN_PREVISION"}
    levels = {"easiest": "green", "more difficult": "blue", "most difficult": "black", "experts only": "black"}
    lifts, runs, sector = [], [], None
    for part in re.split(r'(?=<summary)|(?=<div data-history-node-id="\d+" class="node node--type-)', page):
        if part.startswith("<summary"):
            sector = clean(re.sub(r"<summary[^>]*>", "", part.split("</summary>")[0]))
            continue
        m = re.match(r'<div data-history-node-id="\d+" class="node node--type-(lift|trail)', part)
        if not m:
            continue
        title = re.search(r'<div class="h4 m-0 title">(.*?)(?=<div class="(?:border-radius-full|f-icon icon-condition))', part, re.S)
        if not title:
            continue
        hidden = lambda cls: (re.search(cls + r'[^>]*>\s*<span class="visually-hidden">\s*([^<]*?)\s*<', part) or [None, ""])[1].lower()
        name = clean(re.sub(r'<div class="(?:f-icon icon-level|t-micetype)[^"]*">.*?</div>', " ", title.group(1), flags=re.S))
        st = status.get(hidden("icon-status"), "UNKNOWN")
        if m.group(1) == "lift":
            lifts.append({"name": name, "sector": None, "kind": kind_of(name), "status": st})
        else:
            runs.append({"name": name, "sector": sector, "level": levels.get(hidden("icon-level")), "status": st})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, runs or NONE, None, None


PROVIDERS.update({"skibanff": p_skibanff})
SOURCES.update({
    "banff-sunshine": {"resort": "Banff Sunshine Village", "provider": "skibanff", "operator": "Sunshine Village",
                       "url": "https://www.skibanff.com/the-mountain/mountain-report/lifts-trails-report", "tz": "America/Edmonton"},
})


def p_sunpeaks(src):
    """Sun Peaks' lifts & trail status page: <article class="node node-type-lift|trail ..."> rows; icon-open / icon-tick (groomed, open) / icon-close."""
    page = fetch(src["url"])
    levels = {"1": "green", "2": "blue", "3": "black", "4": "black", "6": "black"}
    sectors = {"tod-mountain": "Tod Mountain", "sundance": "Sundance", "mt-morrisey": "Mt. Morrisey", "orient-ridge": "Orient Ridge", "west-bowl": "West Bowl"}
    lifts, runs = [], []
    for typ, cls, body in re.findall(r'<article[^>]*class="node node-type-(lift|trail)([^"]*)"[^>]*>(.*?)</article>', page, re.S):
        name = clean((re.search(r'field--name-title[^>]*>(.*?)</span>', body, re.S) or [None, ""])[1])
        icons = re.findall(r'<span class="icon-([a-z_-]+)', body.split("row-cell status")[-1])
        st = "OPEN" if ("open" in icons or "tick" in icons) else "CLOSED" if "close" in icons else "UNKNOWN"
        if typ == "lift":
            lifts.append({"name": name, "sector": None, "kind": kind_of(name), "status": st})
        elif "sport-ski" in cls:
            lv = re.search(r"icon-trail_(\d)", body)
            sec = re.search(r"iso-item cat-([a-z-]+)", cls)
            runs.append({"name": name, "sector": sectors.get(sec.group(1)) if sec else None, "level": levels.get(lv.group(1)) if lv else None, "status": st})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, runs or NONE, None, None


PROVIDERS.update({"sunpeaks": p_sunpeaks})
SOURCES.update({
    "sun-peaks": {"resort": "Sun Peaks Resort", "provider": "sunpeaks", "operator": "Sun Peaks Resort",
                  "url": "https://www.sunpeaksresort.com/ski-ride/weather-conditions-cams/lifts-trail-status", "tz": "America/Vancouver"},
})


def p_pgri(src):
    """Pacific Group Resorts' WordPress condition lists (Mt Washington): pgri-clist rows; a row with a difficulty dot is a run."""
    page = fetch(src["url"])
    status = {"open": "OPEN", "closed": "CLOSED", "delayed": "HOLD", "hold": "HOLD", "on hold": "HOLD", "scheduled": "IN_PREVISION", "expected": "IN_PREVISION"}
    levels = {"green": "green", "blue": "blue", "black": "black", "double-black": "black"}
    lifts, runs, area = [], [], None
    for m in re.finditer(r'<p class="pgri-clist__area[^"]*">(.*?)</p>|<div class="pgri-clist__row">(.*?)</div>', page, re.S):
        if m.group(1) is not None:
            area = clean(m.group(1))
            continue
        row = m.group(2)
        name = clean(re.sub(r"<span class=\"pgri-clist__(?:diff|tags|tag|meta)[^\"]*\"[^>]*>.*?</span>", " ",
                            (re.search(r'pgri-clist__name">(.*?)</span>\s*<span class="pgri-clist__pill', row, re.S) or [None, ""])[1], flags=re.S))
        pill = re.search(r'pgri-clist__pill--\w+">([^<]*)<', row)
        st = status.get(clean(pill.group(1)).lower(), "UNKNOWN") if pill else "UNKNOWN"
        diff = re.search(r"pgri-clist__diff--([\w-]+)", row)
        if diff:
            runs.append({"name": name, "sector": area, "level": levels.get(diff.group(1)), "status": st})
        elif name:
            lifts.append({"name": name, "sector": None, "kind": kind_of(name), "status": st})
    if not lifts:
        raise ValueError("no lifts")
    text = clean(page)
    m = re.search(r"Updated ((?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4} \d{1,2}:\d{2} [ap]m)", text)
    return lifts, runs or NONE, ca_stamp(m.group(1), src["tz"]) if m else None, None


PROVIDERS.update({"pgri": p_pgri})
SOURCES.update({
    "mount-washington": {"resort": "Mount Washington Alpine Resort", "provider": "pgri", "operator": "Mount Washington Alpine Resort",
                         "url": "https://www.mountwashington.ca/the-mountain/snow-report/", "tz": "America/Vancouver"},
})


def p_panorama(src):
    """Panorama's daily snow report: a lifts table (#lifts-info) and a trails table (#trails-info) with area header rows."""
    page = fetch(src["url"])
    status = {"open": "OPEN", "closed": "CLOSED", "on hold": "HOLD", "hold": "HOLD", "delayed": "HOLD", "race in progress": "OPEN", "scheduled": "IN_PREVISION"}
    levels = {"beginner": "green", "intermediate": "blue", "advanced": "black", "expert": "black", "double-black": "black"}
    i, k = page.find('id="lifts-info"'), page.find('id="trails-info"')
    if i < 0:
        raise ValueError("no lift table")
    lifts, runs, area = [], [], None
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page[i:k if k > i else None], re.S):
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        if len(cells) >= 2:
            name = clean(cells[0])
            lifts.append({"name": name, "sector": None, "kind": kind_of(name), "status": status.get(clean(cells[1]).lower(), "UNKNOWN")})
    if k > 0:
        end = page.find("</table>", k)
        for row in re.findall(r"<tr([^>]*)>(.*?)</tr>", page[k:end], re.S):
            cells = re.findall(r"<td[^>]*>(.*?)</td>", row[1], re.S)
            if len(cells) == 1:
                area = clean(cells[0])
            elif len(cells) >= 3:
                lv = re.search(r"lvl-([a-z-]+)", cells[1])
                runs.append({"name": clean(cells[0]), "sector": area, "level": levels.get(lv.group(1)) if lv else "black" if "diamond" in cells[1] else None,
                             "status": status.get(clean(cells[2]).lower(), "UNKNOWN")})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, runs or NONE, None, None


PROVIDERS.update({"panorama": p_panorama})
SOURCES.update({
    "panorama": {"resort": "Panorama Mountain Resort", "provider": "panorama", "operator": "Panorama Mountain Resort",
                 "url": "https://www.panoramaresort.com/panorama-today/daily-snow-report", "tz": "America/Edmonton"},
})


def p_rcr(src):
    """Resorts of the Canadian Rockies: the snow report page loads /refresh/refresh.php in a hidden frame, which sets each
    lift's line: snowReport<Lift>Status ... = "LIFT NAME: <span ...>OPEN</span> | <i>Closes at 9:00pm</i>"."""
    page = fetch(src["url"])
    status = {"open": "OPEN", "closed": "CLOSED", "stand by": "HOLD", "standby": "HOLD", "on hold": "HOLD", "delayed": "HOLD", "hold": "HOLD",
              "scheduled": "IN_PREVISION", "expected": "IN_PREVISION", "opening soon": "IN_PREVISION"}
    lifts, seen = [], set()
    for key, name, st in re.findall(r"getElementById\('snowReport(\w+)Status'\)\.innerHTML\s*=\s*\"\s*([^\"<:]+):\s*<span[^>]*>\s*([^<]*?)\s*<", page):
        name = clean(name)
        if key.startswith("Face") or re.search(r"\b(TUBE|RAIL|PARK|NORDIC|CROSS)", name.upper()) or name in seen:
            continue
        seen.add(name)
        lifts.append({"name": nice_case(name) if name.isupper() else name, "sector": None, "kind": kind_of(name), "status": status.get(st.lower(), "UNKNOWN")})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, NONE, None, None


PROVIDERS.update({"rcr": p_rcr})
SOURCES.update({
    "fernie": {"resort": "Fernie Alpine Resort", "provider": "rcr", "operator": "Fernie Alpine Resort (RCR)", "url": "https://skifernie.com/refresh/refresh.php",
               "lifts_url": "https://skifernie.com/conditions/snow-report/#lift-status", "tz": "America/Edmonton"},
    "kimberley": {"resort": "Kimberley Alpine Resort", "provider": "rcr", "operator": "Kimberley Alpine Resort (RCR)", "url": "https://skikimberley.com/refresh/refresh.php",
                  "lifts_url": "https://skikimberley.com/conditions/snow-report/", "tz": "America/Edmonton"},
    "kicking-horse": {"resort": "Kicking Horse Resort", "provider": "rcr", "operator": "Kicking Horse Mountain Resort (RCR)", "url": "https://kickinghorseresort.com/refresh/refresh.php",
                      "lifts_url": "https://kickinghorseresort.com/conditions/snow-report/", "tz": "America/Edmonton"},
    "nakiska": {"resort": "Nakiska", "provider": "rcr", "operator": "Nakiska Ski Area (RCR)", "url": "https://skinakiska.com/refresh/refresh.php",
                "lifts_url": "https://skinakiska.com/conditions/snow-report/", "tz": "America/Edmonton"},
})


def p_revelstoke(src):
    """Revelstoke's lifts & grooming page: one block per lift (h2 + lift-status--x) with its runs (run-difficulty, run-status--x)."""
    page = fetch(src["url"])
    status = {"open": "OPEN", "groomed": "OPEN", "closed": "CLOSED", "standby": "HOLD", "hold": "HOLD", "on-hold": "HOLD", "delayed": "HOLD", "scheduled": "IN_PREVISION"}
    lifts, runs = [], []
    for block in re.split(r'<div class="lifts-runs__lift[^"]*">', page)[1:]:
        head = re.search(r"<h2>(.*?)</h2>(.*?)</div>", block, re.S)
        if not head:
            continue
        sector = clean(head.group(1))
        ls = re.search(r"lift-status--([a-z-]+)", head.group(2))
        if ls:
            lifts.append({"name": sector, "sector": None, "kind": kind_of(sector), "status": status.get(ls.group(1), "UNKNOWN")})
        for row in re.findall(r"<tr>(.*?)</tr>", block, re.S):
            lv, nm, st = re.search(r'run-difficulty ([a-z-]+)', row), re.search(r'run-name">(.*?)</td>', row, re.S), re.search(r"run-status--([a-z-]+)", row)
            if nm:
                runs.append({"name": clean(nm.group(1)), "sector": sector, "level": {"green": "green", "blue": "blue", "black": "black", "double-black": "black"}.get(lv.group(1)) if lv else None,
                             "status": status.get(st.group(1), "UNKNOWN") if st else "UNKNOWN"})
    if not lifts:
        raise ValueError("no lifts")
    m = re.search(r'lifts-runs__timestamp">.*?<strong>(\d{4})-(\d\d)-(\d\d) (\d\d):(\d\d)', page, re.S)
    return lifts, runs or NONE, local_iso(*m.groups(), src["tz"]) if m else None, None


PROVIDERS.update({"revelstoke": p_revelstoke})
SOURCES.update({
    "revelstoke": {"resort": "Revelstoke Mountain Resort", "provider": "revelstoke", "operator": "Revelstoke Mountain Resort",
                   "url": "https://www.revelstokemountainresort.com/mountain/conditions/lifts-grooming/", "tz": "America/Vancouver"},
})


def p_redresort(src):
    """RED Mountain's report data (/snow-report/report-data, what its report page loads): lifts with their runs nested."""
    d = json.loads(fetch(src["url"]))
    status = {"OPEN": "OPEN", "CLOSED": "CLOSED", "HOLD": "HOLD", "ON_HOLD": "HOLD", "DELAYED": "HOLD", "WIND_HOLD": "HOLD",
              "SCHEDULED": "IN_PREVISION", "EXPECTED": "IN_PREVISION", "OPENING": "IN_PREVISION"}
    levels = {"GREEN": "green", "BLUE": "blue", "BLACK": "black", "BLACK_DIAMOND": "black", "DOUBLE_BLACK": "black", "DOUBLEBLACK": "black"}
    lifts, runs, seen, stamps = [], [], set(), []
    for l in d.get("lifts") or []:
        lifts.append({"name": clean(l["name"]), "sector": None, "kind": kind_of(l["name"]), "status": status.get((l.get("status") or "").upper(), "UNKNOWN")})
        stamps.append(l.get("updated_at") or "")
        for r in l.get("runs") or []:
            r = r.get("run") or {}
            if not r.get("id") or r["id"] in seen:
                continue
            seen.add(r["id"])
            stamps.append(r.get("updated_at") or "")
            runs.append({"name": clean(r.get("name")), "sector": r.get("zone"), "level": levels.get((r.get("difficulty") or "").upper().replace(" ", "_")),
                         "status": status.get((r.get("status") or "").upper(), "UNKNOWN")})
    if not lifts:
        raise ValueError("no lifts")
    last = max(stamps) if stamps else ""
    updated = dt.datetime.fromisoformat(last.replace("Z", "+00:00")).astimezone(ZoneInfo(src["tz"])).isoformat() if last else None
    return lifts, runs or NONE, updated, None


PROVIDERS.update({"redresort": p_redresort})
SOURCES.update({
    "red-mountain": {"resort": "Red Mountain Resort", "provider": "redresort", "operator": "RED Mountain Resort",
                     "url": "https://www.redresort.com/snow-report/report-data", "lifts_url": "https://www.redresort.com/report/", "tz": "America/Vancouver"},
})


def p_norquay(src):
    """Norquay's conditions page: each lift is a toggle 'NAME <span class="lift-status is-open">Open</span>' (runs are not machine-readable)."""
    page = fetch(src["url"])
    status = {"open": "OPEN", "closed": "CLOSED", "hold": "HOLD", "on-hold": "HOLD", "delayed": "HOLD", "scheduled": "IN_PREVISION"}
    lifts, seen = [], set()
    for name, st in re.findall(r'jet-toggle__label-text">\s*([^<]+?)\s*<span class="lift-status is-([a-z-]+)"', page):
        name = clean(name)
        if name in seen:
            continue
        seen.add(name)
        lifts.append({"name": name, "sector": None, "kind": kind_of(name), "status": status.get(st, "UNKNOWN")})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, NONE, None, None


PROVIDERS.update({"norquay": p_norquay})
SOURCES.update({
    "norquay": {"resort": "Mt Norquay", "provider": "norquay", "operator": "Banff Norquay", "url": "https://banffnorquay.com/conditions/", "tz": "America/Edmonton"},
})


def p_marmot(src):
    """Marmot Basin's lifts/trails page: <h3 class="lf-status-heading"> blocks; a heading with a lf-status-level icon is a run; h2 = trail area."""
    page = fetch(src["url"])
    status = {"open": "OPEN", "closed": "CLOSED", "hold": "HOLD", "on-hold": "HOLD", "delayed": "HOLD", "scheduled": "IN_PREVISION", "expected": "IN_PREVISION"}
    levels = {"green": "green", "blue": "blue", "black": "black", "double-black": "black", "doubleblack": "black"}
    lifts, runs, area = [], [], None
    for m in re.finditer(r'<h2[^>]*>(.*?)</h2>|<h3 class="lf-status-heading">(.*?)</h3>(.*?)(?=<h3 class="lf-status-heading">|<h2|$)', page, re.S):
        if m.group(1) is not None:
            area = clean(m.group(1))
            continue
        head, rest = m.group(2), m.group(3)
        st = re.search(r"is-status--([a-z-]+)", rest)
        st = status.get(st.group(1), "UNKNOWN") if st else "UNKNOWN"
        lv = re.search(r'lf-status-level">\s*<svg>\s*<use xlink:href="#icon-([a-z-]+)"', head)
        name = clean(re.sub(r'<div class="lf-status-level">.*?</div>', " ", head, flags=re.S))
        if lv:
            runs.append({"name": name, "sector": re.sub(r"\s*Trail Status$", "", area or "") or None, "level": levels.get(lv.group(1)), "status": st})
        else:
            lifts.append({"name": name, "sector": None, "kind": kind_of(name), "status": st})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, runs or NONE, None, None


PROVIDERS.update({"marmot": p_marmot})
SOURCES.update({
    "marmot-basin": {"resort": "Marmot Basin", "provider": "marmot", "operator": "Marmot Basin", "url": "https://www.skimarmot.com/mountain/trail-map-lift-status/", "tz": "America/Edmonton"},
})


def p_whitewater(src):
    """Whitewater: the lift page names each lift and run (data-update-lift / data-update-run keys); /lifts-json/ gives their status."""
    page = fetch(src["url"])
    data = json.loads(fetch(src["api"]))
    status = {"open": "OPEN", "fresh": "OPEN", "groomed": "OPEN", "ungroomed": "OPEN", "closed": "CLOSED", "standby": "HOLD", "hold": "HOLD",
              "delayed": "HOLD", "scheduled": "IN_PREVISION"}
    levels = {"green": "green", "blue": "blue", "black": "black", "double-black": "black", "doubleblack": "black"}
    lifts, runs = [], []
    for sec in re.split(r'<section class="lifts-runs__lift ', page)[1:]:
        head = re.search(r'lifts-runs__lift__heading">\s*<span>(.*?)</span>\s*<span class="lifts-runs__status" data-update-lift="(\w+)"', sec, re.S)
        if not head:
            continue
        lname, lkey = clean(head.group(1)), head.group(2)
        ld = data["lifts"].get(lkey) or {}
        lifts.append({"name": lname, "sector": None, "kind": kind_of(lname), "status": status.get(ld.get("key"), "UNKNOWN")})
        for row in re.findall(r"<tr>(.*?)</tr>", sec, re.S):
            rk = re.search(r'data-update-run="(\w+)"', row)
            if not rk:
                continue
            cells = re.findall(r"<td>(.*?)</td>", row, re.S)
            lv = re.search(r"difficulty-icon--([a-z-]+)", row)
            rd = (ld.get("runs") or {}).get(rk.group(1)) or {}
            runs.append({"name": clean(cells[1]) if len(cells) > 1 else rk.group(1), "sector": lname, "level": levels.get(lv.group(1)) if lv else None,
                         "status": status.get(rd.get("key"), "UNKNOWN")})
    if not lifts:
        raise ValueError("no lifts")
    m = re.search(r"(\w{3}) (\d{1,2}), (\d{4}) at (\d{1,2}):(\d{2})", data.get("update_date") or "")
    mons = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
    updated = local_iso(m.group(3), mons.index(m.group(1).lower()) + 1, m.group(2), m.group(4), m.group(5), src["tz"]) if m and m.group(1).lower() in mons else None
    return lifts, runs or NONE, updated, None


PROVIDERS.update({"whitewater": p_whitewater})
SOURCES.update({
    "whitewater": {"resort": "Whitewater Ski Resort", "provider": "whitewater", "operator": "Whitewater Ski Resort",
                   "url": "https://whitewatermountainresort.com/lift-grooming-status/", "api": "https://whitewatermountainresort.com/lifts-json/", "tz": "America/Vancouver"},
})


def page_text(page):
    page = re.sub(r"<script.*?</script>|<style.*?</style>", " ", page, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page))).strip()


def p_textlist(src):
    """Small resorts whose page prints a plain 'Lift Status' list: 'Name Open Name Closed ...' between two markers in the page text.
    src: start, end (markers), words {word: status}; skip: names that are not lifts."""
    text = page_text(fetch(src["url"]))
    i = text.find(src["start"])
    if i < 0:
        raise ValueError("no lift list")
    j = text.find(src["end"], i + len(src["start"])) if src.get("end") else -1
    block = text[i + len(src["start"]):j if j > i else i + 2000]
    words = src.get("words") or {"Open": "OPEN", "Closed": "CLOSED", "On Hold": "HOLD", "Hold": "HOLD", "Delayed": "HOLD", "Standby": "HOLD"}
    updated = ca_stamp(block, src["tz"])
    m = re.search(src["stamp"], text) if src.get("stamp") else None  # day/month/year hour:minute
    if m:
        updated = local_iso(m.group(3), m.group(2), m.group(1), m.group(4), m.group(5), src["tz"])
    block = re.sub(r"^\s*Last Updated:?\s*\w+ \d{1,2},? \d{4}\s*", "", block)
    lifts = []
    alt = "|".join(sorted(map(re.escape, words), key=len, reverse=True))
    for name, word in re.findall(r"(.+?)\s+(" + alt + r")\b\s*", block):
        if src.get("strip"):
            name = re.sub(src["strip"], " ", name)
        name = re.sub(r"\b(\w) - (\w)", r"\1-\2", name.strip(" -–:|"))
        name = nice_case(name) if name.isupper() else name
        if not name or any(s.lower() in name.lower() for s in src.get("skip", [])):
            continue
        lifts.append({"name": name, "sector": None, "kind": sa_kind(name) if src.get("es") else kind_of(name), "status": words[word]})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, NONE, updated, None


PROVIDERS.update({"textlist": p_textlist})
SOURCES.update({
    "mount-timothy": {"resort": "Mount Timothy", "provider": "textlist", "operator": "Mt. Timothy Ski Area", "url": "https://skitimothy.com/the-mountain/lifts-runs/",
                      "start": "Current Lift Status", "end": "More Information", "skip": ["Tube Park"], "tz": "America/Vancouver"},
})


def p_wixrepeater(src):
    """Wix sites listing lifts in a repeater (Hudson Bay Mountain): each list item has an <h2> name, a status word and 'Last Updated: <date> at h:mm:ss a.m.'."""
    page = fetch(src["url"])
    status = {"OPEN": "OPEN", "CLOSED": "CLOSED", "ON HOLD": "HOLD", "HOLD": "HOLD", "DELAYED": "HOLD", "STANDBY": "HOLD", "OPENING SOON": "IN_PREVISION"}
    lifts, stamps = [], []
    for item in page.split('role="listitem"')[1:]:
        name = re.search(r"<h2[^>]*>(.*?)</h2>", item, re.S)
        if not name:
            continue
        texts = [clean(x) for x in re.findall(r'<(?:p|h\d|span)[^>]*class="[^"]*wixui-rich-text__text[^"]*"[^>]*>(.*?)</(?:p|h\d|span)>', item, re.S)]
        word = next((x.upper() for x in texts if x.upper() in status), None)
        if not word:
            continue
        nm = clean(name.group(1))
        if kind_of(nm) == "Lift":  # lodges, trails and parks share the list
            continue
        lifts.append({"name": nm, "sector": None, "kind": kind_of(nm), "status": status[word]})
        m = re.search(r"(\w+ \d{1,2}, \d{4}) at (\d{1,2}):(\d{2}):\d{2} ([ap])\.m\.", " ".join(texts))
        if m:
            stamps.append(ca_stamp(f"{m.group(1)} {m.group(2)}:{m.group(3)} {m.group(4)}m", src["tz"]))
    if not lifts:
        raise ValueError("no lifts")
    return lifts, NONE, max(stamps) if stamps else None, None


PROVIDERS.update({"wixrepeater": p_wixrepeater})
SOURCES.update({
    "hudson-bay-mountain": {"resort": "Hudson Bay Mountain", "provider": "wixrepeater", "operator": "Hudson Bay Mountain", "url": "https://www.hudsonbaymountain.com/snowreport",
                            "tz": "America/Vancouver"},
})
SOURCES.update({
    "powder-king": {"resort": "Powder King Mountain Resort", "provider": "textlist", "operator": "Powder King Mountain Resort", "url": "https://www.powderking.com/mountain/ski-report",
                    "start": "LIFT REPORT:", "end": "Grooming Report", "words": {"OPEN": "OPEN", "CLOSED": "CLOSED", "ON HOLD": "HOLD"}, "tz": "America/Vancouver"},
})


def p_laparva(src):
    """La Parva's slopes & lifts page: andariveles-status rows (type icon alt, name, status--abierto/cerrado) and pistas-status rows."""
    page = fetch(src["url"])
    st_map = {"abierto": "OPEN", "abierta": "OPEN", "cerrado": "CLOSED", "cerrada": "CLOSED", "en-espera": "HOLD", "detenido": "HOLD", "suspendido": "HOLD",
              "proximamente": "IN_PREVISION", "programado": "IN_PREVISION"}
    kinds = {"arrastre": "Drag lift", "magic carpet": "Magic carpet", "silla": "Chairlift", "telesilla": "Chairlift"}
    levels = {"beginners": "green", "intermediate": "blue", "advanced": "red", "experts": "black", "principiantes": "green", "intermedios": "blue",
              "avanzados": "red", "expertos": "black"}
    lifts, runs = [], []
    for row in re.findall(r'<tr class="andariveles-status__item">(.*?)</tr>', page, re.S):
        alt = (re.search(r'type-icon"><img[^>]*alt="([^"]*)"', row) or [None, ""])[1].lower()
        name = clean((re.search(r'andariveles-status__name">(.*?)</td>', row, re.S) or [None, ""])[1])
        st = re.search(r"andariveles-status__status--([a-z-]+)", row)
        kind = next((v for k, v in kinds.items() if alt.startswith(k)), None) or kind_of(name)
        if "4 personas" in alt and "express" in name.lower():
            kind = "Detachable chairlift"
        lifts.append({"name": name, "sector": None, "kind": kind, "status": st_map.get(st.group(1), "UNKNOWN") if st else "UNKNOWN"})
    sector = None
    for m in re.finditer(r'<t[hd][^>]*colspan[^>]*>(.*?)</t[hd]>|<tr class="pistas-status__item">(.*?)</tr>', page, re.S):
        if m.group(1) is not None:
            sector = clean(m.group(1)) or sector
            continue
        row = m.group(2)
        alt = (re.search(r'pistas-status__icon"><img[^>]*alt="([^"]*)"', row) or [None, ""])[1].lower()
        st = re.search(r"pistas-status__status--([a-z-]+)", row)
        runs.append({"name": clean((re.search(r'pistas-status__name">(.*?)</td>', row, re.S) or [None, ""])[1]), "sector": sector,
                     "level": levels.get(alt), "status": st_map.get(st.group(1), "UNKNOWN") if st else "UNKNOWN"})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, runs or NONE, None, None


PROVIDERS.update({"laparva": p_laparva})
SOURCES.update({
    "la-parva": {"resort": "La Parva", "provider": "laparva", "operator": "La Parva", "url": "https://laparva.cl/en/mountain-report/slopes-and-ski-lifts/", "tz": "America/Santiago"},
})


def p_laslenas(src):
    """Las Leñas' 'pistas' plugin: /estado-pistas/medios/ rows (medio__row--medio + estado_<x>.svg) and /estado-pistas/ run rows per sector."""
    st_map = {"abierta": "OPEN", "abierto": "OPEN", "cerrada": "CLOSED", "cerrado": "CLOSED", "demorada": "HOLD", "suspendida": "HOLD", "en_espera": "HOLD"}
    levels = {"facil": "green", "media": "blue", "dificil": "red", "avanzado": "black"}
    page = fetch(src["url"])
    lifts = []
    for row in re.findall(r'<div class="medios__row">(.*?)(?=<div class="medios__row">|</section)', page, re.S):
        name = clean((re.search(r'medio__row--medio">(.*?)</div>', row, re.S) or [None, ""])[1])
        st = re.search(r"medio__row--estado\">\s*<img[^>]*estado_([a-z_]+)\.svg", row)
        if name:
            lifts.append({"name": name, "sector": None, "kind": sa_kind(name), "status": st_map.get(st.group(1), "UNKNOWN") if st else "UNKNOWN"})
    if not lifts:
        raise ValueError("no lifts")
    runs, sector = [], None
    for m in re.finditer(r'sector__container--sector">(.*?)</div>|<div class="sector__row">(.*?)(?=<div class="sector__row">|<div class="sector__container|</section)',
                         fetch(src["runs_url"]), re.S):
        if m.group(1) is not None:
            sector = clean(m.group(1))
            continue
        row = m.group(2)
        pista = re.search(r'sector__row--pista">\s*<img[^>]*estado_([a-z_]+)\.svg[^>]*>(.*?)</div>', row, re.S)
        st = re.search(r'sector__row--estado">\s*<img[^>]*estado_([a-z_]+)\.svg', row)
        if pista:
            runs.append({"name": clean(pista.group(2)), "sector": sector, "level": levels.get(pista.group(1)),
                         "status": st_map.get(st.group(1), "UNKNOWN") if st else "UNKNOWN"})
    return lifts, runs or NONE, None, None


PROVIDERS.update({"laslenas": p_laslenas})
SOURCES.update({
    "las-lenas": {"resort": "Las Leñas", "provider": "laslenas", "operator": "Las Leñas", "url": "https://laslenas.com/estado-pistas/medios/",
                  "runs_url": "https://laslenas.com/estado-pistas/", "tz": "America/Argentina/Mendoza"},
})


def sa_kind(name):
    """Lift kind for South American names: 'A1 Telesilla …', 'Tk Iris', 'Andarivel …', 'Medio arrastre …'."""
    t = re.sub(r"^[A-Z]\d+\s+", "", name or "").lower()
    for words, kind in [(("telesilla cuádruple desembragable", "desembragable", "express"), "Detachable chairlift"), (("telecabina", "góndola", "gondola"), "Gondola"),
                        (("telesilla", "aerosilla", "silla"), "Chairlift"), (("telesquí", "telesqui", "teleski", "skilift", "arrastre", "poma", "t-bar", "j-bar", "plato", "ancla"), "Drag lift"),
                        (("cinta", "alfombra", "magic"), "Magic carpet"), (("cuerda", "soga"), "Rope tow")]:
        if any(w in t for w in words):
            return kind
    return es_kind(t)


ES_STATUS = {"abierta": "OPEN", "abierto": "OPEN", "abierta parcialmente": "OPEN", "abierto parcialmente": "OPEN", "cerrada": "CLOSED", "cerrado": "CLOSED",
             "en espera": "HOLD", "demorada": "HOLD", "demorado": "HOLD", "detenida": "HOLD", "detenido": "HOLD", "suspendida": "HOLD", "suspendido": "HOLD",
             "por abrir": "IN_PREVISION", "próxima apertura": "IN_PREVISION", "por cerrar": "OPEN"}


def p_castor(src):
    """Cerro Castor's 'estado de pistas y medios' page: itm_instalacion rows (lifts) and itm_pista rows (runs), status in the icon's alt text."""
    page = fetch(src["url"])
    levels = {"facil": "green", "intermedio": "blue", "dificil": "red", "muy dificil": "black", "camino de conexión": "route"}
    lifts, runs = [], []
    for row in re.split(r'<span class="itm_instalacion">', page)[1:]:
        row = row.split('<span class="itm_')[0]
        name = clean(re.sub(r'<span class="pnl_horarios_mobile">.*?</span>', "", (re.search(r'pnl_instalacion">(.*?)</span>\s*<span class="pnl_apertura', row, re.S) or [None, ""])[1], flags=re.S))
        st = re.search(r'pnl_estado"><img[^>]*alt="([^"]*)"', row)
        if name:
            name = re.sub(r"^(\w\d+) ", r"\1 ", nice_case(name) if name.isupper() else name)
            lifts.append({"name": name, "sector": None, "kind": sa_kind(name), "status": ES_STATUS.get(st.group(1).lower(), "UNKNOWN") if st else "UNKNOWN"})
    for row in re.split(r'<span class="itm_pista">', page)[1:]:
        row = row.split('<span class="itm_')[0]
        name = clean((re.search(r'pnl_pista">(.*?)</span>', row, re.S) or [None, ""])[1])
        st = re.search(r'pnl_estado"><img[^>]*alt="([^"]*)"', row)
        lv = re.search(r'pnl_dificultad"><img[^>]*alt="([^"]*)"', row)
        if name:
            runs.append({"name": re.sub(r"\s*-\s*\d+ m$", "", name), "sector": None, "level": levels.get(lv.group(1).lower()) if lv else None,
                         "status": ES_STATUS.get(st.group(1).lower(), "UNKNOWN") if st else "UNKNOWN"})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, runs or NONE, None, None


PROVIDERS.update({"castor": p_castor})
SOURCES.update({
    "cerro-castor": {"resort": "Cerro Castor", "provider": "castor", "operator": "Cerro Castor", "url": "https://www.cerrocastor.com/es_ar/estado-pistas-medios.html",
                     "tz": "America/Argentina/Ushuaia"},
})
SOURCES.update({
    "perito-moreno": {"resort": "Cerro Perito Moreno", "provider": "textlist", "operator": "Laderas Cerro Perito Moreno", "url": "https://www.laderas.com.ar/parte-diario",
                      "start": "MEDIO HORARIO ESTADO", "end": "Sumate", "es": True,
                      "words": {"✅ Abierto": "OPEN", "❌ Cerrado": "CLOSED", "🟡Condicional": "HOLD", "🟡 Condicional": "HOLD", "❌Cerrado": "CLOSED"},
                      "strip": r"\d{1,2}(?:[:.]\d\d)? a \d{1,2}(?:[:.]\d\d)? ?hs\.?", "stamp": r"FECHA HORA (\d\d)/(\d\d)/(\d{4}) (\d\d):(\d\d)",
                      "tz": "America/Argentina/Salta"},
})


def p_antillanca(src):
    """Antillanca's 'parte de pistas': one <tbody> per lift (b = name, small = type, span.ls = status) followed by its run rows."""
    page = fetch(src["url"])
    levels = {"verde": "green", "azul": "blue", "roja": "red", "negra": "black"}
    lifts, runs = [], []
    for body in re.findall(r"<tbody[^>]*>(.*?)</tbody>", page, re.S):
        m = re.search(r"<b>(.*?)</b>\s*<small>(.*?)</small>.*?<span class=\"ls[^\"]*\">(?:<i></i>)?(.*?)</span>", body, re.S)
        if not m:
            continue
        name, typ = clean(m.group(1)), clean(m.group(2))
        lifts.append({"name": name, "sector": None, "kind": sa_kind(typ + " " + name), "status": ES_STATUS.get(clean(m.group(3)).lower(), "UNKNOWN")})
        for r in re.findall(r'<tr class="pd[^"]*"[^>]*>(.*?)</tr>', body, re.S):
            cells = [clean(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)]
            if len(cells) >= 3:
                runs.append({"name": cells[0], "sector": name, "level": levels.get(cells[1].lower()), "status": ES_STATUS.get(cells[2].lower(), "UNKNOWN")})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, runs or NONE, None, None


PROVIDERS.update({"antillanca": p_antillanca})
SOURCES.update({
    "antillanca": {"resort": "Estación Esquí Antillanca", "provider": "antillanca", "operator": "Antillanca", "url": "https://antillanca.cl/reporte-de-pistas/",
                   "tz": "America/Santiago"},
})

# Off for now: out of season with undated figures (Antillanca, Las Leñas); the source answers with a bot check or an empty page from time to time (Kimberley, Mount Washington), 28 Dec 2026
for _k in ('antillanca', 'las-lenas', 'kimberley', 'mount-washington'):
    SOURCES.pop(_k, None)

# Off for now: the feed answers with a bot check from time to time (Nakiska), 28 Dec 2026
for _k in ('nakiska',):
    SOURCES.pop(_k, None)
