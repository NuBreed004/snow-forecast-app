# US Rockies and West Coast. Runs inside tools/lift_status.py (see README.md here).

US_LEVEL = {"greencircle": "green", "green": "green", "easiest": "green", "bluesquare": "blue", "blue": "blue", "more_difficult": "blue",
            "more difficult": "blue", "intermediate": "blue", "blackdiamond": "black", "black": "black", "most_difficult": "black",
            "most difficult": "black", "advanced": "black", "doubleblackdiamond": "black", "double black": "black", "extreme": "black",
            "extreme_terrain": "black", "expert": "black", "experts only": "black", "doubleblack": "black"}


def us_status(text):
    """An American lift/run status word -> OPEN | HOLD | IN_PREVISION | CLOSED."""
    t = (text or "").strip().lower().replace("_", " ")
    if not t:
        return "UNKNOWN"
    if "hold" in t or "delay" in t or "standby" in t or "stand by" in t:
        return "HOLD"
    if t.startswith("open") or t in ("o", "yes", "running", "1", "true", "limited", "partial", "groomed", "operating"):
        return "OPEN"
    if any(w in t for w in ("expected", "anticipated", "scheduled", "opening", "pending", "soon", "forecast")):
        return "IN_PREVISION"
    return "CLOSED"


def us_kind(text, name=""):
    t = f"{text or ''} {name or ''}".lower().replace("_", " ")
    if any(w in t for w in ("high-speed", "high speed", "express", "detach", "six person", "six-pack", "6 chair", "6-pack", "bubble")):
        return "Detachable chairlift"
    for words, kind in [(("telemix", "chondola", "gondola"), "Gondola"), (("tram", "aerial"), "Cable car"),
                        (("carpet", "conveyor", "magic"), "Magic carpet"), (("rope", "handle tow"), "Rope tow"),
                        (("surface", "t-bar", "t bar", "platter", "poma", "j-bar", "j bar", "tow"), "Drag lift"),
                        (("chair", "quad", "triple", "double", "single", "pair"), "Chairlift")]:
        if any(w in t for w in words):
            return kind
    return kind_of(text or name)


