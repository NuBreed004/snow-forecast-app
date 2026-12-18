# Snow forecast app

A single-page mountain snow forecast built on the free [Open-Meteo](https://open-meteo.com/) API.

- 10 preset resorts plus search for any place (Open-Meteo geocoding)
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

- Resorts found through search get `top = village elevation + 800 m`, a guess. For accuracy add the resort to `RESORTS` in `index.html` with real base and top lift elevations.
- Open-Meteo is free for non-commercial use (CC BY 4.0 data). A public or commercial service needs their paid plan.
