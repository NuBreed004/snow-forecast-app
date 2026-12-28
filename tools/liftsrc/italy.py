# Italian Alps and Apennines (lane italy): resorts' own lift pages. Runs inside tools/lift_status.py.

IT_STATUS = {"opened": "OPEN", "open": "OPEN", "aperto": "OPEN", "aperta": "OPEN", "geöffnet": "OPEN", "offen": "OPEN",
             "closed": "CLOSED", "chiuso": "CLOSED", "chiusa": "CLOSED", "geschlossen": "CLOSED",
             "in preparation": "IN_PREVISION", "in preparazione": "IN_PREVISION", "in vorbereitung": "IN_PREVISION"}
IT_LEVEL = {"easy": "blue", "medium": "red", "hard": "black", "difficult": "black", "facile": "blue", "media": "red", "medio": "red", "difficile": "black",
            "leicht": "blue", "mittel": "red", "schwer": "black", "green": "green", "blue": "blue", "red": "red", "black": "black",
            "verde": "green", "blu": "blue", "rosso": "red", "nero": "black", "azzurra": "blue", "rossa": "red", "nera": "black", "skiroute": "route", "itinerario": "route"}


def xkind(text):
    """it_kind plus the English words Italian sites use: "Tow lift", "Monocable ropeway" (a gondola), "Aerial ropeway"."""
    t = (text or "").lower()
    if "monocable" in t or "cablecar" in t:
        return "Gondola"
    if "ropeway" in t or "cableway" in t:
        return "Cable car"
    if "tow lift" in t or "t-bar" in t or "baby lift" in t:
        return "Drag lift"
    return it_kind(text)


def p_cqlist(src):
    """South Tyrol tourist-office lift and slope lists (valgardena.it style, "cq" grid): rows under sector captions,
    a state icon with a tooltip (opened/closed), a type icon and "<b>Name</b> Type". `url` lifts, `runs_url` slopes.
    The page opens with a summary table by lift type ("Chairlift 4", "36 (Tot. 36)"), which is skipped.
    The Val Gardena page also lists the neighbouring Sellaronda areas: `sectors` (name prefixes) picks some."""
    want = lambda sec: not src.get("sectors") or any((sec or "").startswith(w) for w in src["sectors"])
    def rows(page):
        sector = None
        for part in re.split(r'<div class="row (?=(?:row-caption )?gx-3)', page)[1:]:
            part = re.sub(r"<script.*?</script>", "", part, flags=re.S)
            cap = re.match(r'row-caption gx-3[^>]*>\s*<div class="col">([^<]*)</div>', part)
            if cap:
                sector = clean(cap.group(1))
                continue
            yield sector, part
    lifts, runs = [], NONE
    for sector, part in rows(fetch(src["url"])):
        st = re.search(r'col state">.*?data-bs-title="([^"]*)"', part, re.S)
        name = re.search(r'<div><b>(.*?)</b>(.*?)</div>', part, re.S)
        if not (st and name) or "(Tot." in part or not want(sector):
            continue
        typ = clean(name.group(2))
        if re.search(r"bus|elevator|lift$", typ, re.I) and "ski" not in typ.lower():  # ski buses and town lifts
            continue
        lifts.append({"name": clean(name.group(1)), "sector": sector, "kind": it_kind(typ),
                      "status": IT_STATUS.get(st.group(1).strip().lower(), "UNKNOWN")})
    if src.get("runs_url"):
        time.sleep(2)
        runs = []
        for sector, part in rows(fetch(src["runs_url"])):
            name = re.search(r'<div class="col name"><span class=important>(.*?)</span>', part, re.S)
            st = re.search(r'state-label[^>]*>.*?<span>([^<]*)</span>', part, re.S)
            lv = re.search(r'difficulty[^>]*>\s*<span>([^<]*)</span>', part, re.S)
            if name and st and want(sector):
                runs.append({"name": clean(name.group(1)), "sector": sector, "level": IT_LEVEL.get((lv.group(1) if lv else "").strip().lower()),
                             "status": IT_STATUS.get(st.group(1).strip().lower(), "UNKNOWN")})
    return lifts, runs, None, None


ZP = "tx_zeppelinlistdetailplugin_listdetailplugin"


def p_zeppelin(src):
    """Zeppelin Group's Typo3 list plugin (altabadia.org and other South Tyrol sites): the page holds list containers
    (data-action ...ajaxlist, data-content-uid) under headings; each answers a POST of content_uid and page p with
    12 rows, "f_hasLoadMore" while more follow. Row: state icon (icon-checked-circle = open), name, type or difficulty
    (<span class="color-item red">). `lifts`/`runs` give the content uids; without them the headings decide."""
    page = fetch(src["url"])
    lists = re.findall(r'data-action="([^"]*action%5D=ajaxlist[^"]*)" data-content-uid="(\d+)"', page)
    if not lists:
        raise ValueError("no list on the page")
    def read(action, uid):
        out, p = [], 1
        while p < 30:
            time.sleep(2)
            body = urllib.parse.urlencode({f"{ZP}[content_uid]": uid, f"{ZP}[p]": p}).encode()
            part = fetch(urllib.parse.urljoin(src["url"], html.unescape(action)), data=body)
            out += re.findall(r'<tr class="f_entity-element">(.*?)</tr>', part, re.S)
            if "f_hasLoadMore" not in part:
                break
            p += 1
        return out
    lifts, runs = [], NONE
    for action, uid in lists:
        if uid not in (src.get("lifts"), src.get("runs")):
            continue
        is_runs = uid == src.get("runs")
        if is_runs:
            runs = []
        for row in read(action, uid):
            cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
            st = re.search(r"icon-((?:not-)?checked-circle|[a-z-]*circle[a-z-]*)", cells[0]) if cells else None
            if len(cells) < 3 or not st:
                continue
            item = {"name": clean(cells[1]), "sector": None,
                    "status": "OPEN" if st.group(1) == "checked-circle" else "CLOSED" if st.group(1) == "not-checked-circle" else "UNKNOWN"}
            if is_runs:
                lv = re.search(r'color-item ([a-z]+)', cells[2])
                item["level"] = IT_LEVEL.get(lv.group(1) if lv else "")
                runs.append(item)
            else:
                item["kind"] = it_kind(clean(re.sub(r"<svg.*?</svg>", "", cells[2], flags=re.S)))
                lifts.append(item)
    return lifts, runs, None, None


def p_carezza(src):
    """Carezza's and Obereggen's lifts-slopes pages (carezza.it, obereggen.com, one Pimcore build): tables of rows "Nr | <i class=open|half|close> | <strong>Name</strong><br />Type".
    The table whose header has "Type" lists lifts; the others list slopes with a level word (blue/red/black). "half" = partly open."""
    page = re.sub(r"<svg.*?</svg>", "", fetch(src["url"]), flags=re.S)
    st = {"open": "OPEN", "half": "OPEN", "close": "CLOSED", "closed": "CLOSED"}
    lifts, runs = [], []
    for table in re.findall(r"<table.*?</table>", page, re.S):
        is_lifts = re.search(r"<th[^>]*>\s*(Type|Typ|Tipo)\b", table) is not None
        if not is_lifts and not re.search(r"<th[^>]*>\s*(Difficulty|Schwierigkeit|Difficoltà|Level)", table):
            continue  # toboggan runs and the like
        for row in re.findall(r"<tr>(.*?)</tr>", table, re.S):
            cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
            icon = re.search(r'<i class="(\w+)"', row)
            cells = [c for c in cells if not re.fullmatch(r"\s*", c)] if len(cells) > 7 else cells
            at = next((n for n, c in enumerate(cells) if "<strong>" in c), None)
            if at is None or not icon or at + 1 >= len(cells):
                continue
            name = re.search(r"<strong>(.*?)</strong>(?:<br\s*/?>(.*))?", cells[at], re.S)
            item = {"name": clean(name.group(1) if name else cells[2]), "sector": None, "status": st.get(icon.group(1), "UNKNOWN")}
            if is_lifts:
                typ = clean(name.group(2) or "") if name else ""
                item["kind"] = "Gondola" if typ.lower() == "cablecar" else it_kind(typ)  # their "Cablecar" are gondolas
                lifts.append(item)
            else:
                item["level"] = IT_LEVEL.get(clean(cells[at + 1]).lower())
                runs.append(item)
    return lifts, runs or NONE, None, None


