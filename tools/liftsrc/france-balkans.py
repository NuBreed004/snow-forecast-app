# France (Alps, Pyrenees-free lane: Alps, Jura, Vosges, Massif Central), Slovenia and the Balkans / Eastern Europe.
# Runs inside tools/lift_status.py (see README.md here): uses fetch, clean, nice_case, kind_of, local_iso, NONE
# and the providers defined there (lumiplay, lumiplay_report, lumiplan_bulletin).

FB_FR = "Europe/Paris"


def _fb_lumi(rid, resort, station, url, operator=None, **kw):
    """A resort whose own page embeds Lumiplan's snow bulletin (bulletinv3.lumiplan.pro, station=<station>)."""
    return {rid: {"resort": resort, "provider": "lumiplan_bulletin", "operator": operator or f"{resort} (Lumiplan)", "station": station,
                  "url": url, "host": "bulletinv3.lumiplan.pro", "tz": FB_FR, **kw}}


MONTHS_FR = {m: i + 1 for i, m in enumerate(["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
                                             "octobre", "novembre", "décembre"])}


def p_lesorres(src):
    """Les Orres' own page: per sector a lifts table (td.type-rem rem-<code>, td.name-rem, td.horaire, td.ouverture ouvert-<state>)
    and a runs table (td.couleur color-<colour>, td.name, td.ouverture). "Mis à jour le Lundi 28 décembre 2026 - 16h55"."""
    page = fetch(src["url"])
    lifts, runs = [], []
    st = {"ouvert": "OPEN", "fermé": "CLOSED", "ferme": "CLOSED", "prevision": "IN_PREVISION", "prévision": "IN_PREVISION"}
    for block in page.split('<h3 class="secteur-title">')[1:]:
        sector = nice_case(clean(block[:block.find("</h3>")]))
        if not sector.lower().startswith("secteur"):
            continue
        sector = sector[8:].strip()
        rem, _, pis = block.partition('<div class="pistes">')
        for row in re.findall(r'<tr>(.*?)</tr>', rem, re.S):
            code = re.search(r'type-rem rem-(\w+)', row)
            name = re.search(r'class="name-rem">(.*?)</td>', row, re.S)
            state = re.search(r'class="ouverture ouvert-([^"]+)"', row)
            if code and name and state:
                kind = {"tapis": "Magic carpet"}.get(code.group(1)) or kind_of(code.group(1))
                lifts.append({"name": clean(name.group(1)), "sector": sector, "kind": kind, "status": st.get(state.group(1), "UNKNOWN")})
        for row in re.findall(r'<tr>(.*?)</tr>', pis.split("</table>")[0], re.S):
            col = re.search(r'class="couleur color-(\w+)"', row)
            name = re.search(r'class="name">(.*?)</td>', row, re.S)
            state = re.search(r'class="ouverture ouvert-([^"]+)"', row)
            if col and name and state:
                runs.append({"name": clean(name.group(1)), "sector": sector, "status": st.get(state.group(1), "UNKNOWN"),
                             "level": {"verte": "green", "bleue": "blue", "rouge": "red", "noire": "black"}.get(col.group(1))})
    upd = re.search(r"Mis à jour le\s+\w+\s+(\d{1,2})\s+(\w+)\s+(\d{4})\s*-\s*(\d{1,2})h(\d{2})", page)
    updated = local_iso(upd.group(3), MONTHS_FR[upd.group(2).lower()], upd.group(1), upd.group(4), upd.group(5), src["tz"]) if upd else None
    return lifts, runs, updated, None


def p_borovets(src):
    """Borovets' site header (on every page): "Status lifts" and "Статус писти" dropdowns, each a list of
    div.lifts__item with data-status open|closed|mix and a div.lifts__item-title. No update time, no run colours."""
    page = fetch(src["url"])
    lifts_part, _, rest = page.partition("Статус писти")
    runs_part = rest.split('<div class="area__title">')[0]
    item = r'class="lifts__item js-filter-box" data-status="(\w+)".*?lifts__item-title">\s*(.*?)\s*</div>'
    st = {"open": "OPEN", "closed": "CLOSED", "mix": "OPEN"}
    lifts = [{"name": clean(n).replace('"', ""), "sector": src["resort"], "status": st.get(s, "UNKNOWN"),
              "kind": "Detachable chairlift" if "Express" in n else kind_of(clean(n))} for s, n in re.findall(item, lifts_part, re.S)]
    runs = [{"name": clean(n), "sector": src["resort"], "level": None, "status": st.get(s, "UNKNOWN")} for s, n in re.findall(item, runs_part, re.S)]
    return lifts, runs, None, None


