# Crane-notify

Tracks Sandhill Crane reports from [eBird](https://ebird.org) along the migration corridor from Chattanooga, TN to Gainesville, FL: a 50 km band either side of the straight line between them (close to I-75), searched with 11 overlapping eBird circles.

- **Collection:** `collect_sightings.py` runs in GitHub Actions and saves the last 30 days of eBird reports to `docs/data/sightings.json`, keeping older ones so the season's history builds up.
- **Website:** The page in `docs/` (served by GitHub Pages) shows them on a map, as a week-by-week chart of how far down the corridor reports are, and as a list. "Use my location" measures distance and direction from you; your location stays in your browser.

Secret: `EBIRD_API_KEY`.