def p_mtnpowder(src):
    """Alterra and others: the MountainNews (mtnpowder.com) feed the resort's own lift page reads, one resortId per resort.
    `areas` keeps some mountain areas (two resorts in one feed); `skip` drops some."""
    d = json.loads(fetch(f"https://www.mtnpowder.com/feed?resortId={src['rid']}"))
    keep, skip = src.get("areas"), set(src.get("skip", ()))
    lifts, runs, stamps = [], [], []
    for a in d.get("MountainAreas") or []:
        if (keep and a.get("Name") not in keep) or a.get("Name") in skip:
            continue
        for x in a.get("Lifts") or []:
            lifts.append({"name": clean(x["Name"]), "sector": a.get("Name"), "kind": us_kind(x.get("LiftType"), x["Name"]),
                          "status": us_status(x.get("StatusEnglish") or x.get("Status"))})
            stamps.append(x.get("UpdateDate") or "")
        for x in a.get("Trails") or []:
            if x.get("Nordic") == "Yes" or x.get("Difficulty") in ("Uphill Access", "Nordic"):
                continue
            icon = re.sub(r"[^a-z]", "", (x.get("TrailIcon") or "").lower())
            runs.append({"name": clean(x["Name"]), "sector": a.get("Name"),
                         "level": US_LEVEL.get(icon) or US_LEVEL.get((x.get("Difficulty") or "").lower()),
                         "status": us_status(x.get("StatusEnglish") or x.get("Status"))})
    if not lifts:
        raise ValueError("no lifts")
    stamps = [s for s in stamps if re.match(r"\d{4}-\d\d-\d\dT", s)]
    updated = None
    if stamps:
        last = max(dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%S%z") for s in stamps)
        updated = last.isoformat()
    op = (d.get("OperatingStatus") or "").lower()
    station = {"open": op.startswith("open")} if op in ("open", "closed", "closed for the season", "opening soon") or op.startswith("closed") else None
    return lifts, runs or NONE, updated, station


def md_table(text):
    """Rows of the first Markdown table in text, as dicts by header."""
    rows, head = [], None
    for line in text.splitlines():
        if not line.startswith("|"):
            if head and rows:
                break
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if head is None:
            head = [c.lower() for c in cells]
        elif not set("".join(cells)) <= set("-: "):
            rows.append(dict(zip(head, cells)))
    return rows


POWDR_KIND = {"quad": "Chairlift", "triple": "Chairlift", "double": "Chairlift", "single": "Chairlift", "six_person": "Detachable chairlift",
              "high_speed_quad": "Detachable chairlift", "carpet": "Magic carpet", "surface": "Drag lift", "telemix": "Gondola",
              "gondola": "Gondola", "tram": "Cable car", "rope_tow": "Rope tow", "t_bar": "Drag lift"}


def p_powdr(src):
    """POWDR resorts (Snowbird, Copper, Eldora, Mt. Bachelor): the resort's own day-of-report API publishes the lift and trail
    tables as plain Markdown for agents (api.<resort>/api/v1/dor/agent-friendly/lifts|trails). No report time per lift."""
    base = src["api"]
    lifts = [{"name": clean(r["name"]), "sector": r.get("sector") if r.get("sector") not in ("", "N/A") else None,
              "kind": POWDR_KIND.get(r.get("type", "").lower()) or us_kind(r.get("type"), r["name"]), "status": us_status(r.get("status"))}
             for r in md_table(fetch(base + "lifts")) if r.get("name")]
    time.sleep(2)
    runs = [{"name": clean(r["name"]), "sector": r.get("sector") if r.get("sector") not in ("", "N/A") else None,
             "level": US_LEVEL.get(r.get("difficulty", "").lower()), "status": us_status(r.get("status"))}
            for r in md_table(fetch(base + "trails")) if r.get("name")]
    if not lifts:
        raise ValueError("no lifts")
    return lifts, runs or NONE, None, None


PROVIDERS.update({"mtnpowder": p_mtnpowder, "powdr": p_powdr})


def _mp(name, rid, url, tz, operator, **kw):
    return {"resort": name, "provider": "mtnpowder", "operator": operator, "url": url, "rid": rid, "tz": tz, "host": "www.mtnpowder.com", **kw}


def _pw(name, dom, url, tz):
    return {"resort": name, "provider": "powdr", "operator": name, "url": url, "api": f"https://api.{dom}/api/v1/dor/agent-friendly/", "tz": tz,
            "host": f"api.{dom}"}


LA, DEN = "America/Los_Angeles", "America/Denver"
PT_OV = ["Palisades Peak", "Emigrant Peak", "High Camp", "Granite Peak", "Snow King Peak", "KT Peak", "Terrain Parks"]
PT_AM = ["Summit Peak", "Scott/Lakeview Peak", "Sherwood Bowl"]
SOURCES.update({
    "palisades-olympic-valley": _mp("Palisades Tahoe Olympic Valley", 61, "https://www.palisadestahoe.com/mountain-information/mountain-report", LA, "Palisades Tahoe", areas=PT_OV),
    "palisades-alpine-meadows": _mp("Palisades Tahoe Alpine Meadows", 61, "https://www.palisadestahoe.com/mountain-information/mountain-report", LA, "Palisades Tahoe", areas=PT_AM),
    "mammoth": _mp("Mammoth Mountain", 60, "https://www.mammothmountain.com/on-the-mountain/mountain-report", LA, "Mammoth Mountain"),
    "june-mountain": _mp("June Mountain", 59, "https://www.junemountain.com/mountain-information/mountain-report", LA, "June Mountain"),
    "winter-park": _mp("Winter Park Resort", 5, "https://www.winterparkresort.com/the-mountain/mountain-report", DEN, "Winter Park Resort"),
    "arapahoe-basin": _mp("Arapahoe Basin", 93, "https://www.arapahoebasin.com/snow-report/", DEN, "Arapahoe Basin"),
    "deer-valley": _mp("Deer Valley Resort", 49, "https://www.deervalley.com/explore-the-mountain/mountain-report", DEN, "Deer Valley Resort"),
    "solitude": _mp("Solitude Mountain Resort", 65, "https://solitudemountain.com/mountain-and-village/conditions-and-maps", DEN, "Solitude Mountain Resort"),
    "schweitzer": _mp("Schweitzer Mountain Resort", 168, "https://www.schweitzer.com/mountain-info/mountain-report", LA, "Schweitzer"),
    "snow-summit": _mp("Snow Summit", 58, "https://www.bigbearmountainresort.com/mountain-information", LA, "Big Bear Mountain Resort"),
    "bear-mountain": _mp("Bear Mountain", 57, "https://www.bigbearmountainresort.com/mountain-information", LA, "Big Bear Mountain Resort"),
    "snow-valley": _mp("Snow Valley Mountain Resort", 173, "https://www.bigbearmountainresort.com/mountain-information", LA, "Big Bear Mountain Resort"),
    "snowbird": _pw("Snowbird", "snowbird.com", "https://www.snowbird.com/the-mountain/mountain-report/lift-trail-report/", DEN),
    "copper-mountain": _pw("Copper Mountain", "coppercolorado.com", "https://www.coppercolorado.com/the-mountain/conditions-weather/snow-report/", DEN),
    "eldora": _pw("Eldora", "eldora.com", "https://www.eldora.com/the-mountain/current-conditions/snow-report-weather/", DEN),
    "mt-bachelor": _pw("Mt. Bachelor", "mtbachelor.com", "https://www.mtbachelor.com/the-mountain/lift-trail-report/", LA),
})


def page_json(page, marker):
    """The JSON value that follows `marker` in a page."""
    i = page.find(marker)
    if i < 0:
        raise ValueError(f"no {marker!r}")
    return json.JSONDecoder().raw_decode(page, i + len(marker))[0]


def us_iso(text, tz):
    """'2026-12-28 09:15:12' (resort local time) -> ISO with offset."""
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)[ T](\d\d):(\d\d)", text or "")
    return local_iso(*m.groups(), tz) if m else None


