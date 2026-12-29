# Japan, north half (Hokkaido, Tohoku, Niigata, Nagano north, Gunma, Tochigi): sources and providers.
# Runs inside tools/lift_status.py (see README.md here): fetch, clean, kind_of, local_iso, NONE, SOURCES, PROVIDERS.

# Japanese and yukiyama status words -> app status. Checked in this order: the first word found wins.
JP_STATUS = [("OPERATION_TEMPORARILY_SUSPENDED", "HOLD"), ("TODAY_CLOSED", "CLOSED"), ("OUT_OF_SEASON", "OUT_OF_PERIOD"),
             ("SCHEDULED", "IN_PREVISION"), ("STANDBY", "IN_PREVISION"), ("STAND-BY", "IN_PREVISION"), ("WAIT", "IN_PREVISION"),
             ("INVESTIGAT", "HOLD"), ("TEMPORAR", "HOLD"), ("SLOW", "OPEN"),
             ("SUSPENDED", "CLOSED"), ("PREPARING", "IN_PREVISION"), ("OPERATING", "OPEN"), ("RUNNING", "OPEN"),
             ("CLOSED", "CLOSED"), ("CLOSE", "CLOSED"), ("OPEN", "OPEN"),
             ("営業終了", "CLOSED"), ("本日終了", "CLOSED"), ("運転終了", "CLOSED"), ("運行終了", "CLOSED"), ("終了", "CLOSED"),
             ("一時停止", "HOLD"), ("一時運休", "HOLD"), ("待機", "HOLD"), ("調査中", "HOLD"), ("見合わせ", "HOLD"), ("停止中", "HOLD"),
             ("運休", "CLOSED"), ("休止", "CLOSED"), ("クローズ", "CLOSED"), ("閉鎖", "CLOSED"), ("滑走不可", "CLOSED"), ("営業休止", "CLOSED"),
             ("シーズン終了", "OUT_OF_PERIOD"), ("期間外", "OUT_OF_PERIOD"), ("営業期間外", "OUT_OF_PERIOD"),
             ("運行待ち", "IN_PREVISION"), ("準備中", "IN_PREVISION"), ("運行予定", "IN_PREVISION"), ("営業予定", "IN_PREVISION"), ("オープン予定", "IN_PREVISION"),
             ("減速", "OPEN"), ("随時", "OPEN"), ("運行中", "OPEN"), ("運転中", "OPEN"), ("営業中", "OPEN"), ("オープン", "OPEN"), ("滑走可", "OPEN"), ("一部滑走", "OPEN"),
             ("○", "OPEN"), ("◯", "OPEN"), ("〇", "OPEN"), ("●", "OPEN"), ("×", "CLOSED"), ("✕", "CLOSED"), ("△", "IN_PREVISION")]
JP_LEVEL = [("最上級", "black"), ("上級", "black"), ("中級", "red"), ("初級", "green"), ("初心者", "green"), ("ツリーラン", "route"),
            ("expert", "black"), ("advanced", "black"), ("intermediate", "red"), ("beginner", "green")]


def jp_status(text, default="UNKNOWN"):
    t = html.unescape(re.sub(r"<[^>]+>", " ", text or "")).upper()
    for w, st in JP_STATUS:
        if w in t:
            return st
    return default


def jp_level(text):
    t = (text or "").lower()
    for w, lv in JP_LEVEL:
        if w in t:
            return lv
    return None


def jp_kind(name):
    if re.search(r"ropeway|ロープウ[ェエ]イ?", name or "", re.I):
        return "Cable car"
    if re.search(r"escalator|エスカレーター|ムービング|コンベア|ベルト|スノーエスカ|マジックカーペット", name or "", re.I):
        return "Magic carpet"
    if re.search(r"キャビン|ゴンドラ", name or ""):
        return "Gondola"
    k = kind_of(name)
    return "Chairlift" if k == "Lift" and re.search(r"lift|リフト|ﾘﾌﾄ", name, re.I) else k


def _iso_from(text, tz):
    """The first 'YYYY/MM/DD HH:MM' (any of / - . 年月日 separators) in text, as ISO in tz."""
    m = re.search(r"(20\d\d)(?:\s*[/.\-年]\s*|\s+)(\d{1,2})(?:\s*[/.\-月]\s*|\s+)(\d{1,2})\s*日?[^\d]{0,12}?(\d{1,2})\s*[:時]\s*(\d{2})", text or "")
    return local_iso(*m.groups(), tz) if m else None


def p_yukiyama_full(src):
    """yukiyama's public web API (the one the resort's own widget calls), lifts and courses.
    `area` is the ski area id the resort's page passes to it; `skip` lift ids the page leaves out."""
    lifts, runs, stamps, skip = [], [], [], set(src.get("skip", []))
    for n, kind in enumerate(("lift", "course")):
        if n:
            time.sleep(2)
        body = fetch(f"https://web-api.yukiyama.biz/web-api/latest-facility/backward?facilityType={kind}&lang={src.get('lang', 'en')}&skiareaId={src['area']}", raw=True)
        for r in json.loads(body)["results"]:
            if r.get("id") in skip:
                continue
            st = jp_status(r.get("status"))
            if st == "UNKNOWN":
                print(f"  yukiyama: unseen status {r.get('status')!r}", file=sys.stderr)
            if kind == "lift":
                lifts.append({"name": clean(r["name"]), "sector": None, "kind": jp_kind(r["name"]), "status": st})
            else:
                runs.append({"name": clean(r["name"]), "sector": None, "level": None, "status": st})
            if r.get("updateDate"):
                stamps.append(r["updateDate"])
    if not lifts:
        raise ValueError("yukiyama returned no lifts")
    updated = max(stamps) if stamps else None
    if updated:
        updated = dt.datetime.fromisoformat(updated.replace("Z", "+00:00")).replace(microsecond=0).isoformat()
    return lifts, runs or NONE, updated, None


