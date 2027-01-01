# Switzerland and Germany (lane swiss-germany). Runs inside tools/lift_status.py (see README.md here).
#
# Platforms read here:
#   infosnow   APG|SGA iNFOSNOW, the Swiss lift-status system most smaller Swiss resorts embed
#              (www.infosnow.ch/~apgmontagne/?id=N&tab=web-wi or the web2 widget, xid=N); one provider, one id per area.
#   jungfrau   Jungfraubahnen's own live data (the JSON jungfrau.ch's piste report loads): Grindelwald-Wengen,
#              Grindelwald-First, Mürren-Schilthorn.
#   zugspitze  Bayerische Zugspitzbahn's live page (server-rendered): Zugspitze glacier, Garmisch-Classic.


def _is_kind(alt):
    """iNFOSNOW lift type words ('Sesselbahn - 4 Personen', 'Gruppenumlaufbahn', 'Ponylift', 'Luftseilbahn')."""
    t = (alt or "").lower()
    for words, kind in [(("kuppelbar", "détachable"), "Detachable chairlift"), (("sessel", "télésiège", "seggiovia"), "Chairlift"),
                        (("gondel", "umlaufbahn", "kabinen", "télécabine", "cabinovia"), "Gondola"),
                        (("luftseilbahn", "pendelbahn", "téléphérique", "funivia"), "Cable car"),
                        (("standseilbahn", "zahnrad", "bahn -", "funiculaire", "funicolare"), "Train"),
                        (("förderband", "teppich", "tapis", "tappeto"), "Magic carpet"),
                        (("skilift", "ponylift", "kinderlift", "bügel", "teller", "seillift", "téléski", "sciovia", "schlepp"), "Drag lift")]:
        if any(w in t for w in words):
            return kind
    return kind_of(alt)


def p_infosnow(src):
    """iNFOSNOW (APG|SGA): the web2 widget's script that resorts embed (…/?type=ajax&tab=web-js&xid=N), one block per
    category ('Anlagen (8/15 offen)', 'Pisten (…)'), each record with a state icon (1 open, 2 in preparation, 3 closed,
    0 no report) and a type icon whose alt text names the lift type or the run colour."""
    page = fetch(f"https://infosnow.ch/~apgmontagne/?type=ajax&tab=web-js&lang=de&xid={src['xid']}&saison=1").replace("\\'", "'")
    blocks = re.split(r'<div class="isBreakBox">', page)[1:]
    status = {"1": "OPEN", "2": "IN_PREVISION", "3": "CLOSED", "0": "UNKNOWN"}
    levels = {"blau": "blue", "rot": "red", "schwarz": "black", "gelb": "route", "grün": "green", "blau / rot": "red"}
    lifts, runs, found_runs = [], [], False
    for blk in blocks:
        title = clean(re.search(r'class="isH1[^"]*"[^>]*>(.*?)</div>', blk, re.S).group(1)) if 'class="isH1' in blk else ""
        cat = "lifts" if title.startswith("Anlagen") else "runs" if title.startswith("Pisten") else None
        if not cat:
            continue
        found_runs |= cat == "runs"
        for rec in re.findall(r'<div class="isRec">(.*?)<div class="isClear">', blk, re.S):
            st = re.search(r'pics/state/\d+/(\d+)\.svg', rec)
            typ = re.search(r'svg/color/[\d-]+\.svg" alt="([^"]*)"', rec)
            name = re.search(r'<div class="isTxt">(.*?)</div>', rec, re.S)
            if not name:
                continue
            name = re.sub(r"^[\w.]{1,5}\s*•\s*", "", clean(name.group(1)))  # 'C01 • Geils - Hahnenmoos': the code is the operator's
            alt = html.unescape(typ.group(1)) if typ else ""
            s = status.get(st.group(1) if st else "", "UNKNOWN")
            if cat == "lifts":
                lifts.append({"name": name, "sector": src.get("sector"), "kind": _is_kind(alt), "status": s})
            elif alt.lower().startswith("skipiste") or "piste" in alt.lower() and "funpark" not in alt.lower():
                lv = alt.split(" - ", 1)[1].strip().lower() if " - " in alt else ""
                runs.append({"name": name, "sector": src.get("sector"), "level": levels.get(lv), "status": s})
    if not lifts:
        raise ValueError("no lifts")
    return lifts, (runs if found_runs else NONE), None, None


def p_infosnow_multi(src):
    """Several iNFOSNOW areas shown on one resort page: src['areas'] = {xid: sector}."""
    lifts, runs, any_runs = [], [], False
    for i, (xid, sector) in enumerate(src["areas"].items()):
        if i:
            time.sleep(2)
        l, r, _, _ = p_infosnow({"xid": xid, "sector": sector})
        lifts += l
        if r != NONE:
            runs += r
            any_runs = True
    return lifts, (runs if any_runs else NONE), None, None


def p_jungfrau(src):
    """Jungfraubahnen: /api/live-data/resort, the JSON the piste report page (jungfrau.ch) loads; one entry per ski area."""
    data = json.loads(fetch("https://www.jungfrau.ch/api/live-data/resort?locale=de"))
    kinds = {"CHAIR_LIFT_2_SEATS": "Chairlift", "CHAIR_LIFT_4_SEATS": "Chairlift", "CHAIR_LIFT_6_SEATS": "Detachable chairlift",
             "SKI_LIFT": "Drag lift", "CABLE_CAR": "Gondola", "AERIAL_TRAMWAY": "Cable car", "RACK_RAILWAY": "Train",
             "FUNICULAR": "Train", "CONVEYOR_BELT": "Magic carpet"}
    levels = {"EASY": "blue", "MEDIUM": "red", "HARD": "black", "VARIANT": "route"}
    status = {"OPEN": "OPEN", "CLOSED": "CLOSED", "UNAVAILABLE": "CLOSED"}
    area = next((r for r in data["resorts"] if r["resort"]["id"] == src["area"]), None)
    if not area:
        raise ValueError(f"no area {src['area']}")
    lifts = [{"name": clean(x["name"]), "sector": None, "kind": kinds.get(x["liftType"]) or kind_of(x["name"]),
              "status": status.get(x["status"], "UNKNOWN")}
             for x in area["lifts"] if x.get("showInReport") and x["liftType"] in kinds]
    runs = [{"name": clean(x["name"]), "sector": None, "level": levels.get(x.get("difficulty")), "status": status.get(x["status"], "UNKNOWN")}
            for x in area["tracks"] if x.get("showInReport") and (x["trackType"].startswith("PISTE_") or x["trackType"] == "VALLEY_RUN")]
    upd = area.get("lastUpdated")
    updated = dt.datetime.fromisoformat(upd.replace("Z", "+00:00")).isoformat() if upd else None
    return lifts, runs, updated, None


