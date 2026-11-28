import json
import os
from pathlib import Path
import requests

# --- Configuration ---
EBIRD_API_KEY = os.environ["EBIRD_API_KEY"]
NTFY_TOPIC = os.environ["NTFY_TOPIC"]  # e.g., "acworth-cranes-9482" (pick something unique)

# Acworth, GA coordinates (50 km is the eBird API max radius)
LAT = 34.07
LNG = -84.68
DIST_KM = 50
DAYS_BACK = 1  # Check sightings from the past 24 hours
SPECIES_CODE = "sancra"  # Sandhill Crane

STATE_FILE = Path(__file__).with_name("seen_cranes.json")


def load_seen() -> set[str]:
    if STATE_FILE.exists():
        return set(json.loads(STATE_FILE.read_text()))
    return set()


def save_seen(seen: set[str]) -> None:
    STATE_FILE.write_text(json.dumps(sorted(seen), indent=2))


def fetch_recent_cranes() -> list[dict]:
    url = f"https://api.ebird.org/v2/data/obs/geo/recent/{SPECIES_CODE}"
    headers = {"X-eBirdApiToken": EBIRD_API_KEY}
    params = {
        "lat": LAT,
        "lng": LNG,
        "dist": DIST_KM,
        "back": DAYS_BACK,
        "includeProvisional": "true",
    }
    resp = requests.get(url, headers=headers, params=params, timeout=15)
    resp.raise_for_status()
    return resp.json()


def send_alert(obs: dict) -> None:
    count = obs.get("howMany", "Unknown #")
    location = obs.get("locName", "Unknown location")
    obs_time = obs.get("obsDt", "Recently")
    sub_id = obs.get("subId", "")
    checklist_url = f"https://ebird.org/checklist/{sub_id}" if sub_id else ""

    title = f"Sandhill Cranes: {count} spotted nearby"
    body = f"{count} birds at {location}\nTime: {obs_time}"

    headers = {
        "Title": title,
        "Priority": "high",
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
    observations = fetch_recent_cranes()

    new_obs = [o for o in observations if o.get("subId") not in seen]
    for obs in new_obs:
        send_alert(obs)
        if sub_id := obs.get("subId"):
            seen.add(sub_id)

    if new_obs:
        save_seen(seen)
        print(f"Sent {len(new_obs)} new alert(s).")
    else:
        print("No new Sandhill Crane sightings.")


if __name__ == "__main__":
    main()