FL_KIND = {"1": "Chairlift", "2": "Chairlift", "3": "Chairlift", "7": "Chairlift", "4": "Gondola", "5": "Cable car", "6": "Drag lift",
           "8": "Magic carpet", "9": "Cable car"}


def p_fassalift(src):
    """Val di Fassa Lift (valdifassalift.it): one page, lifts in tab #47 and slopes in tab #48, sectors as <h1 class="titolo">,
    each item a row with a type icon (impianti/N.svg or tipo_N level), "<strong>Name</strong>" and stato_1 (open) / stato_2 (closed)
    in the "imp_4 desk" cell. `sectors` picks some sectors."""
    page = fetch(src["url"])
    lifts_part, _, runs_part = page.partition('<a id="48"></a>')
    lifts_part = lifts_part[lifts_part.find('<a id="47"></a>'):]
    runs_part = runs_part[:runs_part.find('<a id="49"></a>')] if '<a id="49"></a>' in runs_part else runs_part
    want = lambda sec: not src.get("sectors") or sec in src["sectors"]
    def items(part):
        sector = None
        for chunk in re.split(r'(?=<h1 class="titolo">)|(?=<p class=" div_contenitore clearfix">)', part):
            head = re.match(r'<h1 class="titolo">([^<]*)', chunk)
            if head:
                sector = clean(head.group(1))
                continue
            name = re.search(r'class="imp_2"><strong>(.*?)</strong>', chunk, re.S)
            st = re.search(r'imp_4 desk"><img src="/images/sfondo/stato_(\d)', chunk)
            if name and st and want(sector):
                yield sector, chunk, clean(name.group(1)), {"1": "OPEN", "2": "CLOSED"}.get(st.group(1), "UNKNOWN")
    lifts = [{"name": re.sub(r"\s*-\s*\d+$", "", n), "sector": sec, "status": st,
              "kind": FL_KIND.get((re.search(r"impianti/(\d+)\.svg", c) or [None, ""])[1]) or it_kind(n)} for sec, c, n, st in items(lifts_part)]
    runs = [{"name": n, "sector": sec, "status": st,
             "level": {"1": "blue", "2": "red", "3": "black"}.get((re.search(r'class="tipo_(\d)"', c) or [None, ""])[1])} for sec, c, n, st in items(runs_part)]
    return lifts, runs, None, None


def p_dreizinnen(src):
    """3 Zinnen Dolomites (dreizinnen.com, Symfony live components): one "Live:Facility" block per lift or slope, rendered in the page.
    Status dot bg-open/bg-closed; lifts: type text then name; slopes: level dot bg-easy/medium/hard then name."""
    def blocks(url):
        page = re.sub(r"\s+", " ", re.sub(r"<svg.*?</svg>", "", fetch(url), flags=re.S))
        return page.split('data-live-name-value="Live&#x3A;Facility"')[1:]
    lifts, runs = [], []
    for b in blocks(src["url"]):
        st = re.search(r"rounded-full shrink-0 flex justify-center items-center bg-(\w+)", b)
        typ = re.search(r'col-span-2 p-3 md:p-5 justify-start items-center space-x-1.5 md:space-x-2"> <span>([^<]*)</span>', b)
        name = re.search(r'col-span-9 md:col-span-3 p-3 md:p-5">([^<]*)<', b)
        if st and name:
            lifts.append({"name": clean(name.group(1)), "sector": None, "kind": xkind(typ.group(1) if typ else name.group(1)),
                          "status": {"open": "OPEN", "closed": "CLOSED"}.get(st.group(1), "UNKNOWN")})
    time.sleep(2)
    for b in blocks(src["runs_url"]):
        st = re.search(r"rounded-full shrink-0 flex justify-center items-center bg-(\w+)", b)
        lv = re.search(r"font-700 w-5 h-5 md:w-6 md:h-6 shrink-0 flex justify-center items-center bg-(\w+)", b)
        name = re.search(r'col-span-8 md:col-span-5 p-3 md:p-5">([^<]*)<', b)
        if st and name:
            runs.append({"name": clean(name.group(1)), "sector": None, "level": {"easy": "blue", "medium": "red", "hard": "black"}.get(lv.group(1) if lv else ""),
                         "status": {"open": "OPEN", "closed": "CLOSED"}.get(st.group(1), "UNKNOWN")})
    return lifts, runs, None, None


LTS_KIND = {"gondolaRopeway": "Gondola", "cableCar": "Cable car", "chairlift": "Chairlift", "skilift": "Drag lift", "dragLift": "Drag lift",
            "conveyorBelt": "Magic carpet", "carpetLift": "Magic carpet", "funicular": "Train", "combinedLift": "Gondola"}


def p_skiworld(src):
    """Skiworld Ahrntal (Nuxt): the page's __NUXT_DATA__ names each area's lifts and slopes by LTS rid ("klauslifts",
    "speikslopes"...); the page's own /api/activities/getbyrids answers those with isOpen, liftType and rating.difficulty
    (LTS scale 1-6: 1-2 blue, 3-4 red, 5-6 black). `area` = klaus | speik | weiss | rein."""
    page = fetch(src["url"])
    data = json.loads(re.search(r'<script[^>]*id="__NUXT_DATA__"[^>]*>(.*?)</script>', page, re.S).group(1))
    def rids(key):
        props = next(x for x in data if isinstance(x, dict) and key in x)
        return [data[data[j]["rid"]] for j in data[props[key]]]
    base = urllib.parse.urljoin(src["url"], "/api/activities/getbyrids?language=en&rids=")
    out = {}
    for what in ("lifts", "slopes"):
        time.sleep(2)
        out[what] = json.loads(fetch(base + ",".join(rids(src["area"] + what))))["data"]
    name = lambda x: clean(x["name"].get("en") or x["name"].get("de") or x["name"].get("it"))
    status = lambda x: "OPEN" if x.get("isOpen") else "CLOSED"
    lifts = [{"name": name(x), "sector": None, "kind": LTS_KIND.get(x.get("liftType")) or xkind(name(x)), "status": status(x)} for x in out["lifts"]]
    runs = [{"name": name(x), "sector": None, "status": status(x), "level": LTS_LEVEL.get((x.get("rating") or {}).get("difficulty"))}
            for x in out["slopes"]]
    return lifts, runs, None, None


def p_civetta(src):
    """Ski Civetta's live page (skicivetta.com, Astro): tables captioned "Impianti – <area>" (name, type, hours, badge)
    and "Piste – <area>" (name, difficulty dot "diff rossa", length, badge aperto/chiuso)."""
    page = re.sub(r" data-astro-cid-\w+", "", fetch(src["url"]))
    lifts, runs = [], []
    for cap, body in re.findall(r"<caption[^>]*>([^<]*)</caption>(.*?)</table>", page, re.S):
        what, _, sector = clean(cap).partition(" – ")
        for row in re.findall(r"<tr>(.*?)</tr>", body, re.S):
            name = re.search(r'<th scope="row">(.*?)</th>', row, re.S)
            cells = re.findall(r"<td>(.*?)</td>", row, re.S)
            badge = re.search(r'class="badge (\w+)"', row)
            if not (name and badge and cells):
                continue
            item = {"name": clean(name.group(1)), "sector": sector or None, "status": IT_STATUS.get(badge.group(1), "UNKNOWN")}
            if what.startswith("Impianti"):
                item["kind"] = it_kind(clean(cells[0]))
                lifts.append(item)
            elif what.startswith("Piste"):
                lv = re.search(r'class="diff (\w+)"', cells[0])
                item["level"] = IT_LEVEL.get(lv.group(1) if lv else "")
                runs.append(item)
    return lifts, runs, None, None