def p_alta(src):
    """Alta: the lift-terrain-status page carries its data as `window.Alta = {...}` (lifts with their runs)."""
    ls = page_json(fetch(src["url"]), "window.Alta = ")["liftStatus"]
    lifts, runs, seen, stamps = [], [], set(), []
    for x in ls["lifts"]:
        lifts.append({"name": clean(x["name"]), "sector": None, "kind": "Chairlift", "status": "OPEN" if x.get("open") else "CLOSED"})
        stamps.append(x.get("updated_at") or "")
        for r in x.get("runs") or []:
            if r["name"] in seen:
                continue
            seen.add(r["name"])
            runs.append({"name": clean(r["name"]), "sector": clean(x["name"]), "level": US_LEVEL.get((r.get("difficulty") or "").lower()),
                         "status": "OPEN" if r.get("open") else "CLOSED"})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, runs or NONE, us_iso(max(stamps), src["tz"]), None


PROVIDERS["alta"] = p_alta
SOURCES["alta"] = {"resort": "Alta Ski Area", "provider": "alta", "operator": "Alta Ski Area", "url": "https://www.alta.com/lift-terrain-status", "tz": DEN}


MCP_STATUS = {"open": "OPEN", "closed": "CLOSED", "on-hold": "HOLD", "hold": "HOLD", "delayed": "HOLD", "scheduled": "IN_PREVISION", "expected": "IN_PREVISION"}
MCP_LEVEL = {"green": "green", "blue": "blue", "double-blue": "blue", "black": "black", "double-black": "black", "double-black-extreme-terrain": "black"}


def p_mcp(src):
    """Mountain Capital Partners resorts (Purgatory, Brian Head, Pajarito, Sandia...): the theme's lifts & trails block, rendered in the page."""
    page = fetch(src["url"])
    lifts = []
    for m in re.finditer(r'<li class="m-lift-status-([a-z-]+)">(.*?)</li>', page, re.S):
        name = re.search(r'm-lift-header">(.*?)</h3>', m.group(2), re.S)
        if not name:
            continue
        alt = re.search(r'alt="([^"]*)"', m.group(2))
        kind = (alt.group(1) if alt else "") or ""
        kind = "Magic carpet" if "carpet" in kind.lower() else "Drag lift" if re.search(r"surface|tow|t-bar|platter", kind, re.I) else us_kind(kind, clean(name.group(1)))
        lifts.append({"name": clean(name.group(1)), "sector": None, "kind": kind, "status": MCP_STATUS.get(m.group(1), us_status(m.group(1)))})
    runs, sector = [], None
    for m in re.finditer(r'm-lift-header" role="button">(.*?)</h3>|<li class="m-filter-target([^"]*)">(.*?)</li>', page, re.S):
        if m.group(1) is not None:
            sector = clean(m.group(1))
            continue
        body = m.group(3)
        nm = re.search(r'<h4 class="[^"]*m-status-([a-z-]+)">(.*?)</h4>', body, re.S)
        st = re.findall(r'class="m-status m-status-([a-z-]+)"', body)
        if nm:
            runs.append({"name": clean(nm.group(2)), "sector": sector, "level": MCP_LEVEL.get(nm.group(1)),
                         "status": MCP_STATUS.get(st[-1], us_status(st[-1])) if st else "UNKNOWN"})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, runs or NONE, None, None


PROVIDERS["mcp"] = p_mcp
SOURCES["purgatory"] = {"resort": "Purgatory Resort", "provider": "mcp", "operator": "Purgatory Resort", "tz": DEN,
                        "url": "https://www.purgatory.ski/mountain/weather-conditions-webcams/"}


def p_sandia(src):
    """Sandia Peak: the snow-report block renders lift and trail tables (rows carry data-status)."""
    page = fetch(src["url"])
    out = {}
    for view in ("lifts", "trails"):
        i = page.find(f'sf-report sf-view-{view}')
        block = page[i:page.find("</table>", i)] if i >= 0 else ""
        rows = []
        for m in re.finditer(r'<tr data-status="([a-z-]+)"><th scope="row">(.*?)</th>(.*?)</tr>', block, re.S):
            cells = [clean(c) for c in re.findall(r"<td>(.*?)</td>", m.group(3), re.S)]
            rows.append((clean(m.group(2)), us_status(m.group(1)), cells))
        out[view] = rows
    lifts = [{"name": n, "sector": None, "kind": us_kind("", n) if "carpet" in n.lower() else "Chairlift", "status": s} for n, s, _ in out["lifts"]]
    runs = [{"name": n, "sector": None, "level": US_LEVEL.get((c[-1].split("·")[0].strip().lower() if c else "")), "status": s} for n, s, c in out["trails"]]
    if not lifts:
        raise ValueError("no lifts")
    return lifts, runs or NONE, None, None