def _fb_state(cls):
    c = cls.lower()
    if "clos" in c or "ferm" in c:
        return "CLOSED"
    if "open" in c or "ouvert" in c:
        return "OPEN"
    if "prev" in c or "prév" in c:
        return "IN_PREVISION"
    if "hold" in c or "attente" in c or "pause" in c:
        return "HOLD"
    return "UNKNOWN"


def p_pralognan(src):
    """Pralognan's own page renders Lumiplan's data: div.block-lumiplan, sectors (h3) with rows
    <span class="i-first i-r-<lift type>|i-p-piste<colour>"></span><p>name</p><span class="i-last i-<state>">. "Mise à jour le 28 décembre 2026" has no time."""
    page = fetch(src["url"])
    page = re.sub(r"\s+", " ", page[page.find('<div class="block-lumiplan">'):])
    lifts, runs = [], []
    for sec in page.split('<h3 class="m-0 text-uppercase">')[1:]:
        title = clean(sec[:sec.find("<")])
        for typ, name, state in re.findall(r'<span class="i-first i-([\w-]+)"></span> <p>([^<]+)</p> <span class="i-last i-([\w-]+)">', sec):
            if typ.startswith("r-") and title.lower().startswith("remont"):
                t = typ[2:]
                kind = ("Cable car" if "phrique" in t else "Detachable chairlift" if "dbrayable" in t else "Chairlift" if "sige" in t
                        else "Gondola" if "cabine" in t else "Magic carpet" if "tapis" in t else "Drag lift" if "ski" in t else kind_of(name))
                lifts.append({"name": clean(name), "sector": "Pralognan", "kind": kind, "status": _fb_state(state)})
            elif typ.startswith("p-piste") and title.lower() == "ski alpin":
                runs.append({"name": clean(name), "sector": "Pralognan", "status": _fb_state(state),
                             "level": {"verte": "green", "bleue": "blue", "rouge": "red", "noire": "black"}.get(typ[7:])})
    return lifts, runs, None, None


def p_gerardmer(src):
    """Gérardmer's snow page: div.blocsecteurs#alpin, per sector div.titrerosetab, then rows of
    div.logo (picto: piste<colour>, teleski..., telesiege..., tapis...), div.nom, div.etat <open|close>."""
    page = fetch(src["url"])
    alpin = page[page.find('id="alpin"'):]
    alpin = alpin[:alpin.find('class="blocsecteurs"', 10)] if 'class="blocsecteurs"' in alpin[10:] else alpin
    lifts, runs = [], []
    for sec in alpin.split('class="titrerosetab">')[1:]:
        sector = clean(re.sub(r"^Secteur\s+", "", sec[:sec.find("<")]))
        for pic, name, state in re.findall(r'picto/(\w+)\.png" ?/?></div>\s*<div class="nom"><strong>(.*?)</strong></div>\s*<div class="etat ([^"]*)"', sec, re.S):
            item = {"name": clean(name), "sector": sector, "status": _fb_state(state)}
            if pic.startswith("piste"):
                item["level"] = {"pistevert": "green", "pistebleu": "blue", "pisterouge": "red", "pistenoir": "black"}.get(pic)
                runs.append(item)
            elif pic.startswith(("teleski", "telesiege", "tapis", "telecorde", "fil")):
                item["kind"] = "Drag lift" if pic.startswith("teleski") else "Chairlift" if pic.startswith("telesiege") else "Magic carpet" if pic.startswith("tapis") else "Rope tow"
                lifts.append(item)
    return lifts, runs, None, None


