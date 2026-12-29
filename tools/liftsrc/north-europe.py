# Northern Europe: Scandinavia, Finland, Britain, Baltics, Russia, Czechia, Slovakia, Poland.
# Runs inside tools/lift_status.py (see README.md here): fetch, clean, kind_of, local_iso, NONE are in scope.

# ---------- SkiStar (Sälen, Åre, Vemdalen, Trysil, Hemsedal) ----------
# The resort's "weather and slopes" page loads one server-rendered "SimpleView" fragment per ski area
# (Hemsedal renders its single area inline). Lifts are grouped by type, slopes by colour; the
# "Deviations" groups repeat items and are skipped.
SKISTAR = "https://www.skistar.com/en/ski-destinations/"
SKISTAR_KIND = {"chairlift": "Chairlift", "t-bar": "Drag lift", "button": "Drag lift", "conveyor": "Magic carpet",
                "gondola": "Gondola", "cable": "Cable car", "rope": "Rope tow", "funicular": "Train", "train": "Train"}
SKISTAR_LEVEL = {"Very easy": "green", "Easy": "blue", "Intermediate": "red", "Difficult": "black"}


def _skistar_area(page, sector):
    lifts, runs = [], []
    groups = re.split(r'<span class="c-lpv-list__group-toggle-text">', page)[1:]
    for g in groups:
        title = re.sub(r"\s*\(.*", "", clean(g.split("</span>", 1)[0]))
        if title.startswith("Deviations"):
            continue
        for li in re.findall(r'<li class="c-lpv-list__item[^"]*">(.*?)</li>', g, re.S):
            m = re.search(r'c-lpv-list__item-name"[^>]*>(.*?)</div>', li, re.S)
            st = re.search(r'c-lpv-list__item-status--is-(open|closed)"', li)
            if not m or not st:
                continue
            name = clean(m.group(1))
            text = clean(re.search(r'c-lpv-list__item-status--is-(?:open|closed)"[^>]*>(.*?)</div>', li, re.S).group(1))
            status = "OPEN" if st.group(1) == "open" else "CLOSED"
            if status == "CLOSED" and re.search(r"(?i)wind|icing|technical|temporar|paused|later", text):
                status = "HOLD"
            if "c-lpv-list__lift-icon" in li:
                code = re.search(r'lift-icon-text">\s*([^<]*?)\s*<', li)
                kind = next((v for k, v in SKISTAR_KIND.items() if k in title.lower()), kind_of(name))
                if "Express" in name and kind == "Chairlift":
                    kind = "Detachable chairlift"
                lift = {"name": f"{code.group(1)} {name}" if code and code.group(1) else name, "sector": sector, "kind": kind, "status": status}
                q = re.search(r'queue-status[^"]*">\s*(\d+)\s*min', li)
                if q:
                    lift["wait"] = int(q.group(1))
                lifts.append(lift)
            elif "c-lpv-list__slope-icon" in li:
                colour = re.search(r"c-lpv__slope-icon--([a-z]+)", li)
                level = SKISTAR_LEVEL.get(title) or {"green": "green", "blue": "blue", "red": "red", "black": "black"}.get(colour.group(1) if colour else "")
                runs.append({"name": name, "sector": sector, "level": level, "status": status})
    return lifts, runs


def p_skistar(src):
    lifts, runs = [], []
    for i, (path, sector) in enumerate(src["areas"].items()):
        if i:
            time.sleep(2)
        a, b = _skistar_area(fetch(SKISTAR + path), sector)
        lifts += a
        runs += b
    return lifts, runs, None, None


def skistar(name, dest, areas, tz="Europe/Stockholm", page="weather-and-slopes"):
    winter = f"{dest}/winter-in-{dest}/{page}/"
    return {"resort": name, "provider": "skistar", "operator": "SkiStar", "url": SKISTAR + winter, "tz": tz,
            "areas": {(winter + a + "/SimpleView/" if a else winter): s for a, s in areas.items()}}


SALEN = {"lindvallen": "Lindvallen", "hogfjallet": "Högfjället", "tandadalen": "Tandådalen", "hundfjallet": "Hundfjället"}
SOURCES.update({
    "skistar-salen": skistar("Sälen", "salen", SALEN, page="weather-slopes"),
    "skistar-lindvallen": skistar("Lindvallen", "salen", {"lindvallen": "Lindvallen"}, page="weather-slopes"),
    "skistar-hogfjallet": skistar("Högfjället", "salen", {"hogfjallet": "Högfjället"}, page="weather-slopes"),
    "skistar-tandadalen": skistar("Tandådalen", "salen", {"tandadalen": "Tandådalen"}, page="weather-slopes"),
    "skistar-hundfjallet": skistar("Hundfjället", "salen", {"hundfjallet": "Hundfjället"}, page="weather-slopes"),
    "skistar-are": skistar("Åre", "are", {"are-by": "Åre By", "are-hogzon": "Högzon", "are-bjornen": "Björnen", "duved": "Duved"}),
    "skistar-vemdalen": skistar("Vemdalen", "vemdalen", {"vemdalsskalet": "Vemdalsskalet", "bjornrike": "Björnrike", "klovsjo": "Klövsjö/Storhogna"}),
    "skistar-vemdalsskalet": skistar("Vemdalsskalet", "vemdalen", {"vemdalsskalet": "Vemdalsskalet"}),
    "skistar-bjornrike": skistar("Björnrike", "vemdalen", {"bjornrike": "Björnrike"}),
    "skistar-klovsjo": skistar("Klövsjö / Storhogna", "vemdalen", {"klovsjo": "Klövsjö/Storhogna"}),
    "skistar-trysil": skistar("Trysil", "trysil", {"turistsentret": "Turistsenteret", "skihytta": "Skihytta",
                                                   "hoyfjellssentretfagerasen": "Høyfjellssenteret/Fageråsen", "hogegga": "Høgegga"}, tz="Europe/Oslo"),
    "skistar-hemsedal": skistar("Hemsedal skisenter", "hemsedal", {"": "Hemsedal"}, tz="Europe/Oslo"),
})
PROVIDERS["skistar"] = p_skistar


# ---------- Branäsgruppen (Branäs, Kungsberget): WordPress "backar och väder" page, server-rendered tables ----------
SE_KIND = {"ankarlift": "Drag lift", "knapplift": "Drag lift", "släplift": "Drag lift", "bygellift": "Drag lift", "barnlift": "Rope tow",
           "repstegslift": "Rope tow", "rullband": "Magic carpet", "åkband": "Magic carpet", "band": "Magic carpet", "stolslift": "Chairlift", "stol": "Chairlift", "kabin": "Gondola", "linbana": "Gondola", "gondol": "Gondola",
           "kabinbana": "Gondola", "sexstol": "Detachable chairlift", "sittlift": "Chairlift", "fyrstol": "Chairlift", "expresslift": "Detachable chairlift"}


def se_kind(text):
    t = (text or "").lower()
    return next((v for k, v in SE_KIND.items() if k in t), kind_of(t))


def se_status(text):
    t = (text or "").strip().lower()
    if t.startswith("öppe") or t.startswith("öppna") or t.startswith("open"):
        return "OPEN"
    if t.startswith("prognos") or "öppnar" in t:
        return "IN_PREVISION"
    if "fel" in t or "vind" in t or "tillfälligt" in t or "paus" in t:
        return "HOLD"
    return "CLOSED"


def p_branas(src):
    page = re.sub(r"<!--.*?-->", "", fetch(src["url"]), flags=re.S)
    lifts, runs = [], []
    for part in re.split(r'<table class="slopes-table slopes-table--', page)[1:]:
        kind_tab, body = part.split('"', 1)[0], part.split("</table>", 1)[0]
        for row in re.findall(r"<tr data-[^>]*>(.*?)</tr>", body, re.S):
            name = re.search(r'bold-text">([^<]+)', row)
            st = re.search(r'slopes-status-text">([^<]*)', row)
            if not name or not st:
                continue
            status = se_status(clean(st.group(1)))
            if kind_tab == "lifts":
                desc = re.search(r'slopes-table--description">(.*?)</td>', row, re.S)
                lifts.append({"name": clean(name.group(1)), "sector": None, "kind": se_kind(clean(desc.group(1)) if desc else name.group(1)),
                              "status": status})
            elif kind_tab.startswith("slopes"):
                lv = re.search(r"slopes__legend__icon--(green|blue|red|black|other)", row)
                runs.append({"name": clean(name.group(1)), "sector": None,
                             "level": {"other": None}.get(lv.group(1), lv.group(1)) if lv else None, "status": status})
    return lifts, runs, None, None


SOURCES.update({
    "branas": {"resort": "Branäs", "provider": "branas", "operator": "Branäs", "url": "https://www.branas.se/skidakning-i-branas/backar-och-vader/", "tz": "Europe/Stockholm"},
    "kungsberget": {"resort": "Kungsberget", "provider": "branas", "operator": "Kungsberget", "url": "https://www.kungsberget.se/skidakning-i-kungsberget/backar-och-vader/", "tz": "Europe/Stockholm"},
})
PROVIDERS["branas"] = p_branas


