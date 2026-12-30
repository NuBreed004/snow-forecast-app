"""Japan, Honshu south of Niigata and Shikoku (lane japan-south).

Three providers:
- `yukiyama_jp`: the yukiyama web API, as a resort's own page calls it (yukiyama_api.js, or a gelandemap.com map whose
  library names `yukiyamaSkiareaId`). Like `yukiyama`, plus the course list (`runs: True`) and the Japanese names
  when the English ones are empty.
- `shigakogen`: Shiga Kogen's lift page (shigakogen.gr.jp/lift_information/) reads system.shigakogen.gr.jp/api/lift,
  one entry per ski area of the Shiga Kogen pass; `area` picks one by its `rid`.
- `jp_html`: a resort's own lift page that writes the status into its HTML. Each source gives `lifts` and `runs`:
  {"from": regex where the block starts, "to": regex where it ends, "item": regex with (?P<name>..) and (?P<st>..)}.
  The status is a Japanese word, an English class or a symbol, read by jp_status().
"""

JP_STATUS = [  # order matters: the longer or more specific word first
    (("一時運休", "一時停止", "運転見合", "見合わせ", "天候回復待", "天候待", "調整中", "待機", "△", "hold", "standby", "slow"), "HOLD"),
    (("シーズン終了", "営業期間外", "期間外", "今季終了", "今シーズン"), "OUT_OF_PERIOD"),
    (("滑走不可", "利用不可", "運休", "休止", "停止", "閉鎖", "クローズ", "営業終了", "本日終了", "貸切", "終了", "close", "stop", "×", "✕", "✖", "suspend"), "CLOSED"),
    (("準備中", "オープン予定", "予定", "preparation", "prepare", "coming", "soon"), "IN_PREVISION"),
    (("運行中", "運転中", "営業中", "運行", "営業", "滑走可", "一部滑走", "全面滑走", "オープン", "open", "operat", "○", "◯", "〇", "●"), "OPEN"),
]


def jp_status(text):
    t = clean(text or "").lower()
    if not t:
        return "UNKNOWN"
    if re.fullmatch(r"[-‐‑‒–—―ーｰ－−]+", t):  # a dash: not running today
        return "CLOSED"
    for words, st in JP_STATUS:
        if any(w in t for w in words):
            return st
    return "UNKNOWN"


def jp_kind(name):
    n = name or ""
    for words, kind in [(("ロープウェイ", "ロープウエイ"), "Cable car"), (("ゴンドラ",), "Gondola"),
                        (("高速", "フード付", "エクスプレス", "express", "Express"), "Detachable chairlift"),
                        (("スノーエスカレーター", "エスカレーター", "escalator", "Escalator", "carpet", "ムービング", "ベルト", "コンベア", "サンキッド", "SunKid", "マジック"), "Magic carpet"),
                        (("Tバー", "Ｔバー", "ロープトウ", "Jバー"), "Drag lift"),
                        (("クワッド", "ペア", "トリプル", "シングル", "リフト", "ロマンス", "6人乗", "クワッド"), "Chairlift")]:
        if any(w in n for w in words):
            return kind
    return kind_of(n)


def jp_level(text):
    t = text or ""
    if "上級" in t or "エキスパート" in t:
        return "black"
    if "中級" in t:
        return "red"
    if "初級" in t or "初心" in t:
        return "blue"
    if "パーク" in t or "park" in t.lower():
        return "park"
    return None


def p_yukiyama_jp(src):
    status = {"OPERATING": "OPEN", "OPEN": "OPEN", "RUNNING": "OPEN", "OPERATION_SLOWED": "OPEN", "TODAY_CLOSED": "CLOSED", "CLOSED": "CLOSED",
              "SUSPENDED": "CLOSED", "STOPPED": "HOLD", "OPERATION_TEMPORARILY_SUSPENDED": "HOLD", "PREPARING": "IN_PREVISION",
              "PREPARATION": "IN_PREVISION", "OUT_OF_SEASON": "OUT_OF_PERIOD"}
    base = "https://web-api.yukiyama.biz/web-api/latest-facility/backward"
    out, stamps, n = {"lift": [], "course": []}, [], 0
    for ftype in ("lift", "course") if src.get("runs") else ("lift",):
        for area, sector in src["areas"].items():
            rows = {}
            for lang in ("en", "ja"):
                if n:
                    time.sleep(2)
                n += 1
                body = fetch(f"{base}?facilityType={ftype}&lang={lang}&skiareaId={area}", raw=True)
                data = json.loads(gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body)
                for r in data["results"]:
                    rows.setdefault(r["id"], r)
                    if not rows[r["id"]].get("name"):
                        rows[r["id"]] = {**rows[r["id"]], "name": r.get("name")}
                if all(r.get("name") for r in rows.values()):
                    break
            for r in rows.values():
                st = status.get(r.get("status"), "UNKNOWN")
                if st == "UNKNOWN":
                    print(f"  yukiyama_jp: unseen status {r.get('status')!r}", file=sys.stderr)
                name = clean(r.get("name") or "")
                if ftype == "lift":
                    out["lift"].append({"name": name, "sector": sector, "kind": jp_kind(name), "status": st})
                else:
                    out["course"].append({"name": name, "sector": sector, "level": jp_level(name), "status": st})
                if r.get("updateDate"):
                    stamps.append(r["updateDate"])
    updated = max(stamps) if stamps else None
    if updated:
        updated = dt.datetime.fromisoformat(updated.replace("Z", "+00:00")).replace(microsecond=0).isoformat()
    return out["lift"], (out["course"] if src.get("runs") else NONE), updated, None