def p_ingenie(src):
    """Ingénie's snow module, the HTML that tourist-office sites built on Ingénie render (body class ControllerNeigeSkiPlan, or a
    block of div.secteur): per sector an h3 with "Mis à jour le lundi 28 décembre 2026 à 08:26", then li.piste rows
    <div class="couleur_<verte|bleue|rouge|noire|vide> remontee_<teleski|telesiege|tapis|...>"><span>name</span><span class="ouverture_<OUVERTE|FERME|...>">.
    `sectors` keeps only the sectors named."""
    page = re.sub(r"\s+", " ", fetch(src["url"]))
    lifts, runs, stamps = [], [], []
    for sec in re.split(r'<div class="secteur[ "]', page)[1:]:
        head = re.search(r"<h3>(.*?)(?:<div|</h3>)", sec)
        sector = clean(head.group(1)) if head else None
        if src.get("sectors") and sector not in src["sectors"]:
            continue
        upd = re.search(r"Mis (?:&agrave;|à) jour le \w+ (\d{1,2}) (\w+) (\d{4}) (?:&agrave;|à) (\d{1,2}):(\d{2})", sec)
        if upd and upd.group(2).lower() in MONTHS_FR:
            stamps.append(local_iso(upd.group(3), MONTHS_FR[upd.group(2).lower()], upd.group(1), upd.group(4), upd.group(5), src["tz"]))
        for col, typ, name, state in re.findall(r'<div class="couleur_(\w+) remontee_(\w*)" ?><span>(.*?)</span><span class="ouverture_(\w+)"', sec):
            st = {"OUVERTE": "OPEN", "OUVERT": "OPEN", "FERME": "CLOSED", "FERMEE": "CLOSED", "PREVISION": "IN_PREVISION"}.get(state.upper(), _fb_state(state))
            if typ:
                kind = {"teleski": "Drag lift", "telesiege": "Chairlift", "tapis": "Magic carpet", "telecabine": "Gondola", "telepherique": "Cable car",
                        "telemix": "Gondola", "telesiege_debrayable": "Detachable chairlift"}.get(typ) or kind_of(clean(name))
                lifts.append({"name": clean(name), "sector": sector, "kind": kind, "status": st})
            elif col in ("verte", "bleue", "rouge", "noire"):
                runs.append({"name": clean(name), "sector": sector, "status": st,
                             "level": {"verte": "green", "bleue": "blue", "rouge": "red", "noire": "black"}[col]})
    return lifts, runs, max(stamps) if stamps else None, None


def p_infomontagne(src):
    """The "infomontagne" page of Les 7 Laux's operator that Le Collet's site embeds: per sector tables captioned
    "<sector> — remontées mécaniques" / "— pistes et itinéraires"; rows with span.poi-title, span.lift-type text or
    span.difficulty <colour> + small "Ski alpin", and span.state state-<open|closed|forecast|...> (or a "closed" sign image)."""
    page = re.sub(r"\s+", " ", re.sub(r"<svg.*?</svg>", "", fetch(src["url"]), flags=re.S))
    lifts, runs = [], []
    for table in re.findall(r"<caption[^>]*>(.*?)</caption>(.*?)</table>", page):
        sector, _, what = clean(table[0]).partition(" — ")
        for row in re.findall(r"<tr data-opening[^>]*>(.*?)</tr>", table[1]):
            name = re.search(r'class="poi-title">(?:<span class="difficulty (\w+)"[^>]*></span>)?(.*?)</span>', row)
            if not name:
                continue
            state = re.search(r'class="state state-([\w-]+)"', row)
            st = ("CLOSED" if "trail-closed-sign" in row else
                  {"open": "OPEN", "opened": "OPEN", "closed": "CLOSED", "forecast": "IN_PREVISION", "hold": "HOLD", "stopped": "HOLD"}.get(state.group(1), _fb_state(state.group(1)))
                  if state else "UNKNOWN")
            if what.startswith("remont"):
                typ = re.search(r'class="lift-type">(?:<span>)?([^<]+)', row)
                lifts.append({"name": clean(name.group(2)), "sector": sector, "status": st, "kind": kind_of(typ.group(1) if typ else name.group(2))})
            elif "Ski alpin" in row and name.group(1):
                runs.append({"name": nice_case(clean(name.group(2))), "sector": sector, "status": st,
                             "level": {"green": "green", "blue": "blue", "red": "red", "black": "black"}.get(name.group(1))})
    return lifts, runs, None, None


def p_gresse(src):
    """Gresse-en-Vercors' hand-kept table: header "APPAREILS TK/TS | OUVERTURE | N° | PISTE | OUVERTURE | REMARQUES";
    a lift cell is empty on the rows of its further runs. No run colours, no update time."""
    page = re.sub(r"\s+", " ", fetch(src["url"]))
    i = page.find("APPAREILS TK/TS")
    table = page[i:page.find("</table>", i)]
    lifts, runs = [], []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", table):
        cells = [clean(c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row)]
        if len(cells) < 5:
            continue
        if cells[0]:
            lifts.append({"name": cells[0], "sector": "Gresse-en-Vercors", "kind": "Magic carpet" if cells[0].lower().startswith("tapis") else kind_of(cells[0]),
                          "status": _fb_state(cells[1])})
        if cells[3]:
            runs.append({"name": cells[3], "sector": "Gresse-en-Vercors", "level": None, "status": _fb_state(cells[4])})
    return lifts, runs, None, None


