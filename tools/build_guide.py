#!/usr/bin/env python3
"""Build guide.html (the Mountain guide fragment) for snow-forecast-app.

Usage: python3 tools/build_guide.py guide.html [guide/photos.json] [photo-url-prefix]
Diagrams are hand-drawn SVG; geometry that needs maths is computed here.
"""
import json, math, sys, html

OUT = sys.argv[1]
PHOTOS = {}
if len(sys.argv) > 2:
    try:
        for p in json.load(open(sys.argv[2])):
            PHOTOS[p["slug"]] = p
    except FileNotFoundError:
        pass
PREFIX = sys.argv[3] if len(sys.argv) > 3 else "guide/"

def e(s):
    return html.escape(s, quote=True)

# ---------------------------------------------------------------- photos
def photo(slug):
    p = PHOTOS.get(slug)
    if not p:
        return ""
    src = PREFIX + p["slug"] + ".jpg"
    cap = e(p.get("caption", ""))
    return (f'<figure class="ph"><img src="{src}" alt="{cap}" loading="lazy" decoding="async">'
            f'<figcaption>{cap}{(' <span class="look"><b>Where to look:</b> ' + e(p["note"]) + "</span>") if p.get("note") else ""} <span class="cr">Photo: <a href="{e(p["commons_page"])}" target="_blank" rel="noopener">{e(p["author"])}</a>, '
            f'<a href="{e(p["license_url"])}" target="_blank" rel="noopener">{e(p["license"])}</a></span></figcaption></figure>')

# ---------------------------------------------------------------- term card
def term(tid, name, keys, body, spot=None, ski=None, aka=None, pic=None, num=None, extra=""):
    n = f'<span class="no">{num}</span>' if num else ""
    a = f'<p class="aka">{aka}</p>' if aka else ""
    s = f'<p><b>How to spot it.</b> {spot}</p>' if spot else ""
    k = f'<p><b>For skiing.</b> {ski}</p>' if ski else ""
    ph = photo(pic) if pic else ""
    return (f'<article class="term" id="t-{tid}" data-k="{e((name+" "+keys).lower())}">'
            f'<h4>{n}{name}</h4>{a}<p class="def">{body}</p>{s}{k}{extra}{ph}</article>')

# ---------------------------------------------------------------- diagrams
def tree(x, y, s=1.0):
    h = 22 * s; w = 9 * s
    return (f'<path class="d-tree" d="M{x:.1f} {y-h:.1f}L{x+w:.1f} {y:.1f}H{x-w:.1f}Z"/>'
            f'<path class="d-trunk" d="M{x:.1f} {y:.1f}v{4*s:.1f}"/>')

def marker(n, x, y, lx=None, ly=None):
    ld = f'<path class="d-lead" d="M{x} {y}L{lx} {ly}"/>' if lx is not None else ""
    return f'{ld}<a href="#t-{ANAT[n-1][0]}" class="d-mk"><circle cx="{x}" cy="{y}" r="15"/><text x="{x}" y="{y+5.5}">{n}</text></a>'

ANAT = [
    ("summit", "Summit"), ("arete", "Arête, ridge"), ("cornice", "Cornice"), ("couloir", "Couloir"),
    ("col", "Col, saddle"), ("northface", "North face"), ("cirque", "Bowl, cirque"),
    ("bergschrund", "Bergschrund"), ("glacier", "Glacier"), ("crevasse", "Crevasse"),
    ("serac", "Serac"), ("moraine", "Moraine"), ("treeline", "Treeline"), ("piste", "Piste"),
]

def anatomy():
    t = []
    t.append('<rect class="d-sky" width="640" height="380"/>')
    t.append('<circle cx="598" cy="44" r="17" class="d-sun"/>')
    t.append('<path class="d-far" d="M0 190L50 150L90 170L140 118L190 160L260 110L330 140L420 95L520 140L580 112L640 150V380H0Z"/>')
    t.append('<path class="d-rock" d="M0 262L70 172L120 120L180 40L236 104L282 120L330 152L382 110L470 70L522 120L562 150L640 218V380H0Z"/>')
    t.append('<path class="d-snow" d="M70 172L120 120L180 40L236 104L282 120L330 152L382 110L470 70L522 120L562 150L612 192L586 200L560 188L535 206L505 193L470 214L440 200L405 222L372 206L345 226L300 214L270 228L240 210L205 230L170 212L140 232L110 214L82 226L52 214Z"/>')
    # north face of the right peak, in shade
    t.append('<path class="d-shade" d="M470 70L382 110L392 150L405 222L440 200L470 214L476 150Z"/>')
    t.append('<path class="d-dark" d="M458 92L442 160L450 204L460 150Z M428 104L413 150L421 196L433 140Z M404 116L398 150L407 186L414 140Z"/>')
    # arete: rocky left face + sharp edge
    t.append('<path class="d-dark" opacity=".55" d="M120 120L150 86L180 42L172 98L142 152Z"/>')
    t.append('<path class="d-ridge" d="M74 170L94 150L101 153L120 121L128 124L150 86L157 90L180 42"/>')
    # rock wall and couloir on the left peak
    t.append('<path class="d-dark" d="M190 62L240 108L258 196L222 214L196 200L186 120Z"/>')
    t.append('<path class="d-snow" d="M213 74C218 110 222 160 229 212L241 210C235 160 229 110 222 80Z"/>')
    # cornice on the ridge
    t.append('<path class="d-snow d-edge" d="M234 103Q256 90 280 98Q298 104 300 116Q294 110 286 112Q288 118 282 120L236 104Z"/>')
    t.append('<path class="d-shade" d="M240 106L282 120L278 126L242 113Z"/>')
    # lower snow
    t.append('<path class="d-snow" d="M0 268L40 252L110 246L170 238L230 244L290 236L390 236L470 240L560 232L640 236V380H0Z"/>')
    # cirque, glacier
    t.append('<path class="d-shade" opacity=".55" d="M266 170Q298 156 330 160Q362 156 396 168L384 196Q330 212 278 196Z"/>')
    t.append('<path class="d-mor" d="M272 236Q278 292 306 340L297 342Q268 292 264 238Z"/>')
    t.append('<path class="d-mor" d="M396 238Q394 292 354 342L364 344Q404 292 404 236Z"/>')
    t.append('<path class="d-mor" d="M296 344Q330 360 366 344L371 353Q330 371 291 353Z"/>')
    t.append('<path class="d-ice" d="M282 196Q330 214 380 194L388 236Q384 270 362 300Q350 322 340 336L318 336Q306 312 300 292Q286 262 282 236Z"/>')
    t.append('<path class="d-crack" stroke-width="3.5" d="M284 190Q330 206 380 188"/>')
    t.append('<path class="d-crack" d="M296 226q14 6 28 2M334 230q14 4 30 -4M300 248q12 6 26 2M338 252q12 2 26 -6M306 268q12 4 22 0M340 270q10 0 18 -6"/>')
    t.append('<path class="d-ice d-icee" d="M303 300l5 -14l8 9l6 -15l8 12l7 -11l8 14l7 -10l6 11l3 4L356 304Z"/>')
    # treeline
    t.append('<path class="d-tl" d="M0 290H272M396 290H640"/>')
    trees = [(14, 318), (34, 304), (52, 330), (70, 310), (92, 336), (110, 302), (128, 322), (150, 342), (168, 308), (190, 330), (212, 312), (236, 338), (252, 318),
             (24, 356), (62, 366), (104, 360), (142, 372), (182, 362), (222, 370), (258, 358),
             (420, 310), (440, 336), (462, 306), (484, 330), (506, 312), (612, 306), (630, 334), (418, 364), (456, 372), (496, 360), (624, 370)]
    for x, y in trees:
        t.append(tree(x, y, 1.0))
    # piste through the trees on the right
    t.append('<path class="d-piste" d="M528 236C552 262 516 290 548 318S604 350 590 380H616C632 350 578 326 574 306S560 262 550 236Z"/>')
    t.append('<path class="d-cord" d="M540 250l8 0M548 286l10 0M560 318l12 0M588 350l10 0"/>')
    t.append('<path class="d-sky-l" d="M0 262L70 172L120 120L180 40L234 103M282 120L330 152L382 110L470 70L522 120L562 150L640 218"/>')
    # markers
    t.append(marker(1, 180, 18))
    t.append(marker(2, 104, 110))
    t.append(marker(3, 262, 78))
    t.append(marker(4, 266, 160, 236, 160))
    t.append(marker(5, 330, 128))
    t.append(marker(6, 432, 150))
    t.append(marker(7, 404, 182))
    t.append(marker(8, 258, 192, 286, 192))
    t.append(marker(9, 420, 262, 384, 250))
    t.append(marker(10, 250, 260, 300, 250))
    t.append(marker(11, 420, 310, 356, 296))
    t.append(marker(12, 252, 300, 270, 290))
    t.append(marker(13, 30, 268, 30, 290))
    t.append(marker(14, 600, 262, 572, 276))
    svg = ('<svg viewBox="0 0 480 285" class="dia" role="img" aria-labelledby="anat-t">'
           '<title id="anat-t">Schematic mountain with numbered features: summit, arête, cornice, couloir, col, north face, cirque, bergschrund, glacier, crevasses, seracs, moraines, treeline and a piste.</title>'
           '<g transform="scale(.75)">' + "".join(t) + '</g></svg>')
    legend = "".join(f'<li><a href="#t-{i}">{n}</a></li>' for i, n in ANAT)
    return (f'<figure class="dg">{svg}<figcaption>Anatomy of a mountain. The sun is in the south, so the left face of the right-hand peak is a north face in shade. Tap a number or a name.</figcaption>'
            f'<ol class="legend">{legend}</ol></figure>')

