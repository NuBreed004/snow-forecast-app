# Austria: resorts added from OpenSkiMap, each read from its operator's own lift page.
# Runs inside tools/lift_status.py (see README.md here): fetch, clean, kind_of, local_iso, NONE, p_* are in scope.

AT = "Europe/Vienna"
DE_STATUS = {"offen": "OPEN", "geöffnet": "OPEN", "open": "OPEN", "in betrieb": "OPEN", "geschlossen": "CLOSED", "closed": "CLOSED",
             "close": "CLOSED", "außer betrieb": "CLOSED", "in vorbereitung": "IN_PREVISION", "vorbereitung": "IN_PREVISION",
             "preparation": "IN_PREVISION", "unterbrochen": "HOLD", "pause": "HOLD"}


def at_kind(text):
    """A lift kind from an Austrian type word or icon name (e.g. '6ersesselbahn', 'eub', 'schlepplift')."""
    t = (text or "").lower()
    for words, kind in [(("pendelbahn", "tragseil", "seilbahn-pendel", "aerial", "luftseilbahn"), "Cable car"),
                        (("standseil", "zahnrad", "funicular", "zug", "train"), "Train"),
                        (("kombibahn", "eub", "gub", "zub", "gondel", "kabinen", "umlauf", "ropeway", "gondola", "cablecar", "3s"), "Gondola"),
                        (("sessel", "chair"), "Chairlift"),
                        (("förderband", "foerderband", "frderband", "zauberteppich", "conveyor", "carpet"), "Magic carpet"),
                        (("seillift", "babylift", "kinderlift", "übungslift"), "Rope tow"),
                        (("schlepp", "teller", "bügel", "anker", "drag", "t-bar", "tbar", "towlift", "skilift", "tallift", "lift"), "Drag lift")]:
        if any(w in t for w in words):
            return kind
    return kind_of(text)


def p_webx_intermaps(src):
    """TYPO3 'tx-webx-intermaps' lift list (Zillertal Arena...): per ski area a 'Bahnen und Lifte' and a 'Pisten' block,
    each item with a status-open/status-close icon, a type icon, a name and for runs a difficulty class."""
    page = fetch(src["url"])
    parts = page.split('<div class="intermaps-list__item">')[1:]
    if not parts:
        raise ValueError("no intermaps list")
    levels = {"easy": "blue", "medium": "red", "intermediate": "red", "difficult": "black", "freeride": "route", "skiroute": "route"}
    lifts, runs, days = [], [], []
    for part in parts:
        h = re.search(r'skiArea-header-title[^>]*>(.*?)</h2>', part, re.S)
        sector = clean(h.group(1)) if h else None
        d = re.search(r"Letzter Stand,?\s*\w*\.?\s*(\d{1,2})\.(\d{1,2})\.(\d{4})(?:,?\s*(\d{1,2}):(\d{2}))?", part)
        if d:
            days.append(d.groups())
        blocks = re.split(r'text-white bg-primary p-2 px-sm-3">\s*<div>', part)[1:]
        for b in blocks:
            title = b.split("<", 1)[0].strip().lower()
            if not (title.startswith("bahnen") or title.startswith("pisten") or title.startswith("lifts") or title.startswith("slopes")):
                continue
            for item in b.split('intermaps-list-skiArea-list__item ')[1:]:
                st = re.search(r'class="status status-(\w+)', item)
                name = re.search(r'item-name">(.*?)</div>', item, re.S)
                if not st or not name:
                    continue
                status = {"open": "OPEN", "close": "CLOSED", "closed": "CLOSED", "preparation": "IN_PREVISION"}.get(st.group(1), "UNKNOWN")
                if title.startswith(("bahnen", "lifts")):
                    icon = re.search(r'leitsystem/([\w-]+)\.svg', item)
                    lifts.append({"name": clean(name.group(1)), "sector": sector, "kind": at_kind(icon.group(1) if icon else name.group(1)), "status": status})
                else:
                    lv = re.search(r'difficulty difficulty-(\w+)', item)
                    runs.append({"name": clean(name.group(1)), "sector": sector, "level": levels.get(lv.group(1)) if lv else None, "status": status})
    updated = None
    if days:
        y = max(days, key=lambda g: (g[2], int(g[1]), int(g[0])))
        if y[3]:
            updated = local_iso(y[2], y[1], y[0], y[3], y[4], src.get("tz", AT))
    return lifts, runs or NONE, updated, None


def p_skiamade(src):
    """Ski amadé's per-area facility tables (skiamade.com/en/ski-areas/<region>/<area>/facilities): type icon, state, name,
    operating hours. Lifts only (the slope tab loads by script). "pages" maps page path -> sector name."""
    kinds = {"cablecar": "Gondola", "combined-lift": "Gondola", "funicular": "Train", "belt-lift": "Magic carpet", "t-bar-lift": "Drag lift",
             "chairlift": "Chairlift", "ski-lift": "Drag lift", "gondola": "Gondola"}
    status = {"opened": "OPEN", "closed": "CLOSED", "preparation": "IN_PREVISION"}
    lifts = []
    for n, (path, sector) in enumerate(src["pages"].items()):
        if n and ("https://www.skiamade.com" + path, False) not in _cache:
            time.sleep(2)
        page = fetch("https://www.skiamade.com" + path)
        rows = re.findall(r"<tr>\s*<td headers=\"slope-facility-type\"(.*?)</tr>", page, re.S)
        if not rows:
            raise ValueError(f"no facility table on {path}")
        seen = {x["name"] for x in lifts}
        page_names = {clean(m) for r in rows for m in re.findall(r'headers="slope-facility-name"[^>]*>(.*?)</td>', r, re.S)}
        if page_names and page_names <= seen:
            # Some area pages serve the whole valley's table again: keep one copy, without a per-area sector.
            for x in lifts:
                if x["name"] in page_names:
                    x["sector"] = None
            continue
        for row in rows:
            name = re.search(r'headers="slope-facility-name"[^>]*>(.*?)</td>', row, re.S)
            st = re.search(r'legend-state-([\w-]+)', row)
            icon = re.search(r'icon icon-([\w-]+)', row)
            if not name:
                continue
            nm = clean(name.group(1))
            if nm in seen:
                continue  # neighbouring area pages repeat the lifts they share
            kind = kinds.get(icon.group(1)) if icon else None
            if kind in (None, "Drag lift", "Gondola"):
                kind = at_kind(nm) if at_kind(nm) != "Lift" else (kind or "Lift")
            item = {"name": nm, "sector": sector, "kind": kind, "status": status.get(st.group(1), "UNKNOWN") if st else "UNKNOWN"}
            lifts.append(item)
    return lifts, NONE, None, None