def p_jprx(src):
    """A Japanese resort's own lift page, read with a row pattern. `lift_rx` / `run_rx`: regexes with named
    groups name, status and optionally level / sector; `lift_cut` / `run_cut`: (start, end) strings that bound
    the part of the page each list sits in; `status_map` / `level_map`: page words or classes to app values
    (else the Japanese words in JP_STATUS / JP_LEVEL); `run_url`: another page for the runs; `hours_open`: today's hours in the status cell mean running; `upd_rx`: a pattern whose first match holds the report time; `follow_rx`: the report is a dated page, found as
    group 1 of this pattern's first match on `url` (the home page that links today's report)."""
    page = fetch(src.get("data") or src["url"])
    if src.get("follow_rx"):
        m = re.search(src["follow_rx"], page)
        if not m:
            raise ValueError("no link to today's report on the page")
        time.sleep(2)
        page = fetch(html.unescape(m.group(1)))
    out = {}
    for kind in ("lift", "run"):
        rx = src.get(kind + "_rx")
        if not rx:
            out[kind] = NONE
            continue
        part = fetch(src[kind + "_url"]) if src.get(kind + "_url") else page
        cut = src.get(kind + "_cut")
        if cut:
            a = part.find(cut[0])
            if a < 0:
                raise ValueError(f"marker {cut[0]!r} not on the page")
            part = part[a:]
            b = part.find(cut[1], len(cut[0])) if cut[1] else -1
            part = part[:b] if b > 0 else part
        items = []
        for m in re.finditer(rx, part, re.S):
            g = m.groupdict()
            name = clean(g["name"])
            if not name:
                continue
            raw = (g.get("status") or "").strip()
            st = src["status_map"].get(raw) if raw in src.get("status_map", {}) else jp_status(raw)
            if st == "UNKNOWN" and src.get("hours_open") and re.search(r"\d{1,2}\s*[:：]\s*\d{2}", raw):
                st = "OPEN"  # the page lists today's hours for a running lift and a mark for a stopped one
            item = {"name": name, "sector": clean(g.get("sector")) or src.get("sector"), "status": st}
            if kind == "lift":
                item["kind"] = jp_kind(name)
            else:
                lv = (g.get("level") or "").strip()
                item["level"] = src["level_map"].get(lv) if lv in src.get("level_map", {}) else jp_level(lv)
            items.append(item)
        if not items:
            raise ValueError(f"no {kind}s on the page")
        out[kind] = items
    updated = None
    if src.get("upd_rx"):
        m = re.search(src["upd_rx"], page, re.S)
        updated = _iso_from(" ".join(x for x in m.groups() if x) if m and m.groups() else (m.group(0) if m else ""), src["tz"])
    return out["lift"], out["run"], updated, None


def p_rusutsu(src):
    """Rusutsu's own lift & trail JSON (what its lift-and-trail-status page loads)."""
    d = json.loads(fetch("https://rusutsu.com/assets/partial/ajax/trail-and-lift/get-front.php"))
    lifts = [{"name": clean(x["nm"]), "sector": None, "kind": jp_kind(x["nm"]), "status": jp_status(x.get("stat"))} for x in d["lift"]]
    secs = {"west": "West Mt.", "east": "East Mt.", "isola": "Mt. Isola"}
    runs = []
    for sec, items in (d.get("trail") or {}).items():
        for x in items:
            runs.append({"name": clean(x["nm"]), "sector": secs.get(sec, sec), "level": jp_level(x.get("lv")), "status": jp_status(x.get("stat"))})
    up = (d.get("other") or {}).get("update")
    updated = dt.datetime.fromtimestamp(int(up), ZoneInfo("Asia/Tokyo")).isoformat() if up else None
    return lifts, runs or NONE, updated, None


PROVIDERS.update({"yukiyama_full": p_yukiyama_full, "jprx": p_jprx, "rusutsu": p_rusutsu})

# Prince Snow Resorts publish yukiyama's status as an HTML table on yukiyamap.com.
YUKIYAMAP = {"lift_cut": ("LIFT CONDITION", "COURSE INFO"), "run_cut": ("COURSE INFO", None),
             "lift_rx": r'<tr><td>(?P<name>[^<]+)</td><td class="infocent (?P<status>[A-Z_]+)',
             "run_rx": r'<tr><td>(?P<name>[^<]+)</td><td class="infocent (?P<status>[A-Z_]+)',
             "upd_rx": r"(20\d\d-\d\d-\d\d \d\d:\d\d) Update"}
JT = "Asia/Tokyo"