def p_jahorina(src):
    """OC Jahorina's ski-info page: cards (h3.oc-dsi-card-title "Lifts", "Slopes", ...) of li.oc-dsi-item oc-dsi-<state>
    with span.oc-dsi-item-name (slopes carry oc-dsi-diff-dot-<plava|crvena|crna|zelena>); "Last updated" is a
    <time data-timestamp="<unix>">."""
    page = re.sub(r"\s+", " ", re.sub(r"<svg.*?</svg>", "", fetch(src["url"]), flags=re.S))
    lifts, runs = [], []
    for card in page.split('<h3 class="oc-dsi-card-title">')[1:]:
        title = card[:card.find("<")].strip()
        for state, body in re.findall(r'<li class="oc-dsi-item oc-dsi-(\w+)">(.*?)</li>', card):
            name = re.search(r'class="oc-dsi-item-name">(.*?)(?:<span class="oc-dsi-sr-only">|</span> <span class="oc-dsi-status)', body)
            if not name:
                continue
            st = {"on": "OPEN", "open": "OPEN", "off": "CLOSED", "closed": "CLOSED", "hold": "HOLD", "partial": "OPEN"}.get(state, _fb_state(state))
            if title == "Lifts":
                n = clean(name.group(1))
                lifts.append({"name": n, "sector": "Jahorina", "status": st, "kind": "Gondola" if "Gondola" in n else kind_of(n)})
            elif title == "Slopes":
                dot = re.search(r"oc-dsi-diff-dot-(\w+)", body)
                runs.append({"name": clean(name.group(1)), "sector": "Jahorina", "status": st,
                             "level": {"zelena": "green", "plava": "blue", "crvena": "red", "crna": "black"}.get(dot.group(1) if dot else "")})
    ts = re.search(r'oc-dsi-hero-updated.*?data-timestamp="(\d+)"', page)
    updated = dt.datetime.fromtimestamp(int(ts.group(1)), ZoneInfo(src["tz"])).isoformat() if ts else None
    return lifts, runs, updated, None


def p_bansko(src):
    """Bansko's "Ski lifts and slopes" panel: after an h3 for lifts and one for slopes, rows of
    span.image (lift_cabina / lift_4 / lift_6 / lift_kotva... icons), span.title and span.status (open.png / close.png)."""
    page = re.sub(r"\s+", " ", fetch(src["url"]))
    i = page.find('<div class="lifts-menu')
    parts = re.split(r"<h3>", page[i:])
    lifts, runs = [], []
    for part in parts[1:3]:
        is_lift = "icons/lift_" in part
        for icon, name, state in re.findall(r'icons/([\w-]+)\.png"></span> <span class="title">([^<]+)</span> <span class="status"><img[^>]*icons/(\w+)\.png', part):
            st = {"open": "OPEN", "close": "CLOSED", "closed": "CLOSED"}.get(state, "UNKNOWN")
            if is_lift:
                kind = {"lift_cabina-01": "Gondola", "lift_kotva_panica-01": "Drag lift"}.get(icon) or ("Chairlift" if icon.startswith("lift_") else "Lift")
                lifts.append({"name": clean(name), "sector": "Bansko", "kind": kind, "status": st})
            elif not icon.endswith("road"):
                runs.append({"name": clean(name), "sector": "Bansko", "level": None, "status": st})
    return lifts, runs, None, None


def p_kranjska(src):
    """Kranjska Gora's "Naprave in proge" page: div.lift rows, a spinning icon (fa-spin) for a running lift.
    Runs only as a count there, so no run list."""
    page = fetch(src["url"])
    lifts = [{"name": clean(n), "sector": "Kranjska Gora", "kind": kind_of(clean(n)), "status": "OPEN" if "fa-spin" in icon else "CLOSED"}
             for icon, n in re.findall(r'<div class="lift"><i class="([^"]*)"></i>([^<]+)</div>', page)]
    return lifts, NONE, None, None