def pol(cx, cy, r, deg):  # deg: compass bearing, 0 = north (up), clockwise
    a = math.radians(deg)
    return cx + r * math.sin(a), cy - r * math.cos(a)

def rose():
    cx, cy, R = 150, 150, 104
    names = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    cls = ["cold", "cold", "mid", "warm", "warm", "warm", "mid", "cold"]
    p = []
    for i, n in enumerate(names):
        b0, b1 = i * 45 - 22.5, i * 45 + 22.5
        x0, y0 = pol(cx, cy, R, b0); x1, y1 = pol(cx, cy, R, b1)
        p.append(f'<path class="r-{cls[i]}" d="M{cx} {cy}L{x0:.1f} {y0:.1f}A{R} {R} 0 0 1 {x1:.1f} {y1:.1f}Z"/>')
        lx, ly = pol(cx, cy, R * 0.68, i * 45)
        p.append(f'<text class="r-t" x="{lx:.1f}" y="{ly+5:.1f}">{n}</text>')
    # NW-N-NE: where most avalanche accidents happen
    x0, y0 = pol(cx, cy, R + 7, -67.5); x1, y1 = pol(cx, cy, R + 7, 67.5)
    p.append(f'<path class="r-risk" d="M{x0:.1f} {y0:.1f}A{R+7} {R+7} 0 0 1 {x1:.1f} {y1:.1f}"/>')
    # sun path, east to west through the south
    sx0, sy0 = pol(cx, cy, R + 22, 100); sx1, sy1 = pol(cx, cy, R + 22, 260)
    p.append(f'<path class="r-sunp" d="M{sx0:.1f} {sy0:.1f}A{R+22} {R+22} 0 0 1 {sx1:.1f} {sy1:.1f}"/>')
    for b, lab in ((110, "morning"), (180, "noon"), (250, "afternoon")):
        x, y = pol(cx, cy, R + 22, b)
        p.append(f'<circle class="d-sun" cx="{x:.1f}" cy="{y:.1f}" r="{9 if b == 180 else 6}"/>')
    p.append(f'<text class="d-t" x="{cx}" y="{cy+R+52}" text-anchor="middle">sun path in winter</text>')
    p.append(f'<text class="d-t r-rt" x="{cx}" y="{cy-R-14}" text-anchor="middle">most accidents: NW–N–NE</text>')
    p.append(f'<circle cx="{cx}" cy="{cy}" r="4" class="r-c"/>')
    svg = ('<svg viewBox="-6 -6 312 330" class="dia sm" role="img" aria-labelledby="rose-t"><title id="rose-t">Compass rose of slope aspects: north-facing slopes are cold and shaded, south-facing slopes get the sun.</title>'
           + "".join(p) + '</svg>')
    return svg

def wind():
    p = ['<rect class="d-sky" width="480" height="230"/>',
         '<path class="d-rock" d="M0 214L170 92L214 84L480 222V230H0Z"/>',
         # thin scoured snow on windward, thick slab on lee
         '<path class="d-snow" d="M0 214L170 92L214 84L216 90L176 98L0 222Z"/>',
         '<path class="d-slab" d="M214 84Q260 92 300 128L480 222L480 226L300 150Q262 116 214 96Z"/>',
         '<path class="d-snow d-edge" d="M208 82Q240 76 262 92Q270 100 260 104Q238 92 214 92Z"/>',
         '<path class="d-crackr" d="M262 104L270 130"/>']
    for y, x0, x1 in ((40, 20, 160), (62, 40, 180), (84, 30, 130)):
        p.append(f'<path class="w-ar" d="M{x0} {y}H{x1}"/><path class="w-ah" d="M{x1-8} {y-5}L{x1} {y}L{x1-8} {y+5}"/>')
    p.append('<path class="w-ar" d="M190 60Q250 58 300 96"/><path class="w-ah" d="M291 92L300 96L297 87"/>')
    p.append('<path class="w-ar" d="M220 46Q300 50 350 110"/><path class="w-ah" d="M340 106L350 110L348 101"/>')
    for x, y in ((120, 70), (140, 78), (170, 70), (196, 74), (232, 70), (262, 82), (286, 100), (312, 108)):
        p.append(f'<circle class="w-p" cx="{x}" cy="{y}" r="2"/>')
    p.append('<text class="d-t" x="18" y="22">wind</text>')
    p.append('<text class="d-t" x="44" y="190">windward: scoured, hard,</text><text class="d-t" x="44" y="206">sastrugi, rocks showing</text>')
    p.append('<text class="d-t" x="292" y="70">cornice</text>')
    p.append('<text class="d-t" x="320" y="146">lee slope: deep</text><text class="d-t" x="320" y="162">wind slab, the trap</text>')
    p.append('<text class="d-t d-warn" x="272" y="124">cracks here</text>')
    return ('<svg viewBox="0 0 480 230" class="dia" role="img" aria-labelledby="wind-t"><title id="wind-t">Cross-section of a ridge: wind scours the windward side and drops the snow on the lee side as a cornice and a wind slab.</title>'
            + "".join(p) + '</svg>')

def hexagon(cx, cy, r, cls="c-gl"):
    pts = " ".join(f"{cx + r*math.cos(math.radians(60*i)):.1f},{cy + r*math.sin(math.radians(60*i)):.1f}" for i in range(6))
    return f'<polygon class="{cls}" points="{pts}"/>'

def dendrite(cx, cy, r):
    d = []
    for i in range(6):
        a = math.radians(60 * i - 90)
        ex, ey = cx + r * math.cos(a), cy + r * math.sin(a)
        d.append(f"M{cx:.1f} {cy:.1f}L{ex:.1f} {ey:.1f}")
        for f, l in ((0.45, 0.32), (0.72, 0.22)):
            bx, by = cx + r * f * math.cos(a), cy + r * f * math.sin(a)
            for s in (-1, 1):
                b = a + s * math.radians(60)
                d.append(f"M{bx:.1f} {by:.1f}l{r*l*math.cos(b):.1f} {r*l*math.sin(b):.1f}")
    return f'<path class="c-ln" d="{"".join(d)}"/>'

def crystals():
    p = []
    x0, x1, y = 24, 456, 120
    def X(t):  # t in degrees C, 0..-30
        return x0 + (x1 - x0) * (-t) / 30
    bands = [(0, -4, "plates"), (-4, -10, "needles, columns"), (-10, -22, "plates; stars near −15 °C if moist"), (-22, -30, "columns, plates")]
    for i, (a, b, lab) in enumerate(bands):
        p.append(f'<rect class="c-b{i%2}" x="{X(a):.1f}" y="18" width="{X(b)-X(a):.1f}" height="{y-18}"/>')
    p.append(hexagon(X(-2), 56, 13))
    p.append(f'<path class="c-ln" d="M{X(-5.5):.1f} 36V78M{X(-7.5):.1f} 40V74"/>')
    p.append(f'<rect class="c-gl" x="{X(-8.6)-6:.1f}" y="46" width="12" height="22" rx="1"/>')
    p.append(hexagon(X(-11.5), 70, 9))
    p.append(dendrite(X(-15.5), 56, 26))
    p.append(hexagon(X(-20), 70, 9))
    p.append(f'<rect class="c-gl" x="{X(-25)-6:.1f}" y="44" width="12" height="24" rx="1"/>')
    p.append(hexagon(X(-28), 56, 9))
    p.append(f'<path class="c-ax" d="M{x0} {y}H{x1}"/>')
    for t in (0, -5, -10, -15, -20, -25, -30):
        p.append(f'<path class="c-ax" d="M{X(t):.1f} {y}v6"/><text class="d-t c-tk" x="{X(t):.1f}" y="{y+22}">{t if t else 0} °C</text>')
    labs = [("plates",), ("needles,", "columns"), ("plates, stars",), ("columns,", "plates")]
    for i, (a, b, lab) in enumerate(bands):
        for j, ln in enumerate(labs[i]):
            p.append(f'<text class="d-t c-lab" x="{(X(a)+X(b))/2:.1f}" y="{98 + j*14 - (len(labs[i])-1)*7}">{ln}</text>')
    return ('<svg viewBox="0 0 480 150" class="dia" role="img" aria-labelledby="cry-t"><title id="cry-t">Snow crystal shape by the temperature of the cloud: plates near 0 °C, needles and columns around −5 °C, plates and star-shaped dendrites around −15 °C, columns and plates when colder.</title>'
            + "".join(p) + '</svg>')

