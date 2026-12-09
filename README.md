# Crane-notify

Tracks Sandhill Crane reports from [eBird](https://ebird.org) around four watchpoints: Kennesaw State University, Atlanta, Chattanooga and the University of Florida (50 km circles).

- **Alerts:** `crane_alert.py` runs in GitHub Actions and sends a phone notification (via ntfy) for each new checklist from the last 7 days.
- **Website:** every run also saves the last 30 days of sightings to `docs/data/sightings.json`. The page in `docs/` (served by GitHub Pages) shows them on a map, as a weekly chart for the season, and as a list. "Use my location" measures distance and direction from you; your location stays in your browser.

Secrets: `EBIRD_API_KEY`, `NTFY_TOPIC`, and optionally `HOME_LAT` / `HOME_LNG` for distances in alerts.