def p_zugspitze(src):
    """Bayerische Zugspitzbahn (zugspitze.de/anlagen): per area ('Zugspitze', 'Garmisch-Classic'), 'Lifte & Bahnen' and
    'Pisten' lists, each row with a status dot (open, limited, closed, unknown)."""
    page = fetch(src["url"])
    parts = re.split(r'<h2[^>]*>(.*?)</h2>', page, flags=re.S)
    status = {"open": "OPEN", "limited": "OPEN", "closed": "CLOSED", "unknown": "UNKNOWN"}
    lifts, runs = [], []
    for i in range(1, len(parts) - 1, 2):
        if clean(parts[i]) != src["area"]:
            continue
        for h3, body in re.findall(r'<h3[^>]*>(.*?)</h3>(.*?)(?=<h3|$)', parts[i + 1], re.S):
            what = clean(h3)
            for dot, icon, name, typ in re.findall(r'status-list__dot--(\w+)".*?status-list__name">\s*<span class="icon ([\w-]+)[^>]*></span>(.*?)</div>'
                                                   r'\s*<div class="status-list__area">(.*?)</div>', body, re.S):
                name, typ = clean(name), clean(typ)
                if what.startswith("Lifte"):
                    kind = "Train" if "rack" in icon or "zahnrad" in typ.lower() else "Gondola" if "umlauf" in typ.lower() else _is_kind(typ)
                    lifts.append({"name": name, "sector": None, "kind": kind, "status": status.get(dot, "UNKNOWN")})
                elif what == "Pisten":
                    runs.append({"name": name, "sector": None, "level": None, "status": status.get(dot, "UNKNOWN")})
    if not lifts:
        raise ValueError(f"no area {src['area']}")
    return lifts, runs, None, None


PROVIDERS.update({"infosnow": p_infosnow, "infosnow_multi": p_infosnow_multi, "jungfrau": p_jungfrau, "zugspitze": p_zugspitze})

CH, DE = "Europe/Zurich", "Europe/Berlin"


def _isn(name, xid, url, operator, **kw):
    return {"resort": name, "provider": "infosnow", "operator": operator, "url": url, "xid": xid, "tz": CH, "host": "infosnow.ch", **kw}


SOURCES.update({
    "grindelwald-wengen": {"resort": "Grindelwald - Männlichen (Schlittelpiste)", "provider": "jungfrau", "operator": "Jungfraubahnen",
                           "url": "https://www.jungfrau.ch/de-ch/jungfrau-ski-region/pistenbericht/", "area": "grindelwald_wengen", "tz": CH},
    "grindelwald-first": {"resort": "Grindelwald First", "provider": "jungfrau", "operator": "Jungfraubahnen",
                          "url": "https://www.jungfrau.ch/de-ch/jungfrau-ski-region/pistenbericht/", "area": "grindelwald_first", "tz": CH},
    "muerren-schilthorn": {"resort": "Mürren/Schilthorn", "provider": "jungfrau", "operator": "Jungfraubahnen / Schilthornbahn",
                           "url": "https://www.jungfrau.ch/de-ch/jungfrau-ski-region/pistenbericht/", "area": "muerren_schilthorn", "tz": CH},
    "zugspitze": {"resort": "Gletscher-Skigebiet Zugspitze", "provider": "zugspitze", "operator": "Bayerische Zugspitzbahn",
                  "url": "https://zugspitze.de/anlagen", "area": "Zugspitze", "tz": DE},
    "garmisch-classic": {"resort": "Skigebiet Garmisch-Classic", "provider": "zugspitze", "operator": "Bayerische Zugspitzbahn",
                         "url": "https://zugspitze.de/anlagen", "area": "Garmisch-Classic", "tz": DE},
})


def p_arosa(src):
    """Arosa Lenzerheide's winter report (server-rendered): every lift with status and type, and under each lift the runs
    it serves (a run can appear under several lifts)."""
    page = fetch(src["url"])
    status = {"open": "OPEN", "closed": "CLOSED", "vorbereitung": "IN_PREVISION"}
    levels = {"blue": "blue", "red": "red", "black": "black", "yellow": "route", "orange": "route", "green": "green"}
    lifts, runs, seen = [], [], set()
    for st, cat, name in re.findall(r'anlagen-status--(\w+)[^>]*>(?:(?!anlagen-status--).)*?anlagen-cat--icon">\s*<i class="icon [\w-]+" aria-label="([^"]*)"'
                                    r'(?:(?!anlagen-status--).)*?facilities__name">([^<]*)<', page, re.S):
        lifts.append({"name": clean(name), "sector": None, "kind": _is_kind(cat), "status": status.get(st, "UNKNOWN")})
    for st, lv, name in re.findall(r'anlagen-status--(\w+)[^>]*>(?:(?!anlagen-status--).)*?anlagen-cat--difficulty__circle difficulty-(\w+)"[^>]*>'
                                   r'</span>\s*</span>\s*</div>\s*<div class="arrange-sizeFill">\s*<span>([^<]*)</span>', page, re.S):
        name = clean(name)
        if name not in seen:
            seen.add(name)
            runs.append({"name": name, "sector": None, "level": levels.get(lv), "status": status.get(st, "UNKNOWN")})
    return lifts, runs, None, None


PROVIDERS["arosa"] = p_arosa
SOURCES["arosa-lenzerheide"] = {"resort": "Arosa Lenzerheide", "provider": "arosa", "operator": "Arosa Bergbahnen / Lenzerheide Bergbahnen",
                                "url": "https://arosalenzerheide.swiss/de/Skigebiet/Bergbahnen/Wintersportbericht", "tz": CH}