PROVIDERS["sandia"] = p_sandia
SOURCES.update({
    "brian-head": {"resort": "Brian Head Resort", "provider": "mcp", "operator": "Brian Head Resort", "tz": DEN, "url": "https://www.brianhead.com/weather-conditions-webcams/"},
    "pajarito": {"resort": "Pajarito Mountain", "provider": "mcp", "operator": "Pajarito Mountain", "tz": DEN, "url": "https://www.pajarito.ski/weather-conditions-webcams/lifts-and-trails/"},
    "sandia": {"resort": "Sandia Peak Ski Area", "provider": "sandia", "operator": "Sandia Peak Ski Area", "tz": DEN, "url": "https://sandia.ski/snow-report/"},
})


def p_sierra(src):
    """Sierra-at-Tahoe: lifts and trails are WordPress posts (sierra_lift / sierra_trail) rendered with a status badge."""
    page = re.sub(r"\s+", " ", fetch(src["url"]))
    lvl = {"novice": "green", "beginner": "green", "easiest": "green", "intermediate": "blue", "advanced": "black", "expert": "black", "double-black": "black"}
    lifts, runs = [], []
    for m in re.finditer(r'<li class="wp-block-post [^"]*type-sierra_(lift|trail)[^"]*">(.*?)(?=<li class="wp-block-post |</ul>)', page):
        body = m.group(2)
        name = re.search(r'class="lift-title[^"]*">(.*?)</h4>', body)
        st = re.search(r'sierra-status-badge[^>]*>\s*([A-Za-z -]+?)\s*</p>', body)
        if not name or not st:
            continue
        status = us_status(st.group(1))
        if m.group(1) == "lift":
            lifts.append({"name": clean(name.group(1)), "sector": None, "kind": us_kind("", clean(name.group(1))), "status": status})
        else:
            d = re.search(r"difficulty-icon--([a-z-]+)", body)
            runs.append({"name": clean(name.group(1)), "sector": None, "level": lvl.get(d.group(1)) if d else None, "status": status})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, runs or NONE, None, None


PROVIDERS["sierra"] = p_sierra
SOURCES["sierra-at-tahoe"] = {"resort": "Sierra-at-Tahoe Ski Resort", "provider": "sierra", "operator": "Sierra-at-Tahoe", "tz": LA,
                              "url": "https://sierraattahoe.com/lifts-trails-grooming/"}


MC_LEVEL = {"easy": "green", "moderate": "blue", "easiest": "green", "beginner": "green", "intermediate": "blue", "more-difficult": "blue", "difficult": "black",
            "advanced": "black", "most-difficult": "black", "expert": "black", "double-black": "black", "extreme": "black"}


def p_mc(src):
    """Sun Valley and Snowbasin: the mountain-report page renders lift and trail tables (mc__table) under accordion headings.
    `skip` drops sectors (Sun Valley's page also carries Dollar Mountain)."""
    page = re.sub(r"\s+", " ", fetch(src["url"]))
    skip = set(src.get("skip", ()))
    tok = re.compile(r'accordion__toggle[^>]*>([^<]+)<'
                     r'|<tr> <td> ([^<]+?) </td> <td class="mc__table-cell mc__table-cell-svg">.*?sr-only">([^<]*)</span>.*?sr-only">(Lift [A-Za-z ]+)</span>'
                     r'|mc__icon mc__icon-([a-z-]+)"></span> <span> ([^<]+?) </span> </td> <td class="mc__table-cell mc__table-cell-svg"> <span class="mc__icon mc__icon-[a-z-]+"></span> <span class="sr-only">(Trail [A-Za-z ]+)</span>')
    lifts, runs, seen, sector = [], [], set(), None
    for m in tok.finditer(page):
        if m.group(1):
            sector = clean(m.group(1))
        elif m.group(2):
            key = ("L", m.group(2).strip())
            if key in seen or sector in skip:
                continue
            seen.add(key)
            lifts.append({"name": clean(m.group(2)), "sector": None, "kind": us_kind(m.group(3), m.group(2)), "status": us_status(m.group(4)[5:])})
        elif m.group(6):
            key = ("T", sector, m.group(6).strip())
            if key in seen or sector in skip or m.group(5) in ("open", "closed"):
                continue
            seen.add(key)
            runs.append({"name": clean(m.group(6)), "sector": sector, "level": MC_LEVEL.get(m.group(5)), "status": us_status(m.group(7)[6:])})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, runs or NONE, None, None


PROVIDERS["mc"] = p_mc
SOURCES.update({
    "sun-valley": {"resort": "Sun Valley - Bald Mountain", "provider": "mc", "operator": "Sun Valley", "tz": DEN, "skip": ["Dollar Mountain"],
                   "url": "https://www.sunvalley.com/the-mountain/mountain-report"},
    "snowbasin": {"resort": "Snowbasin Resort", "provider": "mc", "operator": "Snowbasin Resort", "tz": DEN, "url": "https://www.snowbasin.com/the-mountain/mountain-report/"},
})