def profile():
    # layers from the top: name, thickness (px), hardness index 1..5, class, note
    L = [("New snow", 34, 1, "p-new", "fist"),
         ("Wind slab", 44, 3, "p-slab", "1 finger"),
         ("Buried surface hoar", 8, 1, "p-weak", "fist, weak layer"),
         ("Melt-freeze crust", 8, 5, "p-crust", "knife"),
         ("Rounded grains", 70, 4, "p-round", "pencil"),
         ("Facets, depth hoar", 40, 2, "p-weak2", "4 fingers")]
    p = []
    y = 26; x = 140; W = 44
    p.append('<text class="d-t" x="140" y="18">hardness →</text>')
    tops = []
    LY = {"Buried surface hoar": -8, "Melt-freeze crust": 12}
    for name, h, k, cls, hard in L:
        tops.append(y)
        p.append(f'<rect class="{cls}" x="{x}" y="{y}" width="{k*W}" height="{h}"/>')
        ty = y + h / 2 + LY.get(name, 0)
        if name in LY:
            p.append(f'<path class="d-lead p-ld" d="M{x-6} {ty-4:.0f}L{x} {y+h/2:.0f}"/>')
        p.append(f'<text class="d-t p-n" x="{x-8}" y="{ty+4.5:.0f}" text-anchor="end">{name}</text>')
        if h >= 20:
            p.append(f'<text class="d-t p-h" x="{x+k*W+6}" y="{y+h/2+4.5:.0f}">{hard}</text>')
        y += h
    p.append(f'<rect class="p-gr" x="{x-140}" y="{y}" width="{140+5*W+10}" height="12"/><text class="d-t p-n" x="{x-8}" y="{y+28}" text-anchor="end">ground</text>')
    # brackets
    bx = x + 5 * W + 14
    s0, s1 = tops[0], tops[2]
    p.append(f'<path class="p-br" d="M{bx} {tops[1]}h6V{tops[2]}h-6"/><text class="d-t" x="{bx+12}" y="{(tops[1]+tops[2])/2+4:.0f}">slab</text>')
    p.append(f'<path class="p-br p-brw" d="M{bx} {tops[2]}h6v8h-6"/><text class="d-t d-warn" x="{bx+12}" y="{tops[2]+10}">weak layer</text>')
    p.append(f'<text class="d-t" x="{bx+12}" y="{tops[3]+24}">bed surface</text><path class="p-br" d="M{bx} {tops[3]+2}h6"/>')
    return ('<svg viewBox="0 0 480 290" class="dia" role="img" aria-labelledby="prof-t"><title id="prof-t">A snow profile: layers from the top are new snow, wind slab, buried surface hoar, a crust, settled rounded grains and facets at the ground; bars show hardness from fist to knife.</title>'
            + "".join(p) + '</svg>')

def grains():
    def panel(x, title, body):
        return f'<g transform="translate({x} 0)"><rect class="g-bx" x="2" y="2" width="150" height="120" rx="10"/>{body}<text class="d-t g-tt" x="77" y="112">{title}</text></g>'
    r = ""
    for cx, cy in ((40, 40), (66, 34), (92, 44), (118, 36), (52, 66), (80, 64), (108, 70)):
        r += f'<circle class="g-g" cx="{cx}" cy="{cy}" r="11"/>'
    r += '<path class="g-bond" d="M50 38h6M76 38h6M102 40h6M60 56l-3 4M90 60l4 0"/>'
    f = ""
    for x, y in ((34, 34), (76, 30), (112, 40), (50, 70), (96, 74)):
        f += f'<path class="g-f" d="M{x} {y}l14 -6l10 12l-6 16l-16 -2Z"/>'
    f += '<path class="g-f" d="M118 62l14 20h-28Z"/>'
    m = ""
    for cx, cy in ((48, 48), (100, 50)):
        m += f'<circle class="g-g" cx="{cx}" cy="{cy}" r="20"/><circle class="g-w" cx="{cx+8}" cy="{cy+10}" r="6"/>'
    m += '<path class="g-ice2" d="M14 86H140"/>'
    return ('<svg viewBox="0 0 470 126" class="dia" role="img" aria-labelledby="gr-t"><title id="gr-t">Three ways snow grains change: rounding makes them bond, faceting makes sharp weak grains, melt and refreeze makes coarse grains and crusts.</title>'
            + panel(0, "rounding: stronger", r) + panel(158, "faceting: weaker", f) + panel(316, "melt-freeze: crust", m) + '</svg>')

def path_dia():
    p = ['<rect class="d-sky" width="480" height="260"/>',
         '<path class="d-rock" d="M0 160L90 40L150 70L230 20L330 80L480 150V260H0Z"/>',
         '<path class="d-snow" d="M0 170L90 40L150 70L230 20L330 80L480 160V260H0Z"/>',
         '<path class="a-start" d="M150 70Q190 30 230 22Q262 48 290 62Q240 110 205 112Q170 104 150 70Z"/>',
         '<path class="a-track" d="M205 112Q212 150 218 186L246 186Q236 150 238 110Z"/>',
         '<path class="a-run" d="M190 186Q232 176 276 188Q300 222 286 244Q232 258 178 244Q166 214 190 186Z"/>',
         '<path class="d-tl" d="M0 200H180M286 200H480"/>']
    for x, y in ((20, 230), (44, 214), (70, 238), (100, 220), (130, 244), (156, 222), (316, 232), (342, 248), (368, 222), (396, 244), (424, 226), (452, 248)):
        p.append(tree(x, y, 1.0))
    p.append('<text class="d-t" x="300" y="44">1 start zone</text><text class="d-t a-s" x="300" y="60">steep, 30–45°</text>')
    p.append('<text class="d-t" x="256" y="136">2 track</text><text class="d-t a-s" x="256" y="152">a gully or a lane in the forest</text>')
    p.append('<text class="d-t" x="26" y="172">3 runout</text><text class="d-t a-s" x="26" y="188">debris stops here</text>')
    return ('<svg viewBox="0 0 480 260" class="dia" role="img" aria-labelledby="path-t"><title id="path-t">An avalanche path: a steep start zone, a track cut through the forest, and a runout zone on flatter ground.</title>'
            + "".join(p) + '</svg>')

def slab_dia():
    p = ['<rect class="d-sky" width="480" height="230"/>',
         '<path class="d-rock" d="M0 40L480 200V230H0Z"/>',
         '<path class="p-round" d="M0 40L480 200L480 182L0 22Z"/>',
         '<path class="p-weak" d="M0 22L480 182L480 178L0 18Z"/>',
         # intact slab upslope
         '<path class="p-slab" d="M0 18L150 68L150 46L0 -4Z"/>',
         # crown face
         '<path class="a-crown" d="M150 68V46"/>',
         # moved slab blocks downslope
         '<path class="p-slab" d="M190 84l40 13v-20l-40 -13Z M240 100l46 15v-20l-46 -15Z M300 120l40 13v-18l-40 -13Z"/>',
         '<path class="a-deb" d="M372 150q20 -14 44 -2q16 -10 36 4q18 -4 28 12L480 190L360 152Z"/>',
         ]
    p.append('<text class="d-t" x="104" y="34" text-anchor="end">crown</text><path class="d-lead" d="M108 30L148 50"/>')
    p.append('<text class="d-t" x="180" y="138">bed surface</text><path class="d-lead" d="M210 124L214 88"/>')
    p.append('<text class="d-t d-warn" x="40" y="80">weak layer</text><path class="d-lead" d="M90 70L100 52"/>')
    p.append('<text class="d-t" x="228" y="60">slab breaks into blocks</text>')
    p.append('<text class="d-t" x="372" y="128">debris</text>')
    return ('<svg viewBox="0 0 480 230" class="dia" role="img" aria-labelledby="slab-t"><title id="slab-t">Slab avalanche cross-section: a cohesive slab breaks at the crown, slides on the weak layer over the bed surface, and piles up as debris.</title>'
            + "".join(p) + '</svg>')

def slope():
    ox, oy, R = 26, 196, 170
    p = []
    def pt(a, r=R):
        return ox + r * math.cos(math.radians(a)), oy - r * math.sin(math.radians(a))
    for a0, a1, cls in ((0, 30, "s-lo"), (30, 45, "s-hi"), (45, 60, "s-st")):
        x0, y0 = pt(a0); x1, y1 = pt(a1)
        p.append(f'<path class="{cls}" d="M{ox} {oy}L{x0:.1f} {y0:.1f}A{R} {R} 0 0 0 {x1:.1f} {y1:.1f}Z"/>')
    for a, lab in ((30, "30°"), (38, "38°"), (45, "45°")):
        x, y = pt(a, R + 4); tx, ty = pt(a, R + 22)
        p.append(f'<path class="s-tk" d="M{ox} {oy}L{x:.1f} {y:.1f}"/><text class="d-t" x="{tx:.1f}" y="{ty+4:.1f}" text-anchor="middle">{lab}</text>')
    x, y = pt(15, R * .6); p.append(f'<text class="d-t" x="{x:.1f}" y="{y:.1f}">rarely start</text>')
    x, y = pt(37.5, R * .62); p.append(f'<text class="d-t s-w" x="{x:.1f}" y="{y:.1f}" text-anchor="middle">most slab</text><text class="d-t s-w" x="{x:.1f}" y="{y+15:.1f}" text-anchor="middle">avalanches</text>')
    x, y = pt(53, R * .72); p.append(f'<text class="d-t" x="{x:.1f}" y="{y:.1f}" text-anchor="middle">sluffs</text>')
    p.append(f'<path class="c-ax" d="M{ox} {oy}H{ox+R+40}"/>')
    return ('<svg viewBox="0 0 280 210" class="dia sm" role="img" aria-labelledby="slope-t"><title id="slope-t">Slope angle gauge: below 30 degrees slab avalanches rarely start, between 30 and 45 degrees most slab avalanches start, with a peak near 38 degrees, steeper slopes sluff often.</title>'
            + "".join(p) + '</svg>')