def p_micado(src):
    """micado 'SkigebieteManager' facility API that the resort's own Next.js site calls (/webapi/micadoweb?...ListFacilities):
    lifts (type=lift) and runs (type=piste); status 1 open, 2 closed; meta.lastUpdate is local time."""
    base = urllib.parse.urlsplit(src["url"])
    path = "SkigebieteManager/Micado.SkigebieteManager.Plugin.FacilityApi/ListFacilities.api"
    # Next.js sites proxy it under /webapi/micadoweb; the older React sites ("direct") serve it at the site root.
    api = f"{base.scheme}://{base.netloc}/{path}?" if src.get("direct") else f"{base.scheme}://{base.netloc}/webapi/micadoweb?api={path}&"

    def get(kind):
        q = {"extensions": "o", "client": src["client"], "lang": "de", "omitClosed": "0", "region": src["region"], "season": "winter", "type": kind}
        if src.get("location"):
            q["location"] = src["location"]
        return json.loads(fetch(api + urllib.parse.urlencode(q)))
    status = {1: "OPEN", 2: "CLOSED", 3: "IN_PREVISION"}
    lifts_doc = get("lift")
    regions = sorted({f.get("region") or "" for f in lifts_doc.get("facilities", [])})
    common = ""
    if len(regions) > 1:  # 'SkiWelt Söll', 'SkiWelt Scheffau' -> sectors 'Söll', 'Scheffau'
        words = [r.split() for r in regions]
        n = 0
        while all(len(x) > n and x[n] == words[0][n] for x in words):
            n += 1
        common = " ".join(words[0][:n])

    def sector(f):
        r = f.get("region") or ""
        return (r[len(common):].strip(" -–") or None) if len(regions) > 1 and r else None
    lifts = [{"name": clean(f["title"]), "sector": sector(f), "kind": at_kind(f"{f.get('type')} {f.get('typename')}"),
              "status": status.get(f.get("status"), "UNKNOWN")} for f in lifts_doc.get("facilities", [])
             if re.search(r"chair|rope|drag|conveyor|cable|gondola|funicular|3s|lift|tbar|t-bar|platter|train", f.get("type") or "lift")]
    time.sleep(2)
    levels = {"easy": "blue", "medium": "red", "difficult": "black", "skiroute": "route", "freeride": "route"}
    runs = []
    for f in get("piste").get("facilities", []):
        lv = next((v for k, v in levels.items() if (f.get("type") or "").startswith(k)), None)
        runs.append({"name": clean(f["title"]), "sector": sector(f), "level": lv, "status": status.get(f.get("status"), "UNKNOWN")})
    t = re.match(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)", (lifts_doc.get("meta") or {}).get("lastUpdate") or "")
    updated = local_iso(*t.groups(), src.get("tz", AT)) if t else None
    return lifts, runs or NONE, updated, None


def micado_items(page):
    """Facility objects a micado Next.js page renders into its flight data (self.__next_f), de-duplicated by title+type."""
    flat = page.replace('\\\\', '\\').replace('\\"', '"')
    dec, seen, out = json.JSONDecoder(), set(), []
    for m in re.finditer(r'\{"disableAggregation"', flat):
        try:
            obj, _ = dec.raw_decode(flat, m.start())
        except ValueError:
            continue
        key = (obj.get("title"), obj.get("type"))
        if key not in seen and obj.get("title"):
            seen.add(key)
            out.append(obj)
    last = re.search(r'"lastUpdate":"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)', flat)
    return out, last


def p_micado_page(src):
    """Same micado SkigebieteManager data, as the site's own lift (and run) pages render it server-side."""
    status = {1: "OPEN", 2: "CLOSED", 3: "IN_PREVISION"}
    levels = {"easy": "blue", "medium": "red", "difficult": "black", "skiroute": "route", "freeride": "route"}
    items, last = micado_items(fetch(src["url"]))
    if src.get("runs_url"):
        time.sleep(2)
        more, last2 = micado_items(fetch(src["runs_url"]))
        items += more
        last = last or last2
    regions = sorted({f.get("region") or "" for f in items})
    multi = len(regions) > 1 and src.get("sectors", True)
    lifts, runs = [], []
    for f in items:
        ty = f.get("type") or ""
        st = status.get(f.get("status"), "UNKNOWN")
        sector = (f.get("region") or None) if multi else None
        lv = next((v for k, v in levels.items() if ty.startswith(k)), None)
        if lv or ty.endswith("piste"):
            runs.append({"name": clean(f["title"]), "sector": sector, "level": lv, "status": st})
        elif re.search(r"chair|rope|drag|conveyor|cable|gondola|funicular|3s|lift|tbar|t-bar|platter|train", ty):
            lifts.append({"name": clean(f["title"]), "sector": sector, "kind": at_kind(f"{ty} {f.get('typename')}"), "status": st})
    updated = local_iso(*last.groups(), src.get("tz", AT)) if last else None
    return lifts, runs or NONE, updated, None


def p_lift_table(src):
    """Pimcore 'lift-table' pages (Ski Juwel...): one table per heading ('Anlagen', 'Pisten', 'Dorflifte'...),
    rows with table__status--open/closed, lift type icon or slope-difficulty--<colour>."""
    page = fetch(src["url"])
    tabs = page.split("<table")
    if len(tabs) < 2:
        raise ValueError("no tables")
    status = {"open": "OPEN", "closed": "CLOSED", "preparation": "IN_PREVISION", "in-preparation": "IN_PREVISION", "pause": "HOLD"}
    levels = {"blue": "blue", "red": "red", "black": "black", "green": "green", "yellow": "route", "orange": "route", "route": "route"}
    lifts, runs = [], []
    for k, tab in enumerate(tabs[1:], 1):
        head = re.findall(r"<h\d[^>]*>\s*([^<]{2,60}?)\s*</h\d>", tabs[k - 1])
        head = head[-1].lower() if head else ""
        is_lift = re.search(r"anlage|lift|bahnen", head) and not re.search(r"rodel|loipe|wander", head)
        is_run = re.search(r"piste|slope|abfahrt|skirout", head)
        if not (is_lift or is_run):
            continue
        for row in tab.split("</table>")[0].split('<tr class="table__item">')[1:]:
            st = re.search(r"table__status--([\w-]+)", row)
            name = re.search(r'<span class="(?:font-extra-bold|table--text-bold)">\s*(.*?)\s*</span>', row, re.S)
            if not st or not name:
                continue
            item = {"name": clean(name.group(1)), "sector": None, "status": status.get(st.group(1), "UNKNOWN")}
            if is_run:
                lv = re.search(r"slope-difficulty--(\w+)", row)
                item["level"] = levels.get(lv.group(1)) if lv else None
                runs.append(item)
            else:
                icon = re.search(r"icon icon-([\w-]+) fz", row)
                kind = {"tbar-lift": "Drag lift", "magic-carpet-lift": "Magic carpet", "gondola": "Gondola", "cable-car": "Cable car"}.get(icon.group(1) if icon else "")
                item["kind"] = kind or ("Chairlift" if icon and "chair" in icon.group(1) else "Drag lift" if "dorflift" in head else at_kind(item["name"]))
                lifts.append(item)
    return lifts, runs or NONE, None, None