def p_srbije(src):
    """Skijališta Srbije (state operator) "lifts and slopes" page: Drupal views tables after h3 "Installations"
    (title, field-tip-icare, field-u-funkciji Da/Ne, changed "24.12. 15:27") and "Ski slopes" (title,
    field-tezina Laka/Srednja/Teška, field-prohodna Da/Ne, changed). The newest "changed" is the update time."""
    page = re.sub(r"\s+", " ", fetch(src["url"]))
    cell = lambda row, f: (lambda m: clean(m.group(1)) if m else "")(re.search(rf'views-field-{f}"> (.*?)</td>', row))
    lifts, runs, stamps = [], [], []
    now = dt.datetime.now(ZoneInfo(src["tz"]))
    for part in page.split("<h3>")[1:]:
        title = part[:part.find("<")]
        if title not in ("Installations", "Ski slopes"):
            continue
        for row in re.findall(r"<tr class=\"(?:odd|even)[^\"]*\">(.*?)</tr>", part.split("</table>")[0]):
            name = cell(row, "title")
            ch = re.match(r"(\d{1,2})\.(\d{1,2})\. (\d{1,2}):(\d{2})", cell(row, "changed"))
            if ch:
                y = now.year - (1 if int(ch.group(2)) > now.month else 0)
                stamps.append(local_iso(y, ch.group(2), ch.group(1), ch.group(3), ch.group(4), src["tz"]))
            if title == "Installations":
                yes = cell(row, "field-u-funkciji")
                typ = cell(row, "field-tip-icare")
                kind = {"ski lift": "Drag lift", "gondola": "Gondola", "šestosed": "Detachable chairlift", "četvorosed": "Chairlift",
                        "dvosed": "Chairlift", "trosed": "Chairlift", "pokretna traka": "Magic carpet"}.get(typ.lower()) or kind_of(typ)
                lifts.append({"name": name, "sector": src["resort"], "kind": kind, "status": "OPEN" if yes == "Da" else "CLOSED"})
            else:
                lvl = cell(row, "field-tezina").lower()
                runs.append({"name": f"{name} {cell(row, 'field-oznaka')}".strip(), "sector": src["resort"],
                             "level": "blue" if lvl == "laka" else "black" if lvl == "teška" else "red" if lvl else None,
                             "status": "OPEN" if cell(row, "field-prohodna") == "Da" else "CLOSED"})
    return lifts, runs, max(stamps) if stamps else None, None


def p_kope(src):
    """Kope's skiing page: one block per lift (data-lift-id), button title = name, then a span with the type
    (Towlift / Chairlift) and the status text (Open / Closed). Slopes are loaded by script, so no run list."""
    page = re.sub(r"\s+", " ", re.sub(r"<svg.*?</svg>", "", fetch(src["url"]), flags=re.S))
    lifts = []
    for block in page.split('data-lift-id="')[1:]:
        m = re.search(r'title="([^"]+)">[^<]*</button><span[^>]*>([^<]+)</span>.*?leading-none">([^<]+)</div>', block)
        if not m:
            continue
        typ, state = clean(m.group(2)), clean(m.group(3)).lower()
        lifts.append({"name": clean(m.group(1)), "sector": src["resort"],
                      "kind": {"towlift": "Drag lift", "chairlift": "Chairlift"}.get(typ.lower()) or kind_of(typ),
                      "status": "OPEN" if state.startswith("open") else "CLOSED" if state.startswith("closed") else "HOLD" if "hold" in state else "UNKNOWN"})
    return lifts, NONE, None, None


def p_chabanon(src):
    """Chabanon's "Infos pistes" article: rows of three cells, a type icon (teleski / telesiege / tapis /
    piste-<colour> / luge), the name, and a status icon (Piste-ouverte / Piste-ferme / Piste-en-cours / ...)."""
    page = re.sub(r"\s+", " ", fetch(src["url"]))
    states = {"piste-ouverte": "OPEN", "piste-ferme": "CLOSED", "piste-en-cours": "IN_PREVISION", "piste-hors-periode": "OUT_OF_PERIOD"}
    lifts, runs = [], []
    for m in re.finditer(r'/(teleski|telesiege|tapis[\w-]*|piste-(?:verte|bleue?|rouge|noire))\.png"', page, re.I):
        nxt = re.search(r'<img [^>]*src="[^"]*/([\w-]+)\.png"', page[m.end():m.end() + 1500])
        if not nxt or nxt.group(1).lower() not in states:
            continue
        name = re.search(r"<p[^>]*>(.*?)</p>", page[m.end():m.end() + nxt.start()])
        if not name or not clean(name.group(1)):
            continue
        icon, st = m.group(1).lower(), states[nxt.group(1).lower()]
        if icon.startswith("piste-"):
            runs.append({"name": clean(name.group(1)), "sector": src["resort"], "status": st,
                         "level": {"verte": "green", "bleu": "blue", "bleue": "blue", "rouge": "red", "noire": "black"}.get(icon[6:])})
        else:
            lifts.append({"name": clean(name.group(1)), "sector": src["resort"], "status": st,
                          "kind": {"teleski": "Drag lift", "telesiege": "Chairlift"}.get(icon, "Magic carpet")})
    return lifts, runs, None, None