def types_icons():
    def box(title, body, desc):
        return (f'<figure class="ty"><svg viewBox="0 0 120 96" aria-hidden="true"><rect class="d-sky" width="120" height="96" rx="8"/>'
                f'<path class="d-snow d-sl" d="M0 18L120 78V96H0Z"/>{body}</svg><figcaption><b>{title}</b>{desc}</figcaption></figure>')
    loose = '<circle class="a-pt" cx="24" cy="28" r="3"/><path class="a-loose" d="M24 28Q16 52 36 72Q56 84 66 70Q60 46 24 28Z"/>'
    slab = ('<path class="a-slabf" d="M26 31L58 47L54 56L21 40Z"/><path class="a-slabf" d="M62 49L84 60L80 69L58 58Z"/><path class="a-slabf" d="M88 62L104 70L100 79L84 71Z"/>'
            '<path class="a-crown" d="M26 31L21 40"/><path class="a-crown" d="M6 21L26 31"/>')
    glide = '<path class="g-crk" d="M30 40Q56 30 82 54Q60 44 30 40Z"/><path class="g-crkd" d="M30 40Q56 30 82 54"/>'
    cloud = '<path class="a-cloud" d="M30 60q-8 -14 6 -20q4 -14 20 -10q10 -12 24 -2q16 -2 16 14q12 6 4 18q-6 10 -20 6H40q-12 0 -10 -6Z"/>'
    return ('<div class="types">'
            + box("Loose snow", loose, "starts at a point, fans out")
            + box("Slab", slab, "a whole layer breaks at once")
            + box("Glide crack", glide, "the whole snowpack creeps on smooth ground")
            + box("Powder cloud", cloud, "large dry avalanche turns airborne")
            + '</div>')

# ---------------------------------------------------------------- content
S = []
def sec(id_, title, sub):
    S.append(f'<section class="gsec" id="g-{id_}" aria-labelledby="g-{id_}-h"><h3 id="g-{id_}-h">{title}</h3><p class="gsub">{sub}</p>')
def end():
    S.append('</section>')
def add(x):
    S.append(x)

# ===== Terrain
sec("terrain", "Mountain terrain", "The words guides, bulletins and trail maps use for the shape of a mountain.")
add(anatomy())
add('<div class="terms">')
add(term("summit", "Summit", "peak top", "The highest point of a mountain. A massif can have several summits joined by ridges.",
         spot="The top of the skyline; on a map, a triangle or dot with a height.",
         ski="Lifts rarely reach a real summit: the resort's \"top\" is usually the highest lift station.", num=1))
add(term("arete", "Arête, ridge", "arete ridge crest knife-edge", "A ridge is the line where two slopes meet, linking peaks. An arête is a sharp, narrow ridge, carved by glaciers working on both sides.",
         spot="A thin, sharp skyline edge, often rocky, with snow on one side and rock on the other.",
         ski="Ridges take the wind: one side is scoured hard and icy, the other is loaded with soft snow, often under a cornice.",
         aka="Arête is French for \"fish bone\".", pic="arete", num=2))
add(term("cornice", "Cornice", "cornice overhang lip wind", "An overhanging lip of wind-packed snow on the lee side of a ridge, like a wave about to break.",
         spot="From below or the side: a smooth curl hanging over the edge. From above it looks like ordinary flat snow that simply ends, which is the danger.",
         ski="Stay well back from the edge, because cornices break far behind the lip. A falling cornice can trigger an avalanche on the slope below. Do not linger under cornices on warm afternoons.",
         pic="cornice", num=3))
add(term("couloir", "Couloir", "couloir gully corridor chute", "A steep, narrow gully of snow between rock walls.",
         spot="A white stripe cutting down through a rock face, usually 35–50° or steeper.",
         ski="A classic freeride line, and a funnel: avalanches and rockfall from above all come down it, with no escape to the side. Ski one at a time, early, before the sun hits it.",
         aka="French for \"corridor\".", pic="couloir", num=4))
add(term("col", "Col, saddle", "col saddle pass notch", "The lowest point on a ridge between two peaks.",
         spot="A U- or V-shaped dip in the skyline. On a map, contour lines form an hourglass around it.",
         ski="The natural crossing point for ski tours. Cols channel wind, so they are often scoured hard or carry a cornice.",
         aka="Also: pass, notch (a narrow col).", pic="col", num=5))
add(term("northface", "North face", "north face aspect shade nordwand", "The side of a mountain that faces north. In the northern hemisphere it gets little or no sun in winter. Famous ones: the Eiger, Matterhorn and Grandes Jorasses north faces.",
         spot="On a sunny day it is the side in shadow. On a map, the slope whose downhill direction points north. A phone compass held level, pointing downhill, gives the aspect.",
         ski="Cold, dry powder lasts days longer than on sunny slopes. The same cold keeps weak layers alive for weeks, so many avalanche accidents happen on north-facing slopes. In spring a north face stays hard and icy when south faces are soft.",
         pic="northface", num=6))
add(term("cirque", "Bowl, cirque", "bowl cirque corrie kar amphitheatre", "An amphitheatre-shaped hollow at the head of a valley, carved by a glacier.",
         spot="A half-ring of steep walls around a flatter floor, often holding a lake or a glacier.",
         ski="Wide open powder fields. The walls are avalanche start zones and the floor is where their debris stops; slopes from several sides can release into the same bowl.",
         aka="Also: corrie (Scotland), Kar (German).", pic="cirque", num=7))
add(term("bergschrund", "Bergschrund", "bergschrund crevasse rimaye", "The crevasse at the top of a glacier, where the moving ice pulls away from the ice and snow stuck to the headwall above.",
         spot="A dark line or gap along the foot of the headwall. In winter it can be bridged by snow and hard to see.",
         ski="Often the hardest step in entering or leaving a couloir. A fall above it can end inside it.",
         aka="German; French: rimaye.", pic="bergschrund", num=8))
add(term("glacier", "Glacier", "glacier ice", "A river of ice, built from many years of snow and flowing slowly downhill.",
         spot="Blue-white ice in a valley or cirque, crossed by crevasses, with moraines along its sides.",
         ski="Marked glacier pistes (Tignes, Les 2 Alpes, Hintertux) are safe on the runs. Off the pistes, a glacier needs a rope, a harness and crevasse-rescue skills, or a guide.",
         pic="glacier", num=9))
add(term("crevasse", "Crevasse", "crevasse crack glacier", "A crack in a glacier, often tens of metres deep, opening where the ice bends or speeds up.",
         spot="Open blue cracks where the glacier steepens or turns. Hidden ones show as slight sags or a change of texture in a line across the snow.",
         ski="Snow bridges hide them and weaken in spring and in warm weather. Never ski an unknown glacier unroped without a guide.",
         pic="crevasse", num=10))
add(term("serac", "Serac", "serac icefall ice block tower", "A block or tower of ice where a glacier flows over a steep step and breaks up. A field of them is an icefall.",
         spot="A jumble of blue ice blocks, some as big as houses, on a glacier step or at the top of a cliff.",
         ski="Seracs fall at any time of day or night and in any weather. Never stop beneath them and keep the time spent in their path short.",
         pic="serac", num=11))
add(term("moraine", "Moraine", "moraine debris ridge", "Ridges of rock and gravel a glacier pushes up and leaves behind: lateral moraines along its sides, a terminal moraine at its front.",
         spot="Long, sharp-crested ridges of loose debris along a valley, often bare of trees.",
         ski="The inner walls of a moraine are steep, loose and icy, and the trough beside them is a terrain trap.",
         pic="moraine", num=12))
add(term("treeline", "Treeline", "treeline tree line timberline forest", "The height above which trees stop growing. In the Alps it lies roughly between 1,800 and 2,300 m; it varies with the region and the aspect.",
         spot="Where the forest thins out into scattered trees and then open slopes.",
         ski="Trees give contrast in snowfall and flat light, so storm days are tree days. A straight lane cut down through a forest with no trees in it is usually an avalanche path.",
         pic="treeline", num=13))
add(term("piste", "Piste", "piste run trail groomed", "A marked, groomed and patrolled ski run, protected from avalanches by the resort. See Pistes and markings below.", num=14))
add('</div>')
add('<h4 class="gh">More terrain words</h4><div class="terms">')
add(term("aspect", "Aspect", "aspect orientation facing", "The compass direction a slope faces: a north-facing slope descends towards the north. Bulletins name the aspects where the danger is.",
         spot="Point a phone compass downhill. On a map, the direction that is straight down across the contour lines.",
         ski="Aspect decides sun, wind and snow: see the compass below."))