def p_accordion(src):
    """Paznaun sites (ischgl.com, galtuer.com, kappl-see.com): 'geoeffnete-anlagen' accordion, lifts on the page itself,
    runs on ?type=slope. Each item: status-icon--open/closed, icon-infr-<type> or status--<difficulty>, <h5> name, optional town."""
    status = {"open": "OPEN", "closed": "CLOSED", "preparation": "IN_PREVISION"}
    levels = {"easy": "blue", "medium": "red", "difficult": "black", "skiroute": "route", "freeride": "route"}

    def items(url):
        out = []
        for it in fetch(url).split('<div class="accordion-item facilities-accordion-item">')[1:]:
            st = re.search(r"status-icon--(\w+)", it)
            name = re.search(r"<h5[^>]*>(.*?)</h5>", it, re.S)
            town = re.search(r'grid__ort">(.*?)</div>', it, re.S)
            if st and name and (not src.get("town") or (town and clean(town.group(1)) == src["town"])):
                out.append((it, clean(name.group(1)), status.get(st.group(1), "UNKNOWN")))
        return out
    lifts = []
    for it, name, st in items(src["url"]):
        icon = re.search(r"icon-infr-([\w-]+)", it)
        ic = icon.group(1) if icon else ""
        kind = {"band": "Magic carpet", "schlep": "Drag lift", "eub": "Gondola", "pendel": "Cable car", "kombi": "Gondola"}.get(ic) or \
            ("Chairlift" if ic.startswith("sessel") else at_kind(f"{ic} {name}"))
        lifts.append({"name": name, "sector": None, "kind": kind, "status": st})
    time.sleep(2)
    runs = []
    for it, name, st in items(src["url"] + ("&" if "?" in src["url"] else "?") + "type=slope"):
        lv = re.search(r'class="status status--(\w+)', it)
        num = re.search(r'</span>\s*<span>([^<]+)</span>\s*</div>', it)
        runs.append({"name": f"{clean(num.group(1))} {name}" if num else name, "sector": None, "level": levels.get(lv.group(1)) if lv else None, "status": st})
    return lifts, runs or NONE, None, None


def at_status(text):
    t = (text or "").lower()
    if re.search(r"vorbereit|prepar|prevision|demnächst", t):
        return "IN_PREVISION"
    if re.search(r"unterbroch|pause|hold|stopp", t):
        return "HOLD"
    if re.search(r"geschlossen|closed|close|zu\b|außer betrieb|nicht|inactive|off\b", t):
        return "CLOSED"
    if re.search(r"open|offen|geöffnet|in betrieb|betrieb|active|on\b|yes|ja\b|check", t):
        return "OPEN"
    return "UNKNOWN"


def at_level(text):
    t = (text or "").lower()
    for words, lv in [(("route", "itiner", "freeride", "yellow", "gelb", "orange"), "route"), (("black", "schwarz", "difficult", "schwer", "hard"), "black"),
                      (("red", "rot", "medium", "mittel", "intermediate"), "red"), (("blue", "blau", "easy", "leicht"), "blue"), (("green", "grün"), "green")]:
        if any(w in t for w in words):
            return lv
    return None


def p_rows(src):
    """Configurable reader for a resort page that lists lifts/runs in HTML rows.
    src: url (+ runs_url), "sect" regex whose group 1 is a section heading (default <h2>), "lift_head"/"run_head" regexes
    on that heading ("head_sector": regex whose group 1 of the heading is the sector), "item" regex with named groups name, st and optionally lv (run level), kind, sector; "upd" regex with
    named groups d, m, y, H, M for the source's own report time."""
    lifts, runs, updated = [], [], None
    for n, url in enumerate([src["url"]] + ([src["runs_url"]] if src.get("runs_url") else [])):
        if n:
            time.sleep(2)
        page = fetch(url)
        if src.get("upd") and not updated:
            u = re.search(src["upd"], page, re.S)
            if u:
                g = u.groupdict()
                y = g.get("y") or str(dt.datetime.now(ZoneInfo(src.get("tz", AT))).year)
                updated = local_iso(("20" + y) if len(y) == 2 else y, g["m"], g["d"], g.get("H") or 0, g.get("M") or 0, src.get("tz", AT))
        heads = [(m.start(), clean(m.group(1))) for m in re.finditer(src.get("sect", r"<h2[^>]*>(.*?)</h2>"), page, re.S)] or [(0, "")]
        for k, (pos, head) in enumerate(heads):
            part = page[pos:heads[k + 1][0] if k + 1 < len(heads) else len(page)]
            is_run = bool(re.search(src.get("run_head", r"piste|slope|abfahrt|skirout"), head, re.I)) or (n == 1)
            is_lift = not is_run and bool(re.search(src.get("lift_head", r"bahn|lift|anlage|^$"), head, re.I))
            if not (is_run or is_lift):
                continue
            for m in re.finditer(src["item"], part, re.S):
                g = m.groupdict()
                name = clean(g["name"])
                if g.get("num"):
                    name = f'{clean(g["num"])} {name}'
                if not name or (src.get("skip") and re.search(src["skip"], f"{g.get('kind')} {name}", re.I)):
                    continue
                st = (src.get("stmap") or {}).get(g["st"]) or at_status(g["st"])
                hs = re.search(src["head_sector"], head) if src.get("head_sector") else None
                sector = (clean(g["sector"]).title() if clean(g["sector"]).islower() else clean(g["sector"])) if g.get("sector") else (nice_case(hs.group(1)).title() if hs and hs.group(1).islower() else (nice_case(hs.group(1)) if hs else None))
                item = {"name": name, "sector": sector, "status": st}
                if is_run:
                    item["level"] = (src.get("lvmap") or {}).get(g.get("lv")) or at_level(g.get("lv"))
                    runs.append(item)
                else:
                    km = next((v for k, v in (src.get("kindmap") or {}).items() if g.get("kind") and re.search(k, g["kind"])), None)
                    item["kind"] = km or (at_kind(g.get("kind") or name) if at_kind(g.get("kind") or name) != "Lift" else at_kind(name))
                    lifts.append(item)
    return lifts, runs or NONE, updated, None