SOURCES.update({
    "sahoro": {"resort": "Sahoro", "provider": "yukiyama_full", "operator": "Sahoro Resort (yukiyama)", "url": "https://sahoro-resort.com/", "host": "web-api.yukiyama.biz",
               "area": 381, "skip": [358, 363], "tz": JT},
    "kandatsu": {"resort": "Kandatsu Kogen Ski Resort", "provider": "yukiyama_full", "operator": "Kandatsu Kogen (yukiyama)", "url": "https://www.kandatsu.com/today/", "host": "web-api.yukiyama.biz",
                 "area": 153, "lang": "ja", "tz": JT},
    "rusutsu": {"resort": "Rusutsu Resort Ski Area", "provider": "rusutsu", "operator": "Rusutsu Resort", "url": "https://rusutsu.com/lift-and-trail-status/", "tz": JT},
    "naeba": {"resort": "Naeba Ski Resort", "provider": "jprx", "operator": "Naeba (Prince Snow Resorts)", "url": "https://yukiyamap.com/naeba/anm_map_en.php", "tz": JT, **YUKIYAMAP},
})

SOURCES.update({
    "kamui-ski-links": {"resort": "Kamui Ski Links", "provider": "jprx", "operator": "Kamui Ski Links", "url": "https://www.kamui-skilinks.com/today/", "tz": JT,
                        "lift_rx": r'data-map-id="lift-\d+" aria-label="(?P<name>[^"]+?)：(?P<status>[^"]+)"',
                        "run_rx": r'data-map-id="course-\d+" aria-label="(?P<name>[^"]+?)：(?P<status>[^"]+)"',
                        "upd_rx": r"(20\d\d\.\d\d\.\d\d \d\d:\d\d) 更新"},
})


def p_furapuri(src):
    """Furano (Prince) snow report app's data.json: status 0 runs in its hours, 1 closed, 2 wind, 3 failure, 4 maintenance."""
    d = json.loads(fetch(src["url"].rstrip("/") + "/data.json"))
    now = dt.datetime.now(ZoneInfo(src["tz"]))
    hm = now.hour * 100 + now.minute
    lifts = []
    for x in d["lgrs"]:
        st = {0: "OPEN", 1: "CLOSED", 2: "HOLD", 3: "HOLD", 4: "CLOSED"}.get(x.get("status"), "UNKNOWN")
        if st == "OPEN":
            spans = [h for h in re.sub(r"<br\s*/?>", "", x.get("operating_hours") or "").replace(":", "").split("\n") if h.strip()]
            inside = not spans or any(int(a) <= hm <= int(b) for a, b in (re.findall(r"(\d+)\s*-\s*(\d+)", h)[0] for h in spans if re.search(r"\d+\s*-\s*\d+", h)))
            st = "OPEN" if inside else "CLOSED"
        name = clean(x.get("name_en") or x["name"])
        lifts.append({"name": name, "sector": clean(x.get("zone")), "kind": jp_kind(name + " " + x["name"]), "status": st})
    # The report carries only its date, not a time, so updated stays empty.
    return lifts, NONE, None, None


PROVIDERS["furapuri"] = p_furapuri
SOURCES["furano"] = {"resort": "Furano ski resort", "provider": "furapuri", "operator": "Furano Ski Resort (Prince)", "url": "https://furapuri.com/ski/", "tz": JT}

SOURCES["sapporo-teine"] = {"resort": "Sapporo Teine", "provider": "jprx", "operator": "Sapporo Teine", "url": "https://sapporo-teine.com/snow/gelande-report", "tz": JT,
                            "lift_cut": ('id="LiftTab"', 'id="CourseTab"'), "run_cut": ('id="CourseTab"', '</section>'),
                            "lift_rx": r'list-label__title[^"]*">(?P<name>[^<]+)</p>(?:\s*<p class="list-label__text">[^<]*</p>)?\s*<p class="list-label__status[^"]*">(?P<status>.*?)</p>',
                            "run_rx": r'list-label__title[^"]*">(?P<name>[^<]+)</p>(?:\s*<p class="list-label__text">[^<]*</p>)?\s*<p class="list-label__status[^"]*">(?P<status>.*?)</p>'}

# Hoshino Resorts condition pages (Tomamu): lift names carry a state class, courses a level class and an OPEN/CLOSE text.
HOSHINO_CLS = {"is-running": "OPEN", "is-stopped": "CLOSED", "is-schedule": "IN_PREVISION", "is-survey": "HOLD", "is-temp": "HOLD", "is-close": "CLOSED"}
SOURCES["tomamu"] = {"resort": "Tomamu Ski Resort", "provider": "jprx", "operator": "Hoshino Resorts Tomamu", "url": "https://www.snowtomamu.jp/winter/en/ski/ski-slope/condition/", "tz": JT,
                     "lift_rx": r'<div class="lift-name \w+ (?P<status>is-[\w-]+)">(?P<name>[^<]+)</div>', "status_map": HOSHINO_CLS,
                     "run_rx": r'tooltip-box tooltip-c\d+ (?P<level>lv\d+) is-[\w-]+">\s*<div class="tooltip-box-title">(?P<name>[^<]+)</div>\s*<div class="tooltip-box-p">(?P<status>[^<]*)',
                     "level_map": {"lv00": "green", "lv01": "green", "lv02": "red", "lv03": "black"},
                     "upd_rx": r"(20\d\d\.\d\d\.\d\d \d\d:\d\d) update"}