add(term("chute", "Chute", "chute gully", "A short, steep, narrow run between rocks or trees; a small couloir."))
add(term("gully", "Gully", "gully gulley ravine terrain trap", "A small valley or channel down a slope, cut by water or avalanches.",
         ski="Snow from both sides slides into it, so even a small avalanche can bury someone deeply in a gully."))
add(term("spine", "Spine", "spine flute alaska", "A narrow ridge of snow on a steep face, between runnels (flutes) where sluff runs down. Typical of Alaska and the Andes."))
add(term("convex", "Convex roll", "convex roll rollover", "A place where a slope gets steeper, so you cannot see what is below.",
         ski="The snow is stretched over the roll, which makes it a common trigger point for slab avalanches."))
add(term("trap", "Terrain trap", "terrain trap", "Terrain that makes the result of an avalanche much worse: a gully, a creek bed, a hollow or a lake that collects deep debris, or cliffs and trees that injure.",
         ski="A small slope above a trap can kill. Ask \"what happens if this slides?\", not only \"will it slide?\"."))
add(term("windward", "Windward, lee", "windward leeward lee loaded scoured", "The windward side faces the wind and is scoured. The lee (leeward) side is sheltered, and the wind drops its snow there as cornices and wind slabs.",
         spot="Rime and sastrugi point into the wind; cornices overhang the lee side.",
         ski="Fresh wind-loaded lee slopes are the most likely place to trigger a slab."))
add(term("pillow", "Pillow, wind lip", "pillow wind lip drift", "Pillows are rounded mounds of snow over boulders or stumps. A wind lip is a small cornice-like drift on a roll or a ridge."))
add('</div>')
add('<h4 class="gh">Aspect: north, south and the sun</h4><div class="aspect">' + rose() +
    '<div class="aspect-t"><p><b>North-facing</b> (NW, N, NE): shade all winter, cold and dry snow, powder stays good for days. Weak layers form and last here too, and most avalanche accidents happen on these slopes.</p>'
    '<p><b>East-facing</b>: morning sun. In spring it softens first, so ski it early.</p>'
    '<p><b>South-facing</b> (SE, S, SW): the most sun. Powder turns heavy or crusty within a day or two; in spring this is where the corn snow is, and where wet avalanches start in the afternoon.</p>'
    '<p><b>West-facing</b>: afternoon sun; it softens last in the day.</p>'
    '<p class="note">In the southern hemisphere the sun is in the north, so it is the other way round.</p></div></div>')
end()

# ===== Snow
sec("snow", "How snow forms", "From a crystal in a cloud to powder, crust or slush on the slope.")
add('<p>Snow crystals grow in clouds colder than 0 °C. Water vapour freezes onto a speck of dust or pollen and builds a six-sided ice crystal. Its shape depends on the temperature and the moisture of the cloud: thin plates, needles and columns, or the classic six-armed star (a stellar dendrite) around −15 °C in moist air. Stars pack loosely, so the lightest powder falls from cold, moist clouds. Crystals that fall through supercooled droplets get coated with rime and can end up as graupel pellets.</p>')
add(f'<figure class="dg">{crystals()}<figcaption>Crystal shape by the temperature of the cloud (after Nakaya and Libbrecht). Wetter air grows bigger, more branched crystals.</figcaption></figure>')
add(photo("dendrite"))
add('<p>Once on the ground, snow keeps changing. Fresh powder can be 90–95% air: about 50–100 kg/m³, a tenth of the weight of water. Wind breaks the crystals into fine grains and packs them into dense slabs; days of settling, sun and melt make it heavier still: settled snow weighs about 200–350 kg/m³, wet spring snow 400–500 kg/m³.</p>')
add('<h4 class="gh">Types of snow you ski on</h4><div class="terms">')
add(term("powder", "Powder", "powder pow fresh blower champagne", "Fresh, light, untouched snow. \"Blower\" or \"champagne\" powder is the very light, dry kind from cold storms.",
         spot="Smooth, soft, untracked snow after a snowfall; it puffs up when you ski it.",
         ski="Best in the first hours after a storm, on cold and sheltered slopes. Sun, wind and skiers ruin it within a day or two."))
add(term("crud", "Crud", "crud chopped tracked heavy", "Powder that has been tracked out, or has turned heavy and lumpy. Hard to ski evenly."))
add(term("windpack", "Wind-packed snow", "wind packed board wind crust", "Snow pressed into a firm, chalky surface by the wind. It can carry you, or break into slabs.",
         spot="Matt, dull surface that squeaks; ripples; your skis barely sink in.",
         ski="On a lee slope a hollow, drum-like sound underfoot is a warning: it can be a wind slab."))
add(term("sastrugi", "Sastrugi", "sastrugi wind ridges", "Hard ridges and grooves carved into the snow by strong wind, like frozen waves.",
         spot="Sharp ridges a few cm to tens of cm high, all lined up with the wind.",
         ski="Unpleasant, jarring skiing. They show where the wind took snow from, so look for where it put it: on the lee slopes nearby.",
         pic="sastrugi"))
add(term("crust", "Crust", "crust sun crust rain crust breakable", "A hard layer on top of softer snow, made by sun, rain or wind. A breakable crust holds for one turn and breaks on the next.",
         ski="Once buried, a crust is a smooth surface for a slab to slide on, and weak facets often form around it."))
add(term("corn", "Corn snow", "corn spring snow firn melt freeze", "Coarse round grains made by the daily melt and refreeze of spring. When the top few cm soften, it is some of the best snow of the year.",
         spot="Frozen hard and rough in the morning, then a smooth, buttery, granular surface once the sun has worked on it.",
         ski="Timing is everything: east slopes first, then south, then west. Too early it is ice, too late it is slush and wet avalanches start.",
         pic="corn"))
add(term("slush", "Slush, wet snow", "slush wet snow sticky mashed potatoes", "Snow that is soaked with meltwater or rain. Heavy, slow and sticky.",
         ski="If you sink to the boot top in wet snow, the snowpack is losing strength: time to leave steep slopes."))
add(term("ice", "Hardpack, ice", "ice hardpack boilerplate", "Snow that has been packed, melted and refrozen into a hard, slick surface. \"Boilerplate\" in North American slang."))
add(term("groomed", "Groomed, corduroy", "groomed corduroy piste basher", "Snow smoothed by a snow groomer at night, leaving fine ribs like corduroy. Best first thing in the morning."))
add(term("graupel", "Graupel", "graupel pellets soft hail", "Soft, round pellets of rimed snow, 2–5 mm, from showery, convective storms.",
         spot="Little white balls that bounce and roll, collecting at the foot of steep slopes.",
         ski="A buried graupel layer acts like ball bearings for a day or two."))
add(term("rime", "Rime", "rime hoarfrost ice feathers fog", "Ice feathers that grow on rocks, trees and lift towers when supercooled fog or cloud freezes on contact. They grow into the wind.",
         spot="White feathers sticking out on one side of every object.",
         ski="Rime shows which way the wind blew, so the lee side is the other way.", pic="rime"))
add('</div>')
end()

# ===== Snowpack
sec("pack", "Snowpack and layers", "Every snowfall leaves a layer. Avalanches happen when a strong layer sits on a weak one.")
add('<p>A season of snowfalls builds a layered pack, a little like the rings of a tree. Each layer keeps a record of its weather: a sunny week leaves a crust, a clear cold night leaves frost on the surface, a storm leaves new snow, the wind leaves a dense slab. What matters for avalanches is how the layers are bonded to each other.</p>')
add(f'<figure class="dg">{profile()}<figcaption>A snow profile, as dug in a snow pit. Bars show how hard each layer is: fist, four fingers, one finger, pencil or knife can be pushed into it. A hard slab on a soft, weak layer is the recipe for a slab avalanche.</figcaption></figure>')
add('<h4 class="gh">How layers change</h4>')
add(f'<figure class="dg">{grains()}</figure>')
add('<div class="terms">')
add(term("rounding", "Rounding, settling", "rounding settlement sintering equilibrium", "When the temperature changes little through the pack, sharp crystals round off and sinter together with ice bonds. The snow settles and gets stronger. This is why the danger usually falls in the days after a snowfall."))
add(term("faceting", "Faceting", "facets faceting kinetic temperature gradient", "When the ground is warm (about 0 °C) and the surface is very cold, a steep temperature gradient moves vapour up through the pack. Grains grow into angular facets that hardly bond. Typical in a thin, early-season snowpack during cold, clear weather.",
         spot="In a pit: a layer of sugary, loose grains that run through your fingers.", pic="facets"))
add(term("depthhoar", "Depth hoar", "depth hoar facets cup crystals sugar snow", "Large, cup-shaped faceted crystals near the ground, the end stage of faceting. A notorious persistent weak layer that can last all season.",
         ski="Avalanches that step down to depth hoar are deep and huge, and can be triggered from a thin spot of the pack, near rocks.", pic="depthhoar"))