def p_kumbe(src):
    """Kumbe CMS live-info tables (Trentino tourist boards: sanmartino.com, ...; the markup ski.it uses): p_skiit reads the
    lifts page (Italian, "aperto"/"chiuso"), minus the "Tutti" tab that repeats every lift. `runs_url`: the slopes page, same
    rows with a level icon (icon-pista-red.svg)."""
    lifts = [x for x in p_skiit(src)[0] if (x["sector"] or "").lower() not in ("tutti", "tutte", "all")]
    if src.get("sectors"):
        lifts = [x for x in lifts if x["sector"] in src["sectors"]]
    runs = NONE
    if src.get("runs_url"):
        time.sleep(2)
        page = fetch(src["runs_url"])
        names = {loc: clean(t) for t, loc in re.findall(r'title="([^"]+)" data-locality="(\w+)"', page)}
        runs = []
        for part in re.split(r'<div class="container [^"]*-container" data-locality="', page)[1:]:
            loc = part[:part.find('"')]
            sector = names.get(loc, loc)
            if loc.upper() in ("TUTTI", "TUTTE", "ALL") or (src.get("sectors") and sector not in src["sectors"]):
                continue
            for row in re.findall(r'<tr class="py-3 tr-data"[^>]*>(.*?)</tr>', part, re.S):
                cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
                st = re.search(r'td-state" data-state="\w*">\s*<span[^>]*>\s*<img[^>]*alt="([^"]*)"', row)
                lv = re.search(r"icon-pista-(\w+)\.svg", row)
                if len(cells) >= 4:
                    runs.append({"name": clean(cells[2]), "sector": sector, "level": IT_LEVEL.get(lv.group(1) if lv else ""),
                                 "status": IT_STATUS.get((st.group(1) if st else "").strip().lower(), "UNKNOWN")})
    return lifts, runs, None, None


def p_tabella(src):
    """Trentino lift sites built by the Val di Fassa Lift agency (alpelusia.it ...): <table class="tabella impianti"> and
    <table class="tabella piste">, a row per item with a state icon stato_1 (open) / stato_0 or _2 (closed), the name in
    td.nome, slopes with a level dot "cerchio tipo_N" (1 blue, 2 red, 3 black). Lift type icons are numbered per site: not used."""
    page = fetch(src["url"])
    lifts, runs = [], []
    for what, table in re.findall(r'<table[^>]*class="tabella (impianti|piste)"[^>]*>(.*?)</table>', page, re.S):
        for row in re.findall(r"<tr>(.*?)</tr>", table, re.S):
            st = re.search(r"stato_(\d)\.svg", row)
            name = re.search(r'<td class="nome all_left"><p>(.*?)</p>', row, re.S)
            if not (st and name):
                continue
            item = {"name": clean(name.group(1)), "sector": None, "status": "OPEN" if st.group(1) == "1" else "CLOSED"}
            if what == "impianti":
                item["kind"] = it_kind(item["name"])
                lifts.append(item)
            else:
                lv = re.search(r"cerchio tipo_(\d)", row)
                item["level"] = {"1": "blue", "2": "red", "3": "black"}.get(lv.group(1) if lv else "")
                runs.append(item)
    return lifts, runs, None, None


def p_snowreport(src):
    """Peer.biz "snowreport" modules (South Tyrol sites: ratschings-jaufen.it, vinschgau.net ...): server-rendered blocks
    module:snowReportLiftsResult and module:snowReportSlopesResult, one "snowreport-table-item" per lift or slope with
    "snowreport-item__name <state>" (older build: "item" blocks, <a class="name open">), the lift type text, the slope difficulty "--dN" (LTS 1-6) or a word."""
    page = re.sub(r"\s+", " ", re.sub(r"<svg.*?</svg>", "", fetch(src["url"]), flags=re.S))
    def module(name):
        i = page.find("module:" + name)
        if i < 0:
            return []
        j = page.find("<!-- /module:" + name, i)
        return re.split(r'<div class="(?:snowreport-table-item|item)">', page[i:j if j > 0 else None])[1:]
    state = {"open": "OPEN", "closed": "CLOSED", "close": "CLOSED", "inpreparation": "IN_PREVISION", "preparation": "IN_PREVISION"}
    def base(item):
        m = re.search(r'class="(?:snowreport-item__)?name ([\w-]*)"\s*>(.*?)</(?:span|a)>\s*(?:<div class="desc">|</)', item)
        if not m:
            return None
        name = re.sub(r'^(Abfahrt|Piste|Pista)\s+', "", clean(re.sub(r"<span.*?</span>", "", m.group(2))).replace('"', "").replace("„", "").replace("“", ""))
        title = re.search(r'title="([^"]*)"', m.group(2))  # the icon's tooltip, when the class is left empty
        return {"name": name.strip(), "sector": None,
                "status": state.get(m.group(1).lower()) or IT_STATUS.get(html.unescape(title.group(1)).lower() if title else "", "UNKNOWN")}
    lifts, runs = [], []
    for item in module("snowReportLiftsResult"):
        x = base(item)
        typ = re.search(r'col-type"> <div class="snowreport__column">([^<]*)<', item) or re.search(r'</div> </div> <div class="col-6"> <div class="column">([^<]*)<', item)
        if x:
            x["kind"] = "Magic carpet" if kind_of(x["name"]) == "Magic carpet" else xkind(typ.group(1) if typ else x["name"])
            if x["kind"] == "Lift":
                x["kind"] = de_kind(typ.group(1) if typ else x["name"])
            lifts.append(x)
    for item in module("snowReportSlopesResult"):
        x = base(item)
        d = re.search(r"snowreport-item__difficulty--d(\d)\b[^>]*>\s*([^<]*)", item)
        if x:
            x["level"] = ({"1": "blue", "2": "blue", "3": "red", "4": "red", "5": "black", "6": "black"}.get(d.group(1))
                          or IT_LEVEL.get(d.group(2).strip().lower())) if d else None
            runs.append(x)
    return lifts, runs or NONE, None, None


LTS_KIND.update({"detachableGondolaRopeway": "Gondola", "skiLift": "Drag lift", "detachableChairlift": "Detachable chairlift"})
LTS_LEVEL = {1: "blue", 2: "blue", 3: "red", 4: "red", 5: "black", 6: "black"}


def p_nuxtlts(src):
    """Nuxt sites that render South Tyrol LTS lift data into the page (meran2000.com): __NUXT_DATA__ (devalue: a flat list,
    values are indices) holds a props object listing lift and slope rids (`lifts_key`, `runs_key`) and the LTS objects
    themselves (rid, name{en,de,it}, isOpen, liftType, rating.difficulty 1-6)."""
    data = json.loads(re.search(r'<script[^>]*id="__NUXT_DATA__"[^>]*>(.*?)</script>', fetch(src["url"]), re.S).group(1))
    def res(v, depth=0):
        x = data[v]
        if depth > 6:
            return None
        if isinstance(x, list):
            if x and x[0] in ("Reactive", "ShallowReactive", "Ref", "ShallowRef"):
                return res(x[1], depth)
            return [res(i, depth + 1) for i in x]
        if isinstance(x, dict):
            return {k: res(i, depth + 1) for k, i in x.items()}
        return x
    objs = {}
    for x in data:
        if isinstance(x, dict) and "isOpen" in x and "rid" in x:
            o = {k: res(v) for k, v in x.items() if k in ("rid", "name", "isOpen", "liftType", "rating")}
            objs[o["rid"]] = o
    lk, rk = src.get("lifts_key", "lifts"), src.get("runs_key", "pisten")
    props = next(x for x in data if isinstance(x, dict) and lk in x and rk in x)
    def items(key):
        for r in res(props[key]) or []:
            o = objs.get((r or {}).get("rid"))
            if o:
                n = o.get("name") or {}
                yield o, clean(n.get("en") or n.get("de") or n.get("it") or "")
    lifts = [{"name": n, "sector": None, "kind": LTS_KIND.get(o.get("liftType")) or xkind(n), "status": "OPEN" if o["isOpen"] else "CLOSED"}
             for o, n in items(lk)]
    runs = [{"name": n, "sector": None, "level": LTS_LEVEL.get((o.get("rating") or {}).get("difficulty")),
             "status": "OPEN" if o["isOpen"] else "CLOSED"} for o, n in items(rk)]
    return lifts, runs, None, None