SHIGA_LIFT = {1: "OPEN", 2: "CLOSED", 3: "IN_PREVISION", 4: "CLOSED", 5: "HOLD"}
SHIGA_RUN = {1: "OPEN", 2: "OPEN", 3: "HOLD", 4: "CLOSED", 5: "IN_PREVISION", 6: "CLOSED"}


def p_shigakogen(src):
    data = json.loads(fetch("https://system.shigakogen.gr.jp/api/lift"))
    area = next((a for a in data if str(a.get("rid")) == str(src["area"])), None)
    if area is None:
        raise ValueError(f"no area {src['area']}")
    lifts = [{"name": clean(l["name"].get("en") or l["name"].get("ja")), "sector": None,
              "kind": jp_kind(l["name"].get("ja", "") + (l.get("type") or {}).get("ja", "")), "status": SHIGA_LIFT.get(l.get("status"), "UNKNOWN")}
             for l in area.get("lift") or [] if l.get("is_show", True)]
    runs = [{"name": clean(c["name"].get("en") or c["name"].get("ja")), "sector": None,
             "level": {"1": "blue", "2": "red", "3": "black"}.get(str(c.get("lv"))), "status": SHIGA_RUN.get(c.get("status"), "UNKNOWN")}
            for c in area.get("course") or []]
    return lifts, runs, None, None


def _jp_block(page, spec):
    if not spec:
        return None
    a = re.search(spec["from"], page) if spec.get("from") else None
    start = a.end() if a else 0
    if spec.get("from") and not a:
        raise ValueError(f"block {spec['from']!r} not found")
    b = re.search(spec["to"], page[start:]) if spec.get("to") else None
    return page[start:start + b.start()] if b else page[start:]


def p_jp_html(src):
    raw = fetch(src.get("api") or src["url"], raw=True)
    page = raw.decode(src.get("enc", "utf-8"), "replace")
    page = re.sub(r"<!--.*?-->", "", page, flags=re.S)
    out = {}
    for key in ("lifts", "runs"):
        spec = src.get(key)
        if not spec:
            out[key] = NONE
            continue
        block = _jp_block(page, spec)
        items = []
        heads = [(h.start(), clean(h.group(1))) for h in re.finditer(spec["sectors"], block, re.S)] if spec.get("sectors") else []
        for m in re.finditer(spec["item"], block, re.S):
            g = m.groupdict()
            name = re.sub(r"^(?:\d+|RW)\.\s*", "", clean(g["name"]))
            if not name or re.search(spec.get("skip", r"^$"), name):
                continue
            st = spec.get("map", {}).get(clean(g["st"] or ""), None) or jp_status(g["st"] or "")
            if st == "UNKNOWN" and re.match(r"\d{1,2}[:：]\d{2}", clean(g["st"])):
                st = "OPEN"  # a running time for today
            if g.get("note") and jp_status(g["note"]) in ("CLOSED", "HOLD"):
                st = jp_status(g["note"])
            sector = clean(g.get("sector")) if g.get("sector") else spec.get("sector")
            if heads:
                sector = next((h for pos, h in reversed(heads) if pos < m.start()), sector)
            if key == "lifts":
                items.append({"name": name, "sector": sector, "kind": jp_kind(name + " " + clean(g.get("kind") or "")), "status": st})
            else:
                items.append({"name": name, "sector": sector, "level": jp_level(clean(g.get("level") or "") + name), "status": st})
        out[key] = items
    updated = None
    if src.get("updated"):
        m = re.search(src["updated"], page, re.S)
        if m:
            g = m.groupdict()
            y = g.get("y") or dt.datetime.now(ZoneInfo(src["tz"])).year
            updated = local_iso(y, g["mo"], g["d"], g.get("h") or 0, g.get("mi") or 0, src["tz"])
    return out["lifts"], out["runs"], updated, None