# ---------- Stöten (WordPress, one table row per lift/slope, class "is-open") ----------
def p_stoten(src):
    page = fetch(src["url"], headers={"Accept-Language": "sv"})
    lifts, runs = [], []
    levels = {"very-easy": "green", "easy": "blue", "medium": "red", "difficult": "black"}
    icons = {"button": "Drag lift", "tbar": "Drag lift", "t-bar": "Drag lift", "chair": "Chairlift", "stol": "Chairlift", "band": "Magic carpet",
             "carpet": "Magic carpet", "gondol": "Gondola", "rope": "Rope tow"}
    for m in re.finditer(r'<section title="([^"]*)" id="post-\d+" class="([^"]*)">(.*?)</section>', page, re.S):
        name, cls, body = clean(m.group(1)), m.group(2), m.group(3)
        status = "OPEN" if "is-open" in cls.split() else "CLOSED"
        if "aktyp-lift" in cls:
            code = re.search(r'id_cell"><strong[^>]*>([^<]*)<', body)
            icon = re.search(r'<i class="icon-([a-z-]+)', body)
            kind = next((v for k, v in icons.items() if icon and k in icon.group(1)), kind_of(name))
            lifts.append({"name": f"{code.group(1)} {name}".strip() if code else name, "sector": None, "kind": kind, "status": status})
        elif "aktyp-skidbacke" in cls:
            lv = re.search(r"difficulty-([a-z-]+)\.svg", body)
            if lv:
                runs.append({"name": name, "sector": None, "level": levels.get(lv.group(1)), "status": status})
    return lifts, runs, None, None


# Not enabled: the site serves a "Please wait while your request is being verified" bot check on about one read
# in three (Dec 2026). The provider works when the page comes through; enable it if that check goes away.
# SOURCES["stoten"] = {"resort": "Stöten i Sälen", "provider": "stoten", "operator": "Stöten", "url": "https://www.stoten.se/backar-vader/", "tz": "Europe/Stockholm"}
PROVIDERS["stoten"] = p_stoten


# ---------- Kläppen (Umbraco "Kläppen idag": facility rows with a check/cross icon) ----------
def p_klappen(src):
    page = fetch(src["url"])
    out = {}
    for sec in ("lift-section", "piste-section"):
        i = page.find(f'id="{sec}"')
        j = re.compile(r'id="[a-z-]+-section"').search(page, i + 20)
        body = page[i:j.start() if j else None]
        items = []
        for row in re.split(r'<div class="facility-row', body)[1:]:
            st = re.search(r'facility-status" src="[^"]*(check|cross)', row)
            mark = re.search(r'piste-marking ([a-z]+)"><span class="marking-text">([^<]*)<', row)
            name = re.search(r'facility-text">\s*<p[^>]*>(.*?)</p>', row, re.S)
            if not st or not name:
                continue
            status = "OPEN" if st.group(1) == "check" else "CLOSED"
            if sec == "lift-section":
                code = mark.group(2).strip() if mark else ""
                items.append({"name": f"{code} {clean(name.group(1))}".strip(), "sector": None, "kind": kind_of(name.group(1)), "status": status})
            else:
                items.append({"name": clean(name.group(1)), "sector": None, "level": mark.group(1) if mark and mark.group(1) in ("green", "blue", "red", "black") else None,
                              "status": status})
        out[sec] = items
    return out["lift-section"], out["piste-section"], None, None


SOURCES["klappen"] = {"resort": "Kläppen", "provider": "klappen", "operator": "Kläppen", "url": "https://www.klappen.se/klappen-idag/", "tz": "Europe/Stockholm"}
PROVIDERS["klappen"] = p_klappen


# ---------- Idre Fjäll (Episerver page: one table row per lift/slope, cell class slope-open/slope-closed) ----------
def p_idre(src):
    page = re.sub(r"<svg.*?</svg>", "", fetch(src["url"]), flags=re.S)
    levels = {"veryeasy": "green", "easy": "blue", "medium": "red", "difficult": "black"}
    lifts, runs = [], []
    for m in re.finditer(r'<tr id="[^"]*" class="(skiLift-info|slope-info)">(.*?)</tr>', page, re.S):
        row = m.group(2)
        st = re.search(r'<td class="slope-(open|closed)"', row)
        if not st:
            continue
        status = "OPEN" if st.group(1) == "open" else "CLOSED"
        if m.group(1) == "skiLift-info":
            alt = re.search(r'<img[^>]+alt="([^"]*)"', row)
            name = re.search(r"/>\s*(.*?)<br", row, re.S)
            if name:
                lifts.append({"name": clean(name.group(1)), "sector": None, "kind": se_kind(alt.group(1) if alt else name.group(1)), "status": status})
        else:
            cell = re.search(r'<td class="([a-z]+)[^"]*">(.*?)</td>', row, re.S)
            if cell:
                runs.append({"name": clean(cell.group(2)), "sector": None, "level": levels.get(cell.group(1)), "status": status})
    return lifts, runs, None, None


SOURCES["idre-fjall"] = {"resort": "Idre Fjäll", "provider": "idre", "operator": "Idre Fjäll", "url": "https://www.idrefjall.se/om-oss/information/vader/", "tz": "Europe/Stockholm"}
PROVIDERS["idre"] = p_idre


# ---------- Tänndalen / Orsa Grönklitt (Umbraco "idag" page: lift icon + name + check/times icon, "Liftar uppdaterad: <time>") ----------
def p_idag(src):
    page = fetch(src["url"])
    lifts = []
    for m in re.finditer(r'<img src=["\']?[^ >"\']*/liftsymbols/[^ >"\']*["\']? class="ico_lift" alt="([^"]*)"[^>]*>\s*(.*?)</span>\s*<i class=.fal fa-([a-z-]+)', page, re.S):
        name = clean(m.group(2)).rstrip(":").strip()
        status = {"check": "OPEN", "times": "CLOSED"}.get(m.group(3), "HOLD")
        lifts.append({"name": name, "sector": None, "kind": se_kind(m.group(1) + " " + name), "status": status})
    runs = []
    colours = {"008000": "green", "0000ff": "blue", "ff0000": "red", "000000": "black"}
    for m in re.finditer(r'slopestatus\s+_([0-9a-fA-F]{6}).*?<span class="mx-2">(.*?)</span>.*?fa-(check|times)', page, re.S):
        runs.append({"name": clean(m.group(2)), "sector": None, "level": colours.get(m.group(1).lower()),
                     "status": "OPEN" if m.group(3) == "check" else "CLOSED"})
    stamps = [local_iso(*u, src["tz"]) for u in re.findall(r"(?:Liftar|Pistar) uppdaterad:\s*(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2})", page)]
    return lifts, runs or NONE, max(stamps) if stamps else None, None


SOURCES["orsa-gronklitt"] = {"resort": "Orsa Grönklitt", "provider": "idag", "operator": "Orsa Grönklitt", "url": "https://www.orsagronklitt.se/skidaakning/utfoersaakning/lift-piststatus/", "tz": "Europe/Stockholm"}
SOURCES["tanndalen"] = {"resort": "Tänndalen", "provider": "idag", "operator": "Tänndalen", "url": "https://www.tanndalen.com/paa-plats/tdidag/", "tz": "Europe/Stockholm"}
PROVIDERS["idag"] = p_idag


# ---------- Idre Himmelfjäll (UIkit accordion: lift-tag / slope <colour>-slope + status-tag open|closed) ----------
def p_himmelfjall(src):
    page = fetch(src["url"])
    lifts, runs = [], []
    li = page.find('uk-accordion-content lifts')
    sl = page.find('uk-accordion-content slopes')
    row = re.compile(r'<p class="uk-flex[^"]*">\s*<span class="uk-flex[^"]*">\s*<span class="(lift-tag|slope [a-z]+-slope)">([^<]*)</span>\s*(.*?)</span>\s*<span class="status-tag ([a-z]+)"', re.S)
    for m in row.finditer(page, li):
        status = "OPEN" if m.group(4) == "open" else "CLOSED"
        name = clean(m.group(3))
        if m.group(1) == "lift-tag" and m.start() < sl:
            lifts.append({"name": f"{m.group(2)} {name}", "sector": None, "kind": se_kind(name), "status": status})
        elif m.group(1).startswith("slope"):
            runs.append({"name": name, "sector": None, "level": m.group(1).split()[1].replace("-slope", ""), "status": status})
    u = re.search(r"Uppdaterad:(?:\s|<[^>]+>)*(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2})", page)
    return lifts, runs, local_iso(*u.groups(), src["tz"]) if u else None, None


SOURCES["idre-himmelfjall"] = {"resort": "Idre Himmelfjäll", "provider": "himmelfjall", "operator": "Idre Himmelfjäll", "url": "https://www.idrehimmelfjall.se/liftar-backar-pistkarta", "tz": "Europe/Stockholm"}
PROVIDERS["himmelfjall"] = p_himmelfjall