def p_reportconnector(src):
    """The 'report-connector' status report (TYPO3, server-rendered), as on aletscharena.ch: one tile per lift / slope with
    data-element-type, a type icon title ('Gondelbahn', 'Blaue Piste') and a status class (2 open, 1 closed, 0 out of service)."""
    page = fetch(src["url"])
    status = {"2": "OPEN", "1": "CLOSED", "0": "OUT_OF_PERIOD", "3": "IN_PREVISION"}
    levels = {"blaue": "blue", "rote": "red", "schwarze": "black", "gelbe": "route", "grüne": "green"}
    lifts, runs = [], []
    for tile in page.split('<div class="report-connector__tile" ')[1:]:
        typ = re.search(r'data-element-type="(\w+)"', tile)
        icon = re.search(r'tile-title-icon" title="([^"]*)"', tile)
        name = re.search(r'tile-title-text"[^>]*data-title="([^"]*)"', tile)
        st = re.search(r'tile-status-text--(\d+)', tile)
        if not (typ and name):
            continue
        icon = html.unescape(icon.group(1)) if icon else ""
        s = status.get(st.group(1) if st else "", "UNKNOWN")
        if src.get("resort_id") and f'data-resort-id="{src["resort_id"]}"' not in tile[:300]:
            continue
        if typ.group(1) == "lifts":
            lifts.append({"name": clean(name.group(1)), "sector": None, "kind": _is_kind(icon), "status": s})
        elif typ.group(1) == "slopes":
            w = icon.split()[0].lower() if icon else ""
            runs.append({"name": clean(name.group(1)), "sector": None, "level": levels.get(w), "status": s})
    updated = None
    t = re.search(r"Letzte Aktualisierung: (\d{1,2})\. (\w+) (\d{4}), (\d{1,2})[.:](\d{2})", page)
    months = ["januar", "februar", "märz", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "dezember"]
    if t and t.group(2).lower() in months:
        updated = local_iso(t.group(3), months.index(t.group(2).lower()) + 1, t.group(1), t.group(4), t.group(5), src["tz"])
    return lifts, runs, updated, None


PROVIDERS["reportconnector"] = p_reportconnector
SOURCES["aletsch-arena"] = {"resort": "Aletsch Arena", "provider": "reportconnector", "operator": "Aletsch Bahnen",
                            "url": "https://www.aletscharena.ch/hier-jetzt/live/statusbericht/statusbericht-winter", "tz": CH}


def p_xplores(src):
    """xplores.ch interactive map (Laax embeds it): the resort page names the map's current publication and its live
    'operations' overlay (fed by iNFOSNOW); objects of type lift / slope joined with their operating state."""
    page = fetch(src["url"])
    mid = src["map"]
    pub = re.search(r'"publicationUrl":"(/api/public/maps/%s/publications/[^"]+)"' % mid, page)
    ops = re.search(r'"operationsUrl":"(/api/public/maps/%s/operations[^"]*)"' % mid, page)
    if not (pub and ops):
        raise ValueError("no map urls")
    snap = json.loads(fetch("https://www.xplores.ch" + pub.group(1).replace("\\u0026", "&")))["snapshot"]
    objs = snap["objects"]
    # a slope's colour on the map: blue / red / black / yellow (freeride route) / orange (park)
    colour = {"#3daaef": "blue", "#ff311f": "red", "#1a1919": "black", "#ffda1c": "route"}
    run_colour = {}
    for f in snap.get("featureCollection", {}).get("features", []):
        pr = f.get("properties") or {}
        c = ((pr.get("presentation") or {}).get("line") or {}).get("color")
        if pr.get("layerId") == "slopes" and c:
            run_colour.setdefault(pr.get("resortObjectPublicId"), colour.get(c.lower()))
    time.sleep(2)
    states = {s["resortObjectPublicId"]: s for s in json.loads(fetch("https://www.xplores.ch" + ops.group(1).replace("\\u0026", "&")))["operatingStates"]}
    status = {"open": "OPEN", "closed": "CLOSED", "soon": "IN_PREVISION", "unknown": "UNKNOWN"}
    codes = {"GB": "Gondola", "SB": "Chairlift", "LSB": "Cable car", "LB": "Cable car", "SL": "Drag lift", "FB": "Magic carpet"}
    levels = {"13": "blue", "14": "red", "15": "black", "16": "route", "17": "red"}
    lifts, runs = [], []
    for o in objs:
        if o["type"] not in ("lift", "slope"):
            continue
        name = clean(o["name"].get("de") or o["name"].get("en") or "")
        st = states.get(o["publicId"])
        s = status.get(((st or {}).get("effective") or {}).get("status"), "UNKNOWN")
        if o["type"] == "lift":
            code = name.split()[0]
            lifts.append({"name": name, "sector": None, "kind": codes.get(code) or kind_of(name), "status": s})
        else:
            lv = ((((st or {}).get("physical") or {}).get("difficulty")) or {}).get("code")
            runs.append({"name": name, "sector": None, "level": levels.get(str(lv)) or run_colour.get(o["publicId"]), "status": s})
    return lifts, runs, None, None


PROVIDERS["xplores"] = p_xplores
SOURCES["laax"] = {"resort": "Laax", "provider": "xplores", "operator": "Weisse Arena Bergbahnen", "url": "https://www.laax.com/de/map",
                   "map": "b09f74b0-e9e6-4683-91fe-1d97efcb104b", "tz": CH}

# iNFOSNOW lift-type codes (the type icons resort sites reuse): drag 1/2/65, chair 3-7/55, train 8/51/57, gondola 9/41/122,
# cable car 10/39/281, magic carpet 58; run colours 13 blue, 14 red, 15 black, 16 yellow (route), 17 blue/red.
IS_KIND = {1: "Drag lift", 2: "Drag lift", 65: "Drag lift", 3: "Chairlift", 4: "Chairlift", 5: "Chairlift", 6: "Chairlift",
           7: "Detachable chairlift", 55: "Chairlift", 8: "Train", 51: "Train", 57: "Train", 9: "Gondola", 41: "Gondola",
           122: "Gondola", 10: "Cable car", 39: "Cable car", 281: "Cable car", 58: "Magic carpet"}
IS_LEVEL = {13: "blue", 14: "red", 15: "black", 16: "route", 17: "red"}