def p_monterosa(src):
    """monterosaski.eu Drupal "bollettino-neve-e-piste/<place>" pages, one per village (`pages` {sector: path relative to `url`}): a table with
    Lift / Status / Type headers, rows "N - NAME" with span impianto-aperto|chiuso|riservato-svg and a type icon. No slope list."""
    st = {"aperto": "OPEN", "chiuso": "CLOSED", "riservato": "HOLD"}
    ty = {"gondola": "Gondola", "chairlift": "Chairlift", "funicular": "Funicular", "tapis": "Magic carpet", "cablecar": "Cable car",
          "skilift": "Drag lift", "tow": "Drag lift"}
    lifts = []
    for sector, slug in src["pages"].items():
        page = re.sub(r"\s+", " ", fetch(urllib.parse.urljoin(src["url"], slug)))
        i = page.find('<th class="responsive-table__th text-left">Lift</th>')
        body = page[i:page.find("</table> </div>", i) if page.find("</table> </div>", i) > 0 else None]
        for row in body.split('<tr class="accordion__item__title toggler">')[1:]:
            name = re.search(r'data-col-1="Impianto"> <span class="accordion-arrow"></span>(.*?)</td>', row)
            state = re.search(r"impianto-([a-z]+)-svg", row)
            icon = re.search(r'images/([a-z_-]+)\.svg', row)
            if not name or not state:
                continue
            n = clean(re.sub(r"^\s*\d+\s*-\s*", "", html.unescape(name.group(1))))
            lifts.append({"name": nice_case(n), "sector": sector, "status": st.get(state.group(1), "UNKNOWN"),
                          "kind": ty.get(icon.group(1) if icon else "") or xkind(n)})
    return lifts, NONE, None, None


def p_divtable(src):
    """alpecimbra.it "SkiLift" div tables: div.tr rows with td.type / td.name / td.openclose (statusicon opened|closed) /
    td.area, one page for lifts (`url`) and one for slopes (`runs_url`, td.type = colour name)."""
    def rows(url):
        page = re.sub(r"\s+", " ", fetch(url))
        for row in re.split(r'<div class="tr (?:bglist )?small">', page)[1:]:
            cell = lambda c: (re.search(r'class="td [a-z -]*\b%s"><div class="info">[^<]*</div><div class="text">(.*?)</div>' % c, row) or [None, ""])[1]
            state = re.search(r"statusicon (\w+)", row)
            name = clean(html.unescape(re.sub(r"<[^>]+>", "", cell("name"))))
            if name and state:
                yield name, clean(html.unescape(cell("type"))), clean(re.sub(r"^Area\s+", "", html.unescape(cell("area")))) or None, \
                    {"opened": "OPEN", "closed": "CLOSED"}.get(state.group(1), "UNKNOWN")
    kinds = {"biposto": "Chairlift", "triposto": "Chairlift", "quadriposto": "Chairlift", "seggiovia": "Chairlift",
             "quadriposto-automatico": "Detachable chairlift", "esaposto": "Detachable chairlift", "nastro": "Magic carpet",
             "skilift": "Drag lift", "telecabina": "Gondola", "cabinovia": "Gondola", "funivia": "Cable car"}
    lifts = [{"name": n, "sector": a, "status": st, "kind": kinds.get(t.lower()) or it_kind(t or n)} for n, t, a, st in rows(src["url"])]
    runs = [{"name": n, "sector": a, "status": st, "level": IT_LEVEL.get(t.lower())} for n, t, a, st in rows(src["runs_url"])] \
        if src.get("runs_url") else NONE
    return lifts, runs, None, None


def p_pgtable(src):
    """paganella.net (Kumbe/Webbins CMS) "pg-table" tables, each after an <h4> sector heading ("Lifts Andalo / Fai",
    "Slopes Molveno"): rows <td></td><td>code</td><td>name</td><td><img icon-open|close title=Open|Closed></td><td>type or
    difficulty icon</td>. Lifts page `url`, slopes page `runs_url` (snowpark tables skipped)."""
    def tables(url):
        page = re.sub(r"\s+", " ", fetch(url))
        for m in re.finditer(r'<h4>([^<]*)</h4>(?:(?!<h4>).){0,300}?<table class="pg-table"[^>]*>(.*?)(?=<h4>|$)', page):
            sector = clean(re.sub(r"^(Lifts|Slopes|Impianti|Piste|Lifte|Pisten)\s+", "", m.group(1)))
            for code, name, state, last in re.findall(
                    r'<tr> <td></td> <td>([^<]*)</td> <td>([^<]*)</td> <td> ?<img [^>]*?title="([^"]*)"[^>]*/> ?</td> <td>(.*?)</td>', m.group(2)):
                yield m.group(1), sector, clean(html.unescape(name)), \
                    "OPEN" if re.search(r"open|apert|geöffnet", state, re.I) else "CLOSED", last
    lifts = [{"name": n, "sector": sec, "status": st, "kind": xkind(clean(re.sub(r"<[^>]+>", "", last))) if xkind(clean(re.sub(r"<[^>]+>", "", last))) != "Lift" else xkind(n)}
             for h, sec, n, st, last in tables(src["url"])]
    runs = NONE
    if src.get("runs_url"):
        runs = []
        for h, sec, n, st, last in tables(src["runs_url"]):
            if "snowpark" in h.lower():
                continue
            alt = re.search(r'alt="([^"]*)"', last)
            runs.append({"name": n, "sector": sec, "status": st, "level": IT_LEVEL.get((alt.group(1) if alt else "").lower())})
    return lifts, runs, None, None


def p_liveoverview(src):
    """pontedilegnotonale.com "pagina-live-overview" tables: one per location (h3 title), rows tr.is-open|is-closed with
    td[data-label=Nome]; the type / difficulty is only an inline SVG, matched against the page's legend
    (viewBox and colours of each legend icon but the status ones). Lifts page `url`, slopes page `runs_url`."""
    def rows(url):
        page = re.sub(r"\s+", " ", fetch(url))
        box = lambda svg: (re.search(r'viewbox="([^"]*)"', svg, re.I) or [None, ""])[1]
        colors = lambda svg: frozenset(c.upper() for c in re.findall(r"#[0-9A-Fa-f]{6}", svg))
        legend = [(box(li), colors(li), clean(lbl)) for li, lbl in
                  re.findall(r'<li[^>]*>((?:(?!</li>).)*?legend-icon(?! pagina-live-overview__legend-icon--status)(?:(?!</li>).)*?)<span class="pagina-live-overview__legend-label">([^<]*)</span>', page)]
        def label(svg):  # same colours (slope difficulty), else the one legend icon with this viewbox (lift type)
            same = [l for b, c, l in legend if b == box(svg) and c == colors(svg)]
            if len(same) == 1:
                return same[0]
            same = [l for b, c, l in legend if b == box(svg)]
            return same[0] if len(same) == 1 else ""
        for sec in re.split(r'<h3 id="[^"]*" class="pagina-live-overview__location-title[^"]*">', page)[1:]:
            sector = clean(html.unescape(sec[:sec.find("<")]))
            for st, body in re.findall(r'<tr class="pagina-live-overview__row is-(\w+)"[^>]*>(.*?)</tr>', sec):
                name = re.search(r'data-label="Nome">([^<]*)<', body)
                svg = re.search(r'pagina-live-overview__type">\s*(?:<\?xml[^>]*>\s*)?(<svg.*?</svg>)', body)
                if name:
                    yield clean(html.unescape(name.group(1))), sector, {"open": "OPEN", "closed": "CLOSED"}.get(st, "UNKNOWN"), \
                        label(svg.group(1)) if svg else ""
    lifts = [{"name": n, "sector": sec, "status": st, "kind": xkind(t) if xkind(t) != "Lift" else xkind(n)} for n, sec, st, t in rows(src["url"])]
    runs = [{"name": n, "sector": sec, "status": st, "level": IT_LEVEL.get(t.lower())} for n, sec, st, t in rows(src["runs_url"])] \
        if src.get("runs_url") else NONE
    return lifts, runs, None, None