def p_webx_feratel(src):
    """TYPO3 'webx_feratel_infrastructure' (Stubai...): tabbed tables 'lift', 'slope', 'skiroute'; rows with a fa-check / fa-xmark
    status, a feratel relType icon (lifts) or a coloured circle (runs), then the name."""
    pages = src.get("pages") or {src["url"]: None}
    if len(pages) > 1:
        out = ([], [])
        for n, (url, sector) in enumerate(pages.items()):
            if n:
                time.sleep(2)
            l, r, _, _ = p_webx_feratel({"url": url})
            for x in l + (r if r != NONE else []):
                x["sector"] = sector
            out[0].extend(l)
            out[1].extend(r if r != NONE else [])
        return out[0], out[1] or NONE, None, None
    page = fetch(src["url"])
    rel = {"1": "Gondola", "2": "Gondola", "3": "Chairlift", "4": "Chairlift", "5": "Chairlift", "6": "Chairlift", "7": "Drag lift",
           "8": "Magic carpet", "9": "Magic carpet", "10": "Cable car", "11": "Train"}
    rel.update(src.get("rel") or {})  # the relType numbering is the site's own: some sites need their map
    # Two template versions: tab panes <div class="infrastructures-content__item ... lift"> or plain <table class="lift">.
    parts = re.split(r'<div class="infrastructures-content__item[^"]*?\b(lift|slope|skiroute)\b[^"]*"', page)
    if len(parts) < 3:
        parts = re.split(r'<table class="(lift|slope|skiroute)"', page)
    if len(parts) < 3:
        raise ValueError("no infrastructure tables")
    lifts, runs = [], []
    for kind, part in zip(parts[1::2], parts[2::2]):
        part = re.split(r'<div class="infrastructures-content__item|</table>', part)[0]
        for row in re.findall(r"<tr>(.*?)</tr>", part, re.S):
            st = re.search(r'fa-(check|xmark|times|clock|hourglass)', row)
            cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
            if not st or len(cells) < 3:
                continue
            status = {"check": "OPEN", "xmark": "CLOSED", "times": "CLOSED", "clock": "IN_PREVISION", "hourglass": "IN_PREVISION"}[st.group(1)]
            name = clean(cells[2])
            if kind == "lift":
                r = re.search(r"relType/(\d+)\.png", row)
                lifts.append({"name": name, "sector": None, "kind": rel.get(r.group(1)) if r else at_kind(name), "status": status})
            else:
                lv = re.search(r"(?:text-|fa-circle )(blue|red|black|yellow|orange)", row)
                runs.append({"name": name, "sector": None, "level": "route" if kind == "skiroute" else at_level(lv.group(1)) if lv else None, "status": status})
    return lifts, runs or NONE, None, None


def p_srm(src):
    """Intermaps' public snow & slope report (srm.intermaps.com/reports/<area>/..._skiresort_report.aspx) that resorts link:
    'N von M Anlagen' then 'N von M Pisten' blocks, each row a status icon (169 open, 94 closed, 126 in preparation),
    a type icon and the name; 'Letzte Änderung: dd.mm.yyyy hh:mm'."""
    page = fetch(src["url"])
    status = {"169": "OPEN", "94": "CLOSED", "126": "IN_PREVISION"}
    lift_icons = {"21": "Magic carpet", "22": "Drag lift", "23": "Gondola", "24": "Chairlift", "25": "Chairlift", "26": "Cable car", "27": "Train", "20": "Rope tow"}
    lifts, runs = [], []
    blocks = re.split(r"<b>\s*\d+ (?:von|of) \d+ ([^<]*?)</b>", page)
    for head, body in zip(blocks[1::2], blocks[2::2]):
        h = head.lower()
        is_lift, is_run = "anlage" in h or "lift" in h, "piste" in h or "slope" in h or "abfahrt" in h
        if not (is_lift or is_run):
            continue
        body = re.split(r"<b>|<div class=\"heading", body)[0]
        for row in re.findall(r"<div>\s*(<img.*?)</div>", body, re.S):
            icons = re.findall(r"/(\w+)\.png", row)
            name = clean(re.sub(r"<img[^>]*>", "", row))
            if not icons or not name:
                continue
            st = status.get(icons[0], "UNKNOWN")
            if is_lift:
                k = lift_icons.get(icons[1]) if len(icons) > 1 else None
                lifts.append({"name": name, "sector": None, "kind": k or at_kind(name), "status": st})
            else:
                lv = icons[1].replace("slope_", "") if len(icons) > 1 else ""
                runs.append({"name": name, "sector": None, "level": at_level(lv) or ("route" if "route" in lv or "yellow" in lv else None), "status": st})
    u = re.search(r"Letzte Änderung: (\d\d)\.(\d\d)\.(\d{4}) (\d\d):(\d\d)", page)
    updated = local_iso(u.group(3), u.group(2), u.group(1), u.group(4), u.group(5), src.get("tz", AT)) if u else None
    open_ = re.search(r"Skigebiet:\s*(?:</[^>]+>\s*<[^>]+>\s*)*(offen|geschlossen)", page)
    station = {"open": open_.group(1) == "offen"} if open_ else None
    return lifts, runs or NONE, updated, station


def p_skisport(src):
    """skisport.com (Hinterstoder-Wurzeralm Bergbahnen): the live-info page loads its lift and slope tables as htmx fragments
    (hx-get ...outputlayout=lifts|slopes). Rows: <td class="item-status-open|closed">, name, <td class="lift-slopes-<type>">."""
    page = fetch(src["url"])
    base = "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(src["url"]))
    frags = {re.search(r"outputlayout=(\w+)", u).group(1): base + html.unescape(u)
             for u in re.findall(r'hx-get="([^"]*outputlayout=(?:lifts|slopes)[^"]*)"', page)}
    if "lifts" not in frags:
        raise ValueError("no lift fragment")
    lifts, runs = [], []
    for layout in ("lifts", "slopes"):
        if layout not in frags:
            continue
        time.sleep(2)
        for st, name, typ in re.findall(r'<td class="item-status-(\w+)">.*?</td>\s*<td>([^<]*)</td>\s*<td class="lift-slopes-([\w-]+)"', fetch(frags[layout]), re.S):
            status = {"open": "OPEN", "closed": "CLOSED"}.get(st, at_status(st))
            if layout == "lifts":
                lifts.append({"name": clean(name), "sector": None, "kind": at_kind(typ.replace("_", " ")) if at_kind(typ.replace("_", " ")) != "Lift" else at_kind(name), "status": status})
            else:
                runs.append({"name": clean(name), "sector": None, "level": at_level(typ) or ("route" if "route" in typ else None), "status": status})
    return lifts, runs or NONE, None, None


def p_feratel_json(src):
    """Pages that carry feratel infrastructure records as JSON (Next.js flight data etc.): {"name", "typkrz", "typname",
    "status"}. typkrz 20_AN_* are lifts, 30_PI_* runs (18 easy, 19 medium, 20 difficult, 21+ routes)."""
    page = fetch(src["url"]).replace('\\"', '"')
    seen, lifts, runs = set(), [], []
    for name, krz, typname, st in re.findall(r'"name":"([^"]*)","typ":\d+,"typkrz":"([^"]*)","typname":"([^"]*)","status":"(\w+)"', page):
        if (name, krz) in seen:
            continue
        seen.add((name, krz))
        status = {"open": "OPEN", "closed": "CLOSED", "preparation": "IN_PREVISION"}.get(st, at_status(st))
        if krz.startswith("20_AN"):
            lifts.append({"name": clean(name), "sector": None, "kind": at_kind(typname) if at_kind(typname) != "Lift" else at_kind(name), "status": status})
        elif krz.startswith("30_PI"):
            code = re.match(r"30_PI_(\d+)", krz)
            lv = {"18": "blue", "19": "red", "20": "black"}.get(code.group(1)) if code else None
            runs.append({"name": clean(name), "sector": None, "level": lv or at_level(typname) or ("route" if "route" in typname.lower() else None), "status": status})
    return lifts, runs or NONE, None, None