# ---------- Romme Alpin ("Romme just nu": <li class="open|closed"> rows in #pistelist and #liftlist) ----------
def p_romme(src):
    page = fetch(src["url"])
    levels = {"VeryEasy": "green", "Easy": "blue", "Medium": "red", "Hard": "black"}
    icons = {"ChairLift": "Detachable chairlift", "AnchorLift": "Drag lift", "ButtonLift": "Drag lift", "CarpetLift": "Magic carpet",
             "Gondola": "Gondola", "RopeLift": "Rope tow"}
    i, j = page.find('id="pistelist"'), page.find('id="liftlist"')
    lifts, runs = [], []
    for m in re.finditer(r'<li class="([a-z]+) pt-3[^"]*">(.*?)</li>', page[i:j], re.S):
        lv = re.search(r"difficulty (\w+)", m.group(2))
        name = re.search(r'class="col-8 name">(.*?)</div>', m.group(2), re.S)
        if name:
            runs.append({"name": clean(name.group(1)), "sector": None, "level": levels.get(lv.group(1)) if lv else None,
                         "status": "OPEN" if m.group(1) == "open" else "CLOSED"})
    for m in re.finditer(r'<li class="([a-z]+) pt-3[^"]*">(.*?)</li>', page[j:j + 20000], re.S):
        icon = re.search(r"/Lifts/([A-Za-z]+)", m.group(2))
        code = re.search(r'class="col-1 text-center">([^<]*)<', m.group(2))
        name = re.search(r'class="col-8 name">(.*?)</div>', m.group(2), re.S)
        if name:
            kind = next((v for k, v in icons.items() if icon and icon.group(1).startswith(k)), se_kind(name.group(1)))
            lifts.append({"name": f"{code.group(1).strip()} {clean(name.group(1))}".strip() if code else clean(name.group(1)), "sector": None,
                          "kind": kind, "status": "OPEN" if m.group(1) == "open" else "CLOSED"})
    return lifts, runs, None, None


SOURCES["romme-alpin"] = {"resort": "Romme Alpin", "provider": "romme", "operator": "Romme Alpin", "url": "https://www.rommealpin.se/sv/romme-idag", "tz": "Europe/Stockholm"}
PROVIDERS["romme"] = p_romme


# ---------- Bydalsfjällen (WordPress: lifts-item rows with check/x-mark icon; slopes add a piste_<colour> icon) ----------
def p_bydalsfjallen(src):
    page = fetch(src["url"])
    page = page[:page.find("Information <b>L&auml;ngdskidor") if "Information <b>L&auml;ngdskidor" in page else page.find("Information <b>Längdskidor")]
    g = page.find("Information <b>Gräftåvallen")
    lifts, runs, zone = [], [], None
    for m in re.finditer(r"<h4>([^<]+)</h4>|<div class=\"lifts-item\">(.*?)</div><div class=\"notering-container\">(.*?)</div>", page, re.S):
        if m.group(1):
            zone = nice_case(clean(m.group(1)))
            continue
        row, note = m.group(2), clean(m.group(3))
        st = re.search(r"icons/(check|x-mark)\.svg", row)
        name = re.search(r"<p>(.*?)</p>", row, re.S)
        if not st or not name:
            continue
        sector = "Gräftåvallen" if g > 0 and m.start() > g else zone
        status = "OPEN" if st.group(1) == "check" else "CLOSED"
        lv = re.search(r"icons/piste_([a-z]+)\.svg", row)
        if lv or sector == "Övrigt":
            runs.append({"name": clean(name.group(1)), "sector": sector, "level": lv.group(1) if lv else None, "status": status})
        else:
            lifts.append({"name": clean(name.group(1)), "sector": sector, "kind": se_kind(name.group(1)), "status": status})
    return lifts, runs, None, None


SOURCES["bydalsfjallen"] = {"resort": "Bydalsfjällen", "provider": "bydalsfjallen", "operator": "Bydalsfjällen", "url": "https://www.bydalsfjallen.se/liftar-pister-vader/", "tz": "Europe/Stockholm"}
PROVIDERS["bydalsfjallen"] = p_bydalsfjallen