def p_telluride(src):
    """Telluride: the snow-report page renders a lift table and trail lists (tsr-report-app)."""
    page = re.sub(r"\s+", " ", fetch(src["url"]))
    i = page.find('id="tsr-report-app-lift-table"')
    table = page[i:page.find("</table>", i)] if i >= 0 else ""
    st = lambda s: {"open": "OPEN", "hold": "HOLD", "closed": "CLOSED"}.get(s, "UNKNOWN")
    lifts = [{"name": clean(m.group(2)), "sector": clean(m.group(3)), "kind": us_kind("", clean(m.group(2))), "status": st(m.group(1))}
             for m in re.finditer(r'<tr> <td><span class="tsr-report-app-icon-([a-z]+)"></span></td> <td>(.*?)</td> <td>(.*?)</td>', table)]
    lvl = {"novice": "green", "beginner": "green", "easiest": "green", "intermediate": "blue", "advanced": "black", "expert": "black", "extreme": "black"}
    runs, sector = [], None
    for m in re.finditer(r'<p class="tsr-report-app-trail-list-trail" data-level="([a-z-]*)"[^>]*> <span class="tsr-report-app-level"[^>]*></span> <span>(.*?)</span> <span>(.*?)</span> </p>|tsr-report-app-trail-list-lift"> <h4>(.*?)</h4>', page):
        if m.group(4):
            sector = clean(m.group(4))
            continue
        s = re.findall(r"tsr-report-app-icon-(open|hold|closed)", m.group(3))
        runs.append({"name": clean(m.group(2)), "sector": sector, "level": lvl.get(m.group(1)), "status": st(s[0]) if s else "CLOSED"})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, runs or NONE, None, None


PROVIDERS["telluride"] = p_telluride
SOURCES["telluride"] = {"resort": "Telluride Ski Area", "provider": "telluride", "operator": "Telluride Ski Resort", "tz": DEN, "url": "https://tellurideskiresort.com/snow-report/"}


def p_powmow(src):
    """Powder Mountain: the conditions page (Next.js) renders each lift with its trails and an Open/Closed tag;
    after "Adventure Terrain Status" the same blocks are cat/hike areas, kept as run sectors only."""
    page = fetch(src["url"])
    cut = page.find("Adventure Terrain Status")
    lifts, runs, seen, sector = [], [], set(), None
    tok = re.compile(r'status_liftName__\w+">(.*?)</span>.*?status_tag_([a-z]+)__'
                     r'|status_trailIcon__\w+" aria-hidden="true">(.*?)<span class="status_trailLabel__\w+"><span class="status_trailName__\w+">(.*?)</span>.*?status_tag_([a-z]+)__', re.S)
    for m in tok.finditer(page):
        if m.group(1):
            sector = clean(m.group(1))
            if ("L", sector) not in seen and (cut < 0 or m.start() < cut):
                seen.add(("L", sector))
                lifts.append({"name": sector, "sector": None, "kind": us_kind("", sector), "status": us_status(m.group(2))})
        elif ("T", m.group(4)) not in seen:
            seen.add(("T", m.group(4)))
            icon = m.group(3)
            level = "green" if "status_circle" in icon else "blue" if "status_square" in icon else "black" if "<svg" in icon else None
            runs.append({"name": clean(m.group(4)), "sector": sector, "level": level, "status": us_status(m.group(5))})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, runs or NONE, None, None


PROVIDERS["powmow"] = p_powmow
SOURCES["powder-mountain"] = {"resort": "Powder Mountain Ski Resort", "provider": "powmow", "operator": "Powder Mountain", "tz": DEN, "url": "https://powdermountain.com/conditions"}


def p_sugarbowl(src):
    """Sugar Bowl: the conditions page shows each lift with an open/closed/hold icon (no run list there)."""
    page = re.sub(r"\s+", " ", fetch(src["url"]))
    lifts, seen = [], set()
    for m in re.finditer(r'icon_lift_([a-z]+)\.svg"[^>]*data-update-id="(lift_\d+)_status_icon"[^>]*/></div> <div class="txt_0001_conditions">(.*?)</div>', page):
        if m.group(2) in seen:
            continue
        seen.add(m.group(2))
        lifts.append({"name": clean(m.group(3)), "sector": None, "kind": us_kind("", clean(m.group(3))), "status": us_status(m.group(1))})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, NONE, None, None


PROVIDERS["sugarbowl"] = p_sugarbowl
SOURCES["sugar-bowl"] = {"resort": "Sugar Bowl Resort", "provider": "sugarbowl", "operator": "Sugar Bowl", "tz": LA, "url": "https://www.sugarbowl.com/conditions"}