SOURCES["kiroro"] = {"resort": "Kiroro Resort", "provider": "jprx", "operator": "Kiroro Resort", "url": "https://www.kiroro.co.jp/dashboard/", "tz": JT,
                     "lift_cut": ("<h6>LIFT STATUS", "<h6>COURSE STATUS"), "run_cut": ("<h6>COURSE STATUS", "<h6>KIRORO SNOW WORLD"),
                     "lift_rx": r'<tr><td>(?P<name>[^<]+)</td><td data-lift-id="\d+">(?P<status>[^<]+)</td></tr>',
                     "run_rx": r'<tr><td>(?P<name>[^<]+)</td><td>(?P<status>[^<]+)</td></tr>'}

SOURCES["sapporo-moiwa"] = {"resort": "Sapporo Moiwayama", "provider": "jprx", "operator": "Sapporo Moiwayama (Rinyu Kanko)", "url": "https://sapporo-moiwa.jp/skiareainformation/", "tz": JT,
                            "lift_cut": ("<body", 'id="course-conditions"'), "run_cut": ('id="course-conditions"', "</section>"),
                            "lift_rx": r'<p class="left">(?P<name>[^<]+)</p>\s*<p class="time">[^<]*</p>\s*<p class="right">(?P<status>[^<]+)</p>',
                            "run_rx": r'<p class="left"><span class="(?P<level>\w+)">[^<]*</span>(?P<name>[^<]+)</p>\s*<p class="right">(?P<status>[^<]+)</p>',
                            "level_map": {"black": "black", "red": "red", "green": "green", "blue": "blue"}}

SOURCES["moya-hills"] = {"resort": "Moya Hills", "provider": "jprx", "operator": "Moya Hills", "url": "https://www.moyahills.jp/", "tz": JT,
                         "lift_rx": r'<span style="color: #ffffff;"><strong>\s*(?:[①-⑳]\s*)(?P<name>[^<]+)</strong></span></td>\s*<td[^>]*>(?P<status>[^<]*)</td>',
                         "run_rx": r'<span style="color: #ffffff;"><strong>\s*(?P<name>[^<①-⑳]*(?:ゲレンデ|コース))\s*</strong></span></td>\s*<td[^>]*>(?P<status>[○◯×△])</td>'}

SOURCES["okunakayama"] = {"resort": "Okunakayamakogen Ski Area", "provider": "jprx", "operator": "Okunakayama Kogen", "url": "https://www.okunakayamakogen.jp/winter-season/lift-status/", "tz": JT,
                          "lift_cut": ("lift-jokyo-table", "<h3>コース名"), "run_cut": ("<h3>コース名", "</article>"), "hours_open": True,
                          "lift_rx": r"<tr><t[hd]>(?P<name>[^<]+)</t[hd]><td>(?P<status>[^<]+)</td></tr>",
                          "run_rx": r"<tr><th>(?P<name>[^<]+)</th><td>(?P<status>[^<]+)</td></tr>",
                          "upd_rx": r"(20\d\d/\d+/\d+\s*\d+時\d+分)\s*現在"}

# Appi: the status map's lift images end in _o (running), _w (scheduled), _s (stopped), _e (ended for the day).
SOURCES["appi"] = {"resort": "Appi Kogen Ski Resort", "provider": "jprx", "operator": "APPI Snow Mountain Resort", "url": "https://www.appi.co.jp/snow-mountain-resort/info/", "tz": JT,
                   "lift_rx": r'lift/\d+_(?P<status>\w+)\.gif[^>]*alt="(?P<name>[^"]+)"',
                   "status_map": {"o": "OPEN", "w": "IN_PREVISION", "s": "CLOSED", "e": "CLOSED"}}

SOURCES["amihari"] = {"resort": "Amihari Onsen Ski Resort", "provider": "jprx", "operator": "Kyukamura Iwate-Amihari-Onsen", "url": "https://qkamura.or.jp/iwate/ski/", "tz": JT,
                      "lift_cut": ('tbl_movement_info box_l', '</table>'), "run_cut": ('tbl_movement_info box_r', '</table>'),
                      "lift_rx": r"<th>(?P<name>(?!表示)[^<]+)</th>\s*<td>\s*(?P<status>[〇○◯△×])",
                      "run_rx": r"<th>(?P<name>[^<]+)</th>\s*<td>\s*(?P<status>[〇○◯△×])"}

SOURCES["iwate-kogen"] = {"resort": "Iwate Kogen Snow Park", "provider": "jprx", "operator": "Iwate Kogen Snow Park", "url": "https://iwatekogen.jp/gelande/", "tz": JT,
                          "lift_rx": r'<td class="title lift[^"]*">(?P<name>[^<]+)</td>\s*<td>[^<]*</td>\s*<td>(?P<status>[^<]*)</td>',
                          "run_rx": r'<td class="title">(?P<name>[^<]+)</td>\s*<td class="\w*">(?P<level>[^<]*)</td>\s*<td>(?P<status>[^<]*)</td>'}

SOURCES["tazawako"] = {"resort": "Tazawako Ski Resort", "provider": "jprx", "operator": "Tazawako Ski Resort", "url": "https://www.tazawako-ski.com/", "tz": JT,
                       "lift_rx": r'<div class="box01_c_l">(?P<name>[^<]+)</div>\s*<div class="box01_c_c">(?P<status>[^<]*</div>\s*<div class="box01_c_r">[^<]*)</div>',
                       "run_rx": r'<div class="box01_inner02_box01_contents_l">(?P<name>[^<]+)</div>\s*<div class="box01_inner02_box01_contents_r">(?P<status>[^<]*)</div>'}

