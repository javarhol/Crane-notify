import json
import math
import os
from datetime import datetime, timedelta
from pathlib import Path
import requests

# --- Configuration ---
EBIRD_API_KEY = os.environ["EBIRD_API_KEY"]
NTFY_TOPIC = os.environ["NTFY_TOPIC"]

SPECIES_CODE = "sancra"  # Sandhill Crane
DAYS_BACK = 7  # Look back a week; seen_cranes.json prevents repeat alerts
STATE_FILE = Path(__file__).with_name("seen_cranes.json")

# Home location, read from GitHub secrets so it stays out of this public repo.
# If either is missing, alerts are sent without distance/direction/ETA.
HOME_LAT = os.environ.get("HOME_LAT")
HOME_LNG = os.environ.get("HOME_LNG")
HOME = (float(HOME_LAT), float(HOME_LNG)) if HOME_LAT and HOME_LNG else None

# ASSUMPTION, not a verified figure: average ground speed of a migrating flock.
# Adjust if you find a better number. Used only for the rough arrival estimate.
ASSUMED_SPEED_MPH = 40

# Watchpoints along the I-75 flyway (50 km is the eBird API max radius)
WATCHPOINTS = [
    {"name": "Acworth", "lat": 34.07, "lng": -84.68, "dist": 50},
    {"name": "Chattanooga / I-75 North", "lat": 35.05, "lng": -85.31, "dist": 50},
]


def load_seen() -> set[str]:
    if STATE_FILE.exists():
        return set(json.loads(STATE_FILE.read_text()))
    return set()


def save_seen(seen: set[str]) -> None:
    STATE_FILE.write_text(json.dumps(sorted(seen), indent=2))


def fetch_recent_cranes(lat: float, lng: float, dist: int) -> list[dict]:
    url = f"https://api.ebird.org/v2/data/obs/geo/recent/{SPECIES_CODE}"
    headers = {"X-eBirdApiToken": EBIRD_API_KEY}
    params = {
        "lat": lat,
        "lng": lng,
        "dist": dist,
        "back": DAYS_BACK,
        "includeProvisional": "true",
    }
    resp = requests.get(url, headers=headers, params=params, timeout=15)
    resp.raise_for_status()
    return resp.json()


COMPASS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
           "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]


def distance_and_bearing(lat1, lng1, lat2, lng2) -> tuple[float, str]:
    """Great-circle miles and 16-point compass direction from point 1 to point 2."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat, dlng = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlng / 2) ** 2
    miles = 3958.8 * 2 * math.asin(math.sqrt(a))
    y = math.sin(dlng) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dlng)
    deg = (math.degrees(math.atan2(y, x)) + 360) % 360
    return miles, COMPASS[round(deg / 22.5) % 16]


def location_lines(obs: dict) -> list[str]:
    if not HOME or "lat" not in obs or "lng" not in obs:
        return []
    miles, direction = distance_and_bearing(HOME[0], HOME[1], obs["lat"], obs["lng"])
    lines = [f"{miles:.0f} mi {direction} of home"]

    # Fall migration (Oct-Jan) heads south, spring (Feb-Mar) heads north.
    month = datetime.now().month
    if month in (10, 11, 12, 1):
        approaching = obs["lat"] > HOME[0]
    elif month in (2, 3):
        approaching = obs["lat"] < HOME[0]
    else:
        return lines  # outside migration season: no estimate

    if not approaching:
        lines.append("Already past you for this migration direction")
        return lines

    hours = miles / ASSUMED_SPEED_MPH
    estimate = f"If they fly your way at ~{ASSUMED_SPEED_MPH} mph: ~{hours:.1f} h after sighting"
    try:
        seen_at = datetime.strptime(obs["obsDt"], "%Y-%m-%d %H:%M")
        eta = seen_at + timedelta(hours=hours)
        estimate += f" (around {eta:%a %-I:%M %p})"
    except (KeyError, ValueError):
        pass  # obsDt sometimes has no time of day
    lines.append(estimate)
    lines.append("Rough guess: cranes often stop for days")
    return lines


def send_alert(obs: dict, zone_name: str) -> None:
    count = obs.get("howMany", "Unknown #")
    location = obs.get("locName", "Unknown location")
    obs_time = obs.get("obsDt", "Recently")
    sub_id = obs.get("subId", "")
    checklist_url = f"https://ebird.org/checklist/{sub_id}" if sub_id else ""

    title = f"[{zone_name}] Sandhill Cranes: {count}"
    body = "\n".join([f"{count} birds at {location}", f"Time: {obs_time}", *location_lines(obs)])

    headers = {
        "Title": title,
        "Priority": "high" if zone_name == "Acworth" else "default",
        "Tags": "bird",
    }
    if checklist_url:
        headers["Click"] = checklist_url

    requests.post(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=body.encode("utf-8"),
        headers=headers,
        timeout=10,
    ).raise_for_status()


def main() -> None:
    seen = load_seen()
    sent_count = 0

    for wp in WATCHPOINTS:
        observations = fetch_recent_cranes(wp["lat"], wp["lng"], wp["dist"])
        print(f"{wp['name']}: {len(observations)} observation(s) in the last {DAYS_BACK} day(s)")
        for obs in observations:
            sub_id = obs.get("subId")
            if sub_id and sub_id not in seen:
                send_alert(obs, wp["name"])
                print(f"  Alert sent: {obs.get('howMany', '?')} at {obs.get('locName', '?')} ({sub_id})")
                seen.add(sub_id)
                sent_count += 1

    print(f"Total alerts sent: {sent_count}")
    if sent_count:
        save_seen(seen)


if __name__ == "__main__":
    main()