def p_whitefish(src):
    """Whitefish: the snow report renders each chair (wmr-lift-section) with its runs; difficulty is an inline SVG shape."""
    page = re.sub(r"\s+", " ", fetch(src["url"]))
    lifts, runs, seen, sector = [], [], set(), None
    tok = re.compile(r'data-wmr-lift-id="[^"]*"[^>]*><span>(.*?)</span></div>.*?wmr-lift-status-img" alt="([^"]*)"'
                     r'|<div class="wmr-run-row"><div class="wmr-col wmr-col-difficulty">(.*?)</div><div class="wmr-col-name"><p class="wmr-run-name">(.*?)</p>.*?wmr-col-status"><img[^>]*alt="([^"]*)"')
    for m in tok.finditer(page):
        if m.group(1):
            sector = clean(m.group(1))
            lifts.append({"name": sector, "sector": None, "kind": us_kind("", sector), "status": us_status(m.group(2))})
        elif m.group(4) not in seen:
            seen.add(m.group(4))
            svg = m.group(3)
            level = ("green" if "<circle" in svg else "blue" if "<rect" in svg else "black" if "<path" in svg or "<polygon" in svg else None)
            runs.append({"name": clean(m.group(4)), "sector": sector, "level": level, "status": us_status(m.group(5))})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, runs or NONE, None, None


PROVIDERS["whitefish"] = p_whitefish
SOURCES["whitefish"] = {"resort": "Whitefish Mountain Resort", "provider": "whitefish", "operator": "Whitefish Mountain Resort", "tz": DEN, "url": "https://skiwhitefish.com/snowreport/"}


def p_homewood(src):
    """Homewood: each lift is a toggle titled 'Name | Kind | Hours | Status | n / m runs'; runs carry data-level/data-status."""
    page = re.sub(r"\s+", " ", fetch(src["url"]))
    lifts, runs, seen, sector = [], [], set(), None
    lvl = {"beginner": "green", "intermediate": "blue", "advanced": "black", "expert": "black"}
    tok = re.compile(r'elementor-toggle-title" tabindex="0">([^<]+)<'
                     r'|data-level="([a-z]*)" data-status="([a-z-]*)"><div[^>]*><span[^>]*>[^<]*</span><span[^>]*><span[^>]*>([^<]+)</span>')
    for m in tok.finditer(page):
        if m.group(1):
            parts = [p.strip() for p in html.unescape(m.group(1)).split("|")]
            if len(parts) >= 4:
                sector = parts[0]
                lifts.append({"name": parts[0], "sector": None, "kind": us_kind(parts[1], parts[0]), "status": us_status(parts[3])})
        elif m.group(4).strip() not in seen:
            seen.add(m.group(4).strip())
            runs.append({"name": clean(m.group(4)), "sector": sector, "level": lvl.get(m.group(2)), "status": us_status(m.group(3))})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, runs or NONE, None, None


PROVIDERS["homewood"] = p_homewood
SOURCES["homewood"] = {"resort": "Homewood Ski Area", "provider": "homewood", "operator": "Homewood Mountain Resort", "tz": LA, "url": "https://skihomewood.com/snowreport/"}


RX_LEVEL = {**US_LEVEL, "beginner": "green", "novice": "green", "easy": "green", "circle": "green", "moderate": "blue", "square": "blue",
            "difficult": "black", "diamond": "black", "double-diamond": "black", "double-black": "black", "doublediamond": "black",
            "double_black": "black", "black_diamond": "black", "blue_square": "blue", "green_circle": "green", "most-difficult": "black",
            "more-difficult": "blue", "expert only": "black", "advanced-intermediate": "blue", "rect": "blue", "polygon": "black"}


def rx_block(page, spec):
    if not spec:
        return page
    i = page.find(spec[0])
    if i < 0:
        raise ValueError(f"no {spec[0]!r}")
    j = page.find(spec[1], i + len(spec[0])) if len(spec) > 1 and spec[1] else -1
    return page[i:j if j > 0 else None]


def p_rx(src):
    """A resort page that renders its own lift (and run) list in HTML. The source gives the regexes:
    `lift` with groups name, status (and kind); `run` with name, status (and level); a `sector` group in either regex
    marks a heading. `lifts_in` / `runs_in` = [start, end] markers cut the page first. `level` maps extra level words."""
    page = re.sub(r"\s+", " ", fetch(src["url"]))
    levels = {**RX_LEVEL, **src.get("level", {})}
    out = {}
    for what in ("lift", "run"):
        if not src.get(what):
            continue
        block, rows, seen, sector, head = rx_block(page, src.get(what + "s_in")), [], set(), None, ""
        for m in re.finditer(src[what], block, re.S):
            g = {k: v for k, v in m.groupdict().items() if v is not None}
            if "sector" in g and "name" not in g:
                sector = clean(g["sector"])
                continue
            if "levelhead" in g and "name" not in g:
                head = clean(g["levelhead"]).lower()
                continue
            name = clean(g.get("name"))
            if not name or (sector, name) in seen:
                continue
            seen.add((sector, name))
            st = clean(g.get("status"))
            row = {"name": name, "sector": sector, "status": src["status_map"].get(st, us_status(st)) if src.get("status_map") else us_status(st)}
            if what == "lift":
                row["kind"] = us_kind(clean(g.get("kind", "")), name)
            else:
                lv = clean(g.get("level", "")).lower() or head
                row["level"] = levels.get(lv) or levels.get(lv.split()[0] if lv else "") or next((v for k, v in levels.items() if k in lv and len(k) > 4), None)
            rows.append(row)
        out[what] = rows
    if not out.get("lift"):
        raise ValueError("no lifts")
    updated = None
    if src.get("updated"):  # regex with named groups y, mo, d, h, mi (resort local time)
        m = re.search(src["updated"], page)
        updated = local_iso(*(m.group(k) for k in ("y", "mo", "d", "h", "mi")), src["tz"]) if m else None
    return out["lift"], out.get("run") or NONE, updated, None


