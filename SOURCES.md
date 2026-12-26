# Data sources

Every outside source the app and its scheduled job read, what each is used for, and the terms it comes with.
Last reviewed 20 Dec 2026. When a source is added, removed or changes its terms, update this file in the same change.

**Policy for anything read by the scheduled job** (`tools/lift_status.py`, `tools/avalanche.py`):

- Only official sources: the resort or its lift operator, the feed the operator's own site embeds, or the official avalanche warning service.
- No aggregators (snow-forecast, skiresort, bergfex, onthesnow) as data sources.
- No endpoint that needs a login or a key, and no credentials taken out of page code.
- robots.txt is respected, and anti-bot protection is never worked around.
- Requests go one at a time, 1–3 s apart, with a generic User-Agent (`Mozilla/5.0 (compatible; snow-forecast-status/1.0)`).

## 1. Weather forecast, search and elevations (read live by the browser)

| What | Source | Endpoint | Terms |
|---|---|---|---|
| Forecast: hourly snow, rain, temperature, feels-like, wind, gusts, cloud, freezing level; the home-screen ratings | [Open-Meteo](https://open-meteo.com/) | `https://api.open-meteo.com/v1/forecast` | Free for non-commercial use, data CC BY 4.0. A public or commercial service needs their paid plan. |
| Place search | Open-Meteo Geocoding | `https://geocoding-api.open-meteo.com/v1/search` | Same as above |
| Lowest and highest lift station height for searched places | Open-Meteo Elevation (Copernicus DEM) | `https://api.open-meteo.com/v1/elevation` | Same as above |
| Ski lifts near a searched place, to find its lift range | OpenStreetMap via the Overpass API (three mirrors in turn) | `https://overpass-api.de/api/interpreter` and mirrors | OSM data ODbL; fair-use limits of each Overpass server |
| Preset resorts' elevations | Entered by hand in `RESORTS` in `index.html` | – | – |

## 2. Maps (read live by the browser)

| What | Source | Endpoint | Terms |
|---|---|---|---|
| Base map | OpenStreetMap tiles | `https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png` | © OpenStreetMap contributors, ODbL; OSM tile usage policy (no heavy use) |
| Pistes and lifts layer | [OpenSnowMap](https://www.opensnowmap.org) | `https://tiles.opensnowmap.org/pistes/{z}/{x}/{y}.png` | CC BY-SA, attribution shown on the map; no bulk downloads |
| Map library | Leaflet 1.9.4 from cdnjs | `https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/` | BSD-2-Clause |
| Fonts | Google Fonts (Inter, Barlow Condensed) | `https://fonts.googleapis.com` | SIL Open Font License |
| Apple Maps and Google Maps buttons | Links only | `maps.apple.com`, `google.com/maps` | – |

## 3. Lift and run status (read by `tools/lift_status.py`, every 20 minutes)

The job runs from `.github/workflows/lift-status.yml`. It writes `status/<id>.json`, and the app reads that file.
Each resort is read only from 07:00 to 19:30 in its own time zone.

None of the sources keeps a history: each gives only the state now (N'PY also "Station: open/closed" and the hours, Aramón an issue time and, from about midday, the plan for the next day). "When a lift last ran" (`status/lift-history.json`) is therefore our own record, made from the readings taken during each resort's lift hours, from 20 Dec 2026.

| Resorts | Operator / source | What the job reads | Gives |
|---|---|---|---|
| Cauterets, Gourette, Grand Tourmalet, Luz Ardiden, Piau-Engaly, Peyragudes, La Pierre Saint-Martin | N'PY | `https://www.n-py.com/fr/<slug>/infos-neige` (data embedded in the page) | lifts, runs, waiting times, resort hours, update time |
| Saint-Lary, Font-Romeu Pyrénées 2000 | Altiservice | `https://www.altiservice.com/{saint-lary,font-romeu-pyrenees-2000}/info-pistes` | lifts, runs by sector, update time |
| Grandvalira, Pal Arinsal, Ordino Arcalís | Grandvalira Resorts | `https://www.grandvalira.com/ca/estacio/estat-de-pistes`, `https://www.palarinsal.com/ca/estacio/comunicat-neu`, `https://www.ordinoarcalis.com/ca/estacio/estat-de-pistes` | lifts, runs by sector, update time |
| Formigal, Panticosa | Aramón | `https://www.aramon.com/formigal-panticosa/partes/parteNieve`, one report for both (read once): Formigal's four sectors, and Sabocos and Petrosos for Panticosa | lifts, runs by sector, issue time; in the afternoon the page becomes the opening plan for the next day, which the app labels as such |
| Cerler, Javalambre, Valdelinares | Aramón | `https://www.aramon.com/{cerler,javalambre,valdelinares}/partes/parteNieve` (one page per resort) | lifts, runs by sector, issue time; the afternoon plan for the next day, as for Formigal |
| Candanchú | Candanchú | `https://candanchu.com/data/estado.json`, the JSON its snow report page (`/es/parte-de-nieve`) is drawn from (`/api/` is robots-disallowed and not used) | lifts, runs by sector, resort open/closed, the report's own date and time (an old report is flagged) |
| La Molina, Vall de Núria, Vallter, Espot, Port Ainé, Boí Taüll | FGC (Ferrocarrils de la Generalitat), pirineu365.cat | `https://api.pirineu365.cat/api/v1/web/stations/<15–20>/report?days_offset=0&format=json&language=ca`, the JSON each resort's infoneu page (`https://pirineu365.cat/<slug>/en-directe/infoneu/`) loads | lifts, runs with colours, resort open/closed, update time; no sectors, no hours |
| Masella | Masella | `https://www.masella.com/ca/infoneu` (lifts running now) and `https://www.masella.com/ca/paginas/remuntadors` (all lifts) | lifts (a lift not listed as running is closed), resort hours; no run list (the page lists only open runs), no update time (date only) |
| Val d'Isère, Tignes, Les Arcs, La Plagne, Megève, La Clusaz | Lumiplan interactive map, the one the resorts' sites embed | `https://public.lumiplay.link/interactive-map/v1/map/name/<map>`, then `/map/<id>/staticPoiData` and `/map/<id>/dynamicPoiData` (maps: `Val-d-isere-Tignes`, `Paradiski`, `evasion-mont-blanc`, `La-Clusaz-Manigod`) | lifts, runs by sector; no update time |
| Courchevel, Méribel, Les Menuires, Val Thorens | Les 3 Vallées | `https://www.les3vallees.com/fr/live/ouverture-des-pistes-et-remontees` (read once for all four) | lifts, runs; no update time, no lift types |
| Montgenèvre | Montgenèvre resort | `https://montgenevre.com/hiver/en-direct/infos-neige` (Montgenèvre sector only) | lifts, runs, update time |
| Gudauri, Bakuriani, Goderdzi, Hatsvali, Tetnuldi | Mountain Trails Agency (MTA) | `https://mta.ski/en/resorts/{gudauri-kobi,bakuriani,goderdzi,mestia}` | lifts, runs, last verification time |
| Flachau | Snow Space Salzburg | `https://www.snow-space.com/openlifts` | lifts, runs by area; no update time |
| St. Anton am Arlberg | Ski Arlberg | `https://www.skiarlberg.at/de/live-info/table/{lifts,slopes}?regionId=164` | lifts, runs; no update time |
| Krvavec | RTC Krvavec | `https://www.rtc-krvavec.si/krvavec-data.json` (the data of its live page) | lifts, runs, update time |
| Zermatt | Zermatt Bergbahnen (Matterhorn Paradise) | `https://www.matterhornparadise.ch/en/facility-tab?tab=<id>` for 5 areas | lifts, runs, update time |
| Hakuba (Happo-one) | Happo-one, through the gelandemap.com map its lift page embeds, fed by yukiyama | `https://web-api.yukiyama.biz/web-api/latest-facility/backward?facilityType=lift&lang=en&skiareaId=229` (page: `https://www.happo-one.jp/en/gelande/lift-report/`) | lifts only |
| Niseko | Niseko United (Yukiyama) | `https://web-api.yukiyama.biz/web-api/latest-facility/backward?facilityType=lift&skiareaId=<390,379,394,393>` | lifts only, 4 areas |

**No lift status, and why.** The app shows the reason and a link to the resort's own page, from `NOLIVE` and `NOLIVE_URL` in `index.html`.

- **Live widget that needs its own credentials (Digisnow):** Serre Chevalier, Vars, Les Gets, Morzine, Avoriaz, Superbagnères.
- **Per-lift data only through a URL carrying a key from page code:** Astún (the visible page gives only joint Astún+Candanchú totals).
- **robots.txt forbids it:** Alpe d'Huez and Les Deux Alpes (ATEN Altitude), Baqueira Beret, Sierra Nevada.
- **Anti-bot protection:** Rosa Khutor, Whistler Blackcomb, Port del Comte.
- **No single official source:** Sheregesh.
- **Not connected yet:**
  - Chamonix and La Rosière: their pages are hard to parse reliably.
  - Flaine: the Lumiplan bulletin works only over HTTP.
  - Isola 2000, Valmorel, Sainte-Foy, Ax 3 Domaines, Les Angles: the pages could not be read from the build sandbox.

## 4. Avalanche bulletins (read by `tools/avalanche.py`, every 20 minutes)

The job writes `status/avalanche.json`. Each resort's warning region was found once from the EAWS micro-region polygons (`https://regions.avalanches.org/micro-regions/latest/<provider>_micro-regions.geojson.json`), and the regions are fixed in `RESORTS` in the script.

| Resorts | Warning service | What the job reads | Gives | Terms |
|---|---|---|---|---|
| 24 French Alps and 12 French Pyrenees resorts | Météo-France | EAWS copy: `https://static.avalanche.report/eaws_bulletins/<date>/<date>-FR.json` | level by elevation, validity time | Météo-France content, credited with a link |
| Grandvalira, Ordino Arcalís, Pal Arinsal | Servei Meteorològic d'Andorra | `…/<date>-AD.json` | one level | Credited with a link |
| Baqueira Beret | Centre de Lauegi d'Aran | `…/<date>-ES-CT-L.json` | level by elevation, problems | Credited with a link |
| Formigal, Panticosa | Aludes Aragón, Gobierno de Aragón (regions ES-AR-05 Canfranc-Formigal and ES-AR-08 Balneario de Panticosa-Bachimaña) | `…/<date>-ES-AR.json` | level by elevation, problems | Credited with a link |
| Cerler, Candanchú, Astún | Aludes Aragón, Gobierno de Aragón (regions ES-AR-19 for Cerler, ES-AR-03 for Candanchú and Astún) | `…/<date>-ES-AR.json` | level by elevation, problems | Credited with a link |
| La Molina, Masella, Vall de Núria, Vallter, Espot, Port Ainé, Boí Taüll, Port del Comte | ICGC, Institut Cartogràfic i Geològic de Catalunya (regions ES-CT-VN, -TF, -PA, -RF, -PR) | `…/<date>-ES-CT.json` | level by elevation, problems | Credited with a link |
| Flachau | Lawinenwarndienst Salzburg | `…/<date>-AT-05.json` | level, problems | Credited with a link |
| St. Anton am Arlberg | Lawinenwarndienst Tirol (Euregio) | `…/<date>-AT-07.json` | level, problems | CC BY 4.0 (ALBINA) |
| Krvavec | ARSO (Slovenia) | `…/<date>-SI.json` | level by elevation, problems | Credited with a link |
| Zermatt | SLF (Switzerland) | `https://aws.slf.ch/api/bulletin/caaml/en/json` | level, problems | CC BY 4.0 |
| Whistler Blackcomb | Avalanche Canada | `https://api.avalanche.ca/forecasts/en/products/point?lat=50.06&long=-122.95` | level by terrain band, problems | Credited with a link |
| Niseko, Hakuba | Japan Avalanche Network | `https://data.nadare.jp/avalanche_informations?area_id=<6,2>` (list page) | current level by terrain band | All rights reserved: the app takes only the level and links to the bulletin, no text |

The avalanche.report files are fetched for today and tomorrow, and the bulletin valid now is kept.

**No official bulletin:** Gudauri, Bakuriani, Goderdzi, Hatsvali, Tetnuldi (Georgia's NEA issues only text warnings), Rosa Khutor, Sheregesh, Sierra Nevada, Javalambre and Valdelinares (no EAWS region covers the Sistema Ibérico). Météo-France's own API (DPBRA) needs a free key and is not used.

## 5. Webcams (players embedded in the browser)

Cameras play in their operators' own embeddable players, taken from each resort's official webcam page; nothing is copied or re-hosted. The full list, one link per camera, is `CAMS` in `index.html`.

| Player | Cameras |
|---|---|
| Skaping (`www.skaping.com`) | 86 |
| Webcam-HD (`app.webcam-hd.com`) | 46 |
| Roundshot (`*.roundshot.com`) | 17 |
| Vision Environnement | 11 |
| Viewsurf (`pv.viewsurf.com`) | 5 |
| WhatsUpCams | 5 |
| YouTube live | 3 |
| feratel webtv | 16 |
| foto-webcam.eu | 2 |

Resorts without embedded cameras open a webcam page on skiresort.com (OnTheSnow for Bakuriani) or a web search. These are links only.

## 6. Official piste maps (links only)

The "Official piste map" link in the piste-map panel opens the resort's own map page, from `PISTEMAP` in `index.html`. Each link was checked in December 2026. It points to the resort, its lift operator, its ski area or its official tourist board, and to a page rather than a dated PDF where possible, so the link survives the next season.

Examples:
- N'PY resorts: `n-py.com/fr/<slug>/plan-des-pistes`
- Val Thorens: the Les 3 Vallées PDF
- Georgian resorts: MTA's maps pages
- Alpe d'Huez: `alpedhuez.com/fr/plan-des-pistes`, which redirects to the current PDF

Resorts without an official map link:
- Ax 3 Domaines: its site could not be checked.
- Sheregesh: no single operator.

For these, the panel falls back to the resort's piste map on skiresort.com, labelled as such, or shows no link.

## 7. Mountain guide photos

22 photos from [Wikimedia Commons](https://commons.wikimedia.org) under free licences (public domain, CC BY, CC BY-SA). They are stored in `guide/` and credited under each photo. The author, licence and source page of each are in `guide/photos.json`.