add(term("surfacehoar", "Surface hoar", "surface hoar frost feathers", "Frost that grows on the snow surface on clear, calm, cold nights: sparkling feathers and plates, up to a few cm.",
         spot="Glittering flakes on the snow in the morning sun, especially in shady, sheltered places.",
         ski="Beautiful to ski, deadly once buried: it becomes a thin, persistent weak layer that can stay reactive for weeks.", pic="surfacehoar"))
add(term("meltfreeze", "Melt-freeze crust", "melt freeze crust", "Sun or rain melts the surface and the night refreezes it into a hard crust. Buried, it becomes a bed surface, and facets often grow just above or below it."))
add(term("pit", "Reading the snowpack", "pit test hand hardness pole probe", "Pushing a ski pole straight down, handle first, gives a quick feel of hard and soft layers. A snow pit and stability tests (the compression or extended column test) show how layers break.",
         ski="These tests need practice and do not replace the bulletin. Learn them on an avalanche course."))
add('</div>')
end()

# ===== Avalanches
sec("aval", "Avalanches", "How they form, how to recognise the terrain, and how danger is rated.")
add('<p>Most people caught in avalanches trigger them themselves. A slab avalanche needs four things: a slope steep enough (about 30° or more), a cohesive slab, a weak layer under it, and a trigger, which is usually the extra weight of a skier on a weak spot. Fresh snow, wind and warming are what make the slab and the weak layer react.</p>')
add(f'<figure class="dg">{path_dia()}<figcaption>An avalanche path. Debris can run far out onto flat ground, so the runout zone is dangerous even where the slope is gentle.</figcaption></figure>')
add(f'<figure class="dg">{slab_dia()}<figcaption>Anatomy of a slab avalanche. The slab can release from far away if the weak layer is connected: a skier on flat ground can trigger the slope above.</figcaption></figure>')
add('<h4 class="gh">Types of avalanche</h4>')
add(types_icons())
add('<div class="terms">')
add(term("slab", "Slab avalanche", "slab avalanche crown fracture", "A cohesive layer breaks along a straight fracture line, the crown, and slides as blocks on a weak layer. Slabs cause most avalanche deaths.",
         spot="After the event: a straight, sharp wall across the slope. Before it: wind-loaded lee slopes, whumpfs and shooting cracks.",
         ski="Can be triggered from below, from the side or from a distance. Speeds can exceed 100 km/h.", pic="slabaval"))
add(term("loose", "Loose-snow avalanche", "loose snow sluff point release", "Snow without cohesion starts at a point and gathers more as it goes, fanning out into a teardrop shape. Small dry ones are called sluff.",
         spot="A single point at the top, a widening fan below.",
         ski="Usually small, but they can carry you over cliffs or into a gully. On steep runs, let your sluff go past.", pic="looseaval"))
add(term("wet", "Wet-snow avalanche", "wet snow avalanche spring warming rain", "Released when melt water or rain weakens the pack: in spring afternoons, on sunny slopes, after the first rain on snow.",
         spot="Rollerballs (snowballs rolling down by themselves), sinking deep into wet snow, small wet slides on sunny slopes.",
         ski="Start early and finish before the snow turns wet. A night without a refreeze (cloudy and mild) is a warning.", pic="wet"))
add(term("glide", "Glide avalanche", "glide crack fish mouth gliding snow", "The whole snowpack slowly slides on smooth ground (grass, rock slabs) and opens glide cracks, \"fish mouths\". It can release at any moment, day or night, without a trigger.",
         spot="Dark, curved cracks in the snow showing ground underneath.",
         ski="Do not stop or ski below glide cracks.", pic="glide"))
add(term("powdercloud", "Powder avalanche", "powder cloud avalanche airborne", "A large dry avalanche whose snow becomes airborne as a fast cloud, sometimes over 200 km/h. Its air blast can flatten forest far ahead of the debris."))
add(term("debris", "Debris", "debris deposit", "The snow an avalanche leaves at the bottom: blocks and balls set hard like concrete within seconds of stopping, which is why buried people cannot dig themselves out.",
         spot="Lumpy, dirty piles at the foot of slopes and gullies: a sign of recent activity.", pic="debris"))
add('</div>')
add('<h4 class="gh">Slope angle</h4><div class="aspect">' + slope() +
    '<div class="aspect-t"><p>Slab avalanches mostly start on slopes of 30–45°, most often around 38°. Steeper slopes sluff often and rarely build big slabs; gentler ones rarely release, but debris from above can still reach them.</p>'
    '<p>Slopes feel steeper than they are: a steep black piste is often only about 25–30°. Measure: inclinometer apps on a phone, or slope-angle map layers such as IGN Géoportail (France, \"Carte des pentes\") or swisstopo (\"Slopes over 30°\").</p></div></div>')
add('<h4 class="gh">The five avalanche problems</h4><p>European bulletins (EAWS) name the problem behind the danger, with the aspects and heights where it is found. Each one calls for different choices.</p><div class="terms">')
add(term("p-new", "New snow", "new snow problem", "A lot of fresh snow, especially with wind. Danger is highest during and right after the storm and usually falls within a few days."))
add(term("p-wind", "Wind slab", "wind slab problem drifted", "Wind-drifted snow on lee slopes, behind ridges, in gullies and bowls. Often easy to trigger and easy to spot: avoid fresh drifts.", pic="windslab"))
add(term("p-pwl", "Persistent weak layer", "persistent weak layer problem", "Buried surface hoar, facets or depth hoar. Hard to spot, can be triggered from far away, lasts weeks. Calls for wide margins."))
add(term("p-wet", "Wet snow", "wet snow problem", "Warming, sun or rain soaking the pack. Follows the clock: plan to be off sunny slopes by midday in spring."))
add(term("p-glide", "Gliding snow", "gliding snow problem", "The whole pack gliding on smooth ground. Hard to predict: stay away from glide cracks."))
add('</div>')
add('<h4 class="gh">European avalanche danger scale</h4><p>Read the bulletin every day you go off-piste. Most avalanche deaths happen at levels 2 and 3, the days when the snow looks fine and people go out.</p>')
DS = [("1", "Low", "d1", "Generally stable. Triggering is possible only with large loads, on very few extreme slopes. Only small avalanches."),
      ("2", "Moderate", "d2", "Mostly well bonded, but less so on some steep slopes. Triggering is possible mainly with large loads on the slopes the bulletin names. No large natural avalanches expected."),
      ("3", "Considerable", "d3", "Weakly bonded on many steep slopes. A single skier can trigger avalanches, sometimes large ones; whumpfs and shooting cracks are typical. The critical level for off-piste."),
      ("4", "High", "d4", "Weakly bonded on most steep slopes. Triggering is likely even by a single skier on many steep slopes; many large natural avalanches."),
      ("5", "Very high", "d5", "Generally unstable. Many very large natural avalanches, reaching roads and valleys, even on moderately steep terrain.")]
add('<ol class="danger">' + "".join(f'<li><span class="dl {c}">{n}</span><div><b>{t}</b><p>{d}</p></div></li>' for n, t, c, d in DS) + '</ol>')
add('<p class="note">At the lifts of many French resorts flags show the level: yellow for 1–2, yellow and black chequered for 3–4, black for 5.</p>')
add('<h4 class="gh">Warning signs: stop and rethink</h4><ul class="flags">'
    '<li>Recent avalanches on similar slopes.</li>'
    '<li>A \"whumpf\": the snowpack collapses under you with a sound.</li>'
    '<li>Shooting cracks running out from your skis.</li>'
    '<li>Heavy snowfall in the last one to three days.</li>'
    '<li>Strong wind moving snow: plumes off the ridges, fresh drifts and cornices.</li>'
    '<li>Rapid warming, rain on snow, or no refreeze overnight.</li></ul>')
add('<h4 class="gh">Before you leave the piste</h4><div class="terms">')
add(term("gear", "Transceiver, shovel, probe", "beacon transceiver dva lvs shovel probe airbag gear", "Every person carries all three and knows how to use them; an airbag pack adds a chance of staying on the surface. Check transceivers at the start of every day.",
         ski="Most buried people who survive are dug out within about 15 minutes. After that the chance falls fast, so there is no time to fetch help: your partners are the rescue.", pic="beacon"))
add(term("plan", "Plan and habits", "plan habits one at a time safe spot", "Read the bulletin, choose terrain to match it, ski steep slopes one at a time, stop in safe spots out of the path, keep sight of each other, and be ready to turn back."))
add(term("caught", "If someone is caught", "caught buried rescue 112", "Watch them and mark where you last saw them. Call 112 if you can do it in seconds, switch transceivers to search, search the debris below the last-seen point, pinpoint with the probe, and dig in from downhill.",
         ski="If you are caught yourself: try to get to the side, pull the airbag, fight to stay on top, and as it slows, push a hand up and make an air space in front of your face."))
