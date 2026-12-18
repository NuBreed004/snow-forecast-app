# Snow forecast app

**Live:** https://nubreed004.github.io/snow-forecast-app/

A single-page mountain snow forecast built on the free [Open-Meteo](https://open-meteo.com/) API.

- A map (Leaflet + OpenStreetMap tiles) to pick a resort, or click any spot for a forecast there
- 36 French resorts (24 in the Alps, 12 in the Pyrenees) and 8 elsewhere, plus search for any place (Open-Meteo geocoding)
- Forecast at three elevations (top, mid, bottom) via the API's `elevation` parameter
- Up to 16 days, each split into AM (06–12), PM (12–18) and Night (18–06) blocks
- Snow, rain, freezing level, temperature, feels-like, wind and gusts, cloud cover
- Snow totals for 3 / 7 / all days per elevation, daily snow bars
- Model choice: Best match, ECMWF IFS, GFS, ICON, Météo-France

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