def p_adelbodenlenk(src):
    """Adelboden-Lenk's 'open lifts and pistes' page (server-rendered, iNFOSNOW type icons): one tab per area, each with
    'Cable cars' and 'Slopes' accordions; the state icon is bg-success (open), bg-danger (closed), bg-warning (in preparation)."""
    page = fetch(src["url"])
    tab = page.split(f'id="tab-content-{src["tab"]}"', 1)
    if len(tab) < 2:
        raise ValueError(f"no tab {src['tab']}")
    body = re.split(r'id="tab-content-\d+"', tab[1], maxsplit=1)[0]
    status = {"bg-success": "OPEN", "bg-danger": "CLOSED", "bg-warning": "IN_PREVISION"}
    lifts, runs = [], []
    for grp in re.split(r'accordion-facilities__title', body)[1:]:
        title = clean(grp[grp.find(">") + 1:grp.find("<")])
        for code, name, st in re.findall(r'icon-facility-(\d+)"></span>\s*</div>\s*<div class="ms-3 w-100">\s*<(?:span|div) class="facilities-item__title">(.*?)</(?:span|div)>'
                                         r'.*?facilities-item__state-icon ([\w-]+)', grp, re.S):
            if title.startswith("Cable cars") or title.startswith("Bergbahnen") or title.startswith("Anlagen"):
                lifts.append({"name": clean(name), "sector": None, "kind": IS_KIND.get(int(code)) or kind_of(name), "status": status.get(st, "UNKNOWN")})
            elif title.startswith("Slopes") or title.startswith("Pisten"):
                runs.append({"name": clean(name), "sector": None, "level": IS_LEVEL.get(int(code)), "status": status.get(st, "UNKNOWN")})
    return lifts, runs, None, None


PROVIDERS["adelbodenlenk"] = p_adelbodenlenk
SOURCES.update({
    "adelboden-lenk": {"resort": "Adelboden - Lenk", "provider": "adelbodenlenk", "operator": "Adelboden-Lenk", "tab": "46", "tz": CH,
                       "url": "https://www.adelboden-lenk.ch/en/Service/Lifts-and-pistes"},
    "betelberg": {"resort": "Betelberg", "provider": "adelbodenlenk", "operator": "Lenk Bergbahnen", "tab": "35", "tz": CH,
                  "url": "https://www.adelboden-lenk.ch/en/Service/Lifts-and-pistes"},
})

SOURCES.update({
    # iNFOSNOW areas, each as the resort's own site embeds it (id / xid in the embed URL)
    "flumserberg": _isn("Flumserberg", 37, "https://www.flumserberg.ch/de/informationen/Geoeffnete-Anlagen/Winter", "Bergbahnen Flumserberg"),
    "klewenalp": _isn("Klewenalp - Stockhütte", 64, "https://www.klewenalp.ch/", "Bergbahnen Beckenried-Emmetten"),
    "elm": _isn("Elm", 65, "https://sportbahnenelm.ch/de/sportbahnen-elm/live-status.html", "Sportbahnen Elm"),
    "scuol": _isn("Scuol Motta Naluns", 178, "https://www.bergbahnen-scuol.ch/de/informationen/offene-anlagen-pisten", "Bergbahnen Motta Naluns Scuol-Ftan-Sent"),
    "belalp": _isn("Belalp", 54, "https://www.belalp.ch/de/pisten-status", "Belalp Bahnen"),
    "melchsee-frutt": _isn("Melchsee-Frutt", 117, "https://frutt.ch/anlagen-und-karte", "Sportbahnen Melchsee-Frutt"),
    "cimetta": _isn("Cimetta", 163, "https://www.cardada.ch/de", "Cardada Impianti Turistici"),
    "unterbaech": _isn("Unterbäch - Eischoll", 223, "https://unterbaech.ch/live-aktuelles/wintersportbericht/", "Bergbahnen Unterbäch"),
    "elsigen-metsch": _isn("Elsigenalp", 112, "https://elsigen-metsch.ch/wintersportbericht", "Elsigen-Metsch Bahnen"),
    "moleson": _isn("Moléson", 244, "https://www.moleson.ch/", "Moléson-sur-Gruyères"),
})


def p_sismedia(src):
    """SISAG 'Sismedia' facility list (TYPO3 fmd_sismedia, server-rendered, as on engelberg.ch): each item has a status icon
    (icon-status-check / -error / -ongoing) and a Sismedia type icon (gondelbahn, sesselbahn4, pisteleicht, talabfahrt...)."""
    page = fetch(src["url"])
    status = {"check": "OPEN", "error": "CLOSED", "ongoing": "IN_PREVISION"}
    kinds = {"gondelbahn": "Gondola", "pendelbahn": "Cable car", "standseilbahn": "Train", "skilift": "Drag lift", "foerderband": "Magic carpet",
             "zahnradbahn": "Train", "kinderlift": "Drag lift"}
    levels = {"pisteleicht": "blue", "pistemittel": "red", "pisteschwer": "black", "talabfahrt": None, "skiroute": "route", "freeride": "route"}
    lifts, runs = [], []
    for st, icon, name in re.findall(r'icon-status-([\w-]+)"></i>.*?Icons/Sismedia/([\w-]+)\.svg"/?>.*?<p>(.*?)</p>', page, re.S):
        s = status.get(st, "UNKNOWN")
        if icon in kinds or icon.startswith("sesselbahn"):
            lifts.append({"name": clean(name), "sector": None, "kind": kinds.get(icon) or ("Detachable chairlift" if icon == "sesselbahn6" else "Chairlift"), "status": s})
        elif icon in levels:
            runs.append({"name": clean(name), "sector": None, "level": levels[icon], "status": s})
    return lifts, runs, None, None


PROVIDERS["sismedia"] = p_sismedia
SOURCES["engelberg"] = {"resort": "Engelberg Titlis", "provider": "sismedia", "operator": "Titlis Bergbahnen / Brunni-Bahnen", "url": "https://www.engelberg.ch/offene-anlagen/", "tz": CH}


def p_glacier3000(src):
    """Glacier 3000's live page (server-rendered): 'Skipisten' and 'Anlagen' lists, each point with a green / orange / red
    status label, and 'letzte Aktualisierung: 28.12.2026, 15:39'."""
    page = fetch(src["url"])
    status = {"green": "OPEN", "orange": "IN_PREVISION", "red": "CLOSED"}
    lifts, runs, seen = [], [], set()
    for blk in re.split(r'm_BlockOpeningList_title">', page)[1:]:
        title = blk[:blk.find("<")].strip()
        for st, icon, name in re.findall(r'm_StatusLabel-(\w+)"><span class="m_StatusLabel_icon">.*?</span></span>(<i class="a_IconSlope[^"]*"|)'
                                         r'.*?BlockOpeningPoint_title">([^<]*)', blk.split("m_BlockOpeningList_title")[0], re.S):
            name = clean(name)
            if title == "Skipisten":
                lv = re.search(r"a_IconSlope-(\w+)", icon)
                runs.append({"name": name, "sector": None, "level": {"blue": "blue", "red": "red", "black": "black"}.get(lv.group(1) if lv else ""),
                             "status": status.get(st, "UNKNOWN")})
            elif title == "Anlagen" and name not in seen:
                seen.add(name)
                lifts.append({"name": name, "sector": None, "kind": kind_of(name), "status": status.get(st, "UNKNOWN")})
    t = re.search(r"letzte Aktualisierung: (\d{2})\.(\d{2})\.(\d{4}), (\d{1,2}):(\d{2})", page)
    updated = local_iso(t.group(3), t.group(2), t.group(1), t.group(4), t.group(5), src["tz"]) if t else None
    return lifts, runs, updated, None


