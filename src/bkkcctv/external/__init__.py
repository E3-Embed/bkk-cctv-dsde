"""External data for the CCTV project (the required web-scraping component).

Sources (all public HTTP/JSON APIs, no key needed):

1. Open-Meteo Historical Forecast API  -> hourly rain / temperature / humidity per camera
2. Open-Meteo Air Quality API (CAMS)   -> hourly PM2.5 / PM10 per camera
3. OpenStreetMap Overpass API          -> road class, lanes, POIs and rail stations around each camera
4. Sunrise-Sunset API                  -> sunrise / sunset / twilight per day (day vs night images)

Every fetcher saves the raw JSON response under ``data/raw/external/<source>/`` and every
parser reads only from those files, so the pipeline can be re-run offline and the raw
data can be handed in with the package.
"""
