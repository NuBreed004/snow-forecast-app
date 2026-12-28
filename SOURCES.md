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
| The 742 resorts marked `x:1` in `RESORTS` (name, position, lowest and highest lift station, website) | [OpenSkiMap](https://openskimap.org/) ski areas, built from OpenStreetMap and Skimap.org | `https://tiles.openskimap.org/geojson/ski_areas.geojson`, downloaded once on 28 Dec 2026 | OSM data ODbL: © OpenStreetMap contributors, credited in the app |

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
| Les Angles, Val Louron, Formiguères, Cambre d'Aze, Porté-Puymorens | Lumiplan snow bulletin, the page the resorts embed (Trio Pyrénées for the last three; Les Angles links the older bulletin page of the same station) | `https://bulletinv3.lumiplan.pro/bulletin.php?station=<les-angles,val-louron,formigueres,le-cambre-daze,porte-puymorens>&lang=fr&isSoir=false` | lifts, runs by sector, each lift's hours (the resort hours are taken from them); no update time (the page's "Mis à jour" is its render time) |
| Gavarnie-Gèdre | Lumiplan interactive map embedded on `https://www.ski-gavarnie.com/fr/bulletin-ouverture` | `https://public.lumiplay.link/interactive-map/v1/map/name/Gavarnie`, area "Gavarnie-Gèdre" | lifts, runs; no update time |
| Cerler, Javalambre, Valdelinares | Aramón | `https://www.aramon.com/{cerler,javalambre,valdelinares}/partes/parteNieve` (one page per resort) | lifts, runs by sector, issue time; the afternoon plan for the next day, as for Formigal |
| Candanchú | Candanchú | `https://candanchu.com/data/estado.json`, the JSON its snow report page (`/es/parte-de-nieve`) is drawn from (`/api/` is robots-disallowed and not used) | lifts, runs by sector, resort open/closed, the report's own date and time (an old report is flagged) |
| La Molina, Vall de Núria, Vallter, Espot, Port Ainé, Boí Taüll | FGC (Ferrocarrils de la Generalitat), pirineu365.cat | `https://api.pirineu365.cat/api/v1/web/stations/<15–20>/report?days_offset=0&format=json&language=ca`, the JSON each resort's infoneu page (`https://pirineu365.cat/<slug>/en-directe/infoneu/`) loads | lifts, runs with colours, resort open/closed, update time; no sectors, no hours |
| Masella | Masella | `https://www.masella.com/ca/infoneu` (lifts running now) and `https://www.masella.com/ca/paginas/remuntadors` (all lifts) | lifts (a lift not listed as running is closed), resort hours; no run list (the page lists only open runs), no update time (date only) |
| Val d'Isère, Tignes, Les Arcs, La Plagne, Megève, La Clusaz | Lumiplan interactive map, the one the resorts' sites embed | `https://public.lumiplay.link/interactive-map/v1/map/name/<map>`, then `/map/<id>/staticPoiData` and `/map/<id>/dynamicPoiData` (maps: `Val-d-isere-Tignes`, `Paradiski`, `evasion-mont-blanc`, `La-Clusaz-Manigod`) | lifts, runs by sector; no update time |
| Saint-Gervais, Les Contamines, Combloux, Le Grand-Bornand, Valloire, Valmeinier, Les Sybelles, Puy-Saint-Vincent | Lumiplan interactive map, the one each resort's site embeds (Les Contamines: the Évasion Mont-Blanc map that Saint-Gervais and Megève embed; its own operator page has no embed) | Same endpoints; maps `evasion-mont-blanc` (areas Saint Gervais, Les Contamines), `le-grand-bornand`, `valmeinier-valloire` (area Valloire), `les-sybelles` (all four areas), `Puy-Saint-Vincent`, and by the id the resort embeds: Combloux `8bec5ac4-892a-4efc-8b18-49bd109b50ab` (Portes du Mont-Blanc), Valmeinier `7faeba8c-3285-422a-86b0-0f8d37c81c2e` | lifts, runs by sector; no update time |
| Les Saisies, Le Dévoluy | Lumiplan snow bulletin, the iframe the resorts' sites embed | `https://bulletinv3.lumiplan.pro/bulletin.php?station={les-saisies,super-devoluy}&lang=fr&isSoir=false` (HTML) | lifts, runs by sector, lift hours; its "Mis à jour" line is the page's render time, so no update time |
| Flaine, Courmayeur | Lumiplan report, the page the resorts' sites embed (`lumiplay.link/report/<uuid>`) | `https://public.lumiplay.link/bulletin/v1/bulletin/<uuid>?locale=fr_FR` (Flaine `0be0573e-cc49-441e-ad62-63f11ba5a4e6`; Courmayeur `8fc5b81c-4c03-4c9b-8af8-a475e6a990ab`, locale it_IT), the JSON the page itself loads | lifts, runs by sector; no update time |
| Courchevel, Méribel, Les Menuires, Val Thorens | Les 3 Vallées | `https://www.les3vallees.com/fr/live/ouverture-des-pistes-et-remontees` (read once for all four) | lifts, runs; no update time, no lift types |
| Montgenèvre | Montgenèvre resort | `https://montgenevre.com/hiver/en-direct/infos-neige` (Montgenèvre sector only) | lifts, runs, update time |
| Gudauri, Bakuriani, Goderdzi, Hatsvali, Tetnuldi | Mountain Trails Agency (MTA) | `https://mta.ski/en/resorts/{gudauri-kobi,bakuriani,goderdzi,mestia}` | lifts, runs, last verification time |
| Flachau | Snow Space Salzburg | `https://www.snow-space.com/openlifts` | lifts, runs by area; no update time |
| St. Anton am Arlberg | Ski Arlberg | `https://www.skiarlberg.at/de/live-info/table/{lifts,slopes}?regionId=164` | lifts, runs; no update time |
| Krvavec | RTC Krvavec | `https://www.rtc-krvavec.si/krvavec-data.json` (the data of its live page) | lifts, runs, update time |
| Zermatt | Zermatt Bergbahnen (Matterhorn Paradise) | `https://www.matterhornparadise.ch/en/facility-tab?tab=<id>` for 5 areas | lifts, runs, update time |
| Verbier (4 Vallées) | Téléverbier | `https://www.verbier4vallees.ch/en/useful-information/live-information-winter` (server-rendered) | lifts, runs by area (Verbier, La Tzoumaz, Bruson, 4 Vallées), update time |
| Saas-Fee | Saastal Bergbahnen | `https://www.saas-fee.ch/de/offene-anlagen/saas-fee` | lifts, runs; no update time, no run colours |
| Davos Klosters | Davos Klosters (davos.ch) | `https://www.davos.ch/entdecken/berge-in-davos-klosters/wintersportbericht/anlagen-und-pistenbericht` | lifts by ski area; no runs, no update time |
| St. Moritz (Corviglia) | Engadin St. Moritz Mountains | `https://www.mountains.ch/de/anlagen` (the iNFOSNOW data the page carries, area 41 Corviglia) | lifts, runs; no update time |
| Lech Zürs | Ski Arlberg | `https://www.skiarlberg.at/de/live-info/table/{lifts,slopes}?regionId=4` | lifts, runs; no update time |
| Saalbach Hinterglemm | Skicircus Saalbach Hinterglemm Leogang Fieberbrunn | `https://www.saalbach.com/de/live-info/lifte-und-pisten` | lifts, runs (by number and colour), update time |
| Sölden, Obergurgl-Hochgurgl | Ötztal Tourismus | `https://www.soelden.com/de/live-infos/status?card=lifts`, `https://www.gurgl.com/de/live-infos/status?card=lifts` (data embedded in the page) | lifts, runs by area; no update time |
| Livigno | Skipass Livigno | `https://www.skipasslivigno.com/it/impianti-e-piste/` | lifts only |
| Bormio | Bormio Ski | `https://www.bormioski.eu/info-impianti-e-piste/` | lifts, runs (Bormio, San Colombano); no update time |
| Madonna di Campiglio | Funivie Madonna di Campiglio | `https://www.ski.it/it/live/impianti-aperti` | lifts by area (Campiglio, Pinzolo, Folgarida Marilleva) |
| Hakuba (Happo-one) | Happo-one, through the gelandemap.com map its lift page embeds, fed by yukiyama | `https://web-api.yukiyama.biz/web-api/latest-facility/backward?facilityType=lift&lang=en&skiareaId=229` (page: `https://www.happo-one.jp/en/gelande/lift-report/`) | lifts only |
| Niseko | Niseko United (Yukiyama) | `https://web-api.yukiyama.biz/web-api/latest-facility/backward?facilityType=lift&skiareaId=<390,379,394,393>` | lifts only, 4 areas |
| San Isidro, Leitariegos | Diputación de León (one template for both) | `https://www.nieveleonsanisidro.com/pistas_remontes/{cebolledo,requejines,riopinos,salencias}/`, `https://www.nieveleonleitariegos.com/pistas_remontes/sector/`, and each resort's `/informacion_general/estadoEstacion.html` | lifts, runs by sector, update time, resort open/closed |
| Alto Campoo | Cantur (Gobierno de Cantabria) | the newest report post, found through the site's own list `https://altocampoo.com/wp-json/wp/v2/partes?per_page=1` | lifts, runs, update time, resort open/closed |
| Valgrande-Pajares | Principado de Asturias | `https://www.valgrande-pajares.com/parte-de-nieve-meteo/` | lifts, runs by zone, update time, resort open/closed; from the afternoon the plan for the next day ("PREVISIÓN"), labelled as such |
| Fuentes de Invierno | Principado de Asturias | `https://www.fuentesdeinvierno.com/es/2326/parte-meteorologico.html` | lifts, runs by sector, update time; the plan for the next day when the page says so |
| Valdezcaray | Valdezcaray | `https://www.valdezcaray.es/parte-de-nieve/` | lifts, runs (no difficulty), report date (a time only sometimes), resort open/closed; "Previsión" = plan for that day |
| Valdesquí | Valdesquí | `https://valdesqui.es/valdesqui-hoy/` | lifts, runs, update time, resort open/closed; the "open" icon is inferred, not yet seen on a running day |
| Manzaneda | Estación de Montaña Manzaneda | `https://www.manzaneda.com/parte-de-nieve-webcams` | lifts, runs, resort open/closed from the headline; no update time |

**No lift status, and why.** The app shows the reason and a link to the resort's own page, from `NOLIVE` and `NOLIVE_URL` in `index.html`.

- **Live widget that needs its own credentials (Digisnow):** Serre Chevalier, Vars, Les Gets, Morzine, Avoriaz, Superbagnères.
- **Per-lift data only through a URL carrying a key from page code:** Astún (the visible page gives only joint Astún+Candanchú totals).
- **robots.txt forbids it:** Alpe d'Huez and Les Deux Alpes (ATEN Altitude), Baqueira Beret, Sierra Nevada; Ax 3 Domaines, Le Mourtis, Bourg d'Oueil, Guzet, Monts d'Olmes (their Digisnow widgets, `*.digisnow.app`: `Disallow: /`).
- **Only open/closed and counts, no lift list:** Ascou-Pailhères, Mijanès-Donezan, Goulier (the Ariège tourist board's snow report), Hautacam, Artouste, Camurac.
- **Anti-bot protection:** Rosa Khutor, Whistler Blackcomb, Port del Comte.
- **No single official source:** Sheregesh; La Pinilla (only a totals widget, last generated in July 2024); La Covatilla (the report is published as images).
- **Not connected yet:**
  - Chamonix and La Rosière: their pages are hard to parse reliably.
  - Isola 2000, Valmorel, Sainte-Foy: the pages could not be read from the build sandbox.

### Resorts added from OpenSkiMap

The 742 resorts marked `x:1` in `RESORTS` were looked up one by one in December 2026, region by region. Their lift sources
are in `tools/liftsrc/<region>.py` (austria, swiss-germany, italy, france-balkans, north-europe, us-west,
us-east-canada-east, canada-west-southam-asia, japan-north, japan-south); each source's `url` is the official page it
reads, and the file's comments say which platform it is. The same rules hold: official sources or the platform the
resort embeds, robots.txt respected, no login, no key, no bot-check bypass. 386 resorts have live status; the others
link their own lift page, with the reason in `NOLIVE`. Known gaps: Vail Resorts' sites (Akamai), Prince and Lotte
resorts in Japan, Dolomiti Superski's central data and the Via Lattea (bot checks); Intermaps' winter pages and
DigiSnow (robots.txt); MountainNews widgets that need the page's own token. A few written providers are switched off
at the end of their file, with the reason (out of season, or a host that answers with a bot check now and then).

## 4. Avalanche bulletins (read by `tools/avalanche.py`, every 20 minutes)

The job writes `status/avalanche.json`. Each resort's warning region was found once from the EAWS micro-region polygons (`https://regions.avalanches.org/micro-regions/latest/<provider>_micro-regions.geojson.json`), and the regions are fixed in `RESORTS` in the script.

| Resorts | Warning service | What the job reads | Gives | Terms |
|---|---|---|---|---|
| 24 French Alps and 12 French Pyrenees resorts | Météo-France | EAWS copy: `https://static.avalanche.report/eaws_bulletins/<date>/<date>-FR.json` | level by elevation, validity time | Météo-France content, credited with a link |
| Artouste, Gavarnie-Gèdre, Hautacam, Val Louron, Bourg d'Oueil, Le Mourtis, Guzet, Goulier, Monts d'Olmes, Ascou-Pailhères, Mijanès-Donezan, Camurac, Formiguères, Porté-Puymorens, Cambre d'Aze | Météo-France (massifs FR-65 to FR-74) | same `…/<date>-FR.json` | level by elevation, validity time | Météo-France content, credited with a link |
| Saint-Gervais, Les Contamines, Combloux, Le Grand-Bornand, Les Saisies, Valloire, Valmeinier, Les Sybelles, Puy-Saint-Vincent, Le Dévoluy | Météo-France (massifs FR-02, FR-03, FR-05, FR-09, FR-16, FR-18) | `…/<date>-FR.json` | level by elevation, validity time | Météo-France content, credited with a link |
| Grandvalira, Ordino Arcalís, Pal Arinsal | Servei Meteorològic d'Andorra | `…/<date>-AD.json` | one level | Credited with a link |
| Baqueira Beret | Centre de Lauegi d'Aran | `…/<date>-ES-CT-L.json` | level by elevation, problems | Credited with a link |
| Formigal, Panticosa | Aludes Aragón, Gobierno de Aragón (regions ES-AR-05 Canfranc-Formigal and ES-AR-08 Balneario de Panticosa-Bachimaña) | `…/<date>-ES-AR.json` | level by elevation, problems | Credited with a link |
| Cerler, Candanchú, Astún | Aludes Aragón, Gobierno de Aragón (regions ES-AR-19 for Cerler, ES-AR-03 for Candanchú and Astún) | `…/<date>-ES-AR.json` | level by elevation, problems | Credited with a link |
| La Molina, Masella, Vall de Núria, Vallter, Espot, Port Ainé, Boí Taüll, Port del Comte | ICGC, Institut Cartogràfic i Geològic de Catalunya (regions ES-CT-VN, -TF, -PA, -RF, -PR) | `…/<date>-ES-CT.json` | level by elevation, problems | Credited with a link |
| Courmayeur | AINEVA Valle d'Aosta (region IT-23-AO-22 Val Veny, where the Checrouit ski area lies) | `…/<date>-IT-23.json` | level by elevation, problems | Credited with a link |
| Flachau, Saalbach Hinterglemm (AT-05-14) | Lawinenwarndienst Salzburg | `…/<date>-AT-05.json` | level, problems | Credited with a link |
| St. Anton am Arlberg, Sölden (AT-07-20), Obergurgl-Hochgurgl (AT-07-21) | Lawinenwarndienst Tirol (Euregio) | `…/<date>-AT-07.json` | level, problems | CC BY 4.0 (ALBINA) |
| Krvavec | ARSO (Slovenia) | `…/<date>-SI.json` | level by elevation, problems | Credited with a link |
| Zermatt, Verbier, Saas-Fee, Davos Klosters, St. Moritz | SLF (Switzerland; regions CH-4222, CH-4115, CH-4223, CH-5123, CH-7114) | `https://aws.slf.ch/api/bulletin/caaml/en/json` | level, problems | CC BY 4.0 |
| Lech Zürs | Lawinenwarndienst Vorarlberg (region AT-08-03-01) | `…/<date>-AT-08.json` | level, problems | Credited with a link |
| Livigno, Bormio | AINEVA / Regione Lombardia (region IT-25-SO-03) | `…/<date>-IT-25.json` | level, problems | Credited with a link |
| Madonna di Campiglio | Meteotrentino (region IT-32-TN-04) | `…/<date>-IT-32-TN.json` | level, problems | CC BY 4.0 (ALBINA) |
| Whistler Blackcomb | Avalanche Canada | `https://api.avalanche.ca/forecasts/en/products/point?lat=50.06&long=-122.95` | level by terrain band, problems | Credited with a link |
| Niseko, Hakuba | Japan Avalanche Network | `https://data.nadare.jp/avalanche_informations?area_id=<6,2>` (list page) | current level by terrain band | All rights reserved: the app takes only the level and links to the bulletin, no text |

The avalanche.report files are fetched for today and tomorrow, and the bulletin valid now is kept.

**No official bulletin:** Gudauri, Bakuriani, Goderdzi, Hatsvali, Tetnuldi (Georgia's NEA issues only text warnings), Rosa Khutor, Sheregesh, Sierra Nevada, and the Spanish mountains outside the Pyrenees (AEMET publishes no EAWS bulletin on avalanche.report this season: no `ES` file for 23–26 Dec 2026). Météo-France's own API (DPBRA) needs a free key and is not used.

## 5. Webcams (players embedded in the browser)

Cameras play in their operators' own embeddable players, taken from each resort's official webcam page; nothing is copied or re-hosted. The full list, one link per camera, is `CAMS` in `index.html`.

113 of the 117 hand-entered resorts have cameras in the app (470 cameras). 426 of the 742 resorts from OpenSkiMap have cameras too (1,583 cameras), found in December 2026 on each resort's official webcam page by the same rules: the operator's own player or the resort's own still image, embeddable from another site, still images under about 600 KB. The table below counts the hand-entered resorts only; the rest are in `CAMS`.

| Player | Cameras | With a tile picture |
|---|---|---|
| Skaping (`www.skaping.com`) | 120 | 113 |
| Webcam-HD (`app.webcam-hd.com`) | 70 | 61 |
| feratel webtv (`webtv.feratel.com`) | 66 | 35 |
| Roundshot (`*.roundshot.com`) | 50 | 50 |
| Viewsurf (`pv.viewsurf.com`, `broadcast.viewsurf.com`) | 26 | 0 |
| Panomax (`*.panomax.com`) | 22 | 22 |
| Vision Environnement | 21 | 15 |
| ipcamlive | 14 | 0 |
| YouTube live | 13 | 13 |
| rtsp.me (Valgrande-Pajares, Manzaneda) | 9 | 7 |
| Brownrice (Whistler, from whistler.com) | 8 | 8 |
| neos360 (Superbagnères time-lapse clips, Guzet) | 7 | 1 |
| WhatsUpCams | 5 | 4 |
| foto-webcam.eu | 5 | 5 |
| MTA webcam page (`mta.ski`, Georgian state resorts) | 5 | 0 |
| CamStreamer (Alto Campoo, Isola 2000) | 4 | 0 |
| Tikee, 3Cat, Funivie Campiglio | 3 | 1 |
| Still images the resort refreshes (Masella, Valdezcaray, Valdesquí, La Covatilla, Fuentes de Invierno, La Pinilla) | 22 | 22 |

Still images are shown only where the resort's official page has no player; the app reloads them every 5 minutes. A player or image is used only if it allows being shown on another site (no `X-Frame-Options`, no `frame-ancestors`, no `Cross-Origin-Resource-Policy: same-site`).

**Tile pictures.** A camera's tile shows the latest frame that its operator publishes, loaded fresh every 5 minutes: Skaping `api.skaping.com/media/getLatest`, Roundshot `<sub>.roundshot.com/cams/<id>/thumbnail`, Panomax `live-image.panomax.com/cams/<id>/recent_reduced.jpg`, Webcam-HD `app.webcam-hd.com/api/webcam-image/…/small_…`, Vision Environnement `/live/modules/timelapse/capture…`, foto-webcam.eu `current/400.jpg`, WhatsUpCams snapshots, Brownrice snapshots, YouTube `hqdefault_live.jpg` (from oEmbed), feratel thumbnails as the resort's page links them. Each URL was found in what the player or the resort's page serves. Tiles without such a picture (Viewsurf, ipcamlive, video-only Skaping cameras, most feratel ones) keep the drawn mountains; a picture that fails falls back to them too.

**Sources outside the official pages.** For the last resorts the cameras were found elsewhere but play from their owners: Gudauri (YouTube lives of Vitamin Cafe, Hotel Carpe Diem's ipcamlive, found via gudauri.com), San Isidro (YouTube live of the local portal San Isidro • NET), and the Georgian state resorts (MTA's own webcam page, `mta.ski/en/webcams`, shown whole, since its snapshot images may not be shown elsewhere).

Four resorts have no camera that can be shown here. The Webcams button still opens the in-app view, which says why and has a button to the resort's webcam page or, where none is known, a web search (opens in a new tab):
- Leitariegos: the official sites refuse automated requests.
- Rosa Khutor: its cameras play only inside its own site.
- Bourg d'Oueil: no webcam exists.
- Sheregesh: no official webcam page; the hotel cameras found are offline.

## 6. Official piste maps (links only)

The "Official piste map" link in the piste-map panel opens the resort's own map page, from `PISTEMAP` in `index.html`. Each link was checked in December 2026. It points to the resort, its lift operator, its ski area or its official tourist board, and to a page rather than a dated PDF where possible, so the link survives the next season.

Examples:
- N'PY resorts: `n-py.com/fr/<slug>/plan-des-pistes`
- Val Thorens: the Les 3 Vallées PDF
- Georgian resorts: MTA's maps pages
- Alpe d'Huez: `alpedhuez.com/fr/plan-des-pistes`, which redirects to the current PDF

Resorts without an official map link:
- Ax 3 Domaines: its site could not be checked.
- Ascou-Pailhères, Goulier: no map found on their sites.
- Sheregesh: no single operator.

For these, the panel falls back to the resort's piste map on skiresort.com, labelled as such, or shows no link.

## 7. Mountain guide photos

22 photos from [Wikimedia Commons](https://commons.wikimedia.org) under free licences (public domain, CC BY, CC BY-SA). They are stored in `guide/` and credited under each photo. The author, licence and source page of each are in `guide/photos.json`.
