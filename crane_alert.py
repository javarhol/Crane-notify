import json
import os
from pathlib import Path
import requests

# --- Configuration ---
EBIRD_API_KEY = os.environ["EBIRD_API_KEY"]
NTFY_TOPIC = os.environ["NTFY_TOPIC"]

SPECIES_CODE = "sancra"  # Sandhill Crane
DAYS_BACK = 7  # Look back a week; seen_cranes.json prevents repeat alerts
STATE_FILE = Path(__file__).with_name("seen_cranes.json")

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


def send_alert(obs: dict, zone_name: str) -> None:
    count = obs.get("howMany", "Unknown #")
    location = obs.get("locName", "Unknown location")
    obs_time = obs.get("obsDt", "Recently")
    sub_id = obs.get("subId", "")
    checklist_url = f"https://ebird.org/checklist/{sub_id}" if sub_id else ""

    title = f"[{zone_name}] Sandhill Cranes: {count}"
    body = f"{count} birds at {location}\nTime: {obs_time}"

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
