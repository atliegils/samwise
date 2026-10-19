"""Location & GCS telemetry tools using google-cloud-storage and geopy."""

import json
import time
from datetime import datetime

from geopy.distance import geodesic
from geopy.geocoders import Nominatim
from google.cloud import storage

from agent.config import settings

CLUSTER_RADIUS_M = 150.0
MAX_GEOCODE_CALLS = 20

_geocoder = Nominatim(user_agent="SamPersonalAgent/1.0", timeout=10)


def _get_storage_client() -> storage.Client:
    """Initializes a GCS client using the configured service account key."""
    return storage.Client.from_service_account_json(str(settings.google_application_credentials))


def check_location() -> tuple[bool, str]:
    """Tests GCS telemetry configuration and live bucket access on startup."""
    if not settings.gcp_bucket_name or settings.gcp_bucket_name == "your-bucket-name":
        return False, "GCP_BUCKET_NAME is not configured"
    if not settings.google_application_credentials.exists():
        return False, f"GCS key file not found at {settings.google_application_credentials}"
    try:
        client = _get_storage_client()
        next(client.list_blobs(settings.gcp_bucket_name, max_results=1), None)
        return True, f"Connected to GCS bucket '{settings.gcp_bucket_name}'"
    except Exception as e:
        return False, f"GCS connection failed: {e}"


def read_live_location() -> str:
    """Returns the most recent real-time GPS coordinates and battery level of the user's device."""
    try:
        client = _get_storage_client()
        bucket = client.bucket(settings.gcp_bucket_name)
        blob = bucket.blob("telemetry/live_location.json")
        if not blob.exists():
            return "No live location snapshot found."
        return blob.download_as_text()
    except Exception as e:
        return f"Error reading live location: {e}"


def read_daily_logs(data_type: str, date_str: str) -> str:
    """Retrieves the full historical dataset for a single day from GCS.

    Args:
        data_type: Category of logs to fetch ('air_quality' or 'telemetry').
        date_str: Date to inspect in 'YYYY-MM-DD' format.

    Returns:
        Newline-delimited JSON records or an error message.
    """
    if data_type not in ("air_quality", "telemetry"):
        return "Error: data_type must be 'air_quality' or 'telemetry'."

    try:
        client = _get_storage_client()
        bucket = client.bucket(settings.gcp_bucket_name)
        blobs = list(bucket.list_blobs(prefix=f"{data_type}/{date_str}/"))
        if not blobs:
            return f"No logs found for category '{data_type}' on date {date_str}."

        records = []
        for blob in sorted(blobs, key=lambda b: b.name):
            if blob.name.endswith((".json", ".jsonl")):
                content = blob.download_as_text().strip()
                if content:
                    records.append(content)
        return "\n".join(records)
    except Exception as e:
        return f"Error reading logs for {data_type} on {date_str}: {e}"


def _pick_first(mapping: dict, *keys: str) -> str | None:
    """Returns the first non-empty value for the given keys in a dictionary."""
    return next((mapping[k] for k in keys if mapping.get(k)), None)


def reverse_geocode(lat: float, lon: float) -> str:
    """Converts GPS coordinates into a human-readable address using OpenStreetMap.

    Args:
        lat: WGS-84 latitude.
        lon: WGS-84 longitude.

    Returns:
        JSON string containing concise_address, full_address, and structured fields.
    """
    try:
        location = _geocoder.reverse((lat, lon), exactly_one=True, addressdetails=True)
        if not location:
            return json.dumps({"concise_address": "Unknown location", "full_address": "Unknown"})

        raw = location.raw
        address = raw.get("address", {})
        display = raw.get("display_name", location.address or "Unknown location")

        street = _pick_first(address, "road", "pedestrian", "footway")
        house = address.get("house_number")
        neighbourhood = _pick_first(address, "neighbourhood", "suburb", "quarter")
        city = _pick_first(address, "city", "town", "village", "municipality")
        country = address.get("country")

        street_with_number = f"{street} {house}" if (street and house) else street
        parts = [p for p in (street_with_number, neighbourhood, city, country) if p]
        concise = ", ".join(parts) or display

        return json.dumps(
            {
                "concise_address": concise,
                "full_address": display,
                "structured": {
                    "street": street,
                    "house_number": house,
                    "neighbourhood": neighbourhood,
                    "city": city,
                    "county": address.get("county"),
                    "country": country,
                },
            },
            ensure_ascii=False,
        )
    except Exception as e:
        return f"Error during reverse geocoding: {e}"