# ---------- Ramundberget (Next.js + Sanity: the page's flight data carries a "liftReportSection" with lifts and pistes) ----------
def p_ramundberget(src):
    page = fetch(src["url"])
    txt = "".join(json.loads(c) for c in re.findall(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)', page))
    i = txt.index('"_type":"liftReportSection"')
    sec, _ = json.JSONDecoder().raw_decode(txt[txt.rfind("{", 0, i):])
    levels = {"veryEasy": "green", "easy": "blue", "medium": "red", "hard": "black", "difficult": "black", "expert": "black"}
    lifts = [{"name": clean(l["name"]), "sector": None, "kind": se_kind(l["name"]), "status": "OPEN" if l.get("open") else "CLOSED"}
             for l in sec.get("lifts") or []]
    runs = [{"name": clean(p["name"]), "sector": None, "level": levels.get(p.get("difficulty")), "status": "OPEN" if p.get("open") else "CLOSED"}
            for p in sec.get("pistes") or []]
    return lifts, runs, None, None


# ---------- Lofsdalen (hand-edited CMS tables: lifts under "ÖPPETTIDER LIFTAR", slopes under "Öppna / Stängda nedfarter";
# an empty status cell means closed) ----------
def p_lofsdalen(src):
    page = fetch(src["url"])
    a, b = page.find("PPETTIDER LIFTAR"), page.find("ppna / St")
    end = page.find("Pistkarta", b)

    def rows(chunk):
        for r in re.findall(r"<tr>(.*?)</tr>", chunk, re.S):
            cells = [clean(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)]
            if cells and cells[0] and cells[0] not in ("Nedfart",):
                yield cells[0], cells[-1]

    lifts = [{"name": n, "sector": None, "kind": se_kind(n), "status": "OPEN" if s.lower().startswith("öppe") else "CLOSED"}
             for n, s in rows(page[a:b])]
    runs = [{"name": n, "sector": None, "level": None, "status": "OPEN" if s.lower().startswith("öppe") else "CLOSED"}
            for n, s in rows(page[b:end])]
    return lifts, runs, None, None


SOURCES["ramundberget"] = {"resort": "Ramundberget", "provider": "ramundberget", "operator": "Ramundberget", "url": "https://www.ramundberget.se/sv/information/liftstatus-vinter", "tz": "Europe/Stockholm"}
SOURCES["lofsdalen"] = {"resort": "Lofsdalen", "provider": "lofsdalen", "operator": "Lofsdalen", "url": "https://www.lofsdalen.com/sv/webbkamera-pist", "tz": "Europe/Stockholm"}
PROVIDERS.update({"ramundberget": p_ramundberget, "lofsdalen": p_lofsdalen})


# ---------- Panoraama (Finnish resort maps on panoraama.com; the resort's lift page embeds them) ----------
# The map loads a small "huolto" script that holds the day's data as JS variables:
#   "hs" layout (Luosto, Pyhä, Himos): var hs_<n>_hi_nimi='..', hs_<n>_hi_avoinna='Open'|'Avoinna'|..., runs under _ri_ (extra3 = colour)
#   "le" layout (Levi): var le_<n>_hissin_nimi / le_<n>_hissi_avoinna (On|Closed|Wind), runs le_<n>_nimi / le_<n>_avoinna
PANO_STATUS = {"open": "OPEN", "on": "OPEN", "avoinna": "OPEN", "auki": "OPEN", "closed": "CLOSED", "suljettu": "CLOSED", "kiinni": "CLOSED",
               "standby": "HOLD", "wind": "HOLD", "tuuli": "HOLD", "huolto": "HOLD", "connection": "OPEN", "tilapäisesti suljettu": "HOLD"}
PANO_KIND = {"ankkuri": "Drag lift", "lautanen": "Drag lift", "naruhissi": "Rope tow", "taikamatto": "Magic carpet", "matto": "Magic carpet",
             "go": "Gondola", "gondoli": "Gondola", "6h": "Detachable chairlift", "4h": "Chairlift", "2h": "Chairlift", "tuoli": "Chairlift"}
PANO_LEVEL = {"vih": "green", "sin": "blue", "pun": "red", "mus": "black"}


def _panoraama_one(src, url, p, sector):
    js = fetch(url)
    v = dict(re.findall(r"var ([a-z]+_\d+_[a-z0-9_]+)='([^']*)'", js))
    lifts, runs = [], []

    def st(x):
        x = (x or "").strip().lower()
        return "HOLD" if x in ("seis", "tauko") else PANO_STATUS.get(x, "CLOSED")

    def first(name):
        return clean(name.split(" / ")[0]) if src.get("finnish_names") else clean(name)

    nums = sorted({int(k.split("_")[1]) for k in v if k.startswith(p + "_")})
    if src.get("layout") == "le":
        for n in nums:
            if v.get(f"{p}_{n}_hissin_nimi"):
                lifts.append({"name": first(v[f"{p}_{n}_hissin_nimi"]), "sector": v.get(f"{p}_{n}_hissi_extra3") or sector,
                              "kind": kind_of(v[f"{p}_{n}_hissin_nimi"]), "status": st(v.get(f"{p}_{n}_hissi_avoinna"))})
            if v.get(f"{p}_{n}_nimi") and f"{p}_{n}_avoinna" in v:
                runs.append({"name": clean(v[f"{p}_{n}_nimi"]), "sector": v.get(f"{p}_{n}_extra3") or sector, "level": None,
                             "status": st(v[f"{p}_{n}_avoinna"])})
    else:
        for n in nums:
            for typ in ("hi", "ri"):
                name = v.get(f"{p}_{n}_{typ}_nimi", "").strip()
                if not name:
                    continue
                code = v.get(f"{p}_{n}_{typ}", "").strip()
                status = st(v.get(f"{p}_{n}_{typ}_avoinna"))
                sec = v.get(f"{p}_{n}_{typ}_extra4", "").strip() or sector
                if typ == "hi":
                    sym = v.get(f"{p}_{n}_hi_extra5", "").lower()
                    lifts.append({"name": f"{code} {first(name)}".strip(), "sector": sec, "kind": PANO_KIND.get(sym) or kind_of(name), "status": status})
                else:
                    runs.append({"name": f"{code} {first(name)}".strip(), "sector": sec, "level": PANO_LEVEL.get(v.get(f"{p}_{n}_ri_extra3", "").lower()),
                                 "status": status})
    u = re.search(r"paivitysaika\s*=\s*'(\d{1,2})\.(\d{1,2})\.(\d{2,4}) (\d{1,2}):(\d{2})'", js)
    updated = None
    if u:
        d, mo, y, h, mi = u.groups()
        updated = local_iso(int(y) + (2000 if len(y) == 2 else 0), mo, d, h, mi, src["tz"])
    return lifts, runs, updated


def p_panoraama(src):
    """src["data"]: the data script URL, or a list of (url, prefix, sector) when the map loads several."""
    parts = src["data"] if isinstance(src["data"], list) else [(src["data"], src.get("prefix", "hs"), None)]
    lifts, runs, stamps = [], [], []
    for i, (url, p, sector) in enumerate(parts):
        if i:
            time.sleep(2)
        a, b, u = _panoraama_one(src, url, p, sector)
        lifts += a
        runs += b
        if u:
            stamps.append(u)
    return lifts, runs or NONE, max(stamps) if stamps else None, None


PANO = "https://www.panoraama.com/"
SOURCES.update({
    "levi": {"resort": "Levin hiihtokeskus", "provider": "panoraama", "operator": "Levi Ski Resort (Panoraama)", "url": "https://www.levi.fi/laskettelu-ja-hiihto/rinteet-ja-hissit/rinnekartta/",
             "data": PANO + "levi/skimaps/levi_script.php", "host": "www.panoraama.com", "layout": "le", "prefix": "le", "finnish_names": True, "tz": "Europe/Helsinki"},
    "luosto": {"resort": "Pyhätunturi - Luosto", "provider": "panoraama", "operator": "Luosto (Panoraama)", "url": "https://www.luosto.fi/fi/lapland-ski-resort-luosto-rinteet-ja-hissit",
               "data": PANO + "luosto/huolto/hs_scripti.php?vmu=40", "host": "www.panoraama.com", "finnish_names": True, "tz": "Europe/Helsinki"},
    "ruka": {"resort": "Rukatunturi", "provider": "panoraama", "operator": "Ruka (Panoraama)", "url": "https://www.ruka.fi/fi/hiihtokeskus/rinteet",
             "data": PANO + "ruka/huolto/hs_scripti.php?vmu=31", "host": "www.panoraama.com", "finnish_names": True, "tz": "Europe/Helsinki"},
    "pyha": {"resort": "Pyhätunturi - Luosto", "provider": "panoraama", "operator": "Pyhä (Panoraama)", "url": "https://www.pyha.fi/fi/hiihtokeskus/rinteet",
             "data": PANO + "pyha/huolto/hs_scripti.php?vmu=37", "host": "www.panoraama.com", "finnish_names": True, "tz": "Europe/Helsinki"},
    "yllas": {"resort": "Ylläs Ski Resort", "provider": "panoraama", "operator": "Ylläs (Panoraama)", "url": "https://ski.yllas.fi/rinteet-ja-hissit/rinnekartta/",
              "data": [(PANO + "yllas/huolto/yllasski_scripti.php?vmu=21", "ys", None), (PANO + "yllas/huolto/isoyllas_scripti.php?vmu=21", "iy", None)],
              "host": "www.panoraama.com", "finnish_names": True, "tz": "Europe/Helsinki"},
    "tahko": {"resort": "Tahko", "provider": "panoraama", "operator": "Tahko (Panoraama)", "url": "https://www.tahko.com/en/things-to-do/activities/skiing-and-snowboarding/",
              "data": "https://panoraama.com/tahko/rinnekartta/hs_scripti.php?vmu=10", "host": "panoraama.com", "finnish_names": True, "tz": "Europe/Helsinki"},
    "himos": {"resort": "Hiihtokeskus Himosvuori", "provider": "panoraama", "operator": "Himos (Panoraama)", "url": "https://himos.fi/laskettelu/rinnekartta-ja-rinneinfo/",
              "data": "https://panoraama.com/himos/rinnekartta/hs_scripti.php?vmu=18", "finnish_names": True, "tz": "Europe/Helsinki"},
})
PROVIDERS["panoraama"] = p_panoraama


# ---------- Fnugg widget (Norwegian resort Drupal sites: Alpinco group, Hovden...) ----------
# The resort's own snow-report page renders lift and run lists server-side:
#   <div id="slopes"> ... <span class="slope-text">Very easy (n/m)</span><span class="slope-icon icon-green"> ... <li class="list-group-item">1. Name <span>Åpen</span></li>
#   <div id="lifts"> ... <li class="list-group-item">A. Knerten <span>Åpen</span></li>
#   "Sist oppdatert <span>December 28 08:31</span>"
NO_STATUS = {"åpen": "OPEN", "åpne": "OPEN", "åpent": "OPEN", "open": "OPEN", "stengt": "CLOSED", "closed": "CLOSED", "stengt vind": "HOLD", "vind": "HOLD", "prognose": "IN_PREVISION"}
MONTHS_EN = {m: i + 1 for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"])}


NO_KIND = [("gondol", "Gondola"), ("express", "Chairlift"), ("stolheis", "Chairlift"), ("stol", "Chairlift"), ("teppe", "Magic carpet"),
           ("rullebånd", "Magic carpet"), ("bånd", "Magic carpet"), ("knapp", "Drag lift"), ("t-krok", "Drag lift"), ("trekk", "Drag lift")]


def no_kind(name):
    k = kind_of(name)
    if k not in ("Lift", None):
        return k
    n = name.lower()
    return next((v for w, v in NO_KIND if w in n), k)


def _fnugg_items(block):
    out = []
    for name, st in re.findall(r'<li class="list-group-item">\s*(.*?)\s*<span>\s*(.*?)\s*</span>', block, re.S):
        out.append((clean(html.unescape(re.sub(r"<[^>]+>", "", name))), clean(re.sub(r"<[^>]+>", "", st)).lower()))
    return out


def p_fnugg(src):
    page = fetch(src["url"])
    i_s, i_l = page.find('id="slopes"'), page.find('id="lifts"')
    if i_l < 0 and 'w--lift-list' in page:
        # second layout (Norefjell): <div class="row w--lift-list"> ... <h4 class="h4">Name</h4><span>Åpen</span>
        def items(block):
            return [(clean(html.unescape(n)), clean(st).lower()) for n, st in re.findall(r'<h4 class="h4">([^<]+)</h4>\s*<span>\s*([^<]*?)\s*</span>', block)]
        a, b = page.find('w--lift-list'), page.find('w--slope-list')
        lifts = [{"name": n, "sector": None, "kind": no_kind(n), "status": NO_STATUS.get(st, "CLOSED")} for n, st in items(page[a:b if b > a else a + 30000])]
        runs = [{"name": n, "sector": None, "level": None, "status": NO_STATUS.get(st, "CLOSED")} for n, st in items(page[b:b + 30000])] if b > 0 else []
        return lifts, runs or NONE, None, None
    if i_l < 0:
        return [], [], None, None
    lifts, runs = [], []
    end_l = i_s if i_s > i_l else page.find('class="col-12', i_l + 10)
    for name, st in _fnugg_items(page[i_l:end_l if end_l > 0 else i_l + 40000]):
        lifts.append({"name": name, "sector": None, "kind": no_kind(name), "status": NO_STATUS.get(st, "CLOSED")})
    if i_s >= 0:
        sl = page[i_s:i_l if i_l > i_s else i_s + 80000]
        parts = re.split(r'class="slope-icon icon-(\w+)"', sl)
        # parts: [before, colour1, body1, colour2, body2...]
        for k in range(1, len(parts) - 1, 2):
            level = {"green": "green", "blue": "blue", "red": "red", "black": "black"}.get(parts[k])
            for name, st in _fnugg_items(parts[k + 1]):
                runs.append({"name": name, "sector": None, "level": level, "status": NO_STATUS.get(st, "CLOSED")})
    updated = None
    u = re.search(r"Sist oppdatert\s*<span>\s*([A-Za-z]+)\s+(\d{1,2})\s+(\d{1,2}):(\d{2})", page)
    if u and u.group(1).lower() in MONTHS_EN:
        mo, d, h, mi = MONTHS_EN[u.group(1).lower()], int(u.group(2)), int(u.group(3)), int(u.group(4))
        now = time.gmtime()
        y = now.tm_year - (1 if mo > now.tm_mon + 1 else 0)
        updated = local_iso(y, mo, d, h, mi, "Europe/Oslo")
    return lifts, runs or NONE, updated, None


AL = "https://www.alpinco.com/no/"
SOURCES.update({
    "hafjell": {"resort": "Hafjell", "provider": "fnugg", "operator": "Hafjell (Alpinco)", "url": AL + "hafjell/snorapport"},
    "kvitfjell": {"resort": "Kvitfjell", "provider": "fnugg", "operator": "Kvitfjell (Alpinco)", "url": AL + "kvitfjell/snorapport"},
    "norefjell": {"resort": "Norefjell", "provider": "fnugg", "operator": "Norefjell Skisenter", "url": "https://www.norefjell.com/skibakker"},
    "hovden": {"resort": "Hovden Alpinsenter", "provider": "fnugg", "operator": "Hovden Alpinsenter", "url": "https://hovden.com/status"},
    "skigeilo": {"resort": "Ski Geilo", "provider": "fnugg", "operator": "Skigeilo", "url": "https://www.skigeilo.no/webkamera-og-vaer"},
    "oppdal": {"resort": "Oppdal Skisenter", "provider": "fnugg", "operator": "Oppdal Skisenter (Alpinco)", "url": AL + "oppdal/snorapport"},
})
PROVIDERS["fnugg"] = p_fnugg


# ---------- Skimore (skimore.no/<destination>/status, server-rendered "af-sp" cards) ----------
def p_skimore(src):
    page = fetch(src["url"])
    lifts, runs = [], []
    for head, body in re.findall(r'<div class="af-sp__kort-head">\s*<b>([^<]+)</b>(.*?)</ul>', page, re.S):
        for cls, niv, name, st in re.findall(r'<li class="af-sp__rad([^"]*)">\s*<span class="af-sp__navn"><i class="af-sp__niv([^"]*)"></i><span>([^<]+)</span></span>\s*'
                                             r'<span class="af-sp__status"><i></i>([^<]*)</span>', body):
            status = NO_STATUS.get(st.strip().lower(), "CLOSED" if "is-closed" in cls else "OPEN")
            name = clean(html.unescape(name))
            if head.strip().lower().startswith("heis"):
                lifts.append({"name": name, "sector": None, "kind": no_kind(name), "status": status})
            else:
                level = {"--g": "green", "--b": "blue", "--r": "red", "--s": "black"}.get(niv.strip().replace("af-sp__niv", ""))
                runs.append({"name": name, "sector": None, "level": level, "status": status})
    return lifts, runs or NONE, None, None


SOURCES["skimore-oslo"] = {"resort": "Skimore Oslo", "provider": "skimore", "operator": "Skimore Oslo", "url": "https://www.skimore.no/oslo/status"}
PROVIDERS["skimore"] = p_skimore


# ---------- Glenshee (ski-glenshee.co.uk/Glenshee-Lift-Status) ----------
MON3 = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


def p_glenshee(src):
    page = fetch(src["url"])
    i = page.find("<h4>Lifts</h4>")  # the lift table (the "LIFTS" box above it is a summary)
    if i < 0:
        return [], [], None, None
    j = page.find("<h5>", i)  # labels carry a class since 29 Dec 2026
    lifts = []
    for name, cls, text in re.findall(r'<label[^>]*>([^<]+)</label><div>\s*<span class="tag (\w+)">\s*([^<]*)</span>', page[i:j if j > 0 else None]):
        t = text.strip().lower()
        st = ("OPEN" if cls == "open" or t == "open" else "IN_PREVISION" if "expected" in t or cls == "opening"
              else "HOLD" if "hold" in t or "wind" in t else "CLOSED")
        lifts.append({"name": clean(html.unescape(name)), "sector": None, "kind": kind_of(name), "status": st})
    updated = None
    u = re.search(r"Lift Status at \w+ (\d{1,2}) (\w{3}) (\d{1,2}):(\d{2})", page)
    if u and u.group(2).lower() in MON3:
        mo = MON3[u.group(2).lower()]
        now = time.gmtime()
        y = now.tm_year - (1 if mo > now.tm_mon + 1 else 0)
        updated = local_iso(y, mo, u.group(1), u.group(3), u.group(4), "Europe/London")
    return lifts, NONE, updated, None


SOURCES["glenshee"] = {"resort": "Glenshee Ski Center", "provider": "glenshee", "operator": "Glenshee Ski Centre", "url": "https://www.ski-glenshee.co.uk/Glenshee-Lift-Status"}
PROVIDERS["glenshee"] = p_glenshee


# ---------- Nevis Range (mountain-report "Facilities Status" list) ----------
def p_nevisrange(src):
    page = fetch(src["url"])
    i = page.find('id="lift-status"')
    if i < 0:
        return [], [], None, None
    lifts = []
    # an open facility's <dd> has no class, only its text ("Open")
    for cls, name, st, txt in re.findall(r'<dt class="([\w -]*)">([^<]+)</dt>\s*<dd(?: class="([\w -]*)")?>([^<]*)</dd>', page[i:page.find("</div>", i)]):
        if "bike" in cls:
            continue  # summer bike trails share the list
        st = (st or txt).strip().lower()
        status = {"open": "OPEN", "expected": "IN_PREVISION", "hold": "HOLD", "on-hold": "HOLD", "standby": "HOLD"}.get(st, "CLOSED")
        lifts.append({"name": clean(html.unescape(name)), "sector": None, "kind": kind_of(name + " " + cls), "status": status})
    u = re.search(r"Updated (\d{2})/(\d{2})/(\d{4}) at (\d{1,2}):(\d{2})\s*([ap]m)", page)
    updated = None
    if u:
        d, mo, y, h, mi, ap = u.groups()
        h = int(h) % 12 + (12 if ap == "pm" else 0)
        updated = local_iso(y, mo, d, h, mi, "Europe/London")
    return lifts, NONE, updated, None


SOURCES["nevisrange"] = {"resort": "Nevis Range", "provider": "nevisrange", "operator": "Nevis Range", "url": "https://www.nevisrange.co.uk/mountain-report/"}
PROVIDERS["nevisrange"] = p_nevisrange


# ---------- Bláfjöll (skidasvaedi.is front page, <ul class="list-opnanir"> per area) ----------
IS_KIND = {"toglyfta": "Drag lift", "kaðallyfta": "Rope tow", "færiband": "Magic carpet"}


def p_blafjoll(src):
    page = fetch(src["url"])
    lifts, runs = [], []
    for m in re.finditer(r'<div class="skidalyftur[^"]*"><h4>([^<]+)</h4>', page):
        area = clean(m.group(1))
        if area.lower().startswith("göngu"):
            continue  # cross-country trails
        blk = page[m.end():page.find("</ul>", m.end())]
        for leid, cls, desc, diff, name in re.findall(r'<li leid="([^"]+)" class="([^"]*)" desc="([^"]*)"[^>]*erfidleikastig="([^"]*)">([^<]+)</li>', blk):
            if "hidden" in cls:
                continue
            status = "OPEN" if re.search(r"\bopen\b|\bopid\b", cls) else "HOLD" if "hold" in cls or "bid" in cls else "CLOSED"
            name = clean(html.unescape(name))
            if desc.lower() == "skíðaleið" or diff or leid.startswith("ex"):
                level = {"auðvelt": "green", "létt": "blue", "miðlungs": "red", "erfitt": "black"}.get(diff.lower())
                runs.append({"name": name, "sector": area, "level": level, "status": status})
            else:
                kind = IS_KIND.get(desc.lower()) or ("Chairlift" if "sæta" in name else "Lift")
                lifts.append({"name": name, "sector": area, "kind": kind, "status": status})
    return lifts, runs or NONE, None, None


SOURCES["blafjoll"] = {"resort": "Bláfjöll", "provider": "blafjoll", "operator": "Skíðasvæði höfuðborgarsvæðisins", "url": "https://skidasvaedi.is/"}
PROVIDERS["blafjoll"] = p_blafjoll


# ---------- Arkhyz (resort-arkhyz.ru/map/: table rows under the interactive map) ----------
def p_arkhyz(src):
    page = fetch(src["url"])
    lifts, runs, seen = [], [], set()
    for part in page.split('js-map-table-row" data-number="')[1:]:
        num = part[:part.find('"')]
        blk = part[:part.find("maps-navigation__status") + 80]
        typ = re.findall(r"_type-(\w+)", blk)
        st = re.findall(r"_status-(\w+)", blk)
        if not typ or not st or (num, typ[0]) in seen:
            continue
        seen.add((num, typ[0]))
        name = next((clean(html.unescape(x)) for x in re.findall(r"<div>([^<]+)</div>", blk) if x.strip()), None)
        status = {"ok": "OPEN", "closed": "CLOSED", "wait": "HOLD", "hold": "HOLD"}.get(st[0], "CLOSED")
        if typ[0] in ("green", "blue", "red", "black"):
            runs.append({"name": name or f"Run {num}", "sector": None, "level": typ[0], "status": status})
        else:
            lifts.append({"name": name or f"Lift {num}", "sector": None,
                          "kind": {"gondola": "Gondola", "chairlift": "Chairlift", "travolator": "Magic carpet"}.get(typ[0], "Lift"), "status": status})
    return lifts, runs or NONE, None, None


SOURCES["arkhyz"] = {"resort": "Arhyz", "provider": "arkhyz", "operator": "Arkhyz resort", "url": "https://resort-arkhyz.ru/map/"}
PROVIDERS["arkhyz"] = p_arkhyz


# ---------- SkiResort ČERNÁ HORA – PEC (skiresort.cz "sitour-table" lists) ----------
# Each area page has three tables: Sjezdovky (runs), Lanovky a vleky (lifts), Další služby.
# Row: <span class="status-N"> (1 = green/open, 2 and 3 = red/closed in the site's CSS), code, name, <span class="diff-N"> (runs).
CZ_KIND = [("pojízdný pás", "Magic carpet"), ("pás", "Magic carpet"), ("kabinov", "Gondola"), ("gondol", "Gondola"), ("sedačk", "Chairlift"),
           ("lanovka", "Chairlift"), ("lano", "Rope tow"), ("dětský vlek", "Drag lift"), ("vlek", "Drag lift"), ("kotva", "Drag lift"), ("poma", "Drag lift")]


def cz_kind(name, code=""):
    k = kind_of(name)
    if k != "Lift":
        return k
    n = name.lower()
    return next((v for w, v in CZ_KIND if w in n), "Lift")


def p_sitour(src):
    page = fetch(src["url"])
    lifts, runs = [], []
    for tclass, title, body in re.findall(r'<table class="([^"]*)">\s*<thead>\s*<tr>\s*<th colspan="\d">([^<]+)</th>.*?<tbody>(.*?)</tbody>', page, re.S):
        title = title.strip().lower()
        # the site's CSS colours status-2/6 green in tables with class sitour-lanovky (the run table), status-1 green elsewhere
        green = {"2", "6"} if "sitour-lanovky" in tclass else {"1"}
        for st, cells in re.findall(r'<tr>\s*<td>\s*<span class="status-(\d)"></span>\s*</td>(.*?)</tr>', body, re.S):
            tds = re.findall(r"<td[^>]*>(.*?)</td>", cells, re.S)
            text = [clean(html.unescape(re.sub(r"<[^>]+>", " ", c))) for c in tds]
            status = "OPEN" if st in green else "CLOSED"
            if title.startswith("sjezd"):
                label = " ".join(text[:2]).strip()
                d = re.search(r'class="diff-(\d)"', cells)
                runs.append({"name": label, "sector": src.get("sector"), "level": {"1": "blue", "2": "red", "3": "black"}.get(d.group(1)) if d else None, "status": status})
            elif title.startswith("lanov") or "vlek" in title:
                label = text[0] if text else ""
                carpet = 'class="type-7"' in (tds[0] if tds else "")
                lifts.append({"name": label, "sector": src.get("sector"), "kind": "Magic carpet" if carpet else cz_kind(label), "status": status})
    return lifts, runs or NONE, None, None


def p_sitour_multi(src):
    lifts, runs = [], []
    for i, (url, sector) in enumerate(src["areas"]):
        if i:
            time.sleep(2)
        a, b, _, _ = p_sitour({"url": url, "sector": sector})
        lifts += a
        runs += b if b != NONE else []
    return lifts, runs or NONE, None, None


SR = "https://www.skiresort.cz/skiarealy/"
SOURCES.update({
    "skiresort-cerna-hora-pec": {"resort": "Skiresort Černá Hora-Pec", "provider": "sitour_multi", "operator": "SkiResort ČERNÁ HORA – PEC", "url": "https://www.skiresort.cz/",
                                 "areas": [(SR + "cerna-hora/ch-lanovky-a-vleky", "Černá hora"), (SR + "pec-pod-snezkou/pec-lanovky-a-vleky", "Pec pod Sněžkou"),
                                           (SR + "cerny-dul/dul-lanovky-a-vleky", "Černý Důl"), (SR + "velka-upa/upa-lanovky-a-vleky", "Velká Úpa"),
                                           (SR + "svoboda-nad-upou/svoboda-lanovky-a-vleky", "Svoboda nad Úpou")], "tz": "Europe/Prague"},
    "cerna-hora": {"resort": "Janské Lázně - Černá hora", "provider": "sitour", "operator": "SkiResort ČERNÁ HORA – PEC", "url": SR + "cerna-hora/ch-lanovky-a-vleky", "tz": "Europe/Prague"},
    "pec-pod-snezkou": {"resort": "Pec pod Sněžkou", "provider": "sitour", "operator": "SkiResort ČERNÁ HORA – PEC", "url": SR + "pec-pod-snezkou/pec-lanovky-a-vleky", "tz": "Europe/Prague"},
})
PROVIDERS["sitour"] = p_sitour
PROVIDERS["sitour_multi"] = p_sitour_multi


# ---------- est_holidayinfo WordPress plugin (Benecko...): lifts_view_table / slopes_view_table ----------
def p_holidayinfo_wp(src):
    page = fetch(src["url"])
    lifts, runs = [], []

    def cells(row):
        return re.findall(r"<td class='[a-z]+_view_cell[^']*'>(.*?)</td>", row, re.S)

    for row in re.findall(r"<tr class='lifts_view_row lifts_view_data'>(.*?)</tr>", page, re.S):
        c = cells(row)
        if len(c) < 3:
            continue
        status = "OPEN" if "state_open" in c[0] else "CLOSED"
        name = clean(html.unescape(f"{re.sub('<[^>]+>', '', c[1])} {re.sub('<[^>]+>', '', c[2])}"))
        typ = clean(re.sub("<[^>]+>", "", c[3])).lower() if len(c) > 3 else ""
        kind = ("Magic carpet" if "sunkid" in typ or "pás" in typ else "Chairlift" if "sedač" in typ else "Gondola" if "kabin" in typ
                else "Drag lift" if "vlek" in typ or "kotva" in typ else cz_kind(name))
        lifts.append({"name": name, "sector": None, "kind": kind, "status": status})
    for row in re.findall(r"<tr class='slopes_view_row slopes_view_data'>(.*?)</tr>", page, re.S):
        c = cells(row)
        if len(c) < 4:
            continue
        status = "OPEN" if "state_open" in c[0] else "CLOSED"
        name = clean(html.unescape(f"{re.sub('<[^>]+>', '', c[1])} {re.sub('<[^>]+>', '', c[2])}"))
        col = re.search(r"state_(blue|red|black|green)(?:_(red|black))?\.png", c[3])
        level = (col.group(2) or col.group(1)) if col else None  # "red_black" is a red-to-black run: keep the harder colour
        runs.append({"name": name, "sector": None, "level": level, "status": status})
    return lifts, runs or NONE, None, None


SOURCES["benecko"] = {"resort": "Skiareál Benecko", "provider": "holidayinfo_wp", "operator": "Skiareál Benecko",
                      "url": "https://www.benecko.info/zima/skiareal-benecko/provoz-lanovek-a-vleku/", "tz": "Europe/Prague"}
PROVIDERS["holidayinfo_wp"] = p_holidayinfo_wp


# ---------- Czech CMS tables with on/off switches (Herlíkovice...) ----------
# A heading ("Ski lifts"/"Lanovky a vleky", "Ski slopes"/"Sjezdovky") precedes each <table>;
# each row: <span class="switch sm on|off">, marking, name, type or <i class="state-blue-red"> difficulty.
def p_switchtable(src):
    page = fetch(src["url"])
    lifts, runs = [], []
    for m in re.finditer(r"<table[^>]*>(.*?)</table>", page, re.S):
        wrap = re.findall(r'class="[^"]*table (lifts|slopes)[^"]*"', page[max(0, m.start() - 400):m.start()])
        head = re.sub(r"<[^>]+>", " ", m.group(1)[:400]).lower()
        is_lift = wrap[-1] == "lifts" if wrap else ("lift" in head or "vlek" in head or "lanov" in head)
        for row in re.findall(r"<tr>(.*?)</tr>", m.group(1), re.S):
            sw = re.search(r'class="switch sm (on|off)"', row)
            if not sw:
                continue
            tds = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
            text = [clean(html.unescape(re.sub(r"<[^>]+>", " ", c))) for c in tds]
            name = " ".join(x for x in text[1:3] if x)
            status = "OPEN" if sw.group(1) == "on" else "CLOSED"
            if is_lift:
                typ = (text[3] if len(text) > 3 else "").lower()
                kind = ("Magic carpet" if "pás" in typ or "carpet" in typ or "belt" in typ else "Chairlift" if "sedač" in typ or "chair" in typ
                        else "Gondola" if "kabin" in typ or "gondol" in typ else "Drag lift" if "vlek" in typ or "drag" in typ or "t-bar" in typ else cz_kind(name))
                lifts.append({"name": name, "sector": None, "kind": kind, "status": status})
            else:
                col = re.search(r'class="state-(blue|red|black|green)(?:-(red|black))?"', row)
                runs.append({"name": name, "sector": None, "level": (col.group(2) or col.group(1)) if col else None, "status": status})
    return lifts, runs or NONE, None, None


SOURCES["herlikovice"] = {"resort": "Herlíkovice", "provider": "switchtable", "operator": "Skiareál Herlíkovice",
                          "url": "https://www.herlikovice.cz/en/zima/lyze-a-snowboard/", "tz": "Europe/Prague"}
PROVIDERS["switchtable"] = p_switchtable


# ---------- TMR "data-cube" (Tatry Mountain Resorts: Jasná, Vysoké Tatry, Špindlerův Mlýn, Szczyrk) ----------
# The resort's lifts-and-slopes page loads two HTML fragments from laravel.<domain>/api/<resort>/{lanovky,snehove-zjazdovky}?lang=..
# Rows: <td class="stav"><img alt="Open|Closed">, <td class="typ"><img alt="lift type | difficulty">, <td class="cislo">, name.
TMR_STATUS = {"open": "OPEN", "closed": "CLOSED", "otvorené": "OPEN", "otvorená": "OPEN", "zatvorené": "CLOSED", "zatvorená": "CLOSED",
              "otwarty": "OPEN", "otwarta": "OPEN", "zamknięty": "CLOSED", "zamknięta": "CLOSED", "otevřeno": "OPEN", "zavřeno": "CLOSED",
              "mimo prevádzky": "CLOSED", "czynne": "OPEN", "czynny": "OPEN", "nieczynne": "CLOSED", "nieczynny": "CLOSED", "v prevádzke": "OPEN", "prerušená": "HOLD", "interrupted": "HOLD", "out of operation": "CLOSED"}
TMR_LEVEL = {"easy": "blue", "medium": "red", "difficult": "black", "most difficult": "black", "ľahká": "blue", "stredná": "red", "ťažká": "black",
             "łatwa": "blue", "średnia": "red", "umiarkowana": "red", "trudna": "black", "bardzo trudna": "black"}


def _tmr_rows(frag):
    out = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", frag, re.S):
        st = re.search(r'class="stav[^"]*">\s*<img[^>]*alt="([^"]*)"', row)
        if not st:
            continue
        typ = re.search(r'class="typ">\s*<img[^>]*alt="([^"]*)"', row)
        num = re.search(r'class="cislo">\s*(?:<span>)?([^<]*)', row)
        name = re.search(r'class="name">([^<]*)<', row) or re.search(r'class="cislo">.*?</td>\s*<td[^>]*>([^<]*)<', row, re.S)
        out.append((st.group(1).strip().lower(), (typ.group(1) if typ else "").strip(), clean(num.group(1)) if num else "",
                    clean(html.unescape(name.group(1))) if name else ""))
    return out


def p_tmr(src):
    lifts, runs = [], []
    for st, typ, num, name in _tmr_rows(fetch(src["lifts"])):
        t = typ.lower()
        kind = ("Gondola" if "kabín" in t or "kabin" in t or "gondol" in t else "Cable car" if "kyvadl" in t or "aerial" in t
                else "Chairlift" if "sedač" in t or "krzeseł" in t or "kanapa" in t or "chair" in t else "Magic carpet" if "pás" in t or "taśm" in t or "carpet" in t
                else "Drag lift" if "vlek" in t or "orczyk" in t or "talerz" in t or "drag" in t else kind_of(typ + " " + name))
        lifts.append({"name": f"{num} {name}".strip(), "sector": None, "kind": kind, "status": TMR_STATUS.get(st, "CLOSED")})
    time.sleep(2)
    for st, typ, num, name in _tmr_rows(fetch(src["runs"])):
        runs.append({"name": f"{num} {name}".strip(), "sector": None, "level": TMR_LEVEL.get(typ.lower()), "status": TMR_STATUS.get(st, "CLOSED")})
    return lifts, runs or NONE, None, None


def tmr(resort, operator, page, base, key, lang, tz):
    return {"resort": resort, "provider": "tmr", "operator": operator, "url": page, "host": base.split("/")[2], "tz": tz,
            "lifts": f"{base}/api/{key}/lanovky?lang={lang}&", "runs": f"{base}/api/{key}/snehove-zjazdovky?lang={lang}&"}


SOURCES.update({
    "spindleruv-mlyn": tmr("Špindlerův Mlýn", "SKIAREÁL Špindlerův Mlýn (TMR)", "https://www.skiareal.cz/en/ski-resort/winter/ski-slopes-chairlifts",
                           "https://laravel.skiareal.cz", "spindleruv-mlyn", "en-US", "Europe/Prague"),
    "jasna": tmr("Jasna Low Tatras", "Jasná Nízke Tatry (TMR)", "https://www.jasna.sk/stredisko/info-o-stredisku/lanovky-a-zjazdovky",
                 "https://laravel.jasna.sk", "jasna", "sk-SK", "Europe/Bratislava"),
    "vysoke-tatry": tmr("Vysoké Tatry - Tatranská Lomnica", "Vysoké Tatry (TMR)", "https://www.vt.sk/en/resort/resort-info/lifts-and-slopes",
                        "https://laravel.vt.sk", "vt", "en-US", "Europe/Bratislava"),
    "szczyrk": tmr("Szczyrk Mountain Resort", "Szczyrk Mountain Resort (TMR)", "https://www.szczyrkowski.pl/resort/mapa-trasy-i-koleje",
                   "https://laravel.szczyrkowski.pl", "szczyrkowski", "pl", "Europe/Warsaw"),
})
PROVIDERS["tmr"] = p_tmr


# ---------- Kubínska hoľa (kubinska.sk: "kubinska--table__row" lists with tick/cross icons) ----------
def _kubinska_rows(page, first_header):
    i = page.find(f"<div>{first_header}</div>")
    if i < 0:
        return []
    j = page.find("kubinska--table__header", i + 10)  # the next table (cross-country trails) starts here
    out = []
    for row in re.findall(r'<div class="kubinska--table__row">(.*?)</div>\s*(?=<div class="kubinska--table__row">|</div>)', page[i:j if j > 0 else len(page)], re.S):
        cells = re.findall(r"<div>(.*?)</div>", row, re.S)
        if len(cells) < 2:
            continue
        name = clean(html.unescape(re.sub(r"<[^>]+>", "", cells[0])))
        status = "OPEN" if "green-tick" in cells[1] else "HOLD" if "orange" in cells[1] or "yellow" in cells[1] else "CLOSED"
        diff = re.findall(r"narocnost-(\w+)", row)
        out.append((name, status, diff))
    return out


def p_kubinska(src):
    lp = fetch(src["url"])
    time.sleep(2)
    rp = fetch(src["runs"])
    lifts = [{"name": n, "sector": None, "kind": "Magic carpet" if "pás" in n.lower() else "Chairlift" if "sedač" in n.lower() else "Drag lift" if "vlek" in n.lower() else "Lift",
              "status": s} for n, s, _ in _kubinska_rows(lp, "Názov") if "zipline" not in n.lower()]
    lv = {"lahka": "blue", "ľahká": "blue", "stredna": "red", "tazka": "black"}
    runs = [{"name": n, "sector": None, "level": lv.get(d[0]) if d else None, "status": s} for n, s, d in _kubinska_rows(rp, "Zjazdovka")]
    u = re.search(r"Posledná aktualizácia:\s*(\d{1,2})\.(\d{1,2})\.(\d{4}) (\d{1,2}):(\d{2})", lp)
    updated = local_iso(u.group(3), u.group(2), u.group(1), u.group(4), u.group(5), "Europe/Bratislava") if u else None
    return lifts, runs or NONE, updated, None


SOURCES["kubinska"] = {"resort": "Kubínská hola", "provider": "kubinska", "operator": "Kubínska hoľa", "url": "https://www.kubinska.sk/stredisko/lanovky/",
                       "runs": "https://www.kubinska.sk/stredisko/trate-a-zjazdovky/", "tz": "Europe/Bratislava"}
PROVIDERS["kubinska"] = p_kubinska


# ---------- Zieleniec (Webflow CMS page: one "wyciagi-target" per lift, its runs nested inside) ----------
PL_KIND = {"taśma": "Magic carpet", "tasma": "Magic carpet", "kanapa": "Chairlift", "gondola": "Gondola", "orczyk": "Drag lift", "talerzyk": "Drag lift"}
PL_LEVEL = {"łatwa": "blue", "średnia": "red", "średnio trudna": "red", "trudna": "black", "bardzo łatwa": "green"}


def p_zieleniec(src):
    page = re.sub(r"<svg.*?</svg>", "", fetch(src["url"]), flags=re.S)
    lifts, runs, seen = [], [], set()
    for blk in page.split('class="wyciagi-target"')[1:]:
        st = re.search(r'class="lift-status is-(open|closed)"', blk)
        name = re.search(r'<h3 class="heading-style-h5">([^<]+)</h3>', blk)
        if not (st and name):
            continue
        icon = re.search(r'<img[^>]*src="[^"]*_([^"/_]+)\.svg"[^>]*class="image-6"', blk)
        ik = re.sub(r"%20\d+|%CC%81", "", icon.group(1)).lower() if icon else ""
        ik = "taśma" if ik.startswith("tas") else ik
        lifts.append({"name": clean(html.unescape(name.group(1))), "sector": None, "kind": PL_KIND.get(ik, "Lift"),
                      "status": "OPEN" if st.group(1) == "open" else "CLOSED"})
        for rn, lvl, rest in re.findall(r'<div class="heading-style-h6">([^<]+)</div>.*?<div class="text-block">Poziom</div><div>([^<]*)</div>(.*?)ZAMKNIĘTA', blk, re.S):
            rn = clean(html.unescape(rn))
            if rn in seen:
                continue
            seen.add(rn)
            g = re.search(r'class="tag green( w-condition-invisible)?"', rest)
            runs.append({"name": rn, "sector": None, "level": PL_LEVEL.get(lvl.strip().lower()), "status": "OPEN" if g and not g.group(1) else "CLOSED"})
    return lifts, runs or NONE, None, None


SOURCES["zieleniec"] = {"resort": "Zieleniec", "provider": "zieleniec", "operator": "Zieleniec Ski Arena", "url": "https://zieleniec.pl/zima/aktualne-warunki", "tz": "Europe/Warsaw"}
PROVIDERS["zieleniec"] = p_zieleniec


# ---------- PKL (Polskie Koleje Linowe, Next.js pages: "<lift name>" accordion + "Status: Czynne|Nieczynne") ----------
def p_pkl(src):
    t = fetch(src["url"])
    t = re.sub(r'<svg.*?</svg>', "", re.sub(r' (class|style|data-[\w-]+|id|aria-[\w-]+|tabindex|type)="[^"]*"', "", t), flags=re.S)
    lifts = []
    for name, st in re.findall(r"<button><span>([^<]+)</span></button></h3>.*?<span>Status<!-- -->: </span><span></span><span>([^<]+)</span>", t, re.S):
        s = st.strip().lower()
        n = clean(html.unescape(name))
        low = n.lower()
        kind = ("Gondola" if "gondol" in low else "Magic carpet" if "taśm" in low or "dywan" in low else "Chairlift" if "express" in low or "krzes" in low
                else kind_of(n))
        lifts.append({"name": n, "sector": None, "kind": kind,
                      "status": "OPEN" if s.startswith("czynn") else "HOLD" if "wstrzym" in s else "CLOSED"})
    return lifts, NONE, None, None


SOURCES["jaworzyna-krynicka"] = {"resort": "Jaworzyna Krynicka", "provider": "pkl", "operator": "Polskie Koleje Linowe",
                                 "url": "https://jaworzynakrynicka.pl/koleje-i-trasy", "tz": "Europe/Warsaw"}
PROVIDERS["pkl"] = p_pkl


# ---------- Wierchomla ("station-info" tables: availability-type--tak|nie, seat-type--krzes|orczyk|..., difficulty-type--n|c|..) ----------
def p_stationinfo(src):
    t = fetch(src["url"])
    lifts, runs, seen = [], [], set()
    for tbl in re.findall(r'<table class="station-info">(.*?)</table>', t, re.S):
        is_runs = "difficulty-type" in tbl or "Trudność" in tbl
        for row in re.findall(r"<tr>(.*?)</tr>", tbl, re.S):
            cells = re.findall(r"<td>(.*?)</td>", row, re.S)
            av = re.search(r"availability-type--(\w+)", row)
            if len(cells) < 2 or not av:
                continue
            name = clean(html.unescape(re.sub(r"<[^>]+>", "", cells[0])))
            if (is_runs, name) in seen:
                continue
            seen.add((is_runs, name))
            st = "OPEN" if av.group(1) == "tak" else "CLOSED"
            if is_runs:
                d = re.search(r"difficulty-type--(\w+)", row)
                runs.append({"name": name, "sector": None, "level": {"a": "green", "b": "blue", "c": "red", "d": "black"}.get(d.group(1)) if d else None, "status": st})
            else:
                k = re.search(r"seat-type--(\w+)", row)
                k = k.group(1) if k else ""
                lifts.append({"name": name, "sector": None, "status": st,
                              "kind": "Chairlift" if k.startswith("krzes") else "Drag lift" if k in ("orczyk", "talerz", "talerzyk") else "Magic carpet" if k.startswith("tasm") else kind_of(name)})
    return lifts, runs or NONE, None, None


SOURCES["wierchomla"] = {"resort": "Dwie Doliny Muszyna-Wierchomla", "provider": "stationinfo", "operator": "Stacja Narciarska Wierchomla",
                         "url": "https://www.wierchomla.com.pl/stacja-narciarska-zima/wyciagi-i-trasy", "tz": "Europe/Warsaw"}
PROVIDERS["stationinfo"] = p_stationinfo


# ---------- Czarna Góra (Next.js page; the server payload carries skiReport.lifts / skiReport.routes with isOpen) ----------
def p_czarnagora(src):
    t = fetch(src["url"]).replace('\\"', '"')
    dec = json.JSONDecoder()
    out = {}
    for key in ("lifts", "routes"):
        i = t.find(f'"{key}":[')
        out[key] = dec.raw_decode(t[i + len(key) + 3:])[0] if i >= 0 else []

    def st(a):
        return "OPEN" if a.get("isOpen") else "HOLD" if a.get("closedKind") == "temporarily" else "CLOSED"
    lifts = [{"name": f"{a.get('number') or ''} {a['name']}".strip(), "sector": None, "kind": kind_of(a["name"]), "status": st(a)} for a in out["lifts"]]
    runs = [{"name": f"Trasa {a['name']}", "sector": None, "level": None, "status": st(a)} for a in out["routes"]]
    return lifts, runs or NONE, None, None


SOURCES["czarna-gora"] = {"resort": "Czarna Góra Resort", "provider": "czarnagora", "operator": "Czarna Góra Resort", "url": "https://czarnagora.pl/koleje", "tz": "Europe/Warsaw"}
PROVIDERS["czarnagora"] = p_czarnagora


# ---------- Kotelnica Białczańska (/json/ski-conditions.json, loaded by the site's resort map: live.active per lift/run) ----------
def p_kotelnica(src):
    d = json.loads(fetch(src["url"]))
    lifts, runs = [], []
    for key, o in d.items():
        if not isinstance(o, dict) or "live" not in o:
            continue
        typ = o.get("object-type") or ("ski-run" if key.startswith("ski-run") else "lift" if "lift" in key else "")
        st = "OPEN" if o["live"].get("active") else "CLOSED"
        title = (o.get("content-en") or o.get("content") or {}).get("title") or key
        if typ == "lift":
            lt = (o.get("data") or {}).get("lift-type", "")
            lifts.append({"name": clean(title), "sector": None, "status": st,
                          "kind": {"chair": "Chairlift", "tbar": "Drag lift", "belt": "Magic carpet"}.get(lt, kind_of(title))})
        elif typ == "ski-run":
            no = (o.get("content") or {}).get("no") or key[8:]
            runs.append({"name": f"Run {no}", "sector": None, "level": (o.get("data") or {}).get("difficulty"), "status": st})
    return lifts, runs or NONE, None, None


SOURCES["kotelnica"] = {"resort": "Ośrodek Narciarski Kotelnica Białczańska", "provider": "kotelnica", "operator": "Kotelnica Białczańska",
                        "url": "https://bialkatatrzanska.pl/json/ski-conditions.json", "tz": "Europe/Warsaw"}
PROVIDERS["kotelnica"] = p_kotelnica


# ---------- Koszałkowo / Wieżyca (hand-edited home-page block: "ORCZYK A | Wyciąg czynny: TAK" / "Wyciąg: NIECZYNNY") ----------
def p_wiezyca(src):
    t = re.sub(r"<[^>]+>", "|", fetch(src["url"]))
    t = html.unescape(re.sub(r"\|[\s|]*", "|", t))
    i = t.find("DOSTĘPNE WYCIĄGI")
    t = t[i:] if i >= 0 else t
    lifts = []
    for name, rest, st in re.findall(r"\|((?:ORCZYK|WYCIĄG TAŚMOWY|Wyciąg) [A-Z])( [^|]*)?\|(?:[^|]*\|){0,3}?Wyciąg(?: czynny)?: \|(TAK|NIECZYNNY)", t):
        if "SNOWTUBING" in (name + rest).upper():  # tubing tows are not ski lifts
            continue
        n = name.strip().title().replace("Wyciąg Taśmowy", "Taśmowy")
        lifts.append({"name": n, "sector": None, "kind": "Magic carpet" if "TAŚM" in name.upper() else "Drag lift",
                      "status": "OPEN" if st == "TAK" else "CLOSED"})
    return lifts, NONE, None, None


SOURCES["koszalkowo"] = {"resort": "Koszałkowo", "provider": "wiezyca", "operator": "CAW Koszałkowo-Wieżyca", "url": "https://www.wiezyca.pl/", "tz": "Europe/Warsaw"}
PROVIDERS["wiezyca"] = p_wiezyca


# ---------- time zones for the sources above that are not on Paris time (or were added without one) ----------
for _k, _tz in {"hafjell": "Europe/Oslo", "kvitfjell": "Europe/Oslo", "norefjell": "Europe/Oslo", "hovden": "Europe/Oslo", "skigeilo": "Europe/Oslo",
                "oppdal": "Europe/Oslo", "skimore-oslo": "Europe/Oslo", "glenshee": "Europe/London", "nevisrange": "Europe/London",
                "blafjoll": "Atlantic/Reykjavik", "arkhyz": "Europe/Moscow"}.items():
    SOURCES[_k].setdefault("tz", _tz)