def p_hdrtable(src):
    """Header-driven HTML table (bardonecchiaski.com Kumbe/Webbins "pg-table" without sector headings): columns found by
    their <th> text (`name`, `state`, `type`, `sector` regexes); the state cell's icon title/alt (LBL_APERTO, Open...)
    or text decides OPEN/CLOSED; nested type tables are flattened to their icon name + text. Lifts only."""
    page = re.sub(r"\s+", " ", fetch(src["url"]))
    table = re.search(r'<table class="%s"[^>]*>(.*)' % re.escape(src.get("table", "pg-table")), page).group(1)
    table = re.sub(r"<table>(.*?)</table>", lambda m: " ".join(re.findall(r'icon-([a-z-]+)\.svg', m.group(1)) +
                                                             [re.sub(r"<[^>]+>", " ", m.group(1))]), table)
    table = table[:table.find("</table>")]
    rows = re.findall(r"<tr>(.*?)</tr>", table)
    head = [clean(re.sub(r"<[^>]+>", "", h)).lower() for h in re.findall(r"<th[^>]*>(.*?)</th>", rows[0])]
    col = lambda key, default: next((i for i, h in enumerate(head) if re.search(src.get(key, default), h)), None)
    ci, si, ti, ai = col("name", r"name|nome"), col("state", r"open today|stato|state|status|aperto"), col("type", r"categor|tipo|type"), \
        col("sector", r"area|settore|zona")
    lifts = []
    for row in rows[1:]:
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row)
        if len(cells) < len(head):
            continue
        st = cells[si]
        label = (re.search(r'(?:title|alt)="([^"]*)"', st) or [None, re.sub(r"<[^>]+>", "", st)])[1]
        state = "OPEN" if re.search(r"apert|open|geöffnet", label, re.I) else \
            "CLOSED" if re.search(r"chius|close|geschlossen", label, re.I) else "UNKNOWN"
        name, typ = clean(html.unescape(re.sub(r"<[^>]+>", "", cells[ci]))), clean(cells[ti]) if ti is not None else ""
        kind = xkind(typ.replace("seggiovie", "seggiovia").replace("telecabine", "telecabina").replace("tapis-roulant", "tapis roulant"))
        lifts.append({"name": name, "sector": clean(re.sub(r"<[^>]+>", "", cells[ai])) if ai is not None else None, "status": state,
                      "kind": kind if kind != "Lift" else xkind(name)})
    return lifts, NONE, None, None


def p_riserva(src):
    """riservabianca.it/impianti-piste: lifts as <article class="toggle impianto aperto|chiuso"> (toggle-title, type icon
    impianti-<type>.png); slopes as div.pista blocks (h3 name, label difficulty + cerchio-<colour>, stato icon aperto|chiuso)."""
    page = re.sub(r"\s+", " ", fetch(src["url"]))
    kinds = {"tapis_roulant": "Magic carpet", "chairlift": "Chairlift", "skilift": "Drag lift", "cableway": "Gondola"}
    lifts = []
    for st, body in re.findall(r'<article class="toggle impianto (\w+)">(.*?)</article>', page):
        name = re.search(r'class="toggle-title">([^<]*)<', body)
        icon = re.search(r"impianti-([a-z_]+)\.png", body)
        if name:
            n = clean(html.unescape(name.group(1)))
            lifts.append({"name": n, "sector": None, "status": {"aperto": "OPEN", "chiuso": "CLOSED"}.get(st, "UNKNOWN"),
                          "kind": kinds.get(icon.group(1) if icon else "") or xkind(n)})
    runs = []
    for body in page.split('<div class="row mb-5 pb-5 pista">')[1:]:
        name = re.search(r"<h3[^>]*>([^<]*)</h3>", body)
        colour = re.search(r'class="cerchio-(\w+)"', body)
        st = re.search(r'/img/icons/(aperto|chiuso)\.jpg', body)
        if name and st:
            runs.append({"name": nice_case(clean(html.unescape(name.group(1)))), "sector": None,
                         "status": "OPEN" if st.group(1) == "aperto" else "CLOSED",
                         "level": IT_LEVEL.get(colour.group(1)) if colour else None})
    return lifts, runs, None, None


def p_tdclass(src):
    """campofelice.it impianti.php / piste.php: <td class="impianto|pista"> name, <td class="stato"> button text APERTA/CHIUSA,
    <td class="posti"> seats (chairlift) for lifts. Slope difficulty is only a numbered picture, so no level."""
    def rows(url, cls):
        page = re.sub(r"\s+", " ", fetch(url))
        for row in re.findall(r"<tr>(.*?)</tr>", page):
            name = re.search(r'<td class="%s">([^<]*)</td>' % cls, row)
            st = re.search(r'<td class="stato">(.*?)</td>', row)
            if name and st:
                txt = clean(re.sub(r"<[^>]+>", "", st.group(1))).lower()
                yield clean(html.unescape(name.group(1))), "OPEN" if txt.startswith("apert") else "CLOSED" if txt.startswith("chius") else "UNKNOWN"
    lifts = [{"name": n, "sector": None, "status": st, "kind": xkind(n)} for n, st in rows(src["url"], "impianto")]
    runs = [{"name": n, "sector": None, "status": st, "level": None} for n, st in rows(src["runs_url"], "pista")] if src.get("runs_url") else NONE
    return lifts, runs, None, None


def p_tabber(src):
    """multipassabetone.it stato-impianti / stato-piste (Joomla "jwts" tabs titled Aperti / Chiusi|Chiuso): each entry is
    <strong>N. Name</strong> followed by its details ("Difficoltà: rossa" for slopes)."""
    def rows(url):
        page = re.sub(r"\s+", " ", fetch(url))
        for title, body in re.findall(r'jwts_tabbertab" title="([^"]*)">(.*?)(?=jwts_tabbertab" title=|$)', page):
            st = "OPEN" if title.lower().startswith("apert") else "CLOSED" if title.lower().startswith("chius") else "UNKNOWN"
            for name, rest in re.findall(r"<strong>\s*[\w]+\.\s*(.*?)</strong>(.*?)</p>", body):
                name = clean(html.unescape(re.sub(r"<[^>]+>", " ", name)))
                diff = re.search(r"Difficolt\S*:\s*(\w+)", rest)
                if name:
                    yield name, st, diff.group(1).lower() if diff else ""
    lifts = [{"name": n, "sector": None, "status": st, "kind": "Magic carpet" if "tapis" in n.lower() else xkind(n)} for n, st, d in rows(src["url"])]
    runs = [{"name": n, "sector": None, "status": st, "level": IT_LEVEL.get(d)} for n, st, d in rows(src["runs_url"])] \
        if src.get("runs_url") else NONE
    return lifts, runs, None, None


def p_facilities(src):
    """nassfeld.at "table-facilities" pages: tabs open* / all*; the first table of the id="allLift" / id="allSlopes" tab
    holds every lift (icon type, name, span.status status-open|closed) or slope (first cell status-easy|moderate|difficult)."""
    def rows(url, tab):
        page = re.sub(r"\s+", " ", fetch(url))
        part = page[page.find('id="%s"' % tab):]
        body = part[part.find("<tbody>"):part.find("</tbody>")]
        for row in re.findall(r"<tr>(.*?)</tr>", body):
            cells = re.findall(r"<td[^>]*>(.*?)</td>", row)
            st = re.search(r"status status-(open|closed)", row)
            if len(cells) >= 3 and st:
                yield clean(html.unescape(re.sub(r"<[^>]+>", "", cells[2]))), "OPEN" if st.group(1) == "open" else "CLOSED", cells[0]
    icon = {"cable-car": "Chairlift", "conveyor": "Magic carpet", "cabin": "Gondola", "draglift": "Drag lift"}
    lifts = []
    for n, st, first in rows(src["url"], "allLift"):
        k = de_kind(n)
        ic = re.search(r"icon-([a-z-]+) table-facilities", first)
        lifts.append({"name": n, "sector": None, "status": st, "kind": k if k != "Lift" else icon.get(ic.group(1) if ic else "", xkind(n))})
    level = {"easy": "blue", "moderate": "red", "difficult": "black"}
    runs = [{"name": n, "sector": None, "status": st, "level": level.get((re.search(r"status-(\w+)", first) or [None, ""])[1])}
            for n, st, first in rows(src["runs_url"], "allSlopes")] if src.get("runs_url") else NONE
    return lifts, runs, None, None


