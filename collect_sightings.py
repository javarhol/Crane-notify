"""Save recent Sandhill Crane reports from eBird for the sightings website.

Runs in GitHub Actions. eBird's recent-sightings feed only reaches back 30
days, so docs/data/sightings.json is what builds the season's history over time.
"""
import json
import math
import os
from pathlib import Path

import requests

EBIRD_API_KEY = os.environ["EBIRD_API_KEY"]
SPECIES_CODE = "sancra"  # Sandhill Crane
DAYS_BACK = 30  # eBird's maximum for this feed
SIGHTINGS_FILE = Path(__file__).parent / "docs" / "data" / "sightings.json"

# 50 km is the eBird API's maximum radius. Circles may overlap (Kennesaw State
# and Atlanta do); a checklist is filed under the nearest watchpoint.
# Keep in step with WATCHPOINTS in docs/index.html.
WATCHPOINTS = [
    {"name": "Kennesaw State", "lat": 34.038, "lng": -84.584, "dist": 50},
    {"name": "Atlanta", "lat": 33.749, "lng": -84.388, "dist": 50},
    {"name": "Chattanooga", "lat": 35.05, "lng": -85.31, "dist": 50},
    {"name": "Univ. of Florida", "lat": 29.644, "lng": -82.356, "dist": 50},
]


def miles_between(lat1, lng1, lat2, lng2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat, dlng = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlng / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(a))


def nearest_watchpoint(lat: float, lng: float) -> str:
    return min(WATCHPOINTS, key=lambda w: miles_between(w["lat"], w["lng"], lat, lng))["name"]


def fetch_recent_cranes(lat: float, lng: float, dist: int) -> list[dict]:
    resp = requests.get(
        f"https://api.ebird.org/v2/data/obs/geo/recent/{SPECIES_CODE}",
        headers={"X-eBirdApiToken": EBIRD_API_KEY},
        params={"lat": lat, "lng": lng, "dist": dist, "back": DAYS_BACK, "includeProvisional": "true"},
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()


def record_sightings(observations: list[dict]) -> int:
    """Merge observations into the data file, keyed by checklist. Returns how many were new."""
    existing = json.loads(SIGHTINGS_FILE.read_text()) if SIGHTINGS_FILE.exists() else []
    by_id = {s["subId"]: s for s in existing}
    added = 0
    for obs in observations:
        sub_id = obs.get("subId")
        if not sub_id or "lat" not in obs:
            continue
        if sub_id not in by_id:
            added += 1
        by_id[sub_id] = {
            "subId": sub_id,
            "zone": nearest_watchpoint(obs["lat"], obs["lng"]),
            "date": obs.get("obsDt"),
            "count": obs.get("howMany"),  # missing when the observer only noted presence
            "loc": obs.get("locName"),
            "lat": round(obs["lat"], 4),
            "lng": round(obs["lng"], 4),
        }
    SIGHTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    rows = sorted(by_id.values(), key=lambda s: (s["date"] or "", s["subId"]))
    SIGHTINGS_FILE.write_text(json.dumps(rows, indent=1) + "\n")
    return added


def main() -> None:
    collected = []
    for wp in WATCHPOINTS:
        observations = fetch_recent_cranes(wp["lat"], wp["lng"], wp["dist"])
        print(f"{wp['name']}: {len(observations)} observation(s) in the last {DAYS_BACK} days")
        collected.extend(observations)
    print(f"New sightings saved: {record_sightings(collected)}")


if __name__ == "__main__":
    main()