PROVIDERS["rx"] = p_rx


def _rx(rid, name, url, tz, lift, run=None, **kw):
    SOURCES[rid] = {"resort": name, "provider": "rx", "operator": name, "url": url, "tz": tz, "lift": lift, "run": run, **kw}


_rx("angel-fire", "Angel Fire Resort", "https://www.angelfireresort.com/trail-and-lift-status/", DEN,
    r'<tr> <td class="fw-700 uppercase">(?P<name>[^<]+)</td> <td><span class="status status-(?P<status>[a-z-]+)"',
    r'<h3>(?P<levelhead>[A-Za-z ]+)</h3>|<tr> <td class="fw-700 uppercase">(?P<name>[^<]+)</td> <td><span class="status status-(?P<status>[a-z-]+)"',
    lifts_in=["lift-report", "</table>"], runs_in=["<h2>Trail Status</h2>", "</section>"])
_rx("monarch", "Monarch Mountain", "https://skimonarch.com/conditions/", DEN,
    r'<td data-label="Lift Name"> (?P<name>[^<]+?) </td> <td [^>]*data-label="Status"> <span[^>]*>(?P<status>[^<]+)</span>',
    r'<td data-label="Trail"> (?P<name>[^<]+?) </td> <td [^>]*data-label="Difficulty"> <div class="difficulty-icon"> <svg[^>]*>\s*<(?P<level>[a-z]+).*?data-label="Status"> <span[^>]*>(?P<status>[^<]+)</span>',
    level={"path": "black"})

_rx("lookout-pass", "Lookout Pass", "https://skilookout.com/snow-report/", LA,
    r'data-lift-id="[^"]*"> <h4>(?P<name>[^<]+)</h4> <div class="lift-status-container"> <div class="lift-status [a-z-]*"> (?P<status>[A-Za-z ]+?) </div>',
    r'data-lift-id="[^"]*"> <h4>(?P<sector>[^<]+)</h4>|<td class="trail-name"> (?P<name>[^<]+?) </td> <td class="status-cell"> <span class="status-badge [a-z-]*"> (?P<status>[A-Za-z ]+?) </span>.*?difficulty-symbol (?P<level>[a-z-]+)"')
_rx("mt-rose", "Mount Rose Ski Tahoe", "https://skirose.com/snow-report/", LA,
    r'data-src="[^"]*/(?P<kind>[a-z0-9-]+)\.svg" class="report-icon lift-icon.*?<div class="rose-name"> (?P<name>[^<]+?) </div> </div> </div> <div class="column column-status"> <span[^>]*>(?P<status>[^<]+)</span>')
_rx("grand-targhee", "Grand Targhee Resort", "https://www.grandtarghee.com/mountain/reports-hours/lifts-trails-report", DEN,
    r'node--type-lift[^"]*"> <div class="cell title"> <div class="accordion-heading"> <button[^>]*>(?P<name>[^<]+)</button>(?:(?!</article>).)*?status [a-z-]+" title="(?P<status>[^"]+)"',
    r'node--type-lift[^"]*"> <div class="cell title"> <div class="accordion-heading"> <button[^>]*>(?P<sector>[^<]+)</button>'
    r'|node--type-trail[^"]*"> <div class="cell title"> <div class="d-flex ai-center"> <div class="f-icon level [a-z-]+" title="(?P<level>[^"]+)"> [^<]* </div> (?P<name>[^<]+?) </div>(?:(?!</article>).)*?status [a-z-]+" title="(?P<status>[^"]+)"')
_rx("red-lodge", "Red Lodge Mountain", "https://www.redlodgemountain.com/mountain/snow-report/", DEN,
    r'<div class="col-xs-4 chair-status [a-z-]*"><h3>Chair Status</h3><span class="chair-staus"><img[^>]*alt="(?P<status>[a-z-]+)"(?:(?!chair-header-right).)*chair-header-right[^>]*><h2>(?P<name>[^<]+)</h2>',
    r'chair-header-right[^>]*><h2>(?P<sector>[^<]+)</h2>|<div class="run row [a-z]+"> <div class="run-name[^>]*>(?P<name>[^<]+)</div> <div class="run-level[^>]*><img[^>]*alt="(?P<level>[a-z_]+)"(?:(?!run row).)*?<div class="run-status[^>]*><img[^>]*alt="(?P<status>[a-z_-]+)"')