def p_ktg(src):
    """kaunertaler-gletscher.at nowbox: two "ktgTable" tables (Anlagen / Pisten) under an h3 with "Aktualisiert am
    DD.MM.YYYY um HH:MM"; div.tableDot with no class = open, "closed" = closed; lift type icon-<type>, slope colour
    nrColor color-<c>. Toboggan runs (Rodelbahn) are left out."""
    page = re.sub(r"\s+", " ", fetch(src["url"]))
    up = re.search(r"Aktualisiert am (\d+)\.(\d+)\.(\d{4}) um (\d+):(\d+)", page)
    updated = local_iso(up.group(3), up.group(2), up.group(1), up.group(4), up.group(5), src["tz"]) if up else None
    icon = {"schlepplift": "Drag lift", "sessellift": "Chairlift", "gondel": "Gondola", "lift": "Magic carpet"}
    lifts, runs = [], []
    for title, body in re.findall(r"<h3>([^<]*)</h3>(.*?)</table>", page):
        for row in re.findall(r"<tr>(.*?)</tr>", body):
            dot = re.search(r'class="status[^"]*"><div class="tableDot ?(\w*)"', row)
            if not dot:
                continue
            st = "CLOSED" if dot.group(1) == "closed" else "OPEN" if dot.group(1) == "" else "UNKNOWN"
            if title.startswith("Anlagen"):
                name = clean(html.unescape(re.search(r'class="hideOnMobile">([^<]*)<', row).group(1)))
                ic = re.search(r'class="type[^"]*"><i class="icon icon-([a-z-]+)"', row)
                k = de_kind(name)
                lifts.append({"name": name, "sector": None, "status": st, "kind": k if k != "Lift" else icon.get(ic.group(1) if ic else "", "Lift")})
            else:
                name = clean(html.unescape(re.search(r'<td class="workingPeriod">([^<]*)<', row).group(1)))
                if re.search(r"rodel", name, re.I):
                    continue
                c = re.search(r"nrColor color-(\w+)", row)
                runs.append({"name": name, "sector": None, "status": st, "level": IT_LEVEL.get(c.group(1)) if c else None})
    return lifts, runs, updated, None


def p_drupalviews(src):
    """apricaonline.com situazione-neve-e-piste (Drupal views): rows with td.views-field-title, td.views-field-field-
    tipologia-impianto (lifts) or div.point-<Colour> (slopes), and div.elemento-Aperta|Chiusa. A row with a type cell is a
    lift, one with a colour point is a slope."""
    page = re.sub(r"\s+", " ", fetch(src["url"]))
    lifts, runs = [], []
    for row in re.findall(r'<tr class="(?:odd|even)[^"]*">(.*?)</tr>', page):
        name = re.search(r'views-field-title" >(.*?)</td>', row)
        st = re.search(r'class="elemento-(\w+)', row)
        if not name or not st:
            continue
        n = clean(html.unescape(re.sub(r"<[^>]+>", "", name.group(1))))
        status = {"aperta": "OPEN", "aperto": "OPEN", "chiusa": "CLOSED", "chiuso": "CLOSED"}.get(st.group(1).lower(), "UNKNOWN")
        typ = re.search(r'views-field-field-tipologia-impianto" >(.*?)</td>', row)
        if typ:
            k = xkind(clean(typ.group(1)))
            lifts.append({"name": nice_case(n), "sector": None, "status": status, "kind": k if k != "Lift" else xkind(n)})
        else:
            c = re.search(r'class="point-(\w+)"', row)
            runs.append({"name": n, "sector": None, "status": status, "level": IT_LEVEL.get(c.group(1).lower()) if c else None})
    return lifts, runs or NONE, None, None


def p_jetlisting(src):
    """skiareavalchiavenna.it (Elementor JetEngine listings): each item has <span class="lifts <type>"> (lifts), a
    <span class="stato-aperto|chiuso"> and its name in the next h5 (inside an <a> on the slopes page). Lifts `url`,
    slopes `runs_url` (slope colour from a <span class=" azzurra|rossa|nera "> between the status and the name)."""
    kinds = {"funicolare": "Funicular", "cabinovia": "Gondola", "funivia": "Cable car", "seggiovia": "Chairlift", "seggiovia4": "Chairlift",
             "seggiovia6": "Detachable chairlift", "skilift": "Drag lift", "sciovia": "Drag lift", "tapis": "Magic carpet", "tappeto": "Magic carpet"}
    def rows(url):
        page = re.sub(r"\s+", " ", fetch(url))
        prev = 0
        for m in re.finditer(r'<span class="stato-(\w+)">', page):
            before, after = page[prev:m.start()], page[m.end():m.end() + 1500]
            prev = m.end()
            name = re.search(r"<h5[^>]*>(?:<a[^>]*>)?([^<]+)<", after)
            colour = re.search(r'<span class=" ?(azzurra|blu|rossa|nera|verde) ?">', after[:after.find("<h5")])
            if name:
                typ = re.findall(r'<span class="(?:lifts|piste|pista) ([a-z0-9-]+)">', before) or ([colour.group(1)] if colour else [])
                yield clean(re.sub(r"\s*[–-]?\s*Chius[ao] per la stagione.*$", "", html.unescape(name.group(1)))), {"aperto": "OPEN", "aperta": "OPEN", "chiuso": "CLOSED", "chiusa": "CLOSED"}.get(m.group(1), "UNKNOWN"), \
                    typ[-1] if typ else ""
    lifts = [{"name": n, "sector": None, "status": st, "kind": kinds.get(t) or xkind(n)} for n, st, t in rows(src["url"])]
    runs = [{"name": n, "sector": None, "status": st, "level": IT_LEVEL.get(t)} for n, st, t in rows(src["runs_url"])] if src.get("runs_url") else NONE
    return lifts, runs, None, None


def p_mapblock(src):
    """pianidibobbio.com ski-area map pages: block id="impianti_aperti" with "N impianti aperti / M" then a table of lifts
    ("<Type> NAME" + "(Aperto|Chiuso)"), then "N piste aperte / M" and the slopes. Cross-country and snowpark rows are
    left out. No difficulty is shown (the label colour is the status)."""
    page = re.sub(r"\s+", " ", fetch(src["url"]))
    part = page[page.find('id="impianti_aperti"'):]
    blocks = re.findall(r'<div class="fw-bold mb-2">([^<]*)</div><table[^>]*>(.*?)</table>', part)
    def items(body):
        for name, st in re.findall(r'">([^<]*)</span> <span class="small">\((\w+)\)</span>', body):
            yield clean(html.unescape(name)), {"aperto": "OPEN", "aperta": "OPEN", "chiuso": "CLOSED", "chiusa": "CLOSED"}.get(st.lower(), "UNKNOWN")
    lifts, runs, kind = [], NONE, ""
    for head, body in blocks:  # a list continues in further columns whose heading is just &nbsp;
        kind = "lifts" if "impiant" in head.lower() else "runs" if "piste" in head.lower() else kind
        if kind == "lifts":
            for n, st in items(body):
                m = re.match(r"(Cabinovia|Seggiovia|Tapis roulant|Skilift|Sciovia|Funivia)\s+(.*)", n, re.I)
                lifts.append({"name": nice_case(m.group(2) if m else n), "sector": None, "status": st, "kind": xkind(m.group(1) if m else n)})
        elif kind == "runs":
            runs = (runs if runs != NONE else []) + [{"name": nice_case(n), "sector": None, "status": st, "level": None}
                                                     for n, st in items(body) if not re.search(r"fondo|snowpark", n, re.I)]
    return lifts, runs, None, None