PROVIDERS["glacier3000"] = p_glacier3000
SOURCES["glacier-3000"] = {"resort": "Glacier 3000", "provider": "glacier3000", "operator": "Glacier 3000", "url": "https://www.glacier3000.ch/de/live-offnungen/", "tz": CH}
SOURCES["obersaxen"] = _isn("Obersaxen", 53, "https://www.obersaxen-mundaun.ch/de/betriebszeiten-berichte/wintersportbericht", "Bergbahnen Obersaxen Mundaun")


def p_facilityitem(src):
    """Swiss resort sites built on the same template as graechen.ch (server-rendered 'facility-item' sections with iNFOSNOW
    type icons icon-facility-N and a state badge bg-success / bg-danger / bg-warning)."""
    page = fetch(src["url"])
    status = {"bg-success": "OPEN", "bg-danger": "CLOSED", "bg-warning": "IN_PREVISION", "bg-secondary": "CLOSED"}
    lifts, runs = [], []
    for sec in page.split('<section class="facility-item')[1:]:
        code = re.search(r"icon-facility-(\d+)", sec)
        name = re.search(r'facility-item__title-text">(.*?)</h\d>', sec, re.S)
        st = re.search(r'facility-item__state ([\w-]+)', sec)
        sub = re.search(r'facility-item__subtitle-text">(.*?)</span>', sec, re.S)
        if not name:
            continue
        sub = clean(sub.group(1)).lower() if sub else ""
        s = status.get(st.group(1) if st else "", "UNKNOWN")
        code = int(code.group(1)) if code else None
        if code is None and "icon-ski" in sec[:300] and "piste" in sub:
            lv = next((v for k, v in {"blau": "blue", "rot": "red", "schwarz": "black", "gelb": "route", "route": "route"}.items() if k in sub), None)
            runs.append({"name": clean(name.group(1)), "sector": None, "level": lv, "status": s})
        elif code is None:
            continue
        elif code in IS_KIND:
            lifts.append({"name": clean(name.group(1)), "sector": None, "kind": IS_KIND[code], "status": s})
        elif code in IS_LEVEL:
            runs.append({"name": clean(name.group(1)), "sector": None, "level": IS_LEVEL[code], "status": s})
    return lifts, runs, None, None


PROVIDERS["facilityitem"] = p_facilityitem
SOURCES["graechen"] = {"resort": "Grächen", "provider": "facilityitem", "operator": "Bergbahnen Grächen", "url": "https://graechen.ch/de/Info-Service/Lifte", "tz": CH}


def p_alpenplus(src):
    """Alpen Plus resorts (brauneck-bergbahn.de, alpenbahnen-spitzingsee.de): server-rendered 'Liftstatus' and 'Pistenstatus'
    tables, each row a State label (Geöffnet / Geschlossen / In Vorbereitung) then the title with an icon-ski-* type icon."""
    _last = {}

    def rows(url):
        page = _last["page"] = fetch(url)
        return re.findall(r'State_label__\w+">([^<]*)</p></div></div><div class="Title_title__\w+">(?:<i class="[^"]*icon-ski-([\w-]+)"[^>]*></i>)?'
                          r'<span>(.*?)</span></div>(.*?)(?=<div class="State_state__|$)', page, re.S)
    status = lambda t: {"geöffnet": "OPEN", "geschlossen": "CLOSED", "in vorbereitung": "IN_PREVISION"}.get(clean(t).lower(), "UNKNOWN")
    kinds = {"ropeway": "Gondola", "cablecar": "Cable car", "tow": "Drag lift", "draglift": "Drag lift", "carpet": "Magic carpet", "conveyor": "Magic carpet"}
    lifts = [{"name": clean(n), "sector": None, "kind": "Chairlift" if ic.startswith("chair") else kinds.get(ic) or kind_of(n), "status": status(st)}
             for st, ic, n, _ in rows(src["url"])]
    time.sleep(2)
    levels = {"leicht": "blue", "mittel": "red", "schwer": "black", "skiroute": "route"}
    runs = []
    for st, ic, n, rest in rows(src["runs_url"]):
        typ = re.search(r'Type_label__\w+">([^<]*)</p>', rest)
        runs.append({"name": clean(n), "sector": None, "level": levels.get(clean(typ.group(1)).lower()) if typ else None, "status": status(st)})
    if not runs and "Keine Pisten gefunden" in _last.get("page", ""):
        return lifts, NONE, None, None  # the run page lists no runs at all ("Keine Pisten gefunden!"): no run list today
    return lifts, runs, None, None


PROVIDERS["alpenplus"] = p_alpenplus
SOURCES.update({
    "brauneck": {"resort": "Brauneck", "provider": "alpenplus", "operator": "Brauneck- und Wallbergbahnen (Alpen Plus)", "tz": DE,
                 "url": "https://www.brauneck-bergbahn.de/de/lift-pistenstatus.html", "runs_url": "https://www.brauneck-bergbahn.de/de/pistenstatus.html"},
    "spitzingsee": {"resort": "Skigebiet Spitzingsee - Tegernsee", "provider": "alpenplus", "operator": "Alpenbahnen Spitzingsee (Alpen Plus)", "tz": DE,
                    "url": "https://www.alpenbahnen-spitzingsee.de/de/liftstatus.html", "runs_url": "https://www.alpenbahnen-spitzingsee.de/de/pistenstatus.html"},
})


def p_davos_area(src):
    """One ski area of the Davos Klosters report (existing p_davos), kept to the sectors named in src['sectors']."""
    lifts, runs, updated, station = p_davos(dict(src, url=SOURCES["davos-klosters"]["url"]))
    keep = lambda rows: [r for r in rows if r.get("sector") in src["sectors"]]
    return keep(lifts), (keep(runs) if runs is not NONE else runs), updated, station