add('</div>')
add('<p class="note"><b>Bulletins:</b> <a href="https://www.avalanches.org/" target="_blank" rel="noopener">avalanches.org</a> (all European services: France, Spain, Andorra, Austria, Slovenia and more), <a href="https://www.meteofrance.com/meteo-montagne" target="_blank" rel="noopener">Météo-France montagne</a> (French Alps and Pyrenees), <a href="https://avalanche.org/" target="_blank" rel="noopener">avalanche.org</a> (USA), <a href="https://avalanche.ca/" target="_blank" rel="noopener">avalanche.ca</a> (Canada). Where there is no bulletin, ask the ski patrol.</p>')
add('<p class="note">This guide explains words and ideas. It is not training: take an avalanche course, and go off-piste with a guide until you have.</p>')
end()

# ===== Pistes
sec("pistes", "Pistes and markings", "What the colours, poles and words on the trail map mean.")
add('<div class="grades"><div><h4>Europe</h4><ul>'
    '<li><span class="gd" style="background:#2e9b4f"></span><b>Green</b> beginner (France, Spain, Andorra)</li>'
    '<li><span class="gd" style="background:#1f6fe0"></span><b>Blue</b> easy</li>'
    '<li><span class="gd" style="background:#d2312d"></span><b>Red</b> intermediate</li>'
    '<li><span class="gd" style="background:#111"></span><b>Black</b> difficult</li></ul></div>'
    '<div><h4>North America</h4><ul>'
    '<li><svg class="gs" viewBox="0 0 20 20"><circle cx="10" cy="10" r="8" fill="#2e9b4f"/></svg><b>Green circle</b> easiest</li>'
    '<li><svg class="gs" viewBox="0 0 20 20"><rect x="2" y="2" width="16" height="16" fill="#1f6fe0"/></svg><b>Blue square</b> intermediate</li>'
    '<li><svg class="gs" viewBox="0 0 20 20"><path d="M10 1L19 10L10 19L1 10Z" fill="#111"/></svg><b>Black diamond</b> difficult</li>'
    '<li><svg class="gs gs2" viewBox="0 0 36 20"><path d="M9 1L17 10L9 19L1 10Z M27 1L35 10L27 19L19 10Z" fill="#111"/></svg><b>Double black</b> experts only</li></ul></div></div>'
    '<p class="note">Grades are set by each resort, so a red in one place can be a black in another. Japanese resorts usually mark runs beginner, intermediate and advanced, with colours that vary.</p>')
add('<div class="terms">')
add(term("route", "Ski route, itinerary", "ski route itinerary skiroute freeride route yellow orange", "A marked run that is usually protected from avalanches but is not groomed, and often not patrolled like a piste. Shown on trail maps with dashed lines or yellow and orange markers; the rules differ by country and resort."))
add(term("offpiste", "Off-piste, freeride", "off piste hors piste freeride sidecountry", "Anything outside marked pistes and routes. No grooming, no avalanche control, no patrol: you are responsible for yourself and for anyone below you. Side-country is off-piste reached from the lifts."))
add(term("touring", "Ski touring, backcountry", "ski touring backcountry skinning randonnee skins splitboard", "Climbing on skis with skins and free heels, then skiing down, away from the lifts. Ski touring in Europe, backcountry skiing in North America."))
add(term("poles", "Piste markers", "piste markers poles marking", "Poles along the edges of a piste, in the colour of its grade, often numbered towards the bottom so rescuers can find you. Crossed poles or a rope mean closed; yellow-and-black signs warn of danger.",
         spot="In fog, follow the poles: they show the safe edge of the run.", pic="markers"))
add('</div>')
end()