def p_fb_multi(src):
    """Several sources read as one resort (an umbrella ski area): each part's items keep their sector,
    or get the part's name as sector when the part has a single sector."""
    lifts, runs, station = [], [], None
    for part in src["parts"]:
        sub = {**SOURCES[part]} if isinstance(part, str) else part
        l, r, _, s = PROVIDERS[sub["provider"]](sub)
        several = len({y.get("sector") for y in l or []}) > 1
        for x in (l or []) + (r if r not in (None, NONE) else []):
            x["sector"] = x.get("sector") if several else sub["resort"]
        lifts += l or []
        runs += r if r not in (None, NONE) else []
        if s:
            station = {"open": (station or {}).get("open", False) or s.get("open"), "hours": (station or {}).get("hours") or s.get("hours")}
        time.sleep(2)
    return lifts, runs, None, station


PROVIDERS.update({"lesorres": p_lesorres, "borovets": p_borovets, "fb_multi": p_fb_multi,
                  "pralognan": p_pralognan, "gerardmer": p_gerardmer, "ingenie": p_ingenie, "infomontagne": p_infomontagne, "gresse": p_gresse, "jahorina": p_jahorina, "bansko": p_bansko, "kranjska": p_kranjska, "srbije": p_srbije, "kope": p_kope, "chabanon": p_chabanon})