PROVIDERS["davos_area"] = p_davos_area
SOURCES.update({
    "rinerhorn": {"resort": "Rinerhorn", "provider": "davos_area", "operator": "Davos Klosters Bergbahnen", "sectors": ["Rinerhorn"], "tz": CH,
                  "url": "https://www.davos.ch/entdecken/berge-in-davos-klosters/wintersportbericht/anlagen-und-pistenbericht"},
    "madrisa": {"resort": "Madrisa", "provider": "davos_area", "operator": "Davos Klosters Bergbahnen", "sectors": ["Madrisa"], "tz": CH,
                "url": "https://www.davos.ch/entdecken/berge-in-davos-klosters/wintersportbericht/anlagen-und-pistenbericht"},
})


def p_chasseral(src):
    """chasseral-snow.ch 'Etat des installations': one cms-installation tile per drag lift (is-open / is-closed). No piste list."""
    page = fetch(src["url"])
    st = {"open": "OPEN", "closed": "CLOSED"}
    lifts = [{"name": clean(n), "sector": None, "kind": "Drag lift", "status": st.get(s, "UNKNOWN")}
             for s, n in re.findall(r'cms-installation is-([a-z]+)"><strong>([^<]+)</strong>', page)]
    return lifts, NONE, None, None


PROVIDERS["chasseral"] = p_chasseral
SOURCES["bugnenets-savagnieres"] = {"resort": "Bugnenets-Savagnières", "provider": "chasseral", "operator": "Téléskis Chasseral – Les Bugnenets-Savagnières",
                                    "url": "https://www.chasseral-snow.ch/installations/", "tz": CH}
SOURCES["evolene"] = _isn("Evolène", 63, "https://www.evolene-region.ch/fr/live-espace-dent-blanche", "Télé-Evolène")


SDDS4_KIND = {601: "Drag lift", 602: "Chairlift", 610: "Drag lift", 604: "Gondola", 605: "Cable car", 606: "Train", 607: "Chairlift", 608: "Chairlift",
              609: "Chairlift", 612: "Chairlift", 617: "Magic carpet"}
SDDS4_LEVEL = {288: "blue", 320: "red", 326: "black"}


def p_sdds4(src):
    """Intermaps server-rendered snow reports (sdds4.intermaps.com/<area>/*.aspx, srm.intermaps.com/reports/...), which
    resorts embed or link. Sections are headings naming 'Anlagen' / 'Lifte' and 'Pisten'; each row has a status icon then a
    type icon then the name. Numeric status icons are read from the page's own legend (offen / geschlossen / in
    Vorbereitung / keine Meldung); srm reports use open.svg / closed.svg. src may carry 'levels' {type code: colour}."""
    page = fetch(src["url"])
    def word(t):
        t = t.strip().lower()
        return ("UNKNOWN" if "keine" in t else "IN_PREVISION" if "vorbereitung" in t or "preparation" in t
                else "IN_PREVISION" if t == "inprep" else "CLOSED" if "geschlossen" in t or "closed" in t else "OPEN" if "offen" in t or "open" in t else "UNKNOWN")
    legend = {c: word(t) for c, t in re.findall(r'icon_set/(\d+)\.png"\s*/?>\s*([^<]+)', page)}
    legend.update({c: "UNKNOWN" for c in re.findall(r'/(\d+)\.png"\s*/?>\s*keine Meldung', page)})
    levels = {**SDDS4_LEVEL, "slope_blue": "blue", "slope_red": "red", "slope_black": "black", "slope_route": "route", "slope_route2": "route", **{int(k): v for k, v in src.get("levels", {}).items()}}
    kinds = {**SDDS4_KIND, **{int(k): v for k, v in src.get("kinds", {}).items()}}
    row = re.compile(r'<img src="[^"]*/([\w-]+)\.(?:png|svg)"\s*/?>\s*<img src="[^"]*/([\w-]+)\.(?:png|svg)"\s*/?>\s*(?:<div[^>]*>)?\s*([^<]+)')
    parts = re.split(r'<h\d[^>]*>([^<]{2,80})</h\d>', page)
    lifts, runs, updated = [], [], None
    for head, body in zip(parts[1::2], parts[2::2]):
        head = clean(head).lower()
        rows = [(legend.get(s) or word(s), int(ty) if ty.isdigit() else ty, clean(n)) for s, ty, n in row.findall(body) if clean(n)]
        if ("anlagen" in head or head.startswith(("lifte", "bahnen"))) and "funpark" not in head:
            lifts += [{"name": n, "sector": None, "kind": kinds.get(ty) or kind_of(n), "status": s} for s, ty, n in rows]
        elif "pisten" in head and "funpark" not in head:
            runs += [{"name": n, "sector": None, "level": levels.get(ty), "status": s} for s, ty, n in rows]
        m = re.search(r"Letzte Aktualisierung:\s*(?:<b>)?\s*(\d\d)\.(\d\d)\.(\d{4}),? (\d\d):(\d\d)", body)
        if m and not updated:
            d, mo, y, h, mi = m.groups()
            updated = local_iso(y, mo, d, h, mi, src["tz"])
    return lifts, runs, updated, None


PROVIDERS["sdds4"] = p_sdds4
SOURCES["savognin"] = {"resort": "Savognin", "provider": "sdds4", "operator": "Savognin Bergbahnen", "tz": CH,
                       "url": "https://sdds4.intermaps.com/savognin/snowreport_savognin_bivio_albula.aspx?lang=de"}
SOURCES["corvatsch"] = _isn("Corvatsch-Furtschellas", 42, "https://www.corvatsch-diavolezza.ch/betriebszeiten-tarife/anlagen-und-pisten", "Corvatsch AG")