SOURCES["onikobe"] = {"resort": "Onikobe Ski Area", "provider": "jprx", "operator": "Onikobe Ski Area", "url": "https://www.onikoube.com/snow/lift/", "tz": JT,
                      "lift_cut": ("運行リフト", "</table>"),
                      "lift_rx": r"<tr><td>(?P<name>[^<]+)</td><td>(?P<status>[^<]+)</td>",
                      "upd_rx": r"更新日時：(20\d\d年\d+月\d+日\s*\d+:\d+)"}

SOURCES["zao-onsen"] = {"resort": "Zao Onsen Ski Resort", "provider": "jprx", "operator": "Zao Onsen Ski Resort", "url": "https://zaomountainresort.com/ropeway-lift-information/", "tz": JT,
                        "lift_rx": r'<td class="name">(?P<name>[^<]+)</td><td class="jyoko"[^>]*>(?P<status>[^<]*)</td>',
                        "run_url": "https://zaomountainresort.com/course-gelande-infomation/",
                        "run_rx": r'<td class="name">(?P<name>[^<]+)</td><td class="kahi"[^>]*>(?P<status>[^<]*)</td>'}

SOURCES["eboshi"] = {"resort": "Miyagi Zao Eboshi Resort", "provider": "jprx", "operator": "Miyagi Zao Eboshi Resort", "url": "https://eboshi.co.jp/winter/condition/", "tz": JT,
                     "lift_cut": ("<h3>リフト運行状況", "<h3>コース状況"), "run_cut": ("<h3>コース状況", "<h3>現在のゲレンデ"),
                     "lift_rx": r'<p class="txt-title">(?P<name>[^<]+?)\s*(?:<span[^>]*>[^<]*</span>\s*)?</p>\s*</div>\s*</th>\s*<td>(?P<status>[^<]*)</td>',
                     "run_rx": r'<p class="txt-title">(?P<name>[^<]+)</p>\s*</div>\s*</th>\s*<td class="rank">(?P<level>[^<]*)</td>\s*<td class="ok_ng">(?P<status>[^<]*)</td>'}


def p_gelandemap(src):
    """gelandemap.com, the interactive map some Japanese resorts embed as their lift page: the map's public
    library lists each lift with its operating status (yukiyama codes, or AUTO = by today's hours)."""
    lib = json.loads(fetch(f"https://gelandemap.com/api/public/maps/{src['map']}/library"))
    now = dt.datetime.now(ZoneInfo(src["tz"]))
    lifts, stamps = [], []
    for x in lib.get("lifts") or []:
        code = x.get("opStatus") or ""
        if code == "AUTO":
            hours = x.get("opManualHours") or {}
            a, b = (hours.get("start") or x.get("opStartTime")), (hours.get("end") or x.get("opEndTime"))
            st = "UNKNOWN"
            if a and b:
                st = "OPEN" if a <= now.strftime("%H:%M") <= b else "CLOSED"
        elif code == "OPERATION_SLOWED":
            st = "OPEN"
        else:
            st = jp_status(code)
        lifts.append({"name": clean(x["name"]), "sector": None, "kind": jp_kind(x["name"]), "status": st})
        if x.get("opUpdatedAt"):
            stamps.append(x["opUpdatedAt"])
    if not lifts:
        raise ValueError("no lifts on the map")
    updated = max(stamps) if stamps else None
    if updated:
        updated = dt.datetime.fromisoformat(updated.replace("Z", "+00:00")).replace(microsecond=0).isoformat()
    return lifts, NONE, updated, None


PROVIDERS["gelandemap"] = p_gelandemap
SOURCES["tainai"] = {"resort": "Tainai Ski and Snowboard area", "provider": "gelandemap", "operator": "Tainai Resort (gelandemap)", "url": "https://www.tainairesort.jp/skislope.html",
                     "host": "gelandemap.com", "map": "tainai", "tz": JT}

SOURCES["grandeco"] = {"resort": "Grandeco Snow Resort", "provider": "jprx", "operator": "Grandeco Snow Resort", "url": "https://grandecoresort.co.jp/snow/course/", "tz": JT,
                       "lift_cut": ("ゴンドラ・リフト状況</th>", "</table>"), "run_cut": ('<th colspan="3">コース</th>', "</table>"),
                       "lift_rx": r'<div class="label">\s*(?:<span[^>]*>[^<]*</span>)?\s*(?P<name>[^<]+)</div>\s*<div class="rightinfo">\s*<span class="time">[^<]*</span>\s*<span class="status[^"]*">(?P<status>[^<]+)</span>',
                       "run_rx": r'<div class="label[^"]*">(?P<name>[^<]+)</div>\s*<span class="status[^"]*">(?P<status>[^<]+)</span>'}