def p_bormio_eu(src):
    """bormio.eu live-info/impianti-e-piste (Kumbe/Webbins): one tab per ski area (h3 "<area> Ski Area", `area` picks it),
    a last-update line "Month D, YYYY HH:MM:SS", and a "Lift status" list of <dt> with icon-open|closed, a type icon
    (alt funivia|seggiovia|...) and "N Name M". The slope list has no names, so no runs."""
    page = re.sub(r"\s+", " ", fetch(src["url"]))
    i = page.find("<h3> %s" % src["area"])
    part = page[i:page.find('role="tabpanel"', i + 10) if page.find('role="tabpanel"', i + 10) > 0 else None]
    up = re.search(r'class="last-update"> <p>(\w+) (\d+), (\d{4}) (\d+):(\d+)', part)
    months = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
    updated = local_iso(up.group(3), months.index(up.group(1).lower()) + 1, up.group(2), up.group(4), up.group(5), src["tz"]) \
        if up and up.group(1).lower() in months else None
    block = part[part.find("Lift status"):part.find("Piste status")]
    lifts = []
    for st, typ, name in re.findall(r'icon-(open|closed)\.svg"[^>]*> <img [^>]*alt="([^"]*)"[^>]*> ([^<]*)</dt>', block):
        n = clean(re.sub(r"^\d+\s+|\s+\d+$", "", clean(html.unescape(name))))
        k = xkind(typ)
        lifts.append({"name": n, "sector": None, "status": "OPEN" if st == "open" else "CLOSED", "kind": k if k != "Lift" else xkind(n)})
    return lifts, NONE, updated, None


def p_isopen(src):
    """brentonicoski.com facilities/index and skislopes/index (Tecnoprogress CMS): lifts as a.facility-item (h1.facility-title,
    h2.facility-type, span.isopen open|closed); slopes as a.slope-item (h1.slope-title, fa-circle <colour>, isopen,
    h2.slope-station as sector)."""
    page = re.sub(r"\s+", " ", fetch(src["url"]))
    lifts = []
    for body in page.split('class="facility-item"')[1:]:
        name, typ = re.search(r'class="facility-title">([^<]*)<', body), re.search(r'class="facility-type">([^<]*)<', body)
        st = re.search(r'class="isopen (\w+)"', body)
        if name and st:
            n, t = clean(html.unescape(name.group(1))), clean(typ.group(1)) if typ else ""
            k = xkind(n) if xkind(n) != "Lift" else xkind(t.replace("Segg.", "Seggiovia"))
            lifts.append({"name": n, "sector": None, "status": {"open": "OPEN", "closed": "CLOSED"}.get(st.group(1), "UNKNOWN"), "kind": k})
    runs = NONE
    if src.get("runs_url"):
        runs = []
        for body in re.sub(r"\s+", " ", fetch(src["runs_url"])).split('class="slope-item"')[1:]:
            name, st = re.search(r'class="slope-title">([^<]*)<', body), re.search(r'class="isopen (\w+)"', body)
            colour, station = re.search(r"fa-circle[^\"]* (\w+)\"", body), re.search(r'class="slope-station">([^<]*)<', body)
            if name and st:
                runs.append({"name": clean(html.unescape(name.group(1))), "sector": clean(station.group(1)) if station else None,
                             "status": {"open": "OPEN", "closed": "CLOSED"}.get(st.group(1), "UNKNOWN"),
                             "level": IT_LEVEL.get(colour.group(1)) if colour else None})
    return lifts, runs, None, None


VG_LIFTS = "https://www.valgardena.it/en/winter-holidays-dolomites/slopes-ski-lifts/open-lifts/"
VG_RUNS = "https://www.valgardena.it/en/winter-holidays-dolomites/slopes-ski-lifts/open-slopes/"

PROVIDERS.update({"isopen": p_isopen, "bormio_eu": p_bormio_eu, "mapblock": p_mapblock, "jetlisting": p_jetlisting, "drupalviews": p_drupalviews, "ktg": p_ktg, "facilities": p_facilities, "tabber": p_tabber, "tdclass": p_tdclass, "riserva": p_riserva, "hdrtable": p_hdrtable, "liveoverview": p_liveoverview, "pgtable": p_pgtable, "divtable": p_divtable, "monterosa": p_monterosa, "nuxtlts": p_nuxtlts, "snowreport": p_snowreport, "tabella": p_tabella, "kumbe": p_kumbe, "civetta": p_civetta, "skiworld": p_skiworld, "dreizinnen": p_dreizinnen, "fassalift": p_fassalift, "carezza": p_carezza, "cqlist": p_cqlist, "zeppelin": p_zeppelin})