GUIDE_CSS = r"""
<style>
#guide .gintro{color:var(--mute);margin:0 0 6px}
#guide .gtools{position:sticky;top:var(--dock,0px);z-index:5;background:var(--bg);padding:8px 0;display:flex;flex-direction:column;gap:8px;border-bottom:1px solid var(--line)}
#guide .gq{width:100%;padding:0 12px;border:1px solid var(--line);background:var(--panel);color:var(--ink)}
#guide .gnav{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none;margin:0 -4px;padding:0 4px}
#guide .gnav::-webkit-scrollbar{display:none}
#guide .gnav a{flex:none;display:inline-flex;align-items:center;min-height:40px;padding:0 14px;border:1px solid var(--line);border-radius:999px;text-decoration:none;font-size:.9375rem;font-weight:600;background:var(--panel);white-space:nowrap}
#guide .gnav a[aria-current=true]{background:var(--snow);border-color:var(--snow);color:#fff}
#guide .gsec{scroll-margin-top:120px;padding-top:18px}
#guide h3{font-family:"Barlow Condensed","Arial Narrow",sans-serif;font-size:1.875rem;line-height:1.1;margin:10px 0 2px}
#guide .gsub{color:var(--mute);margin:0 0 12px}
#guide .gh{font-size:1.0625rem;margin:22px 0 8px}
#guide p{max-width:72ch}
#guide .gsec>p,#guide .aspect-t p{color:var(--ink)}
#guide .note{color:var(--mute);font-size:.9375rem}
#guide a{color:var(--snow)}
#guide .dg{margin:12px 0;padding:10px;background:var(--panel);border:1px solid var(--line);border-radius:14px;max-width:760px}
#guide .dg figcaption{color:var(--mute);font-size:.875rem;margin-top:6px}
#guide .dia{width:100%;height:auto;display:block}
#guide .dia.sm{max-width:320px;margin:0 auto}
#guide .legend{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:2px 12px;margin:8px 0 0;padding-left:1.6em;font-size:.9375rem}
#guide .legend a{display:inline-block;padding:5px 0;text-decoration:none;color:var(--ink)}
#guide .legend li::marker{color:var(--snow);font-weight:700}
#guide .terms{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:10px}
#guide .term{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:12px 14px;scroll-margin-top:120px}
#guide .term.hit{border-color:var(--snow);box-shadow:0 0 0 2px var(--snow)}
#guide .term h4{margin:0 0 4px;font-size:1.0625rem;display:flex;align-items:center;gap:8px}
#guide .term p{margin:6px 0 0;font-size:.9375rem;color:var(--mute)}
#guide .term p.def{color:var(--ink)}
#guide .term p b{color:var(--ink)}
#guide .term .aka{font-size:.8125rem;margin:0;font-style:italic}
#guide .no{flex:none;width:24px;height:24px;border-radius:50%;background:var(--snow);color:#fff;font-size:.8125rem;display:inline-grid;place-items:center}
#guide .ph{margin:10px 0 0}
#guide .ph img{width:100%;height:auto;aspect-ratio:3/2;object-fit:cover;border-radius:10px;display:block;background:var(--panel2)}
#guide .ph figcaption{font-size:.8125rem;color:var(--mute);margin-top:4px}
#guide .ph .cr{display:block;font-size:.75rem}
#guide .ph .look{display:block;color:var(--ink,inherit);margin-top:3px}
#guide .gsec>.ph{max-width:520px}
#guide .aspect{display:grid;grid-template-columns:minmax(0,320px) minmax(0,1fr);gap:16px;align-items:center;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:12px;max-width:900px}
#guide .types{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px;margin:0 0 10px}
#guide .ty{margin:0;background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:8px}
#guide .ty svg{width:100%;height:auto;display:block}
#guide .ty figcaption{font-size:.8125rem;color:var(--mute);margin-top:4px}
#guide .ty figcaption b{display:block;color:var(--ink);font-size:.9375rem}
#guide .danger{list-style:none;padding:0;margin:0;display:flex;flex-direction:column;gap:8px;max-width:760px}
#guide .danger li{display:flex;gap:12px;align-items:flex-start;background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:10px 12px}
#guide .danger p{margin:2px 0 0;font-size:.9375rem;color:var(--mute)}
#guide .dl{flex:none;width:40px;height:40px;border-radius:8px;display:grid;place-items:center;font-weight:700;font-size:1.25rem}
#guide .d1{background:#ccff66;color:#1d2a00}#guide .d2{background:#ffff00;color:#2a2600}#guide .d3{background:#ff9900;color:#2a1600}
#guide .d4{background:#ff0000;color:#fff}#guide .d5{background:repeating-conic-gradient(#ff0000 0 25%,#000 0 50%) 0 0/20px 20px;color:#fff;text-shadow:0 0 3px #000,0 0 3px #000}
#guide .flags{max-width:72ch;padding-left:1.2em}#guide .flags li{margin:4px 0}
#guide .grades{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px;max-width:760px}
#guide .grades>div{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:10px 14px}
#guide .grades h4{margin:0 0 6px}#guide .grades ul{list-style:none;margin:0;padding:0}
#guide .grades li{display:flex;align-items:center;gap:8px;min-height:32px;font-size:.9375rem}
#guide .gd{width:28px;height:14px;border-radius:3px;flex:none}
#guide .gs{width:20px;height:20px;flex:none}#guide .gs2{width:36px}
#guide .gempty{color:var(--mute);padding:16px 0}
#guide [hidden]{display:none!important}
/* diagram paint */
#guide .d-sky{fill:var(--panel2)}
#guide .d-far{fill:light-dark(#cfdbe6,#1c3247)}
#guide .d-rock{fill:light-dark(#86939f,#4a5c6c)}
#guide .d-dark{fill:light-dark(#56636f,#2d3b48)}
#guide .d-snow{fill:light-dark(#fff,#dce7f0)}
#guide .d-shade{fill:light-dark(#c3d2e1,#9db1c3)}
#guide .d-edge{stroke:light-dark(#9fb1c2,#6f869a);stroke-width:1.5}
#guide .d-ice{fill:light-dark(#bfe2f5,#86bedc)}
#guide .d-icee{stroke:light-dark(#4f8fb5,#2f6585);stroke-width:1.2}
#guide .d-crack{fill:none;stroke:light-dark(#2f6585,#173b52);stroke-width:2;stroke-linecap:round}
#guide .d-mor{fill:light-dark(#a8998a,#75695b)}
#guide .d-tree{fill:light-dark(#2f6b4f,#3f8a66)}
#guide .d-trunk{stroke:light-dark(#6b4f3a,#8a6a50);stroke-width:2}
#guide .d-piste{fill:light-dark(#fff,#e9f1f8);stroke:var(--snow);stroke-width:1.5}
#guide .d-cord{stroke:light-dark(#c9d6e2,#b5c6d6);stroke-width:2}
#guide .d-ridge{fill:none;stroke:light-dark(#2b3742,#1b2630);stroke-width:3;stroke-linejoin:round}
#guide .d-tl{stroke:var(--mute);stroke-width:1.5;stroke-dasharray:6 5}
#guide .d-sun{fill:#f5c542}
#guide .d-sl{stroke:light-dark(#9fb1c2,#6f869a);stroke-width:1.2}
#guide .d-sky-l{fill:none;stroke:light-dark(#7d8fa1,#8fa6bb);stroke-width:1.6;stroke-linejoin:round}
#guide .d-lead{stroke:var(--ink);stroke-width:1.5}
#guide .d-mk circle{fill:var(--snow);stroke:light-dark(#fff,#0a1520);stroke-width:2.5}
#guide .d-mk text{fill:#fff;font:700 16px Inter,system-ui,sans-serif;text-anchor:middle}
#guide .d-t{fill:var(--ink);font:600 13px Inter,system-ui,sans-serif;paint-order:stroke;stroke:var(--panel2);stroke-width:3px;stroke-linejoin:round}
#guide .d-warn{fill:#c4372c}
#guide .r-cold{fill:light-dark(#b9d3ee,#24496e)}#guide .r-mid{fill:light-dark(#dfe8f0,#2a3e52)}#guide .r-warm{fill:light-dark(#f8e2a8,#6b5420)}
#guide .r-cold,#guide .r-mid,#guide .r-warm{stroke:var(--panel);stroke-width:2}
#guide .r-t{fill:var(--ink);font:700 14px Inter,system-ui,sans-serif;text-anchor:middle}
#guide .r-risk{fill:none;stroke:#c4372c;stroke-width:5;stroke-linecap:round}
#guide .r-rt{fill:#c4372c}
#guide .r-sunp{fill:none;stroke:#e7a614;stroke-width:2;stroke-dasharray:4 5}
#guide .r-c{fill:var(--ink)}
#guide .aspect .d-t{stroke:var(--panel)}
#guide .w-ar{fill:none;stroke:var(--snow);stroke-width:2.5;stroke-linecap:round}
#guide .w-ah{fill:none;stroke:var(--snow);stroke-width:2.5;stroke-linecap:round;stroke-linejoin:round}
#guide .w-p{fill:light-dark(#fff,#dce7f0);stroke:var(--mute);stroke-width:.8}
#guide .d-slab{fill:light-dark(#dbe8f6,#b9cde0);stroke:light-dark(#7d97b0,#58728a);stroke-width:1.2}
#guide .d-crackr{stroke:#c4372c;stroke-width:2.5;stroke-dasharray:4 3}
#guide .c-b0{fill:light-dark(#eaf2fa,#14283a)}#guide .c-b1{fill:light-dark(#dde9f5,#1a3248)}
#guide .c-gl{fill:light-dark(#fff,#dce7f0);stroke:var(--snow);stroke-width:1.6}
#guide .c-ln{fill:none;stroke:var(--snow);stroke-width:2;stroke-linecap:round}
#guide .c-ax{stroke:var(--mute);stroke-width:1.5}
#guide .c-tk{text-anchor:middle;font-weight:400;font-size:12px}
#guide .c-lab{text-anchor:middle;font-size:12px}
#guide .dg .d-t{stroke:var(--panel)}
#guide .p-new{fill:light-dark(#fff,#e6eef5);stroke:var(--line)}
#guide .p-slab{fill:light-dark(#cfe0f3,#9fb9d2);stroke:light-dark(#7d97b0,#58728a)}
#guide .p-weak,#guide .p-weak2{fill:#e8817a}
#guide .p-crust{fill:light-dark(#7fa6c8,#5d86ab)}
#guide .p-round{fill:light-dark(#e3ebf3,#7a92a8);stroke:var(--line)}
#guide .p-gr{fill:light-dark(#8b7a66,#5e5244)}
#guide .p-n{font-weight:400;font-size:12px}
#guide .p-h{font-weight:400;font-size:11px;fill:var(--mute)}
#guide .p-br{fill:none;stroke:var(--ink);stroke-width:1.5}
#guide .p-brw{stroke:#c4372c}
#guide .g-bx{fill:var(--panel2);stroke:var(--line)}
#guide .g-g{fill:light-dark(#fff,#dce7f0);stroke:var(--snow);stroke-width:1.5}
#guide .g-bond{stroke:var(--snow);stroke-width:5;stroke-linecap:round}
#guide .g-f{fill:light-dark(#fff,#dce7f0);stroke:#c4372c;stroke-width:1.5;stroke-linejoin:miter}
#guide .g-w{fill:light-dark(#9cc8ee,#5a8fbf)}
#guide .g-ice2{stroke:light-dark(#7fa6c8,#5d86ab);stroke-width:6;stroke-linecap:round}
#guide .g-tt{text-anchor:middle;font-size:12px;stroke:var(--panel2)}
#guide .a-start{fill:#e8817a;opacity:.55}
#guide .a-track{fill:#e7a614;opacity:.55}
#guide .a-run{fill:light-dark(#b8c7d6,#8aa2b8);stroke:var(--mute);stroke-dasharray:3 3}
#guide .a-s{font-weight:400;font-size:12px}
#guide .a-crown{stroke:#c4372c;stroke-width:3;fill:none;stroke-linecap:round}
#guide .a-deb{fill:light-dark(#dbe8f6,#b9cde0);stroke:light-dark(#7d97b0,#58728a)}
#guide .a-pt{fill:#c4372c}
#guide .a-loose{fill:light-dark(#dbe8f6,#b9cde0);stroke:light-dark(#7d97b0,#58728a);stroke-dasharray:2 2}
#guide .a-slabf{fill:light-dark(#dbe8f6,#b9cde0);stroke:light-dark(#7d97b0,#58728a)}
#guide .g-crk{fill:light-dark(#6b5a48,#4b3f33)}
#guide .g-crkd{fill:none;stroke:#c4372c;stroke-width:1.5}
#guide .a-cloud{fill:light-dark(#eef3f8,#dce7f0);stroke:light-dark(#9fb1c2,#6f869a)}
#guide .s-lo{fill:light-dark(#d9ead7,#22402b)}#guide .s-hi{fill:light-dark(#ffcf8a,#7a4b10)}#guide .s-st{fill:light-dark(#dfe5ea,#2a3a48)}
#guide .s-tk{stroke:var(--ink);stroke-width:1;stroke-dasharray:3 3}
#guide .s-w{fill:light-dark(#8a3a00,#ffd9a8)}
@media(max-width:640px){
  #guide .aspect{grid-template-columns:1fr}
  #guide .terms{grid-template-columns:1fr}
  #guide h3{font-size:1.625rem}
  #guide .gsec,#guide .term{scroll-margin-top:112px}
}
</style>
"""

NAV = [("terrain", "Terrain"), ("snow", "Snow"), ("pack", "Snowpack"), ("aval", "Avalanches"), ("pistes", "Pistes")]
head = ('<p class="gintro">A pocket reference for the mountain words used in forecasts, bulletins and on the hill, with diagrams and photos.</p>'
        '<div class="gtools"><input class="gq" id="gq" type="search" placeholder="Find a word: couloir, cornice, depth hoar…" aria-label="Find a word in the guide" autocomplete="off" enterkeyhint="search">'
        '<nav class="gnav" aria-label="Guide sections">' + "".join(f'<a href="#g-{i}" data-s="{i}">{t}</a>' for i, t in NAV) + '</nav></div>'
        '<p class="gempty" id="gempty" hidden>No match. Try another word.</p>')

credits = [p for p in PHOTOS.values()]
cred = ""
if credits:
    cred = ('<details class="note gcred"><summary>Photo credits</summary><ul>' +
            "".join(f'<li>{e(p["term"])}: <a href="{e(p["commons_page"])}" target="_blank" rel="noopener">{e(p["author"])}</a>, <a href="{e(p["license_url"])}" target="_blank" rel="noopener">{e(p["license"])}</a>, Wikimedia Commons</li>' for p in credits) +
            '</ul></details>')

out = GUIDE_CSS + head + "".join(S) + cred
open(OUT, "w").write(out)
used = sorted(PHOTOS)
print("written", OUT, len(out), "bytes; photos available:", len(used))