# Hoshino Resorts Nekoma Mountain (north = Nekoma, south = former Alts Bandai): map lifts carry circle/cross/triangle.
SOURCES["nekoma"] = {"resort": "Hoshino Resorts Nekoma Mountain", "provider": "jprx", "operator": "Hoshino Resorts Nekoma Mountain", "url": "https://www.nekoma.co.jp/liftguide/", "tz": JT,
                     "lift_rx": r'class="mapImage_lift [^"]*" data-id="lift_\d+" data-status="(?P<status>\w+)">\s*<div class="mapImage_liftInner c-content-block-jp"[^>]*>\s*<img[^>]*alt="(?P<name>[^"]+)"',
                     "status_map": {"circle": "OPEN", "cross": "CLOSED", "triangle": "IN_PREVISION"},
                     "run_rx": r'data-id="course_\d+" data-index="\d+">\s*<div class="statusUpper">\s*<div class="statusStat">\s*<p class="statusStat_level \w+">(?P<level>[^<]*)</p>\s*<p class="statusStat_open[^"]*">(?P<status>[^<]*)</p>.*?c-content-inline-jp">(?P<name>[^<]+)</span>'}


def p_inawashiro(src):
    """Inawashiro Snow Paradise: the JSON files its home page loads (openFlag 1/0, gerendeDiv = area)."""
    areas = {1: "Sky", 2: "Base", 3: "Minero"}
    out = []
    for n, kind in enumerate(("lift", "course")):
        if n:
            time.sleep(2)
        items = []
        for x in json.loads(fetch(f"https://www.inawashiro-ski.com/jsonData/{kind}.json")):
            st = {"1": "OPEN", "0": "CLOSED"}.get(str(x.get("openFlag")), "UNKNOWN")
            item = {"name": clean(x.get("name")), "sector": areas.get(int(x.get("gerendeDiv") or 0)), "status": st}
            item.update({"kind": jp_kind(item["name"])} if kind == "lift" else {"level": None})
            items.append(item)
        out.append(items)
    if not out[0]:
        raise ValueError("the resort publishes an empty lift list (closed or not open yet)")
    return out[0], out[1] or NONE, None, None


PROVIDERS["inawashiro"] = p_inawashiro
SOURCES["inawashiro"] = {"resort": "Inawashiro Snow Paradise", "provider": "inawashiro", "operator": "Inawashiro Snow Paradise", "url": "https://www.inawashiro-ski.com/", "tz": JT}

SOURCES["daikura"] = {"resort": "Aizu Kogen Daikura Ski Resort", "provider": "jprx", "operator": "Aizu Kogen Daikura", "url": "https://daikura.net/skislope/", "tz": JT,
                      "lift_rx": r'<th class="ico_(?:rift|snow|lift|gondola)">(?P<name>[^<]+)</th>\s*<td>[^<]*</td>\s*<td>[^<]*</td>\s*<td><img src="[^"]*/ico_(?P<status>[a-z]+)\.png"',
                      "run_rx": r'<th class="ico_\w+">(?P<name>[^<]+)</th>\s*(?:<td>[^<]*</td>\s*){4}<td>(?P<level>[^<]*)</td>\s*<td>.*?</td>\s*<td><img src="[^"]*/ico_(?P<status>[a-z]+)\.png"',
                      "status_map": {"batu": "CLOSED", "maru": "OPEN", "sankaku": "IN_PREVISION"}}

_TK = r'<span class="course-number\s*(?P<level>[\w-]*)">[^<]*</span><span>(?P<name>[^<]+)</span>\s*</span>\s*<i class="status status--(?P<status>\w+)">'
SOURCES["takatsue"] = {"resort": "Aizu Kogen Takatsue Ski Resort", "provider": "jprx", "operator": "Takatsue Ski Resort", "url": "https://www.takatsue.jp/gelande/", "tz": JT,
                       "lift_cut": ('id="lift-status"', "</footer>"), "run_cut": ("<body", 'id="lift-status"'), "lift_rx": _TK, "run_rx": _TK,
                       "status_map": {"open": "OPEN", "close": "CLOSED", "stop": "HOLD", "prep": "IN_PREVISION"},
                       "level_map": {"green": "green", "red": "red", "black": "black", "blue": "blue"}}

SOURCES["muica"] = {"resort": "Muica Snow Resort", "provider": "jprx", "operator": "Muica Snow Resort", "url": "https://www.muikamachi.com/ski/", "tz": JT, "hours_open": True,
                    "lift_rx": r'<dt class="todayBlk02__sub"><span>(?P<name>.*?)</span></dt>.*?<p class="todayBlk02__txt">(?P<status>.*?)</p>'}

SOURCES["ishiuchi"] = {"resort": "Ishiuchi Maruyama Ski Resort", "provider": "jprx", "operator": "Ishiuchi Maruyama Ski Resort", "url": "https://ishiuchi.or.jp/winter/ski/lift-course/", "tz": JT,
                       "lift_cut": ("リフト名</th>", "</table>"), "run_cut": ("コース名</th>", None),
                       "lift_rx": r'<td class="first2">(?P<name>.*?)</td><td class="center (?P<status>\w+)">',
                       "run_rx": r'<td class="center level-bg-(?P<level>\w+)">[^<]*</td><td class="first">(?P<name>[^<]+)</td><td class="center (?P<status>\w+)">',
                       "status_map": {"open": "OPEN", "close": "CLOSED", "stay": "IN_PREVISION", "stop": "HOLD"},
                       "level_map": {"green": "green", "red": "red", "black": "black", "blue": "blue", "orange": "red"}}