SOURCES.update({
    # valgardena.it lists Val Gardena and the neighbouring Sellaronda areas; each resort takes its sectors (runs only for the first two)
    "val-gardena": {"resort": "Val Gardena", "provider": "cqlist", "operator": "Val Gardena-Gröden (tourist office)", "tz": "Europe/Rome",
                    "url": VG_LIFTS, "runs_url": VG_RUNS, "sectors": ["Selva", "Ortisei", "S. Cristina"]},
    "seiser-alm": {"resort": "Seiser Alm - Mont de Sëuc - Alpe di Siusi", "provider": "cqlist", "operator": "Val Gardena-Gröden (tourist office)", "tz": "Europe/Rome",
                   "url": VG_LIFTS, "runs_url": VG_RUNS, "sectors": ["Alpe di Siusi"]},
    "arabba": {"resort": "Arabba", "provider": "cqlist", "operator": "Val Gardena-Gröden (tourist office)", "tz": "Europe/Rome",
               "url": VG_LIFTS, "sectors": ["Arabba", "Marmolada"]},
    "alta-badia": {"resort": "Alta Badia", "provider": "zeppelin", "operator": "Alta Badia (tourist office)", "tz": "Europe/Rome",
                   "url": "https://www.altabadia.org/en/open-lifts-snow-report-dolomites", "lifts": "2518", "runs": "2520"},

    "carezza": {"resort": "Carezza", "provider": "carezza", "operator": "Carezza Dolomites", "tz": "Europe/Rome",
                "url": "https://carezza.it/en/lift-systems/ski-area/lifts-slopes"},

    # Val di Fassa Lift: the Fassa lift companies' joint page (Catinaccio, Buffaure, Ciampac, Belvedere, Pordoi, Col Rodella)
    "val-di-fassa": {"resort": "Val di Fassa", "provider": "fassalift", "operator": "Val di Fassa Lift", "tz": "Europe/Rome", "url": "https://www.valdifassalift.it/it/inverno/gli-impianti-sciistici-di-risalita"},
    "belvedere-col-rodella": {"resort": "Belvedere - Col Rodella - Passo Pordoi", "provider": "fassalift", "operator": "Val di Fassa Lift", "tz": "Europe/Rome",
                              "url": "https://www.valdifassalift.it/it/inverno/gli-impianti-sciistici-di-risalita", "sectors": ["Canazei - Belvedere", "Passo Pordoi - Sass Pordoi", "Campitello - Col Rodella"]},
    "buffaure-ciampac": {"resort": "Buffaure - Ciampac", "provider": "fassalift", "operator": "Val di Fassa Lift", "tz": "Europe/Rome",
                         "url": "https://www.valdifassalift.it/it/inverno/gli-impianti-sciistici-di-risalita", "sectors": ["Pozza - Buffaure", "Alba - Ciampac"]},

    "drei-zinnen": {"resort": "3 Zinnen Dolomites (Dobbiaco - San Candido - Braies - Sesto - Alta Pusteria)", "provider": "dreizinnen",
                    "operator": "3 Zinnen Dolomites", "tz": "Europe/Rome", "url": "https://www.dreizinnen.com/en/skiing/skiing/cable-cars-lifts",
                    "runs_url": "https://www.dreizinnen.com/en/skiing/skiing/slopes"},

    "klausberg": {"resort": "Klausberg Skiarena", "provider": "skiworld", "operator": "Skiworld Ahrntal", "tz": "Europe/Rome", "area": "klaus",
                  "url": "https://www.skiworldahrntal.it/de/winter/information/allgemein/geoeffnete-pisten-lifte/"},
    "speikboden": {"resort": "Speikboden", "provider": "skiworld", "operator": "Skiworld Ahrntal", "tz": "Europe/Rome", "area": "speik",
                   "url": "https://www.skiworldahrntal.it/de/winter/information/allgemein/geoeffnete-pisten-lifte/"},

    "ski-civetta": {"resort": "Ski Civetta", "provider": "civetta", "operator": "Ski Civetta", "tz": "Europe/Rome",
                    "url": "https://skicivetta.com/it/live/impianti-e-piste"},

    # Kumbe CMS (Trentino tourist boards, same markup as ski.it): the Italian page, as p_skiit reads "aperto"/"chiuso"
    "san-martino": {"resort": "San Martino di Castrozza - Passo Rolle", "provider": "kumbe", "operator": "San Martino di Castrozza (tourist board)",
                    "tz": "Europe/Rome", "url": "https://www.sanmartino.com/it/piste-impianti-live-info/impianti-aperti",
                    "runs_url": "https://www.sanmartino.com/it/piste-impianti-live-info/piste-aperte"},

    # ski.it (Funivie Madonna di Campiglio): the madonna-di-campiglio source reads it whole; these take one area each, with slopes
    "pinzolo": {"resort": "Pinzolo", "provider": "kumbe", "operator": "Funivie Pinzolo (ski.it)", "tz": "Europe/Rome", "sectors": ["Pinzolo"],
                "url": "https://www.ski.it/it/live/impianti-aperti", "runs_url": "https://www.ski.it/it/live/piste"},
    "folgarida-marilleva": {"resort": "Folgarida-Marilleva", "provider": "kumbe", "operator": "Funivie Folgarida Marilleva (ski.it)", "tz": "Europe/Rome",
                            "sectors": ["Folgarida Marilleva"], "url": "https://www.ski.it/it/live/impianti-aperti", "runs_url": "https://www.ski.it/it/live/piste"},

    "latemar": {"resort": "Latemar Dolomites", "provider": "carezza", "operator": "Obereggen Latemar", "tz": "Europe/Rome",
                "url": "https://obereggen.com/en/ropeways/winter/open_lifts_slopes"},

    "alpe-lusia": {"resort": "Ski Area Alpe Lusia", "provider": "tabella", "operator": "Alpe Lusia", "tz": "Europe/Rome",
                   "url": "https://www.alpelusia.it/it/inverno/live-info"},

    "ratschings-jaufen": {"resort": "Ratschings-Jaufen", "provider": "snowreport", "operator": "Ratschings-Jaufen", "tz": "Europe/Rome",
                          "url": "https://www.ratschings-jaufen.it/de/bergbahnen/live/pisten-liftanlagen.html"},

    "meran-2000": {"resort": "Meran 2000", "provider": "nuxtlts", "operator": "Meran 2000", "tz": "Europe/Rome",
                   "url": "https://www.meran2000.com/en/info/live-info/"},

    # Vinschgau tourist board pages (same Peer snowreport module): Ortler area = Sulden + Trafoi
    "sulden": {"resort": "Sulden", "provider": "snowreport", "operator": "Ortler Skiarena (Vinschgau tourist board)", "tz": "Europe/Rome",
               "url": "https://www.vinschgau.net/de/ortlergebiet/aktivurlaub/ski-wintersport/schneehoehen-lifte.html"},

    "monterosa-ski": {"resort": "Monterosa Ski", "provider": "monterosa", "operator": "Monterosa S.p.A.", "tz": "Europe/Rome",
                      "url": "https://monterosaski.eu/en/bollettino-neve-e-piste/",
                      "pages": {"Champoluc-Frachey": "champoluc", "Gressoney-La-Trinite": "/en/snow-report/gressoney-lt", "Alagna Valsesia": "alagna-valsesia"}},

    "folgaria": {"resort": "Folgaria", "provider": "divtable", "operator": "Skiarea Folgaria-Fiorentini (Alpe Cimbra)", "tz": "Europe/Rome",
                 "url": "https://www.alpecimbra.it/it/ski-area-alpe-cimbra/ski-area-alpe-cimbra/impianti-ski-area-folgaria-fiorentini/120-0.html",
                 "runs_url": "https://www.alpecimbra.it/it/ski-area-alpe-cimbra/ski-area-alpe-cimbra/piste-skiarea-folgaria-fiorentini/48-0.html"},
    "lavarone": {"resort": "Ski Center Lavarone", "provider": "divtable", "operator": "Ski Center Lavarone (Alpe Cimbra)", "tz": "Europe/Rome",
                 "url": "https://www.alpecimbra.it/it/ski-area-alpe-cimbra/ski-area-alpe-cimbra/impianti-ski-center-lavarone/159-0.html",
                 "runs_url": "https://www.alpecimbra.it/it/ski-area-alpe-cimbra/ski-area-alpe-cimbra/piste-ski-center-lavarone/157-0.html"},

    "paganella": {"resort": "Paganella", "provider": "pgtable", "operator": "Paganella 2001 (paganella.net)", "tz": "Europe/Rome",
                  "url": "https://www.paganella.net/en/live/lifts-opening-times", "runs_url": "https://www.paganella.net/en/live/ski-slopes"},

    "ponte-di-legno-tonale": {"resort": "Ponte di Legno - Passo Tonale", "provider": "liveoverview", "operator": "Pontedilegno-Tonale (Adamello Ski)",
                              "tz": "Europe/Rome", "url": "https://www.pontedilegnotonale.com/it/ponte-di-legno-tonale-sci/impianti/",
                              "runs_url": "https://www.pontedilegnotonale.com/it/ponte-di-legno-tonale-sci/piste/"},

    "bardonecchia": {"resort": "Bardonecchia", "provider": "hdrtable", "operator": "Colomion (bardonecchiaski.com)", "tz": "Europe/Rome",
                     "url": "https://www.bardonecchiaski.com/en/live-info/open-lifts"},

    "riserva-bianca": {"resort": "Riserva Bianca", "provider": "riserva", "operator": "Riserva Bianca (Limone Piemonte)", "tz": "Europe/Rome",
                       "url": "https://riservabianca.it/impianti-piste"},

    "campo-felice": {"resort": "Campo Felice", "provider": "tdclass", "operator": "Campo Felice S.p.A.", "tz": "Europe/Rome",
                     "url": "https://www.campofelice.it/ita/impianti.php", "runs_url": "https://www.campofelice.it/ita/piste.php"},

    "abetone": {"resort": "Area Sciistica Abetone", "provider": "tabber", "operator": "Consorzio Abetone Multipass", "tz": "Europe/Rome",
                "url": "https://www.multipassabetone.it/stato-impianti", "runs_url": "https://www.multipassabetone.it/stato-piste"},

    "nassfeld": {"resort": "Nassfeld", "provider": "facilities", "operator": "Nassfeld Pressegger See (nassfeld.at)", "tz": "Europe/Vienna",
                 "url": "https://www.nassfeld.at/en/Winter-World/Sun-Ski-World/Skigebiet-Nassfeld/Anlagen",
                 "runs_url": "https://www.nassfeld.at/en/Winter-World/Sun-Ski-World/Skigebiet-Nassfeld/Pisten"},

    "kaunertal": {"resort": "Kaunertaler Gletscher", "provider": "ktg", "operator": "Kaunertaler Gletscherbahnen", "tz": "Europe/Vienna",
                  "url": "https://www.kaunertaler-gletscher.at/kaunertaler-gletscher/nowbox.html"},

    "aprica": {"resort": "Aprica", "provider": "drupalviews", "operator": "Aprica (apricaonline.com)", "tz": "Europe/Rome",
               "url": "https://www.apricaonline.com/it/situazione-neve-e-piste"},

    "valchiavenna": {"resort": "Skiarea Valchiavenna Madesimo/Campodolcino", "provider": "jetlisting", "operator": "Skiarea Valchiavenna",
                     "tz": "Europe/Rome", "url": "https://www.skiareavalchiavenna.it/impianti-skiarea-valchiavenna/",
                     "runs_url": "https://www.skiareavalchiavenna.it/piste-ski/"},

    "piani-di-bobbio": {"resort": "Piani di Bobbio - Valtorta Skiarea", "provider": "mapblock", "operator": "ITB Piani di Bobbio", "tz": "Europe/Rome",
                        "url": "https://pianidibobbio.com/it/ski-area/mappa/bobbio-valtorta"},

    "santa-caterina": {"resort": "Santa Caterina", "provider": "bormio_eu", "operator": "Santa Caterina Impianti (via bormio.eu)", "tz": "Europe/Rome",
                       "url": "https://www.bormio.eu/en/live-info/impianti-e-piste", "area": "Santa Caterina Valfurva Ski Area"},

    "brentonico": {"resort": "Brentonico", "provider": "isopen", "operator": "Brentonico Ski", "tz": "Europe/Rome",
                   "url": "https://www.brentonicoski.com/it/facilities/index", "runs_url": "https://www.brentonicoski.com/it/skislopes/index"},
})
