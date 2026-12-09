# Crane-notify

Tracks Sandhill Crane reports from [eBird](https://ebird.org) around four watchpoints: Kennesaw State University, Atlanta, Chattanooga and the University of Florida (50 km circles).

- **Collection:** `collect_sightings.py` runs in GitHub Actions and saves the last 30 days of eBird reports to `docs/data/sightings.json`, keeping older ones so the season's history builds up.
- **Website:** The page in `docs/` (served by GitHub Pages) shows them on a map, as a weekly chart for the season, and as a list. "Use my location" measures distance and direction from you; your location stays in your browser.

Secret: `EBIRD_API_KEY`.