SOURCES["gala-yuzawa"] = {"resort": "Gala Yuzawa Snow Resort", "provider": "jprx", "operator": "Gala Yuzawa", "url": "https://gala.co.jp/winter/gelande/", "tz": JT,
                          "lift_cut": ("リフト運行予定</h3>", "</table>"), "run_cut": ("コースオープン予定</h3>", "リフト運行予定</h3>"),
                          "lift_rx": r'<td>(?P<name>[^<]+)</td>\s*<td>(?P<status>[○×△－-])</td>',
                          "run_rx": r'<td>(?P<level>[^<]*)</td>\s*<td>(?P<name>[^<]+)</td>\s*<td>(?P<status>[○×△－-])</td>',
                          "status_map": {"○": "OPEN", "×": "CLOSED", "△": "OPEN", "－": "OUT_OF_PERIOD", "-": "OUT_OF_PERIOD"}}

SOURCES["iwappara"] = {"resort": "Iwappara", "provider": "jprx", "operator": "Iwappara Ski Resort", "url": "https://iwa-ppara.com/", "tz": JT, "hours_open": True,
                       "follow_rx": r'href="(https://iwa-ppara\.com/gelandecond/\d{8}/)"',
                       "lift_cut": ("リフト運行状況", "</table>"), "run_cut": ('scope="row"', "リフト運行状況"),
                       "lift_rx": r'<tr>\s*<td>(?P<name>[^<]+)</td>\s*<td[^>]*>(?P<status>[^<]+)</td>',
                       "run_rx": r'scope="row">\d+</th>\s*<td>(?P<name>[^<]+)</td>\s*<td[^>]*>(?P<status>[^<]+)</td>'}

SOURCES["togari"] = {"resort": "Togari Onsen Ski Resort", "provider": "jprx", "operator": "Togari Onsen Ski Resort", "url": "https://togari.jp/winter/", "tz": JT,
                     "lift_cut": ("リフト運行状況</dt>", "</dl>"),
                     "lift_rx": r'<li><span>(?P<name>[^<]+)</span><em class="lift lift--\w+">(?P<status>[^<]+)</em>'}

SOURCES["itoigawa-seaside"] = {"resort": "Itoigawa Seaside Valley Ski Resort", "provider": "jprx", "operator": "Itoigawa Seaside Valley", "url": "https://seasidevalley.com/", "tz": JT,
                               "lift_cut": ('<table class="lift_table">', "</table>"),
                               "lift_rx": r'<td class="lift_name">(?P<name>[^<]+)</td>\s*<td class="lift_bg">\s*(?P<status>[〇○△×✕])',
                               "status_map": {"〇": "OPEN", "○": "OPEN", "△": "HOLD", "×": "CLOSED", "✕": "CLOSED"},
                               "upd_rx": r'リフト運行状況</p>\s*<p class="date">([^<]+)</p>'}

SOURCES["hunter-shiobara"] = {"resort": "Hunter Mountain Shiobara Ski Area", "provider": "jprx", "operator": "Hunter Mountain Shiobara", "url": "https://www.hunter.co.jp/winter/gelande/", "tz": JT,
                              "lift_rx": r'/img/lift/lg_\d+_\d+\.gif" alt="(?P<name>[^"（]+)（(?P<status>[^）"]+)）"',
                              "run_rx": r'/img/cg/cg_\d+_\d+\.png" alt="(?P<name>[^"（]+)（(?P<status>[^）"]+)）"'}

SOURCES["naspa"] = {"resort": "NASPA Ski Garden", "provider": "jprx", "operator": "NASPA New Otani", "url": "https://www.naspa.co.jp/ski/gerende/", "tz": JT,
                    "lift_rx": r'<p class="lift-name">\s*<span>(?P<name>[^<]+)</span>(?:(?!lift-item)[\s\S])*?lift-operation">\s*<img src="[^"]*/(?P<status>\w+)-ico\.svg"',
                    "run_rx": r'<span class="name">(?P<name>[^<]+)</span>\s*<span class="course-level \w+">(?P<level>[^<]*)</span>(?:(?!course-item)[\s\S])*?course-operation">\s*<img src="[^"]*/(?P<status>\w+)-ico\.svg"',
                    "status_map": {"ok": "OPEN", "pre": "IN_PREVISION", "not": "CLOSED", "end": "CLOSED"},
                    "upd_rx": r'<span class="y">(\d{4})</span>/<span class="m">(\d+)</span>/<span class="d">(\d+)</span><span class="update">(\d+:\d+)'}

SOURCES["nozawa-onsen"] = {"resort": "Nozawa Onsen", "provider": "jprx", "operator": "Nozawa Onsen Snow Resort", "url": "https://nozawaski.com/winter/course/", "tz": JT,
                           "lift_rx": r'<div class="layer_lift" id="[^"]*">\s*<span class="tip">[^<]*</span>\s*<img[^>]*src="[^"]*_(?P<status>on|off)\.gif" alt="(?P<name>[^"]+)"',
                           "run_cut": ('id="now_course"', "</section>"),
                           "run_rx": r'<td class="no_\d+">(?P<name>[^<]+)</td>\s*<td class="lift_\d+">(?P<status>[^<]*)</td>',
                           "status_map": {"on": "OPEN", "off": "CLOSED", "〇": "OPEN", "◯": "OPEN", "○": "OPEN", "△": "OPEN", "×": "CLOSED"}}