def p_leukerbad(src):
    """leukerbad.ch/anlagen: server-rendered rows per <h3> section ('Bahnen', 'Skipisten / Funpark'). A lift row carries an
    iNFOSNOW type icon (apg_icons/N.svg), a piste row a colour icon (apg_icons/lkb_slopes_<colour>.svg) and its number;
    then the name (font-bold) and a lift-state class (open / in_preparation / closed)."""
    page = fetch(src["url"])
    st = {"open": "OPEN", "in_preparation": "IN_PREVISION", "closed": "CLOSED"}
    colours = {"blue": "blue", "red": "red", "black": "black", "yellow": "route", "orange": "route"}
    parts = re.split(r'<h3[^>]*>([^<]{2,60})</h3>', page)
    lifts, runs, updated = [], [], None
    for head, body in zip(parts[1::2], parts[2::2]):
        head, seen = head.strip(), set()
        if head == "Bahnen":
            for code, name, s in re.findall(r'apg_icons/(\d+)\.svg"[^>]*>\s*</div>.*?font-bold[^"]*">([^<]+)</span>.*?lift-state ([a-z_]+)', body, re.S):
                if name not in seen:
                    seen.add(name)
                    lifts.append({"name": clean(name), "sector": None, "kind": IS_KIND.get(int(code)) or kind_of(name), "status": st.get(s, "UNKNOWN")})
        elif head.startswith("Skipisten"):
            for col, num, name, s in re.findall(r'lkb_slopes_([a-z]+)\.svg".*?font-bold">([^<]*)</span>.*?font-bold[^"]*">([^<]+)</span>.*?lift-state ([a-z_]+)', body, re.S):
                if name not in seen:
                    seen.add(name)
                    runs.append({"name": clean(f"{num} {name}"), "sector": None, "level": colours.get(col), "status": st.get(s, "UNKNOWN")})
            m = re.search(r"Zuletzt aktualisiert: (\d\d)\.(\d\d)\.(\d{4}), (\d\d):(\d\d)", body)
            if m:
                d, mo, y, h, mi = map(int, m.groups())
                updated = local_iso(y, mo, d, h, mi, src["tz"])
    return lifts, runs, updated, None


PROVIDERS["leukerbad"] = p_leukerbad
SOURCES["leukerbad-torrent"] = {"resort": "Leukerbad (Torrent)", "provider": "leukerbad", "operator": "Torrent-Bahnen Leukerbad-Albinen",
                                "url": "https://leukerbad.ch/anlagen", "tz": CH}
SOURCES.update({
    "sudelfeld": {"resort": "Sudelfeld - Bayrischzell", "provider": "sdds4", "operator": "Bergbahnen Sudelfeld (Alpen Plus)", "tz": DE,
                  "url": "https://sdds4.intermaps.com/alpenplus/detail_sudelfeld.aspx"},
    "grosser-arber": {"resort": "Großer Arber", "provider": "sdds4", "operator": "Arber-Bergbahn", "tz": DE,
                      "url": "https://srm.intermaps.com/reports/arber/arber.aspx?lang=de",
                      "levels": {417: "blue", 419: "red", 422: "black"}, "kinds": {21: "Magic carpet", 23: "Gondola", 30: "Chairlift", 31: "Drag lift"}},
})


def p_statusbox(src):
    """bergbahnen-hindelang-oberjoch.de/status/: <li class="lift|skirun"> rows with a status-icon open / closed class.
    The page gives no piste difficulty."""
    page = fetch(src["url"])
    st = {"open": "OPEN", "closed": "CLOSED"}
    rows = re.findall(r'<li class="(lift|skirun)">\s*<span class="status-icon ([a-z]+)"[^>]*>.*?</span>\s*(?:<a[^>]*>)?\s*([^<]+)', page, re.S)
    lifts = [{"name": clean(n.replace("&shy;", "")), "sector": None, "kind": kind_of(clean(n.replace("&shy;", ""))), "status": st.get(s, "UNKNOWN")}
             for c, s, n in rows if c == "lift"]
    runs = [{"name": clean(n), "sector": None, "level": None, "status": st.get(s, "UNKNOWN")} for c, s, n in rows if c == "skirun"]
    return lifts, runs, None, None


PROVIDERS["statusbox"] = p_statusbox
SOURCES["hindelang-oberjoch"] = {"resort": "Hindelang Oberjoch", "provider": "statusbox", "operator": "Bergbahnen Hindelang-Oberjoch",
                                 "url": "https://www.bergbahnen-hindelang-oberjoch.de/status/", "tz": DE}


def p_okb(src):
    """OK Bergbahnen (ok-bergbahnen.com/info-service/anlagen-pistenstatus/): one server-rendered panel per mountain
    (id okb-status-panel-<x>) with groups 'Lifte:' and 'Pisten:'; rows hold the name (pistes with a badge leicht / mittel /
    schwer and a number) and a tag geöffnet / geschlossen / in Vorbereitung."""
    page = fetch(src["url"])
    st = {"geöffnet": "OPEN", "geschlossen": "CLOSED", "in vorbereitung": "IN_PREVISION"}
    lv = {"leicht": "blue", "mittel": "red", "schwer": "black"}
    lifts, runs = [], []
    for pid, sector in src["panels"].items():
        i = page.find(f'id="okb-status-panel-{pid}"')
        if i < 0:
            raise ValueError(f"no panel {pid}")
        panel = page[i:page.find('id="okb-status-panel-', i + 10) if page.find('id="okb-status-panel-', i + 10) > 0 else None]
        for group in re.split(r'panel-title okb-label">', panel)[1:]:
            title = group[:group.find("<")].strip().rstrip(":").lower()
            for name, tag in re.findall(r'<span class="okb-status__panel-name">(.*?)</span>\s*<span class="okb-tag[^"]*">([^<]+)</span>', group, re.S):
                badge = re.search(r'panel-badge--(\w+)">([^<]*)</span>', name)
                label = clean(re.sub(r"<[^>]+>", " ", re.sub(r'<span class="okb-status__panel-badge[^>]*>[^<]*</span>', "", name)))
                s = st.get(clean(tag).lower(), "UNKNOWN")
                if title == "lifte":
                    lifts.append({"name": label, "sector": sector, "kind": kind_of(label), "status": s})
                elif title == "pisten":
                    runs.append({"name": f"{badge.group(2)} {label}".strip() if badge else label, "sector": sector,
                                 "level": lv.get(badge.group(1)) if badge else None, "status": s})
    return lifts, runs, None, None


PROVIDERS["okb"] = p_okb
_OKB = "https://www.ok-bergbahnen.com/info-service/anlagen-pistenstatus/"
SOURCES.update({
    "fellhorn-kanzelwand": {"resort": "Skigebiet Fellhorn/Kanzelwand", "provider": "okb", "operator": "Oberstdorf Kleinwalsertal Bergbahnen", "url": _OKB, "tz": DE,
                            "panels": {"fellhorn-fhb": "Fellhorn", "fellhorn-kwb": "Kanzelwand"}},
    "soellereck": {"resort": "Skigebiet Söllereck", "provider": "okb", "operator": "Oberstdorf Kleinwalsertal Bergbahnen", "url": _OKB, "tz": DE,
                   "panels": {"soellereck-soellereck": "Söllereck"}},
})