MICADO_HTML = {
    # micado Next.js sites that render the facility list as HTML (CSS-module class names are hashed: match the suffixes only).
    "provider": "rows", "sect": r'data-type="(\w+)"', "lift_head": r"^lift$", "run_head": r"^(?:pist|piste|slope)$",
    "item": r'data-state="(?P<st>\w+)">.*?<p class="\w+_value">(?P<num>[^<]*)</p></div><div class="\w+_title">(?:<i class="[^"]*icon-ski-(?P<kind>[\w-]+)"[^>]*></i>)?<span>(?P<name>[^<]*)</span>(?:<span[^>]*>[^<]*</span>)?</div>(?:<div class="\w+_text"><p class="\w+_value \w+_type \w+_(?P<lv>\w+)")?',
    "kindmap": {r"chairlift": "Chairlift", r"draglift|babylift|tbar|platter": "Drag lift", r"ropeway|gondola|cabin": "Gondola", r"conveyor|carpet": "Magic carpet", r"funicular": "Train", r"cablecar|aerial": "Cable car"},
}


def p_loser(src):
    """loser.at's own live endpoint (/wp-json/loser/v2/live, read by its 'Bergbericht' page): lifts.items / slopes.items with
    name.de, isOpen and the item's own updatedAt (UTC). Intermaps status ids: 169 open, 94 closed. No lift types or levels."""
    doc = json.loads(fetch(src["url"]))
    stamps = []

    def items(key):
        out = []
        for it in (doc.get(key) or {}).get("items", []):
            name = clean((it.get("name") or {}).get("de") or "")
            st = "OPEN" if it.get("isOpen") else "CLOSED" if it.get("isOpen") is False else "UNKNOWN"
            if it.get("updatedAt"):
                stamps.append(it["updatedAt"])
            out.append((name, st))
        return out
    lifts = [{"name": n, "sector": None, "kind": at_kind(n), "status": st} for n, st in items("lifts")]
    runs = [{"name": n, "sector": None, "level": None, "status": st} for n, st in items("slopes")]
    updated = None
    if stamps:
        updated = dt.datetime.fromisoformat(max(stamps)).astimezone(ZoneInfo(src.get("tz", AT))).isoformat()
    return lifts, runs or NONE, updated, None


def amade(name, *areas):
    """A Ski amadé source from (path-after-/en/ski-areas/, sector) pairs."""
    first = areas[0][0]
    return {"resort": name, "provider": "skiamade", "operator": "Ski amadé", "tz": AT,
            "url": f"https://www.skiamade.com/en/ski-areas/{first}" + ("" if "facilities" in first else "/facilities"),
            "pages": {f"/en/ski-areas/{p}" + ("" if "facilities" in p else "/facilities"): s for p, s in areas}}


PROVIDERS.update({"webx_intermaps": p_webx_intermaps, "skiamade": p_skiamade, "micado": p_micado, "micado_page": p_micado_page, "lift_table": p_lift_table, "accordion": p_accordion, "rows": p_rows, "webx_feratel": p_webx_feratel, "srm": p_srm, "skisport": p_skisport, "feratel_json": p_feratel_json, "loser": p_loser})

_PEAKS = [("12-peaks-ski-region/radstadt-altenmarkt", "Radstadt-Altenmarkt"), ("12-peaks-ski-region/zauchensee-flachauwinkl", "Zauchensee-Flachauwinkl"),
          ("12-peaks-ski-region/flachauwinkl-kleinarl", "Flachauwinkl-Kleinarl"), ("12-peaks-ski-region/flachau", "Flachau"),
          ("12-peaks-ski-region/wagrain", "Wagrain"), ("12-peaks-ski-region/stjohann", "St. Johann"), ("12-peaks-ski-region/eben", "Eben"),
          ("12-peaks-ski-region/filzmoos", "Filzmoos")]
_SD = [("schladming-dachstein/planai", "Planai"), ("schladming-dachstein/hochwurzen", "Hochwurzen"), ("schladming-dachstein/hauser-kaibling", "Hauser Kaibling"),
       ("schladming-dachstein/reiteralm", "Reiteralm"), ("schladming-dachstein/fageralm", "Fageralm"), ("schladming-dachstein/galsterberg", "Galsterberg"),
       ("schladming-dachstein/ramsau", "Ramsau"), ("schladming-dachstein/dachstein-gletscher", "Dachstein Gletscher")]