def p_honokidaira(src):
    """Hida Honokidaira: its lift page fills the status from the theme's api/weather.php (JSON)."""
    d = json.loads(fetch(src["api"]))
    st = {"open": "OPEN", "closed": "CLOSED", "pre": "IN_PREVISION", "stop": "HOLD"}
    lifts = [{"name": clean(n), "sector": None, "kind": jp_kind(n), "status": st.get(v, "UNKNOWN")} for n, v in (d.get("lift_status") or {}).items()
             if "スノータクシー" not in n]
    runs = [{"name": clean(n), "sector": None, "level": jp_level(n), "status": st.get(v, "UNKNOWN")} for n, v in (d.get("course_status") or {}).items()]
    m = re.match(r"(\d{4})-(\d{2})-(\d{2}) (\d{1,2}):(\d{2})", d.get("updated") or "")
    updated = local_iso(*m.groups(), src["tz"]) if m else None
    return lifts, runs, updated, None


PROVIDERS["honokidaira"] = p_honokidaira

PROVIDERS.update({"yukiyama_jp": p_yukiyama_jp, "shigakogen": p_shigakogen, "jp_html": p_jp_html})

_JP = {"tz": "Asia/Tokyo"}
SOURCES.update({
    "biwako-valley": {**_JP, "resort": "Biwako Valley", "provider": "yukiyama_jp", "operator": "Biwako Valley (yukiyama)",
                      "url": "https://www.biwako-valley.com/w_season/openclose/", "host": "web-api.yukiyama.biz", "areas": {"301": None}, "runs": True},
    "jiigatake": {**_JP, "resort": "Jiigatake Snow Resort", "provider": "yukiyama_jp", "operator": "Jiigatake (yukiyama)",
                  "url": "https://jiigatake.com/gelande/", "host": "web-api.yukiyama.biz", "areas": {"234": None}, "runs": True},
    "okushiga-kogen": {**_JP, "resort": "Shiga Kogen Okushiga Kogen Ski Area", "provider": "shigakogen", "operator": "Shiga Kogen",
                       "url": "https://www.shigakogen.gr.jp/lift_information/", "host": "system.shigakogen.gr.jp", "area": 15},
    "yakebitaiyama": {**_JP, "resort": "Shiga Kogen Yakebitaiyama Ski Area", "provider": "shigakogen", "operator": "Shiga Kogen",
                      "url": "https://www.shigakogen.gr.jp/lift_information/", "host": "system.shigakogen.gr.jp", "area": 14},
    "yokoteyama": {**_JP, "resort": "Shiga Kogen Yokoteyama Ski Area", "provider": "shigakogen", "operator": "Shiga Kogen",
                   "url": "https://www.shigakogen.gr.jp/lift_information/", "host": "system.shigakogen.gr.jp", "area": 17},
    "kawaba": {**_JP, "resort": "Kawaba Ski Resort", "provider": "jp_html", "operator": "Kawaba", "url": "https://www.kawaba.co.jp/gelande/",
               "lifts": {"from": r"<span>リフト運行状況</span>", "to": r"<span>コース状況</span>",
                         "item": r'status-icon (?P<st>\w+)">.*?info-title">(?P<name>[^<]+)<'},
               "runs": {"from": r"<span>コース状況</span>", "to": r"<span>パーク状況</span>",
                        "item": r'status-icon (?P<st>\w+)">.*?info-title">(?P<name>[^<]+)<'}},
    "okutone": {**_JP, "resort": "Okutone", "provider": "jp_html", "operator": "Okutone Snow Park", "url": "https://okutone.jp/gelande/",
                "lifts": {"from": r"施設営業案内", "to": r"コースオープン状況",
                          "item": r'<td class="title lift[^"]*">(?P<name>.*?)</td>\s*<td>.*?</td>\s*<td>(?P<st>.*?)</td>'},
                "runs": {"from": r"コースオープン状況", "to": r"パークアイテム",
                         "item": r'<td class="title">(?P<name>.*?)</td>\s*<td>(?P<level>.*?)</td>\s*<td>(?P<st>.*?)</td>'}},
    "ryuoo": {**_JP, "resort": "Ryuoo Ski Park", "provider": "jp_html", "operator": "Ryuoo Ski Park", "url": "https://ryuoo.com/winter/gelande/",
              "lifts": {"from": r'<ol class="list-lift">', "to": r"</ol>",
                        "item": r'b-name">\s*<span>(?:<span class="number">[^<]*</span>)?(?P<name>[^<]*)</span>\s*</div>\s*<div class="b-time">\s*<span[^>]*>(?P<st>[^<]*)</span>'},  # number span and status class since 29 Dec 2026
              "runs": {"from": r'id="lnk_status_course"', "to": r"</table>",
                       "item": r'<tr>\s*<th><span>(?P<name>[^<]*)</span></th>\s*<td>(?P<level>[^<]*)</td>\s*<td>[^<]*</td>\s*<td>(?P<st>[^<]*)</td>'}},
    "kusatsu": {**_JP, "resort": "Kusatsu Onsen Ski Resort", "provider": "jp_html", "operator": "Kusatsu Onsen Ski Resort", "url": "https://www.932-onsen.com/winter/course/",
                "lifts": {"from": r'<div class="course" id="lift">', "to": r'<div class="course" id="(?!lift)|</main>',
                          "item": r'course-area_status is-(?P<st>\w+)".*?course-area_name">(?P<name>[^<]+)<', "skip": r"スカイスウィング|バンジップ"},
                "runs": {"from": r'<div class="course" id="course">', "to": r'<div class="course" id="lift">',
                         "item": r'course-area_level">(?P<level>.*?)</div>\s*<p class="course-area_status is-(?P<st>\w+)".*?course-area_name">(?P<name>[^<]+)<', "skip": r"スノーシュー"}},
    "pine-beak": {**_JP, "resort": "Sugadairakogen Pine Beak Ski Area", "provider": "jp_html", "operator": "Sugadaira Kogen Pine Beak", "url": "https://pinebeak.jp/open_course/",
                  "lifts": {"from": r">リフト</th>", "to": r"</table>",
                            "item": r'<td[^>]*>(?P<name>[^<]*)</td><td[^>]*>(?P<st>[^<]*)</td><td[^>]*>[^<]*</td><td[^>]*>(?P<note>[^<]*)</td>', "map": {"ー": "CLOSED"}},
                  "runs": {"from": r">おおまつエリア</th>", "to": r"</table>\s*</div>\s*</div>\s*</div>\s*</div>\s*</div>\s*<footer|<section id=\"weather_atlas",
                           "item": r'<td[^>]*>(?P<name>[^<]*)</td><td[^>]*>[^<]*</td><td[^>]*>(?P<st>[^<]*)</td><td[^>]*>(?P<note>[^<]*)</td>', "map": {"ー": "CLOSED"}}},
    "yunomaru": {**_JP, "resort": "Yunomaru Ski Area", "provider": "jp_html", "operator": "Yunomaru Ski Area", "url": "https://yunomaru.co.jp/gerende/",
                 "lifts": {"from": r"<h3>運行リフト</h3>", "to": r"</section>",
                           "item": r'ysl-status-card-title">(?P<name>[^<]*)</div>.*?ysl-badge ysl-badge-\w+">.*?<span>(?P<st>[^<]*)</span>'},
                 "runs": {"from": r"<h3>滑走可能コース</h3>", "to": r"</section>",
                          "item": r'ysl-status-card-title">(?P<name>[^<]*)</div>\s*(?:<span class="ysl-front-difficulty[^"]*">(?P<level>[^<]*)</span>)?.*?ysl-badge ysl-badge-\w+">.*?<span>(?P<st>[^<]*)</span>'},
                 "updated": r"最終更新：\s*(?:<strong>)?(?P<y>\d{4})年(?P<mo>\d{1,2})月(?P<d>\d{1,2})日\s*(?P<h>\d{1,2}):(?P<mi>\d{2})"},
    "blanche-takayama": {**_JP, "resort": "Blanche Takayama", "provider": "jp_html", "operator": "Blanche Takayama", "url": "https://blanche-ski.com/winter/today/",
                         "lifts": {"from": r'<table id="tablepress-2"', "to": r"</table>",
                                   "item": r'<td class="column-1">(?P<name>[^<]*)</td><td class="column-2">(?:<p[^>]*>)?(?P<st>[^<]*)'},
                         "runs": {"from": r'<table id="tablepress-3"', "to": r"</table>",
                                  "item": r'(?:<td rowspan="\d+" class="column-1">(?P<level>[^<]*)</td>)?<td class="column-2">(?P<name>[^<]*)</td><td class="column-3">(?:<p[^>]*>)?(?P<st>[^<]*)'}},
    "honokidaira": {**_JP, "resort": "Honokidaira Ski Area", "provider": "honokidaira", "operator": "Hida Honokidaira", "url": "https://hounoki-daira.com/gelande/",
                    "api": "https://hounoki-daira.com/wp/wp-content/themes/hoonoki2026/api/weather.php"},
    "norikura-br": {**_JP, "resort": "Blue Resort Norikura", "provider": "jp_html", "operator": "Mt. Norikura Snow Resort", "url": "https://www.brnorikura.jp/course/",
                    "lifts": {"from": r'class="courseLiftCard"', "to": r"</table>",
                              "item": r'courseLiftCard-name">(?P<name>[^<]*)</td>.*?courseLiftCard-pill -\w+">\s*<span[^>]*>\s*</span>\s*(?P<st>[^<]*)<'},
                    "updated": r'courseCondition-updated">[^<]*<time[^>]*datetime="(?P<y>\d{4})-(?P<mo>\d\d)-(?P<d>\d\d)T(?P<h>\d\d):(?P<mi>\d\d)'},
    "jam-katsuyama": {**_JP, "resort": "JAM Fukui Katsuyama Mountain Resort", "provider": "jp_html", "operator": "JAM Katsuyama", "url": "https://jamresort.jp/activity-white/condition/",
                      "lifts": {"from": r'un_condition_bar__s">リフト</h3>', "to": r"</ul>",
                                "item": r'un_condition_rowName">(?P<name>[^<]*)</p>.*?un_condition_markLabel">(?P<st>[^<]*)<', "skip": r"運行時間"},
                      "runs": {"from": r'un_condition_bar__s">コース</h3>', "to": r"</ul>",
                               "item": r'un_condition_rowName">(?P<name>[^<]*)</p>.*?un_condition_markLabel">(?P<st>[^<]*)<'},
                      "updated": r"<span>(?P<y>\d{4})/(?P<mo>\d{1,2})/(?P<d>\d{1,2})</span>\s*<span>(?P<h>\d{1,2}):(?P<mi>\d\d)更新"},
    "koumi": {**_JP, "resort": "Chateraise Ski Valley Koumi", "provider": "jp_html", "operator": "Chateraise Ski Valley Koumi", "url": "https://koumi.chateraiseski.jp/trails/",
              "lifts": {"from": r'<p class="ttl">リフト運行状況</p>', "to": r"</ul>", "item": r"<li>\s*<p>(?P<name>[^<]*)</p>\s*<p class=\"param\">(?P<st>[^<]*)</p>"},
              "runs": {"from": r'<p class="ttl">コース</p>', "to": r"</ul>", "item": r"<li>\s*<p>(?P<name>[^<]*)</p>\s*<p class=\"param\">(?P<st>[^<]*)</p>"},
              "updated": r"更新日時:\s*(?P<y>\d{4})年(?P<mo>\d{1,2})月(?P<d>\d{1,2})日\s*(?P<h>\d{1,2}):(?P<mi>\d\d)"},
    "hakodateyama": {**_JP, "resort": "Hakodateyama Ski Resort", "provider": "jp_html", "operator": "Hakodateyama", "url": "https://www.hakodateyama.com/winter/slope/",
                     "lifts": {"from": r'<p class="lb__h">リフト<em>', "to": r"</ol>", "item": r'lb__st[^"]*"><i></i>(?P<st>[^<]*)</span><span class="lb__nm">(?P<name>[^<]*)<'},
                     "runs": {"from": r'<p class="lb__h">コース<em>', "to": r"</section>|<script",
                              "item": r'lb__st[^"]*"><i></i>(?P<st>[^<]*)</span><span class="lb__nm">(?P<name>[^<]*)<'}},
    "sun-meadows": {**_JP, "resort": "Sun Meadows Kiyosato Ski Area", "provider": "jp_html", "operator": "Sun Meadows Kiyosato", "url": "https://www.sunmeadows.co.jp/winter/today/",
                    "lifts": {"from": r'class="v2-lift__row v2-lift__row--head"', "to": r"</section>",
                              "item": r'v2-lift__name" role="cell">(?P<name>[^<]*)</span>\s*<span class="v2-lift__status[^"]*" role="cell">(?P<st>[^<]*)</span>'},
                    "updated": r'v2-condition__date">\s*<small>(?P<y>\d{4})\.</small>(?P<mo>\d{1,2})\.(?P<d>\d{1,2})\s*<small>(?P<h>\d{1,2}):(?P<mi>\d\d)'},
    "osorakan": {**_JP, "resort": "Osorakan Snow Park", "provider": "jp_html", "operator": "Osorakan Snow Park", "url": "https://www.osorakan.co.jp/winter",
                 "lifts": {"from": r'id="tab_panel-3"', "to": r'id="tab_panel-4"',
                           "item": r'operation-status">\s*<p class="[^"]*"><span>(?P<st>[^<]*)</span></p>\s*</td>\s*<th>(?P<name>[^<]*)</th>\s*</tr>\s*<tr>\s*<td>(?P<note>[^<]*)</td>'}},
    "fujimi-panorama": {**_JP, "resort": "Fujimi Panorama Resort", "provider": "jp_html", "operator": "Fujimi Panorama Resort", "url": "https://www.fujimipanorama.com/snow/course/",
                        "lifts": {"from": r"</i>リフト・ゴンドラ</h3>", "to": r"</table>",
                                  "item": r'<td><span class="label[^"]*">[^<]*</span>(?P<name>[^<]*)</td>\s*<td>.*?</td>\s*<td[^>]*><span[^>]*>(?P<st>[^<]*)</span>'},
                        "runs": {"from": r"</i>ゲレンデ</h3>", "to": r"</table>",
                                 "item": r'<td><span class="label[^"]*">(?P<level>[^<]*)</span>(?P<name>[^<]*)</td>\s*<td[^>]*><span[^>]*>(?P<st>[^<]*)</span>'},
                        "updated": r"更新 (?P<y>\d{4})年(?P<mo>\d{1,2})月(?P<d>\d{1,2})日 (?P<h>\d{1,2}):(?P<mi>\d\d)"},
    "hida-nagareha": {**_JP, "resort": "Hida Nagareha Resort", "provider": "jp_html", "operator": "Hida Nagareha", "url": "https://hida-nagareha.com/ski-area/",
                      "lifts": {"from": r'id="liftOperationStatus"', "to": r"</table>", "item": r"<dt>(?P<name>[^<]*)</dt>.*?</dl>\s*</td>\s*<td class=\"\w+\">(?P<st>[^<]*)</td>"},
                      "runs": {"from": r'id="courseOperationStatus"', "to": r"</table>", "item": r"<dt>(?P<name>[^<]*)</dt>\s*<dd>(?P<level>[^<]*)</dd>.*?</dl>\s*</td>\s*<td class=\"\w+\">(?P<st>[^<]*)</td>",
                               "map": {"△": "OPEN"}},
                      "updated": r'id="liftOperationStatus">.*?<div class="update">(?:<i[^>]*></i>)?(?P<y>\d{4})\.(?P<mo>\d\d)\.(?P<d>\d\d) (?P<h>\d\d):(?P<mi>\d\d)'},
    "saioto": {**_JP, "resort": "Utopia Saioto", "provider": "jp_html", "operator": "Utopia Saioto", "url": "https://www.saioto.co.jp/information/",
               "lifts": {"from": r'<section id="lift"', "to": r"</table>",
                         "item": r"<tr>\s*<td>(?P<name>[^<]*)</td>\s*<td>[^<]*</td>\s*<td>(?P<st>[^<]*)</td>\s*<td class=\"info\">(?P<note>[^<]*)</td>", "map": {"-": "CLOSED"}},
               "runs": {"from": r'<section id="course"', "to": r"</section>",
                        "item": r"<tr>\s*<td>(?P<name>[^<]*)</td>\s*<td>(?P<st>[^<]*)</td>\s*<td class=\"info\">(?P<note>[^<]*)</td>", "map": {"-": "CLOSED"}}},
    "washigatake": {**_JP, "resort": "Washigatake Ski Area", "provider": "jp_html", "operator": "Washigatake", "url": "https://ski.washigatake.jp/condition/",
                    "lifts": {"from": r'<section id="lift"', "to": r"</table>",
                              "item": r'<th class="name">(?P<name>[^<]*)</th>\s*<td>[^<]*</td>\s*<td>(?P<st>[^<]*)</td>\s*<td class="info">(?P<note>[^<]*)</td>', "map": {"-": "CLOSED"}}},
    "oku-kannabe": {**_JP, "resort": "Oku Kannabe Ski Area", "provider": "jp_html", "operator": "Kannabe Kogen Manba", "url": "https://www.manba-ski.jp/information/",
                    "lifts": {"from": r"リフト運行状況</h2>", "to": r"</table>",
                              "item": r'<th>(?P<name>[^<]*)</th>\s*<td>[^<]*</td>\s*<td class="status">(?P<st>[^<]*)</td>\s*<td class="info">(?P<note>[^<]*)</td>', "map": {"-": "CLOSED"}},
                    "runs": {"from": r"各コース利用状況</h2>", "to": r"</table>",
                             "item": r'<th>(?P<name>[^<]*)</th>\s*<td class="status">(?P<st>[^<]*)</td>\s*<td class="info">(?P<note>[^<]*)</td>', "map": {"-": "CLOSED"}}},
    "dynaland": {**_JP, "resort": "Dynaland Ski Area", "provider": "jp_html", "operator": "Dynaland", "url": "https://www.dynaland.co.jp/condition/",
                 "lifts": {"from": r'<h2 class="jp">リフト運行状況</h2>', "to": r"</table>",
                           "item": r'<tr>\s*<td>(?P<name>[^<]*)</td>\s*<td>[^<]*</td>\s*<td>(?P<st>[^<]*)</td>', "map": {"-": "CLOSED"}}},
    "okuibuki": {**_JP, "resort": "Gransnow Okuibuki", "provider": "jp_html", "operator": "Gransnow Okuibuki", "url": "https://www.okuibuki.co.jp/gelande/",
                 "lifts": {"from": r'id="lift">', "to": r"</section>", "map": {"": "CLOSED", "mark": "OPEN", "prep": "IN_PREVISION"},
                           "item": r'lcl-course__status">\s*(?:<span class="lcl-course__(?P<st>\w+)">[^<]*</span>)?\s*</div>.*?lcl-course__ttl">(?P<name>[^<]*)<'},
                 "runs": {"from": r'id="lift_info">', "to": r'id="lift">', "map": {"": "CLOSED", "mark": "OPEN", "prep": "IN_PREVISION"},
                          "item": r'lcl-course__status">\s*(?:<span class="lcl-course__(?P<st>\w+)">[^<]*</span>)?\s*</div>.*?lcl-course__ttl">(?P<name>[^<]*)<'},
                 "updated": r"（(?P<y>\d{4})/(?P<mo>\d{1,2})/(?P<d>\d{1,2}) (?P<h>\d{1,2}):(?P<mi>\d\d) 更新）"},
    "iox-arosa": {**_JP, "resort": "IOX-AROSA", "provider": "jp_html", "operator": "IOX-AROSA", "url": "https://iox-arosa.jp/gelande",
                  "lifts": {"from": r"<h5>ゴンドラ・リフト</h5>", "to": r"</table>", "skip": r"^(?:平日|土日祝日)$", "map": {"―": "CLOSED", "ー": "CLOSED", "-": "CLOSED"},
                            "item": r"<tr[^>]*>\s*<td[^>]*>(?P<st>(?:(?!</td>).)*)</td>\s*<td[^>]*>(?:(?!</td>).)*</td>\s*<td[^>]*>(?P<name>(?:(?!</td>).)*)</td>"},
                  "runs": {"from": r"<h5>ゲレンデ</h5>", "to": r"<h6>パーク|設置場所エリア", "map": {"―": "CLOSED", "ー": "CLOSED", "確認中": "HOLD"}, "skip": r"^(?:コース|設置場所エリア)$",
                           "item": r"<tr[^>]*>\s*<td[^>]*>(?P<name>(?:(?!</td>).)*)</td>\s*<td[^>]*>(?P<st>(?:(?!</td>).)*)</td>\s*<td[^>]*>(?:(?!</td>).)*</td>\s*</tr>"}},
    "osa": {**_JP, "resort": "Osa Ski Resort", "provider": "jp_html", "operator": "Geihoku Kogen Osa", "url": "https://osaski.co.jp/",
            "lifts": {"from": r'id="lift-contents"', "to": r"</ul>", "map": {"―": "CLOSED", "－": "CLOSED", "ー": "CLOSED", "-": "CLOSED"},
                      "item": r'p-frontLift__itemTtl[^"]*">(?P<name>[^<]*)</h3>(?:(?!</li>).)*?(?:p-frontLift__txt">(?P<st>(?:(?!</p>).)*)</p>|</li>)'},
            "runs": {"from": r'p-frontState__ttl">積雪状況</h2>', "to": r"</ul>", "map": {"―": "CLOSED", "－": "CLOSED", "ー": "CLOSED"},
                     "item": r'p-frontState__itemTtl[^"]*">(?P<name>[^<]*)</h3>.*?p-frontState__txt">(?:(?!</p>).)*</p>(?:(?!</li>).)*?p-frontState__txt">(?P<st>(?:(?!</p>).)*)</p>'}},
    "up-kannabe": {**_JP, "resort": "UP Kannabe Ski Resort", "provider": "jp_html", "operator": "UP Kannabe", "url": "https://kannabe.co.jp/",
                   "lifts": {"from": r'class="lift-status"', "to": r"</section>", "item": r'<dt>(?P<name>[^<]*)</dt>\s*<dd class="lift-status__\w+" aria-label="(?P<st>[^"]*)"'}},
    "yabuhara": {**_JP, "resort": "Yabuhara Kogen", "provider": "jp_html", "operator": "Yabuhara Kogen", "url": "https://www.yabuhara-kogen.jp/",
                 "lifts": {"from": r"明日の天気予想", "to": r"</table>", "item": r"<th>(?P<name>[^<]*リフト[^<]*)</th>\s*<td>(?P<st>[^<]*)</td>"}},
    "tateyama-sanroku": {**_JP, "resort": "Tateyama Sanroku Ski Area", "provider": "jp_html", "operator": "Tateyama Sanroku", "url": "https://www.tateyama36.co.jp/",
                         "lifts": {"from": r"LIFT STATU", "to": r'class="topNews', "item": r'topCourse_name">(?P<name>.*?)</p>\s*<div class="topCourse_icon">\s*<p class="topCourse_icon_text">(?P<st>[^<]*)</p>', "skip": r"キッズパーク|ナイター"}},
    "yomase": {**_JP, "resort": "Yomase Onsen Ski Area", "provider": "jp_html", "operator": "X-JAM Takaifuji / Yomase", "url": "https://x-jam.jp/",
               "lifts": {"from": r"<h2>LIFT</h2>", "to": r"<h2>(?!LIFT)|</section>",
                         "item": r'<div class="flex-item">(?P<name>[^<]*)<p>(?P<st>[^<]*)</p>', "sectors": r"<h3>(.*?)</h3>"}},
    "tambara": {**_JP, "resort": "Tambara Ski Park", "provider": "jp_html", "operator": "Tokyu Resorts", "url": "https://www.tambara.co.jp/winter/gelande/",
                "lifts": {"from": r"リフト運行状況\s*</div>", "to": r"コース・パーク状況",
                          "item": r'gelandeInfoData lift">\s*<i>[^<]*</i>\s*<p>(?P<name>(?:(?!</p>).)*)</p>\s*<span>(?P<st>[^<]*)</span>'},
                "runs": {"from": r"コース・パーク状況\s*</div>", "to": r"その他のコース状況",
                         "skip": r"^連絡通路$|^たんばランド", "item": r'gelandeInfoData (?:course|park)"(?:"[^"]*"|[^>"])*>\s*<i[^>]*>[^<]*</i>\s*<p>(?P<name>(?:(?!<span).)*)(?:<span class="rank[^"]*">(?P<level>[^<]*)</span>)?</p>\s*<span>(?P<st>[^<]*)</span>'}},
    "meiho": {**_JP, "resort": "Meiho Ski Resort", "provider": "jp_html", "operator": "Meiho Ski", "url": "https://www.meihoski.co.jp/winter/gelande/",
              "lifts": {"from": r"p-gelandeMaplift__list", "to": r"</ul>", "item": r'_(?P<st>[a-z]+)\.gif" alt="(?P<name>[^"]*)"'},
              "runs": {"from": r'id="link_run"', "to": r"<footer",
                       "item": r'p-gelandeCourse__statusText">(?P<st>[^<]*)</p>.*?p-gelandeCourse__label[^>]*>(?P<level>[^<]*)</p>\s*<p class="p-gelandeCourse__name">(?P<name>[^<]*)</p>'}},
    "komaruyama": {**_JP, "resort": "Kitashiga Komaruyama Ski Resort", "provider": "jp_html", "operator": "Komaruyama", "url": "https://www.komaruyama.jp/komaruyama/",
                   "lifts": {"from": r"運行状況</th>", "to": r"</table>",
                             "item": r"<td[^>]*><strong>(?P<name>[^<]*)</strong></td>\s*<td[^>]*>[^<]*</td>\s*<td[^>]*>(?P<st>[^<]*)</td>"}},
    "sugadaira-taro": {**_JP, "resort": "Sugadaira Taro Area", "provider": "jp_html", "operator": "Sugadaira Kogen Snow Resort", "url": "https://sugadaira-snowresort.com/condition/",
                       "lifts": {"from": r'<table class="tbl-status s-red">', "to": r"コース状況",
                                 "item": r'<th class="title">(?P<name>(?:(?!</th>).)*)</th>\s*<td><span class="status-[a-z]+">(?P<st>[^<]*)</span>'},
                       "runs": {"from": r"<h4>裏太郎ゲレンデ</h4>", "to": r"コース規制情報",
                                "item": r'<th class="title">(?P<name>(?:(?!</th>).)*)</th>\s*<td>(?P<level>[^<]*)</td>\s*<td><span class="status-[a-z]+">(?P<st>[^<]*)</span>'}},
})
# END