SOURCES.update({
    # Lumiplan interactive maps / reports that the resorts' own pages embed
    "paradiski": {"resort": "Paradiski", "provider": "lumiplay", "operator": "Paradiski (Lumiplan)", "map": "Paradiski", "tz": FB_FR,
                  "url": "https://www.lesarcs.com/fr/les-arcs-en-direct"},
    "les-7-laux": {"resort": "Les 7 Laux", "provider": "lumiplay", "operator": "Les 7 Laux (Lumiplan)", "map_id": "957de085-2374-467f-9e43-e201be02fc12", "tz": FB_FR,
                   "url": "https://www.les7laux.com/hiver/ski-alpin-nordique-autres-glisses/ski/plan-des-pistes/", "host": "public.lumiplay.link"},
    "la-bresse-hohneck": {"resort": "La Bresse - Hohneck", "provider": "lumiplay", "operator": "La Bresse Hohneck, Labellemontagne (Lumiplan)",
                          "map_id": "ce6e6eaa-c427-4b57-91a9-85ce91a53bd2", "tz": FB_FR, "url": "https://labresse.labellemontagne.com/fr/ouverture-des-pistes/", "host": "public.lumiplay.link"},
    "metabief": {"resort": "Metabief - Mont d'or", "provider": "lumiplay", "operator": "Métabief (Lumiplan)", "map_id": "f1737561-56e1-4857-ad93-45a0cbf6828f", "tz": FB_FR,
                 "url": "https://www.station-metabief.com/fr/domaine", "host": "public.lumiplay.link"},
    "super-besse": {"resort": "Super Besse", "provider": "lumiplay", "operator": "Super-Besse (Lumiplan)", "map": "Super-Besse", "tz": FB_FR,
                    "url": "https://superbesse.com/domaine-skiable/", "host": "public.lumiplay.link"},
    "chamonix-balme": {"resort": "Balme - Vallorcine", "provider": "lumiplay", "operator": "Compagnie du Mont-Blanc (Lumiplan)", "map": "chamonix_balme_hiver", "tz": FB_FR,
                       "url": "https://www.chamonix.com/infos-live", "host": "public.lumiplay.link"},
    "chamonix-grands-montets": {"resort": "Les Grands Montets", "provider": "lumiplay", "operator": "Compagnie du Mont-Blanc (Lumiplan)", "map": "chamonix_grands-montets_hiver",
                                "tz": FB_FR, "url": "https://www.chamonix.com/infos-live", "host": "public.lumiplay.link"},
    "portes-du-mont-blanc": {"resort": "Les Portes du Mont-Blanc", "provider": "lumiplay_report", "operator": "Les Portes du Mont-Blanc (Lumiplan)",
                             "report": "03b3bf91-f02a-4f8c-8f94-ea65a1f0e5c3", "tz": FB_FR, "host": "public.lumiplay.link",
                             "url": "https://www.lesportesdumontblanc.fr/hiver/infoneige-portes-du-mont-blanc/"},
    "le-lioran": {"resort": "Le Lioran", "provider": "lumiplay_report", "operator": "Le Lioran (Lumiplan)", "report": "bb959563-67e1-4bfc-9bcd-2f9427ddb51c", "tz": FB_FR,
                  "url": "https://www.lelioran.com/hiver/bulletin-meteo-douverture-du-domaine/", "host": "public.lumiplay.link"},
    # Lumiplan's snow bulletin (the resort page embeds or links bulletinv3.lumiplan.pro/bulletin.php?station=...)
    **_fb_lumi("bernex", "Bernex", "bernex", "https://www.bernexstation.fr/fr/horaires-ouverture-hiver"),
    **_fb_lumi("le-seignus", "Val d'Allos - Le Seignus", "seignus", "https://www.seignus-allos.fr/fr/", "Le Seignus (Lumiplan)"),
    **_fb_lumi("monts-jura", "Lélex", "monts-jura", "https://www.paysdegex-montsjura.com/station-monts-jura/se-preparer/bulletin-neige-ouvertures-des-pistes/", "Station des Monts Jura (Lumiplan)"),
    **_fb_lumi("lans-en-vercors", "Montagnes de Lans", "lans-en-vercors", "https://www.vercors-experience.com/infos-pistes-ouverture-enneigement-lans-en-vercors.html"),
    **_fb_lumi("autrans-meaudre", "Domaine Autrans - Méaudre", "autrans-meaudre", "https://station.autrans-meaudre.fr/fr/meteoinfos-neige-ouverture/"),
    **_fb_lumi("font-d-urle", "Font d'Urle Chaud Clapier", "font-d-urle", "https://www.lesstationsdeladrome.fr/ouverture/", "Les stations de la Drôme (Lumiplan)"),
    **_fb_lumi("valberg", "Domaine skiable Valberg", "valberg", "https://bulletinv3.lumiplan.pro/bulletin.php?station=valberg&lang=fr&isSoir=false", "Valberg (Lumiplan)"),
    **_fb_lumi("le-sauze", "Le Sauze 1400 / Le Super-Sauze 1700", "sauze", "https://www.sauze.com/ski/bulletin-neige/", "Le Sauze (Lumiplan)", sectors=["Sauze", "Super-Sauze"]),
    **_fb_lumi("la-norma", "La Norma", "la-norma", "https://www.la-norma.ski/meteo-et-etat-des-pistes/"),
    **_fb_lumi("valfrejus", "Valfréjus", "valfrejus", "https://www.valfrejus.ski/meteo-etat-des-pistes/"),
    **_fb_lumi("aussois", "Aussois", "aussois", "https://bulletinv3.lumiplan.pro/bulletin.php?station=aussois&lang=fr&isSoir=false"),
    **_fb_lumi("bonneval-sur-arc", "Bonneval-sur-Arc", "bonneval-sur-arc", "https://bulletinv3.lumiplan.pro/bulletin.php?station=bonneval-sur-arc&lang=fr&isSoir=false"),
    **_fb_lumi("thollon", "Thollon-les-Mémises", "thollon", "https://bulletinv3.lumiplan.pro/bulletin.php?station=thollon&lang=fr&isSoir=false"),
    **_fb_lumi("laguiole", "Laguiole", "laguiole", "https://www.tourisme-en-aubrac.com/neige/station-de-laguiole/enneigement/"),
    **_fb_lumi("queyras-molines", "Queyras - Molines/Saint-Véran", "queyras", "https://bulletinv3.lumiplan.pro/bulletin.php?station=queyras&lang=fr&isSoir=false",
               "Queyras (Lumiplan)", sectors=["Molines / Saint-Véran", "Molines / Saint-Véran Alpin"]),  # " Alpin" since 31 Dec 2026
    **_fb_lumi("queyras-abries", "Queyras - Haut-Guil (Abriès)", "queyras", "https://abries-queyras.com/pistes-abries.html", "Queyras (Lumiplan)", sectors=["Abriès", "Abriès Alpin"]),
    # Umbrella areas made of resorts above
    "haute-maurienne-vanoise": {"resort": "Espace Haute Maurienne Vanoise", "provider": "fb_multi", "operator": "Haute Maurienne Vanoise (Lumiplan)", "tz": FB_FR,
                                "url": "https://bulletinv3.lumiplan.pro/bulletin.php?station=aussois&lang=fr&isSoir=false", "host": "bulletinv3.lumiplan.pro",
                                "parts": ["aussois", "bonneval-sur-arc", "valfrejus", "la-norma"]},
    "espace-lumiere": {"resort": "Espace Lumière", "provider": "fb_multi", "operator": "Espace Lumière (Lumiplan)", "tz": FB_FR, "host": "bulletinv3.lumiplan.pro",
                       "url": "https://bulletinv3.lumiplan.pro/bulletin.php?station=val-d-allos&lang=fr&isSoir=false", "parts": [{"resort": "La Foux d'Allos", "provider": "lumiplan_bulletin", "station": "val-d-allos"}, "le-seignus"]},
    **_fb_lumi("praz-de-lys-sommand", "Praz de Lys Sommand", "praz-lys-sommand", "https://www.prazdelys-sommand.com/explorer/la-station/le-domaine-skiable/infos-pistes/"),
    # Ingénie's snow module on the tourist office's site
    "hirmentaz": {"resort": "Hirmentaz - Les Habères", "provider": "ingenie", "operator": "Bellevaux-Hirmentaz / Les Habères (Ingénie)", "tz": FB_FR,
                  "url": "https://www.alpesduleman.com/bulletin-neige-hirmentaz.html"},
    # Resort pages read directly
    "chabanon": {"resort": "Chabanon", "provider": "chabanon", "operator": "Chabanon (Selonnet)", "tz": FB_FR,
                 "url": "https://www.selonnetchabanon-tourisme.fr/article-infos-pistes.563543.40147.html"},
    "kope": {"resort": "Kope", "provider": "kope", "operator": "Kope", "tz": "Europe/Ljubljana", "url": "https://www.kope.si/en/skiing"},
    "kopaonik": {"resort": "Kopaonik", "provider": "srbije", "operator": "Skijališta Srbije", "tz": "Europe/Belgrade",
                 "url": "https://www.skijalistasrbije.rs/en/lifts-and-slopes-kopaonik"},
    "bansko": {"resort": "Bansko", "provider": "bansko", "operator": "Bansko (Yulen)", "tz": "Europe/Sofia",
               "url": "https://www.banskoski.com/en/page/lifts-and-ski-slopes"},
    "kranjska-gora": {"resort": "Kranjska Gora", "provider": "kranjska", "operator": "RTC Žičnice Kranjska Gora", "tz": "Europe/Ljubljana",
                      "url": "https://www.ski-kranjska-gora.com/sl/zima/naprave-in-proge"},
    "jahorina": {"resort": "Jahorina olimpijski centar", "provider": "jahorina", "operator": "OC Jahorina", "tz": "Europe/Sarajevo",
                 "url": "https://www.oc-jahorina.com/en/ski-info/"},
    "gresse-en-vercors": {"resort": "Gresse en Vercors", "provider": "gresse", "operator": "Gresse-en-Vercors", "tz": FB_FR,
                          "url": "https://gresse-en-vercors.fr/ouverture-des-pistes-ski-alpin-hauteur-de-neige/"},
    "le-collet": {"resort": "Le Collet d'Allevard", "provider": "infomontagne", "operator": "Le Collet d'Allevard", "tz": FB_FR,
                  "url": "https://infomontagne.les7laux.com/infos-pistes-collet.php"},
    "pralognan": {"resort": "Pralognan-la-Vanoise", "provider": "pralognan", "operator": "Pralognan-la-Vanoise", "tz": FB_FR,
                  "url": "https://www.pralognan.com/remontees-mecaniques/"},
    "gerardmer": {"resort": "Gérardmer", "provider": "gerardmer", "operator": "Gérardmer Ski", "tz": FB_FR,
                  "url": "https://www.gerardmer-ski.com/fr/meteo-enneigement?hiver=1"},
    "borovets": {"resort": "Borovets", "provider": "borovets", "operator": "Borovets", "tz": "Europe/Sofia",
                 "url": "https://www.borovets-bg.com/en/information/lifts-status"},
    "les-orres": {"resort": "Les Orres", "provider": "lesorres", "operator": "Les Orres", "tz": FB_FR,
                  "url": "https://www.lesorres.com/infos-pratiques/infos-neige-et-ouverture-des-pistes"},
})