def p_npt3lifts(src):
    """skiliftkarussell.de lift table (TYPO3 npt3intermaps_liftlist, server-rendered): one <tbody data-resort> per area,
    rows with data-status status-yes / status-no / other and a type title ('6er Sesselbahn'). Lifts only; no piste list."""
    page = fetch(src["url"])
    st = {"status-yes": "OPEN", "status-no": "CLOSED"}
    lifts = []
    for body in page.split('<tbody data-resort=')[1:]:
        area = re.search(r'resort-name">([^<]+)', body)
        for s, name, typ in re.findall(r'npt3intermaps-lift-table__lift[^"]*" data-status="([\w-]+)".*?<strong>([^<]+)</strong>.*?lift-icon--type[^"]*" title="([^"]*)"', body, re.S):
            lifts.append({"name": clean(name), "sector": clean(area.group(1)) if area else None, "kind": kind_of(typ) or kind_of(name),
                          "status": st.get(s, "CLOSED")})
    return lifts, NONE, None, None


PROVIDERS["npt3lifts"] = p_npt3lifts
SOURCES["winterberg"] = {"resort": "Skiliftkarussell Winterberg", "provider": "npt3lifts", "operator": "Skiliftkarussell Winterberg",
                         "url": "https://www.skiliftkarussell.de/ski/live-info/lift-und-pisteninfo", "tz": DE}


def p_feratelwp(src):
    """feratel snow report as the resort's own WordPress serves it (wp-json/feratel/v1/fulldata, used by its pages):
    LIFTE/LIFT and PISTEN/PISTE with TYPKRZ (20_AN_..._SL, 30_PI_18_EUROLEICHT ...) and a German STATUS word."""
    d = json.loads(fetch(src["url"]))
    def status(s):
        s = (s or "").lower()
        return ("OPEN" if s.startswith("offen") or s == "in betrieb" else "IN_PREVISION" if "vorbereitung" in s
                else "CLOSED" if "geschlossen" in s or "gesperrt" in s else "UNKNOWN")
    def kind(k, n):
        for key, v in (("TRAGSEIL", "Cable car"), ("PENDEL", "Cable car"), ("GONDEL", "Gondola"), ("KABINE", "Gondola"), ("SB", "Chairlift"),
                       ("SESSEL", "Chairlift"), ("FOERDERBAND", "Magic carpet"), ("_SL", "Drag lift"), ("SCHLEPP", "Drag lift"), ("STANDSEIL", "Train")):
            if key in k:
                return v
        return kind_of(n)
    levels = {"LEICHT": "blue", "MITTEL": "red", "SCHWER": "black", "ROUTE": "route"}
    lst = lambda x: x if isinstance(x, list) else [x] if x else []
    lifts = [{"name": clean(l.get("_ORIG_NAME") or l["NAME"]), "sector": None, "kind": kind(l.get("TYPKRZ", ""), l["NAME"]),
              "status": status(l.get("STATUS"))} for l in lst(d.get("LIFTE", {}).get("LIFT"))]
    runs = [{"name": clean(r.get("_ORIG_NAME") or r["NAME"]), "sector": None,
             "level": next((v for k, v in levels.items() if k in r.get("TYPKRZ", "")), None), "status": status(r.get("STATUS"))}
            for r in lst(d.get("PISTEN", {}).get("PISTE"))]
    t = re.match(r"(\d\d)\.(\d\d)\.(\d{4}) (\d\d):(\d\d)", d.get("ZULETZT_AKTUALISIERT") or "")
    updated = local_iso(t.group(3), t.group(2), t.group(1), t.group(4), t.group(5), src["tz"]) if t else None
    return lifts, runs, updated, None


PROVIDERS["feratelwp"] = p_feratelwp
SOURCES["oberwiesenthal"] = {"resort": "Skigebiet Oberwiesenthal", "provider": "feratelwp", "operator": "Fichtelberg Schwebebahn / Skigebiet Oberwiesenthal",
                             "url": "https://othal.de/wp-json/feratel/v1/fulldata", "tz": DE}


def p_lumiplaywp(src):
    """Lumiplay WordPress plugin blocks (lesrousses.com 'Info pistes'): server-rendered grid items, each with a type icon
    (svg id lp_runway_lift_* for lifts; for pistes an inline icon whose fill is the piste colour), the name, and a status
    icon (svg id lp_runway_slope_open / _scheduled / _closed)."""
    page = fetch(src["url"])
    kinds = {"teleski": "Drag lift", "telecorde": "Drag lift", "telesiege": "Chairlift", "telesiege_debrayable": "Detachable chairlift",
             "rolling_carpet": "Magic carpet", "telecabine": "Gondola", "telepherique": "Cable car", "funiculaire": "Train"}
    fills = {"#69af2e": "green", "#0052b4": "blue", "#e42623": "red", "#000000": "black", "#1d1d1b": "black"}
    def status(sid):
        return ("OPEN" if sid.endswith("_open") else "IN_PREVISION" if sid.endswith("_scheduled") else
                "CLOSED" if sid.endswith("_closed") else "UNKNOWN")
    lifts, runs = [], []
    for item in page.split('class="kg-content-sector--grid--item kg-padding-inline-small"')[1:]:
        if "infos-status-container" not in item:
            continue
        info, rest = item.split("message-poi-container", 1)
        name = re.findall(r"<span>([^<]+)</span>", info)
        sid = re.findall(r'<svg id="([\w-]+)"', rest.split("infos-status-container", 1)[1])
        if not name or not sid:
            continue
        name, s = clean(html.unescape(name[0])), status(sid[0])
        lift = re.search(r'<svg id="lp_runway_lift_(\w+)"', info)
        if lift:
            lifts.append({"name": name, "sector": None, "kind": kinds.get(lift.group(1)) or kind_of(name), "status": s})
        else:
            col = {f.lower() for f in re.findall(r'fill="(#[0-9A-Fa-f]{6})"', info)}
            runs.append({"name": name, "sector": None, "level": next((fills[c] for c in col if c in fills), None), "status": s})
    return lifts, runs, None, None


PROVIDERS["lumiplaywp"] = p_lumiplaywp
SOURCES["les-rousses"] = {"resort": "Les Rousses", "provider": "lumiplaywp", "operator": "Station des Rousses", "tz": "Europe/Paris",
                          "url": "https://www.lesrousses.com/sejourner/informations-pratique/infos-pistes-station-des-rousses/infos-pistes-ski-alpin/"}