_rx("powderhorn", "Powderhorn", "https://www.powderhorn.com/conditions/", DEN,
    r'<p class="pgri-clist__area">(?P<sector>[^<]+)</p>|<span class="pgri-clist__name"> (?P<name>[^<]+?) </span> <span class="pgri-clist__pill pgri-clist__pill--[a-z-]+">(?P<status>[^<]+)</span>',
    lifts_in=["pgri-clist--lifts", "</section>"])


def p_sundance(src):
    """Sundance: the mountain-report page fills itself from /api/mountain-information (lift-status, grooming = trails, terrain-parks)."""
    d = json.loads(fetch(src["api"]))
    lifts = [{"name": clean(x["Lifts"]), "sector": None, "kind": us_kind(x.get("type"), x["Lifts"]), "status": us_status(x.get("status_value"))}
             for x in d.get("lift-status") or [] if x.get("Lifts") and x.get("display", "yes") == "yes"]
    runs = [{"name": clean(x["Trails"]), "sector": x.get("type") or None, "level": US_LEVEL.get((x.get("difficulty") or "").lower()), "status": us_status(x.get("status_value"))}
            for key in ("grooming", "terrain-parks") for x in d.get(key) or [] if x.get("Trails") and x.get("display", "yes") == "yes"]
    if not lifts:
        raise ValueError("no lifts")
    return lifts, runs or NONE, None, None


PROVIDERS["sundance"] = p_sundance
SOURCES["sundance"] = {"resort": "Sundance Resort", "provider": "sundance", "operator": "Sundance Mountain Resort", "tz": DEN,
                       "url": "https://www.sundanceresort.com/mountain-report/", "api": "https://www.sundanceresort.com/api/mountain-information"}


ASPEN_KIND = {"1": "Chairlift", "2": "Chairlift", "3": "Chairlift", "4": "Detachable chairlift", "6": "Detachable chairlift", "8": "Gondola"}


def p_aspen(src):
    """Aspen Snowmass: each mountain's lift-status page loads /AspenSnowmass/LiftStatus/Feed?mountain=<feed key> (lifts only).
    `type` is the seat count; 8 = gondola. Lifts named Gondola/Carpet keep their own kind."""
    d = json.loads(fetch(src["feed"]))
    lifts = []
    for x in d.get("liftStatuses") or []:
        name = clean(x.get("liftName"))
        if not name:
            continue
        kind = us_kind("", name)
        if kind == "Lift":
            kind = ASPEN_KIND.get(str(x.get("type")), "Lift")
        lifts.append({"name": name, "sector": clean(x.get("area")) if clean(x.get("area")) != name else None, "kind": kind, "status": us_status(x.get("status"))})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, NONE, None, None


PROVIDERS["aspen"] = p_aspen
for _id, _key, _name in (("snowmass", "Snowmass", "Snowmass"), ("aspen-mountain", "AspenMountain", "Aspen Mountain"),
                         ("aspen-highlands", "AspenHighlands", "Aspen Highlands"), ("buttermilk", "Buttermilk", "Buttermilk")):
    SOURCES[_id] = {"resort": _name, "provider": "aspen", "operator": "Aspen Skiing Company", "tz": DEN,
                    "url": f"https://www.aspensnowmass.com/four-mountains/{_id}/lift-status",
                    "feed": f"https://www.aspensnowmass.com/AspenSnowmass/LiftStatus/Feed?mountain={_key}&areas=&isSummer=False"}
_rx("mission-ridge", "Mission Ridge", "https://missionridge.com/mountain-report", LA,
    r'<td class="title">(?P<name>[^<]+)</td> <td class="summit">(?P<status>[^<]+)</td>',
    r'<h4>(?P<sector>[^<]+)</h4>|(?:<td class="difficulty"><img[^>]*src="/media/trail-icons/mark-(?P<level>[a-z-]+)\.svg" /></td> )?<td class="trail">(?P<name>[^<]+)</td> <td class="status">(?P<status>[^<]*)</td>',
    status_map={"O": "OPEN", "X": "CLOSED", "AM": "OPEN", "PM": "OPEN", "": "CLOSED"},
    lifts_in=['<table class="status">', '</table>'], runs_in=['<table class="status trail">', None],
    updated=r'Last updated: (?P<h>\d+):(?P<mi>\d\d):\d\d, (?P<y>\d{4})-(?P<mo>\d\d)-(?P<d>\d\d) </p> <table class="status">')
_rx("bridger-bowl", "Bridger Bowl", "https://bridgerbowl.com/weather", DEN,
    r'<span class="shrink-0 font-bold"[^>]*>(?P<name>[^<]+)</span><span aria-hidden="true"[^>]*></span><span class="shrink-0"[^>]*>(?P<status>[^<]+)</span>',
    lifts_in=['id="lift-status"', '</section>'])

# Off for now: the page serves a stub instead of the report from time to time (Lookout Pass), 28 Dec 2026
for _k in ('lookout-pass',):
    SOURCES.pop(_k, None)