SOURCES.update({
    "brandnertal": {"resort": "Brandnertal – Brand/Bürserberg", "provider": "rows", "operator": "Brandnertal", "tz": AT,
                    "url": "https://www.vorarlberg-alpenregion.at/brandnertal/de/services/winterbericht",
                    "sect": r'accordion--status-item (lift|slope)"', "lift_head": r"^lift$", "run_head": r"^slope$",
                    "item": r'<div class="accordion--status-item--status">\s*<i class="status-icon (?P<st>\w+)"></i>\s*(?:<i class="icon icon--transport-(?P<kind>[\w-]+)">.*?</i>\s*)?<strong>(?P<name>[^<]*)</strong>\s*</div>(?:\s*<div class="accordion--status-item--level (?P<lv>\w+)")?'},
    "lienz": {"resort": "Lienzer Bergbahnen", "provider": "rows", "operator": "Lienzer Bergbahnen", "tz": AT,
              "url": "https://www.lienzer-bergbahnen.at/liftstatus-betriebszeiten/", "sect": r"(?!)", "lift_head": r"^$",
              "stmap": {"open": "OPEN", "closed": "CLOSED", "sommer": "OUT_OF_PERIOD"},
              "kindmap": {r"gondel": "Gondola", r"sessel": "Chairlift", r"schlepp|teller|bügel": "Drag lift", r"band|teppich": "Magic carpet"},
              "item": r'data-region="(?P<sector>\w+)" data-status="(?P<st>\w+)".*?<i class="icon-(?P<kind>[\w-]+)"></i>\s*</div>\s*<span class="lift-code">(?P<num>[^<]*)</span>\s*<span class="card-name">(?P<name>[^<]*)'},
    "loser": {"resort": "Loser-Altaussee", "provider": "loser", "operator": "Loser Bergbahnen", "tz": AT,
              "url": "https://www.loser.at/wp-json/loser/v2/live"},
    "wildkogel": dict(MICADO_HTML, resort="Wildkogel", operator="Wildkogel-Bergbahnen", tz=AT,
                      url="https://www.wildkogel-arena.at/de/bergbahnen-wildkogel/anlagen-pisten.html"),
    "zauchensee-micado": {"resort": "Zauchensee-Flachauwinkl", "provider": "micado", "operator": "Liftgesellschaft Zauchensee", "tz": AT, "direct": True,
                          "url": "https://www.zauchensee.at/de/winter/lifte-pisten.html", "client": "https://ski.salzburgersportwelt.com/", "region": "altenmarkt-zauchensee"},
    "dachstein-west": {"resort": "Skiregion Dachstein West", "provider": "feratel_json", "operator": "Dachstein West", "tz": AT,
                       "url": "https://www.dachstein.at/de/winter/pistenplan-geoeffnete-anlagen"},
    "krippenstein": {"resort": "Freesports Arena Dachstein Krippenstein", "provider": "feratel_json", "operator": "Dachstein Tourismus AG", "tz": AT,
                     "url": "https://www.dachstein-salzkammergut.com/de/winter/lift-pistenstatus"},
    "pitztaler-gletscher": {"resort": "Pitztaler Gletscher", "provider": "rows", "operator": "Pitztaler Gletscherbahn", "tz": AT,
                            "url": "https://www.pitztaler-gletscher.at/statusbericht", "sect": r"(?!)", "lift_head": r"^$",
                            "stmap": {"": "OPEN", "closed": "CLOSED"},
                            "kindmap": {r"standseil": "Train", r"gondel": "Gondola", r"sessel": "Chairlift", r"schlepp|tellerlift|bügel": "Drag lift", r"band|teppich": "Magic carpet"},
                            "upd": r"Aktualisiert am (?P<d>\d\d)\.(?P<m>\d\d)\.(?P<y>\d{4}) um (?P<H>\d\d):(?P<M>\d\d)",
                            "item": r'<td scope="row" class="showOnMobile"><div class="tableDot (?P<st>\w*)"></div>\s*<i class="icon icon-(?P<kind>[\w-]+)"></i>\s*(?:(?P<sector>[A-Z]+) \|\| )?(?P<name>[^<]*)</td>'},
    "lermoos": {"resort": "Lermoos Grubigstein", "provider": "rows", "operator": "Bergbahnen Langes", "tz": AT,
                "url": "https://www.bergbahnen-langes.at/winter/anlagen-pisten/", "sect": r'<th colspan="(\d">[^<]*)</th>',
                "lift_head": r"^3", "run_head": r"^2", "head_sector": r">(.+)$", "stmap": {"on": "OPEN", "off": "CLOSED"},
                "item": r'<td>(?P<name>[^<]*?)\s*<span>\((?P<lv>(?:Piste|Skiroute|Route)[^<]*|(?P<kind>[^<]*))\)</span></td><td width="50"><img src="[^"]*/(?P<st>on|off)\.svg"'},
    "kuehtai": {"resort": "Kühtai", "provider": "rows", "operator": "Kühtai Bergbahnen", "tz": AT,
                "url": "https://www.kuehtai.info/winter/skigebiet/bahnen-lifte/", "sect": r'<(?:ul|table) class="kuehtai-(lifts|slopes)__(?:list|table)',
                "lift_head": r"^lifts$", "run_head": r"^slopes$",
                "item": r'kuehtai-(?:lifts|slopes)__item--(?P<st>\w+)">.*?__(?:name|col-name)">(?P<name>[^<]*)<(?:/td><td class="kuehtai-slopes__col-number">(?P<num>[^<]*)<)?.*?(?:__type">(?P<kind>[^<]*)|__difficulty--(?P<lv>[\w-]+))'},
    "berwang": {"resort": "Berwang", "provider": "rows", "operator": "Bergbahnen Berwang", "tz": AT,
                "url": "https://www.berwang.tirol/geoeffnete-anlagen", "sect": r'<div class="(lift|track|infra) item">',
                "lift_head": r"^lift$", "run_head": r"^track$", "lvmap": {"18": "blue", "19": "red", "20": "black", "21": "route"},
                "kindmap": {r"kombibahn": "Gondola", r"eub|gondel": "Gondola", r"ersb": "Chairlift", r"_sl$": "Drag lift", r"foerderband": "Magic carpet"},
                "item": r'(?:/static/ski/(?P<kind>\w+)\.svg"|class="icon type-(?P<lv>\d+)")[^>]*>(?:</div>)?\s*(?:</div>)?\s*<div class="description">(?P<name>[^<]*)</div>\s*<div class="status"><img src="/static/ski/status-(?P<st>\d)\.svg"',
                "stmap": {"1": "OPEN", "2": "CLOSED"}},
    "turracher-hoehe": {"resort": "Turracher Höhe", "provider": "rows", "operator": "Turracher Höhe Bergbahnen", "tz": AT,
                        "url": "https://www.turracherhoehe.at/de/winter/bahnen-und-pisten", "sect": r'<h2 class="uk-h2">(.*?)</h2>',
                        "lift_head": r"Bahnen|Lifte", "run_head": r"^Skipisten$",
                        "item": r'<span class="status (?P<st>\w+)"></span>\s*<span>(?P<name>[^<]*)</span>\s*</div>\s*</td>\s*<td class="uk-width-1-4">\s*<div class="uk-flex uk-flex-middle">\s*<span class="(?:lift|slope[^"]*)">\s*(?:<img[^>]*alt="(?P<kind>[^"]*)"|<span class="slope-type-[\w-]+ slope-difficulty-(?P<lv>\w+)")'},
    "wurzeralm": {"resort": "Wurzeralm", "provider": "skisport", "operator": "Hinterstoder-Wurzeralm Bergbahnen", "tz": AT,
                  "url": "https://skisport.com/wurzeralm/de/live-info/lifte-pisten"},
    "hinterstoder": {"resort": "Skigebiet Hinterstoder", "provider": "skisport", "operator": "Hinterstoder-Wurzeralm Bergbahnen", "tz": AT,
                     "url": "https://skisport.com/hinterstoder/de/live-info/lifte-pisten"},
    "tauplitz": {"resort": "Tauplitz / Bad Mitterndorf", "provider": "rows", "operator": "Die Tauplitz", "tz": AT,
                 "url": "https://www.dietauplitz.com/de/ski/geoeffnete-pisten-und-lifte.php", "sect": r'<table class="(iSki\w+)"',
                 "lift_head": r"^iSkiLifts$", "run_head": r"^iSkiSlopes$",
                 "item": r'<span class="status (?P<st>\w+)">.*?<td class="typname"><span class="(?P<lv>\w+)"><span>(?P<kind>[^<]*)</span>.*?<td class="name"><span>(?P<name>[^<]*)'},
    "katschberg": {"resort": "Katschberg-Aineck", "provider": "rows", "operator": "Katschbergbahnen", "tz": AT,
                   "url": "https://www.katschi.at/live-vom-berg", "sect": r'class="(liftstatus|pistenstatus)-ueber"',
                   "lift_head": r"^liftstatus$", "run_head": r"^pistenstatus$",
                   "item": r'<div class="(?:liftname|pistenname)"><span>(?P<name>[^<]*)</span></div><div class="(?:lifttyp|pistentyp)[^"]*"><span>(?:(?P<lv>(?:Piste|Skiroute|Route)[^<]*)|(?P<kind>[^<]*))</span></div><div class="(?:lift|pisten)status (?P<st>[^"]*)"'},
    "nordkette": {"resort": "Nordkette", "provider": "rows", "operator": "Innsbrucker Nordkettenbahnen", "tz": AT,
                  "url": "https://www.nordkette.com/lifte-pisten/", "sect": r"(?!)", "lift_head": r"^$", "skip": r"skylinepark|park",
                  "kindmap": {r"hungerburg": "Train", r"seegrube": "Cable car", r"sessel": "Chairlift"},
                  "stmap": {"open": "OPEN", "closed": "CLOSED"},
                  "item": r'/(?P<kind>[\w-]+)\.svg"[^>]*>\s*</div>\s*<div class="livedata-list-item-content">\s*<div class="livedata-list-item-name">(?P<name>[^<]*)</div>\s*<div class="livedata-list-item-status-text">\s*<div class="livedata-list-item-status-text-(?P<st>\w+)"'},
    "bad-kleinkirchheim": {"resort": "Bad Kleinkirchheim", "provider": "webx_feratel", "operator": "Bad Kleinkirchheimer Bergbahnen", "tz": AT,
                           "url": "https://www.badkleinkirchheim.com/skigebiet/pisten-anlagen/",
                           "rel": {"1": "Gondola", "2": "Drag lift", "3": "Chairlift", "4": "Chairlift", "5": "Magic carpet", "17": "Chairlift"}},
    "grossarltal": {"resort": "Großarltal-Dorfgastein", "provider": "micado_page", "operator": "Großarler Bergbahnen", "tz": AT,
                    "url": "https://www.grossarltal.info/de/winter/skiurlaub/aktueller-lift-pistenstatus.html"},
    "kitzsteinhorn": {"resort": "Kaprun - Kitzsteinhorn/Maiskogel", "provider": "rows", "operator": "Gletscherbahnen Kaprun AG", "tz": AT,
                      "url": "https://www.kitzsteinhorn.at/de/winter/informationen/pistenplan-oeffnungszeiten",
                      "sect": r'<div id="([\w-]+)">\s*<div class="live-status__legend', "lift_head": r"-lift$", "run_head": r"-pisten$",
                      "head_sector": r"^(\w+)-", "stmap": {"1": "OPEN", "0": "CLOSED", "2": "CLOSED", "3": "IN_PREVISION"},
                      "item": r'<span class="status status-(?P<st>\d)"></span></div><div>(?P<name>[^<]*)</div><div><span class="icon-\d+" title="(?:(?P<kind>[^"]*(?:Bahn|bahn|lift|Lift|Band|band|SB|EUB|ZUB)[^"]*)|(?P<lv>[^"]*))"'},
    "kleinwalsertal": {"resort": "Kleinwalsertal-Oberstdorf", "provider": "rows", "operator": "Kleinwalsertal Tourismus", "tz": AT,
                       "url": "https://www.kleinwalsertal.com/de/kleinwalsertal-live/bergsportbericht-kleinwalsertal/bergbahnen-kleinwalsertal",
                       "sect": r"(?!)", "lift_head": r"^$",
                       "item": r'<div class="h6">(?P<name>[^<]*)<span class="area--status-report--item-status-text[^"]*">(?P<st>[^<]*)</span></div>\s*<div class="area--status-report--item-info">(?P<kind>[^<]*)</div>'},
    "obertauern": {"resort": "Obertauern", "provider": "rows", "operator": "Obertauern Seilbahnen", "tz": AT,
                   "url": "https://www.obertauern.com/winter/liftanlagen.html",
                   "sect": r'<h2 class="od-obertauerndaten-section__title">(.*?)</h2>', "lift_head": r"^Lifte$", "run_head": r"^Pisten$",
                   "stmap": {"1": "OPEN", "0": "CLOSED", "2": "IN_PREVISION"},
                   "kindmap": {r"sba|sb\d": "Chairlift", r"^sl|schlepp": "Drag lift", r"band": "Magic carpet", r"eub|gondel|kb": "Gondola"},
                   "item": r'class="liftstatus">\s*<img src="[^"]*/(?P<st>\w+)\.gif".*?class="lifttyp">\s*<img src="[^"]*/(?P<kind>\w+)\.jpg".*?class="liftname">(?P<name>.*?)</td>'},
    "schmitten": {"resort": "Schmittenhöhe Zell am See", "provider": "rows", "operator": "Schmittenhöhebahn AG", "tz": AT,
                  "url": "https://www.schmitten.at/de/Winter-Bergerlebnis/Skifahren/Geoeffnete-Anlagen-und-Pisten",
                  "sect": r'id="(tab-[\w-]+)" role="tabpanel"', "lift_head": r"tab-text-img", "run_head": r"tab-table",
                  "item": r'icon-status-(?P<st>offen|gesperrt)[^>]*>\s*</i>\s*</td>\s*<td>(?:<i class="icon icon-[\w-]+ icon--status text-(?P<lv>\w+)"[^>]*></i>)?(?P<name>[^<]*)</td>(?:\s*<td class="anlagen-icon-container"><i[^>]*aria-description="(?P<kind>[^"]*)")?'},
    "diedamskopf": {"resort": "Skigebiet Diedamskopf", "provider": "micado_page", "operator": "Bergbahnen Diedamskopf", "tz": AT,
                    "url": "https://www.diedamskopf.at/de/winterbahnen.html"},
    "damuels-mellau": {"resort": "Skigebiet Damüls-Mellau-Faschina", "provider": "micado", "operator": "Seilbahnen Damüls-Mellau", "tz": AT, "direct": True,
                       "url": "https://www.damuels-mellau.at/de/liftstatus.html", "client": "http://ski.damuels-mellau.at/", "region": "damuels-mellau"},
    "st-johann-tirol": {"resort": "St Johann in Tirol", "provider": "micado", "operator": "Bergbahnen St. Johann in Tirol", "tz": AT, "direct": True,
                        "url": "https://www.bergbahnen-stjohann.at/", "client": "https://sgm.bergbahnen-stjohann.at", "region": "stjohann", "location": "stjohann"},
    "stubai": {"resort": "Stubai", "provider": "webx_feratel", "operator": "Stubai (TVB Stubai Tirol)", "tz": AT,
               "url": "https://www.stubai.at/info-service/geoeffnete-anlagen/",
               "pages": {"https://www.stubai.at/skigebiete/schlick2000/schlick-live/geoeffnete-anlagen/": "Schlick 2000",
                         "https://www.stubai.at/skigebiete/elferbahnen/elfer-live/geoeffnete-anlagen/": "Elfer",
                         "https://www.stubai.at/skigebiete/serlesbahnen/serles-live/geoeffnete-anlagen/": "Serles",
                         "https://www.stubaier-gletscher.com/stubai-live/geoeffnete-anlagen/": "Stubaier Gletscher"}},
    "stubaier-gletscher": {"resort": "Stubaier Gletscher", "provider": "webx_feratel", "operator": "Stubaier Gletscherbahn", "tz": AT,
                           "url": "https://www.stubaier-gletscher.com/stubai-live/geoeffnete-anlagen/"},
    "golm": {"resort": "Golm", "provider": "rows", "operator": "Golm Silvretta Lünersee Tourismus", "tz": AT,
             "url": "https://www.golm.at/de/aktuelles",
             "sect": r'<summary class="accordion--header">(.*?)<', "lift_head": r"^Lifte", "run_head": r"^Pisten",
             "item": r'class="item[^"]*">\s*(?:<i class="icon icon--[\w-]*?(?P<kind>cablecar|chairlift|draglift|gondola|[\w]+)">.*?</i>\s*)?<span class="h4 item--name">(?P<name>.*?)</span>\s*<span class="item--status item--status--(?P<st>[\w-]+)'},
    "nauders": {"resort": "Nauders Bergkastel", "provider": "rows", "operator": "Bergbahnen Nauders", "tz": AT,
                "url": "https://www.nauders.com/de/Aktuelles/Anlagen-Nauders", "sect": r'class="fz22">(.*?)<',
                "lift_head": r"^Anlagen", "run_head": r"^Pisten", "skip": r"winterhiking|sledge|hike",
                "item": r'status status--(?P<st>[\w-]+)".*?</span></span>\s*(?:<span class="(?:icon icon-(?P<kind>[\w-]+)|status status--(?P<lv>[\w-]+))[^>]*>.*?)?</div>\s*</td>\s*<td colspan="2">(?P<name>.*?)</td>'},
    "silvretta-montafon": {"resort": "Silvretta Montafon", "provider": "rows", "operator": "Silvretta Montafon", "tz": AT,
                           "url": "https://www.silvretta-montafon.at/de/info-service/lift-info",
                           "lift_head": r"Bahnen", "run_head": r"Pisten",
                           "item": r'<td class="strong d-xs-block">(?P<name>.*?)</td>.*?state-with-icon is-(?P<st>[\w-]+)',
                           "upd": r"Status</span>\s*<time>(?P<d>\d\d)\.(?P<m>\d\d)\.(?P<y>\d{4})</time>\s*\|\s*<time>(?P<H>\d\d):(?P<M>\d\d)"},
    "gargellen": {"resort": "Gargellen", "provider": "rows", "operator": "Bergbahnen Gargellen", "tz": AT,
                  "url": "https://www.montafon.at/gargellen/de/besuch-planen/geoeffnete-anlagen",
                  "sect": r'<summary class="accordion--header">(.*?)<', "lift_head": r"Lifte", "run_head": r"Pisten|Skirouten",
                  "item": r'item--name">(?P<name>.*?)</span>\s*<span class="item--status item--status--(?P<st>[\w-]+)'},
    "ischgl": {"resort": "Silvretta Arena Ischgl/Samnaun", "provider": "accordion", "operator": "Silvrettaseilbahn AG", "tz": AT,
               "url": "https://www.ischgl.com/de/winter/silvretta-arena/geoeffnete-anlagen"},
    "galtuer": {"resort": "Galtür", "provider": "accordion", "operator": "Silvapark Galtür", "tz": AT,
                "url": "https://www.galtuer.com/de/winter/skigebiet-silvapark/geoeffnete-anlagen"},
    "kappl": {"resort": "Kappl", "provider": "accordion", "operator": "Bergbahnen Kappl", "tz": AT, "town": "Kappl",
              "url": "https://www.kappl-see.com/de/winter/skigebiet/geoeffnete-anlagen"},
    "see": {"resort": "See", "provider": "accordion", "operator": "Bergbahnen See", "tz": AT, "town": "See",
            "url": "https://www.kappl-see.com/de/winter/skigebiet/geoeffnete-anlagen"},
    "ski-juwel": {"resort": "Ski Juwel Alpbachtal-Wildschönau", "provider": "lift_table", "operator": "Ski Juwel Alpbachtal Wildschönau", "tz": AT,
                  "url": "https://www.skijuwel.com/de/winter/lifte-und-pisten"},
    "seefeld-rosshuette": {"resort": "Seefeld - Rosshütte", "provider": "micado_page", "operator": "Bergbahnen Rosshütte", "tz": AT,
                           "url": "https://www.seefeld.com/en/rosshuette-ski-area-status.html"},
    "steinplatte": {"resort": "Skigebiet Steinplatte Winklmoosalm", "provider": "micado_page", "operator": "Bergbahnen Steinplatte", "tz": AT,
                    "url": "https://www.steinplatte.tirol/de/liftstatus.html", "runs_url": "https://www.steinplatte.tirol/de/pistenstatus-highlights.html"},
    "hochzeiger": {"resort": "Hochzeiger", "provider": "micado_page", "operator": "Hochzeiger Bergbahnen Pitztal", "tz": AT,
                   "url": "https://www.hochzeiger.com/de/liftstatus-hochzeiger.html", "runs_url": "https://www.hochzeiger.com/de/pistenstatus-hochzeiger.html"},
    "skiwelt": {"resort": "SkiWelt Wilder Kaiser - Brixental", "provider": "micado", "operator": "SkiWelt Wilder Kaiser - Brixental", "url": "https://www.skiwelt.at/de/liftstatus.html",
                "client": "https://sgm.skiwelt.at", "region": "skiwelt", "tz": AT},
    "kitzski": {"resort": "KitzSki", "provider": "micado", "operator": "Bergbahn AG Kitzbühel", "url": "https://www.kitzski.at/de/aktuelle-info/kitzski-liftstatus.html",
                "client": "https://sgm.kitzski.at", "region": "kitzski", "tz": AT},
    "ski-amade": amade("Ski amadé", *_PEAKS),
    "schladming-dachstein": amade("Schladming Dachstein", *_SD),
    "planai-hochwurzen": amade("Planai & Hochwurzen", *_SD[:2]),
    "hauser-kaibling": amade("Hauser Kaibling", _SD[2]),
    "reiteralm": amade("Reiteralm", _SD[3]),
    "ramsau-dachstein": amade("Ramsau am Dachstein", _SD[6]),
    "ski-gastein": amade("Ski Gastein - Schlossalm/Angertal/Stubnerkogel", ("gastein/schlossalm/facilities-schlossalm", "Schlossalm"),
                         ("gastein/schlossalm/facilities-angertal", "Angertal"), ("gastein/schlossalm/facilities-stubnerkogel", "Stubnerkogel")),
    "grossarl-dorfgastein": amade("Großarltal-Dorfgastein", ("grossarltal/grossarl", "Großarl"), ("gastein/dorfgastein", "Dorfgastein")),
    "hochkoenig": amade("Hochkönig", ("hochkoenig/maria-alm", "Maria Alm"), ("hochkoenig/dienten", "Dienten"), ("hochkoenig/muehlbach", "Mühlbach")),
    "wagrain": amade("Wagrain", _PEAKS[4]),
    "zauchensee": amade("Zauchensee-Flachauwinkl", _PEAKS[1]),
    "shuttleberg": amade("Shuttleberg Flachauwinkl-Kleinarl", _PEAKS[2]),
    "zillertal-arena": {"resort": "Zillertal Arena", "provider": "webx_intermaps", "operator": "Zillertal Arena",
                        "url": "https://www.zillertalarena.com/winter/skigebiet/lifte-pisten/", "tz": AT},
})

# Off for now: kept as alternatives, no resort uses them
for _k in ('zauchensee', 'grossarl-dorfgastein'):
    SOURCES.pop(_k, None)