def _cluster_pings(records: list[dict]) -> list[dict]:
    """Groups consecutive pings within CLUSTER_RADIUS_M using geopy.distance.geodesic."""
    groups: list[list[dict]] = []
    for rec in records:
        if groups:
            current_group = groups[-1]
            centroid = (
                sum(p["lat"] for p in current_group) / len(current_group),
                sum(p["lon"] for p in current_group) / len(current_group),
            )
            if geodesic(centroid, (rec["lat"], rec["lon"])).meters <= CLUSTER_RADIUS_M:
                current_group.append(rec)
                continue
        groups.append([rec])

    return [
        {
            "lat": sum(p["lat"] for p in group) / len(group),
            "lon": sum(p["lon"] for p in group) / len(group),
            "ping_count": len(group),
            "tst_start": group[0].get("tst", 0),
            "tst_end": group[-1].get("tst", 0),
            "batt_start": group[0].get("batt"),
            "batt_end": group[-1].get("batt"),
        }
        for group in groups
    ]


def _format_timestamp(ts: int | float) -> str:
    """Formats a Unix timestamp as HH:MM, or '??:??' if missing."""
    return datetime.fromtimestamp(ts).strftime("%H:%M") if ts else "??:??"


def summarize_location_day(date_str: str) -> str:
    """Generates a concise location timeline for a full day by clustering telemetry pings.

    Args:
        date_str: The date to summarize in 'YYYY-MM-DD' format.

    Returns:
        Human-readable location timeline and battery summary for the day.
    """
    raw = read_daily_logs("telemetry", date_str)
    if raw.startswith(("No logs found", "Error")):
        return raw

    records = []
    for line in raw.strip().splitlines():
        try:
            rec = json.loads(line.strip())
            if "lat" in rec and "lon" in rec:
                records.append(rec)
        except json.JSONDecodeError:
            continue

    if not records:
        return f"No valid telemetry records found for {date_str}."

    records.sort(key=lambda r: r.get("tst", 0))
    clusters = _cluster_pings(records)

    geocode_count = 0
    timeline_lines = []
    for cluster in clusters:
        start_str = _format_timestamp(cluster["tst_start"])
        end_str = _format_timestamp(cluster["tst_end"])

        if cluster["ping_count"] <= 2:
            location_str = "Transit"
        elif geocode_count < MAX_GEOCODE_CALLS:
            geo_raw = reverse_geocode(cluster["lat"], cluster["lon"])
            geocode_count += 1
            time.sleep(1.1)
            try:
                location_str = json.loads(geo_raw).get(
                    "concise_address", f"{cluster['lat']:.4f}, {cluster['lon']:.4f}"
                )
            except Exception:
                location_str = f"{cluster['lat']:.4f}, {cluster['lon']:.4f}"
        else:
            location_str = f"{cluster['lat']:.4f}, {cluster['lon']:.4f}"

        timeline_lines.append(f"  {start_str}–{end_str}  {location_str}")

    batt_start = clusters[0].get("batt_start")
    batt_end = clusters[-1].get("batt_end")
    batt_line = ""
    if batt_start is not None and batt_end is not None:
        batt_line = f"\nBattery: {batt_start}% → {batt_end}%"
        if batt_end < 20:
            batt_line += " ⚠️ LOW"

    return (
        f"Location Summary for {date_str}:\n"
        + "\n".join(timeline_lines)
        + batt_line
        + f"\n({len(records)} pings collapsed into {len(clusters)} locations)"
    )
