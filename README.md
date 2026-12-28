# Snow forecast app

**Live:** https://nubreed004.github.io/snow-forecast-app/

A mobile-first ski forecast that answers one question: when should I go skiing? Built on the free [Open-Meteo](https://open-meteo.com/) API.

- **Home: where to ski:** the start screen rates every resort for today and the next two days (two requests to Open-Meteo in all, one at mid-mountain and one at the top, cached for 45 minutes). Your favorites come first, then the resorts with ideal conditions (powder, bluebird, or fresh snow with sun), best first, and the full ranking on request. Tap a resort for its forecast; tap the star to keep it.
- **Navigation:** Home, Forecast and Guide tabs, pinned at the top of the screen. On the forecast, the Top/Mid/Base switch sits above the table it controls, with each height, and stays in view while you read the table.
- **Verdict first:** the next powder day (15 cm or more of fresh snow at mid-mountain), or the best bet when there is none, with a snow stake that fills to the fresh snow.
- **When to go:** a swipeable strip of up to 16 days, each rated Powder, Bluebird powder, Fresh snow, Fresh & sunny, Sunny, Average, Soft snow, Rain or Wind hold. A tile fills with blue by its fresh snow.
- **Day by day:** three columns a day, morning 06–12, afternoon 12–18 and night 18–06 (night columns tinted), from the current block onward, at the top, middle or base of the lifts: snow, weather, rain, freezing level, temperature, feels-like, wind and gusts, cloud.
- **Choose a resort:** 117 resorts: 61 French (34 Alps, 27 Pyrenees), 3 in Andorra, 27 in Spain (14 Pyrenees, 13 in the other ranges: Cantabrian, Sistema Central, Sistema Ibérico, La Rioja, Galicia, Sierra Nevada), 5 Swiss, 6 Austrian, 4 Italian, Krvavec in Slovenia, 5 in Georgia (Gudauri, Bakuriani, Goderdzi, Hatsvali, Tetnuldi) and 5 elsewhere (Hakuba and Niseko in Japan, Whistler, Rosa Khutor, Sheregesh), search for any town, or a map where you tap a dot or any spot.
- **Elevation diagram:** next to the snow stake, the resort drawn to scale from sea level: snow from the lowest lift to the top, Top/Mid/Base marks (tap one to switch the table) and the 0 °C line from the forecast for the current hour. "Compare with" sets the dashed reference: by default the highest other resort in the same region (the highest anywhere for the mixed "Elsewhere" group), or any resort or well-known summit (Mont Blanc, Elbrus, Kazbek, Aneto, Everest and others). The choice is remembered.
- **Table or graph:** the forecast shows as a table (morning, afternoon, night) or as an hour-by-hour graph: weather icons every three hours, temperature (red above 0 °C, blue below), snow and rain bars, and wind with gusts and direction arrows, each panel on its own scale. Touch or hover for any hour. Wind is in m/s everywhere in the app.
- **Synced scrolling:** the day strip and the table (or graph) scroll together: swipe the days and the table follows to the same day; scroll the table and the strip moves to the day at its left edge.
- **Resort map labels and cards:** on every map the resort names show under the dots from zoom 7 (names that would overlap are hidden; the open resort and favorites win). Tapping a dot or a name opens a card (region, heights, the next three days, lifts open now) with a "See details" button that opens the resort; a tap alone never leaves the map.
- **Resorts map:** under the piste map, a map of the resorts around the open one, which is drawn larger with a dark ring, a pulsing ring and its name in bold.
- **Piste map:** at the bottom of the forecast, a closed panel with a map of the resort: pistes by difficulty and lifts from OpenSnowMap (OpenStreetMap data), other resorts as dots you can tap, a link to the resort's official piste map (106 resorts; otherwise its piste map on skiresort.com where known), its coordinates and links to Apple Maps and Google Maps. It stays open once you open it.
- **Avalanche danger (97 resorts):** above the lifts, the official bulletin's danger level (1–5, European scale colours), split by elevation or terrain band where the service splits it, the avalanche problems, the validity time and a link to the full bulletin. `tools/avalanche.py` runs in the same workflow and writes `status/avalanche.json`. Sources, all official and keyless: the EAWS bulletins re-published by avalanche.report (Météo-France, Andorra, Lauegi for Val d'Aran, Salzburg, Tyrol, ARSO Slovenia), SLF for Zermatt, Avalanche Canada for Whistler, and the Japan Avalanche Network's list page for Niseko and Hakuba (level and link only; it reports current conditions, not a forecast). Each resort's warning region was found once from the EAWS micro-region polygons. Georgia, Russia and Sierra Nevada have no official bulletin the app can use, and the app says so.
- **Lifts and runs (84 resorts):** above the piste map, which lifts and runs are open, by the operator's sectors, with run colors, waiting times where given, the resort's hours and when the resort last reported. The counts show on the closed panel. Outside the lift hours (the resort's own, else 08:00–18:00, 21:00 in Japan), or when the resort reports itself closed, every lift reads Closed with the time of the last update. Under a lift that is not running: when it last ran ("Ran today", "Last open 3 days ago (22 Dec)", "Not open since 20 Dec"). No source keeps that history, so `tools/lift_history.py` builds it from each reading taken during the lift hours (`status/lift-history.json`, counted from 20 Dec 2026, rebuilt from the git history of the status files with `--backfill`). `.github/workflows/lift-status.yml` runs `tools/lift_status.py` every 20 minutes; each resort is read only from 07:00 to 19:30 in its own time zone, and `status/<resort>.json` is committed when something changed. The app reads that file. A report older than 30 hours is flagged; a source that gives no time of its own shows when the current state was first seen; a section the resort is not reporting right now says so.
  - Sources are the operators' own public pages or the live feed their site embeds: N'PY (7 Pyrenees resorts), Altiservice (Saint-Lary, Font-Romeu), Grandvalira Resorts (Grandvalira, Pal Arinsal, Ordino Arcalís), Aramón (Formigal, Panticosa, Cerler, Javalambre, Valdelinares), FGC (La Molina, Vall de Núria, Vallter, Espot, Port Ainé, Boí Taüll), Candanchú, Masella, the Diputación de León (San Isidro, Leitariegos), Alto Campoo, Valgrande-Pajares, Fuentes de Invierno, Valdezcaray, Valdesquí, Manzaneda, Lumiplan (its public maps, reports and snow bulletins: Val d'Isère, Tignes, Les Arcs, La Plagne, Megève, La Clusaz, Saint-Gervais, Les Contamines, Combloux, Le Grand-Bornand, Les Saisies, Valloire, Valmeinier, Les Sybelles, Puy-Saint-Vincent, Le Dévoluy, Flaine, Courmayeur, Les Angles, Val Louron, Formiguères, Cambre d'Aze, Porté-Puymorens, Gavarnie), Les 3 Vallées (Courchevel, Méribel, Les Menuires, Val Thorens), Montgenèvre, MTA (Gudauri, Bakuriani, Goderdzi, Hatsvali, Tetnuldi), Snow Space Salzburg (Flachau), Ski Arlberg (St. Anton, Lech Zürs), Verbier 4 Vallées, Saas-Fee, Davos Klosters, mountains.ch (St. Moritz), Saalbach Hinterglemm, Ötztal (Sölden, Obergurgl), Livigno, Bormio, ski.it (Madonna di Campiglio), RTC Krvavec, Zermatt Bergbahnen, yukiyama (Happo-one, Niseko United; lifts only).
  - Not covered, on purpose: aggregators; feeds behind a login or a key taken from page code (Digisnow: Serre Chevalier, Vars, Les Gets, Morzine, Avoriaz, Superbagnères); hosts whose robots.txt forbids it (Alpe d'Huez, Les Deux Alpes, Baqueira Beret, Sierra Nevada); sites behind anti-bot walls (Rosa Khutor, Whistler). A new source is one entry in `SOURCES`, plus a provider function if its page is new.
- **Pickers:** every drop-down (resort, weather model, forecast length, "Compare with") is the app's own list instead of the browser's: heights right-aligned, a filter for long lists (names that start with what you type come first), keyboard support (arrows, Page Up/Down, Enter, Esc, type to jump), and on phones a short list opens upward above the bottom bar when there is more room there, while a long one (resort, "Compare with") opens as a full-screen sheet that stays in place while you type in its filter.
- **Favorites:** tap the star next to a resort's name (any place found by search or on the map works too). Favorites head the home screen with their next three days, and the resort panel and list. They are kept in this browser.
- **Mountain guide:** a reference to mountain words, the Guide tab: terrain (couloir, north face, cornice, cirque, glacier, crevasse, serac and more, on a numbered diagram of a mountain), aspect and the sun, how snow forms and the types of snow, snowpack layers and weak layers, avalanches (types, slab anatomy, slope angle, the five avalanche problems, the European danger scale, warning signs, gear) and piste grades. Diagrams are drawn for the app; photos come from Wikimedia Commons under free licences, credited under each photo, with a line on where to look in it (22 photos in `guide/`, licences in `guide/photos.json`). A search box filters the terms. The guide (`guide.html`, built by `tools/build_guide.py`) and its photos load only when opened.
- **About:** how days are rated, how to read the table and the diagram, and the data sources: the second tab next to the guide.
- **Webcams:** 113 resorts show their live cameras inside the app (470 cameras, a few of them still images the resort refreshes); each tile shows the camera's latest frame where its operator publishes one (357 cameras): tap Webcams, watch the camera in the viewer, tap a tile to switch. They play in the camera operators' own embeddable players (Skaping, Roundshot, feratel and others), found on each resort's official webcam page; nothing is copied or re-hosted. For the four resorts without a usable camera the same view says why.
- **Always fresh:** the forecast is fetched live on every open. When you come back to the app (home-screen app, background tab, phone unlock) or keep it open, it reloads by itself once the data is older than 30 minutes or the date has changed.
- **Phone friendly:** controls sit in a bottom dock within thumb reach, 44 px touch targets, light and dark themes, and it installs to the home screen (Add to Home Screen) as "Powder watch".

### How a day is rated

Fresh snow is what falls at mid-mountain from noon the day before to noon on the day. Gusts are read at the top.

| Rating | Rule |
|---|---|
| Wind hold | top gusts of 22 m/s (80 km/h) or more (lifts may close) |
| Powder / Bluebird powder | 15 cm or more fresh; bluebird when the day's cloud cover is under 40% |
| Rain | 1 mm of rain or more at mid-mountain during the day |
| Fresh snow / Fresh & sunny | 5 to 15 cm fresh |
| Soft snow | daytime high above 3 °C at mid-mountain |
| Sunny | cloud cover under 40% |
| Average | anything else |

All outside data sources, what each is used for and its terms are listed in [SOURCES.md](SOURCES.md).
How the data jobs are started, their run log, alerts and tokens are in [OPERATIONS.md](OPERATIONS.md).

## Run

Open `index.html` in a browser, or serve the folder:

```bash
python3 -m http.server 8000
```

## Notes

- Places found through search get real lift elevations: ski lifts within 7 km are read from OpenStreetMap (Overpass API, three mirrors tried in turn), and the lowest and highest station heights come from the Copernicus DEM via the Open-Meteo Elevation API. Found values are cached in the browser.
- If no lifts are found or Overpass is down, the bottom is the place's own height and the top is the 90th percentile of the terrain within about 4 km; the page labels this as an estimate.
- Preset resorts use hand-entered elevations from `RESORTS` in `index.html`.
- Open-Meteo is free for non-commercial use (CC BY 4.0 data). A public or commercial service needs their paid plan.