SOURCES["akakura-onsen"] = {"resort": "Akakura Onsen Ski Area", "provider": "jprx", "operator": "Akakura Onsen Ski Area", "url": "https://akakura-ski.com/gelande/", "tz": JT,
                            "lift_cut": ("リフト運行状況</th>", "</table>"), "run_cut": ("コースオープン状況</th>", "</table>"),
                            "lift_rx": r'<td class="title lift[^"]*">(?:\d+\)\s*)?(?P<name>[^<]+)</td>\s*<td>[^<]*</td>\s*<td>(?P<status>[^<]*)</td>',
                            "run_rx": r'<td class="title">(?:\d+\)\s*)?(?P<name>[^<]+)</td>\s*<td[^>]*>(?P<level>[^<]*)</td>\s*<td>(?P<status>[^<]*)</td>',
                            "status_map": {"○": "OPEN", "〇": "OPEN", "△": "OPEN", "×": "CLOSED"},
                            "upd_rx": r'<h3 class="update">UPDATE:([^<]+)</h3>'}

SOURCES["alpen-blick"] = {"resort": "Ikenotaira Onsen ALPEN BLICK Ski Resort", "provider": "jprx", "operator": "Ikenotaira Onsen Alpen Blick", "url": "https://alpenblick-resort.com/ski", "tz": JT,
                          "lift_cut": ('id="lisft"', "</table>"),
                          "lift_rx": r'</noscript>(?P<name>[^<]+)</span>(?:<span class="small">[^<]*</span>)?</th><td class="[^"]*">(?P<status>[^<]*)</td>',
                          "status_map": {"運行中": "OPEN", "運行停止": "CLOSED", "運休": "CLOSED", "準備中": "IN_PREVISION", "一時停止": "HOLD"}}

SOURCES["madarao"] = {"resort": "Madarao Kogen Mountain Resort", "provider": "jprx", "operator": "Madarao Mountain Resort", "url": "https://www.madarao.jp/ski/conditions", "tz": JT, "hours_open": True,
                      "lift_cut": ("リフト運行予定</th>", "ツリーラン・パーク情報"),
                      "lift_rx": r'<th>(?P<name>[^<]+)</th>\s*<td class="is-center">(?P<status>[\s\S]*?)</td>'}

SOURCES["hodaigi"] = {"resort": "Hodaigi Ski Resort", "provider": "jprx", "operator": "Hodaigi", "url": "https://hodaigi.jp/", "tz": JT,
                      "lift_cut": ('data-map="lift"', 'data-map="course"'), "run_cut": ('data-map="course"', None),
                      "lift_rx": r'<g data-name="(?P<name>[^"]+)" class="is-(?P<status>\w+)"',
                      "run_rx": r'<path class="is-(?P<status>\w+)" data-name="(?P<name>[^"（]+?)\s*(?P<level>最上級|上級|中級|初級)?(?:（[^"]*)?"',
                      "status_map": {"active": "OPEN", "open": "OPEN", "ready": "IN_PREVISION", "close": "CLOSED"}}

SOURCES["mt-t"] = {"resort": "Mt. T", "provider": "jprx", "operator": "Tanigawadake Ropeway", "url": "https://tanigawadake-joch.com/mt-t/conditions/", "tz": JT,
                   "lift_cut": ('id="lift"', "</table>"),
                   "lift_rx": r'<dt>(?P<name>[^<]+)</dt>\s*<dd class="(?P<status>\w+)">',
                   "status_map": {"open": "OPEN", "close": "CLOSED", "stop": "HOLD", "prep": "IN_PREVISION"}}

SOURCES["oze-iwakura"] = {"resort": "White World Oze Iwakura", "provider": "jprx", "operator": "Oze Iwakura Resort", "url": "https://www.oze-iwakura.co.jp/ski/slopeguide/today/", "tz": JT,
                          "lift_cut": ("<th>運行リフト</th>", "</table>"),
                          "lift_rx": r'<tr>\s*<th>(?P<name>[^<]+)</th>\s*<td class="is-(?P<status>\w+)">',
                          "run_rx": r'<span class="name">(?P<name>[^<]+)<span class="cd">(?P<status>[^<]+)</span>',
                          "status_map": {"yes": "OPEN", "partial": "OPEN", "no": "CLOSED", "OPEN": "OPEN", "CLOSE": "CLOSED"}}

_MN = r'<dt>(?P<name>[^<]+)</dt>\s*<dd>(?P<status>[^<]*)</dd>'
SOURCES["marunuma"] = {"resort": "Marunuma Kogen Ski Resort", "provider": "jprx", "operator": "Marunuma Kogen", "url": "https://www.marunuma.jp/winter/", "tz": JT,
                       "lift_cut": ("リフト運行状況</h3>", "コース滑走状況</h3>"), "run_cut": ("コース滑走状況</h3>", "パーク営業情報</h3>"),
                       "lift_rx": _MN, "run_rx": _MN,
                       "status_map": {"運行": "OPEN", "運休": "CLOSED", "停止": "HOLD", "準備中": "IN_PREVISION", "OPEN": "OPEN", "CLOSE": "CLOSED"}}

# Off for now: the resort publishes an empty lift list until it opens (Inawashiro), 28 Dec 2026
for _k in ('inawashiro',):
    SOURCES.pop(_k, None)

# Off for now: times out from GitHub's runners only (Gala Yuzawa), 29 Dec 2026
for _k in ('gala-yuzawa',):
    SOURCES.pop(_k, None)
