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

# The migration corridor: a straight line from Chattanooga to Gainesville
# (it runs close to I-75). eBird only searches circles of up to 50 km, so the
# corridor is covered by overlapping circles spaced along that line; sightings
# farther than CORRIDOR_HALF_WIDTH_KM from the line are dropped.
# Keep in step with CORRIDOR in docs/index.html.
CORRIDOR_START = (35.05, -85.31)  # Chattanooga
CORRIDOR_END = (29.644, -82.356)  # University of Florida, Gainesville
CORRIDOR_HALF_WIDTH_KM = 50
CIRCLE_RADIUS_KM = 50  # eBird API maximum
CIRCLE_SPACING_KM = 70  # < radius * 2 so the circles overlap


def km_between(a: tuple[float, float], b: tuple[float, float]) -> float:
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dlat, dlng = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlng / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def corridor_circles() -> list[tuple[float, float]]:
    n = math.ceil(km_between(CORRIDOR_START, CORRIDOR_END) / CIRCLE_SPACING_KM) + 1
    return [
        (CORRIDOR_START[0] + (CORRIDOR_END[0] - CORRIDOR_START[0]) * i / (n - 1),
         CORRIDOR_START[1] + (CORRIDOR_END[1] - CORRIDOR_START[1]) * i / (n - 1))
        for i in range(n)
    ]


def km_from_corridor(lat: float, lng: float) -> float:
    """Distance from the corridor's center line (flat approximation, fine at this scale)."""
    kx = 111.32 * math.cos(math.radians((CORRIDOR_START[0] + CORRIDOR_END[0]) / 2))
    ax, ay = CORRIDOR_START[1] * kx, CORRIDOR_START[0] * 110.57
    bx, by = CORRIDOR_END[1] * kx, CORRIDOR_END[0] * 110.57
    px, py = lng * kx, lat * 110.57
    t = max(0, min(1, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2)))
    return math.hypot(px - (ax + t * (bx - ax)), py - (ay + t * (by - ay)))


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
    by_id = {s["subId"]: s for s in existing if km_from_corridor(s["lat"], s["lng"]) <= CORRIDOR_HALF_WIDTH_KM}
    for s in by_id.values():
        s.pop("zone", None)  # left over from the old four-watchpoint setup
    added = 0
    for obs in observations:
        sub_id = obs.get("subId")
        if not sub_id or "lat" not in obs:
            continue
        if km_from_corridor(obs["lat"], obs["lng"]) > CORRIDOR_HALF_WIDTH_KM:
            continue
        if sub_id not in by_id:
            added += 1
        by_id[sub_id] = {
            "subId": sub_id,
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
    for i, (lat, lng) in enumerate(corridor_circles(), 1):
        observations = fetch_recent_cranes(lat, lng, CIRCLE_RADIUS_KM)
        print(f"Circle {i} ({lat:.2f}, {lng:.2f}): {len(observations)} observation(s) in the last {DAYS_BACK} days")
        collected.extend(observations)
    print(f"New sightings saved: {record_sightings(collected)}")


if __name__ == "__main__":
    main()
