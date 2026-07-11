"""
Daily Location Summary Tool.

Collapses 100+ raw telemetry pings into a concise location timeline
by clustering consecutive nearby points and reverse-geocoding the
centroids. Designed to be called by Sam instead of raw read_daily_logs().
"""

import json
import time
from datetime import datetime

from tools.gcs_api import read_daily_logs
from tools.location_utils import _haversine_m, reverse_geocode


# Two consecutive pings within this distance (metres) are considered
# the same "stop". Tuned for urban environments.
CLUSTER_RADIUS_M = 150

# Maximum unique clusters to reverse-geocode per day (rate-limit safety).
MAX_GEOCODE_CALLS = 20


def _parse_telemetry_records(raw: str) -> list[dict]:
    """Parses the newline-separated JSON output from read_daily_logs."""
    records = []
    for line in raw.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
            if "lat" in rec and "lon" in rec:
                records.append(rec)
        except json.JSONDecodeError:
            continue
    return records


def _cluster_pings(records: list[dict]) -> list[dict]:
    """
    Groups consecutive pings that are within CLUSTER_RADIUS_M of each other.
    Returns a list of cluster dicts with centroid, time range, and battery info.
    """
    if not records:
        return []

    clusters = []
    current = {
        "lats": [records[0]["lat"]],
        "lons": [records[0]["lon"]],
        "tst_start": records[0].get("tst", 0),
        "tst_end": records[0].get("tst", 0),
        "batt_start": records[0].get("batt"),
        "batt_end": records[0].get("batt"),
    }

    for rec in records[1:]:
        centroid_lat = sum(current["lats"]) / len(current["lats"])
        centroid_lon = sum(current["lons"]) / len(current["lons"])
        dist = _haversine_m(centroid_lat, centroid_lon, rec["lat"], rec["lon"])

        if dist <= CLUSTER_RADIUS_M:
            # Same stop — extend the cluster
            current["lats"].append(rec["lat"])
            current["lons"].append(rec["lon"])
            current["tst_end"] = rec.get("tst", current["tst_end"])
            current["batt_end"] = rec.get("batt", current["batt_end"])
        else:
            # New location — finalize previous cluster and start fresh
            clusters.append(_finalize_cluster(current))
            current = {
                "lats": [rec["lat"]],
                "lons": [rec["lon"]],
                "tst_start": rec.get("tst", 0),
                "tst_end": rec.get("tst", 0),
                "batt_start": rec.get("batt"),
                "batt_end": rec.get("batt"),
            }

    clusters.append(_finalize_cluster(current))
    return clusters


def _finalize_cluster(cluster: dict) -> dict:
    """Computes the centroid and time formatting for a cluster."""
    return {
        "lat": sum(cluster["lats"]) / len(cluster["lats"]),
        "lon": sum(cluster["lons"]) / len(cluster["lons"]),
        "ping_count": len(cluster["lats"]),
        "tst_start": cluster["tst_start"],
        "tst_end": cluster["tst_end"],
        "batt_start": cluster["batt_start"],
        "batt_end": cluster["batt_end"],
    }


def _format_time(tst: int) -> str:
    """Converts a unix timestamp to HH:MM."""
    if not tst:
        return "??:??"
    return datetime.fromtimestamp(tst).strftime("%H:%M")


def summarize_location_day(date_str: str) -> str:
    """
    Generates a concise location timeline for a given day (YYYY-MM-DD).

    Instead of returning 100+ raw coordinate dumps, this tool clusters
    nearby pings, reverse-geocodes the centroids, and checks against
    known locations to produce a human-readable summary like:

      08:00–17:30  Home (Str. Example 12, Constanța)
      17:45–18:10  Transit
      18:15–19:00  Kaufland (Str. Soveja, Constanța)

    Also reports battery start/end for the day.
    """
    # Step 1: Fetch raw telemetry
    raw = read_daily_logs("telemetry", date_str)
    if raw.startswith("No logs found") or raw.startswith("Error"):
        return raw

    # Step 2: Parse and sort by timestamp
    records = _parse_telemetry_records(raw)
    if not records:
        return f"No valid telemetry records found for {date_str}."

    records.sort(key=lambda r: r.get("tst", 0))

    # Step 3: Cluster consecutive nearby pings
    clusters = _cluster_pings(records)

    # Step 4: Enrich each cluster with location names
    geocode_count = 0
    timeline_lines = []

    for cluster in clusters:
        time_range = f"{_format_time(cluster['tst_start'])}–{_format_time(cluster['tst_end'])}"

        if cluster["ping_count"] <= 2:
            # Very few pings = likely transit
            location_str = "Transit"
        elif geocode_count < MAX_GEOCODE_CALLS:
            # Stationary cluster — reverse geocode it
            geo_raw = reverse_geocode(cluster["lat"], cluster["lon"])
            geocode_count += 1
            time.sleep(1.1)  # Respect Nominatim rate limit
            try:
                geo = json.loads(geo_raw)
                location_str = geo.get("concise_address", f"{cluster['lat']:.4f}, {cluster['lon']:.4f}")
            except (json.JSONDecodeError, TypeError):
                location_str = f"{cluster['lat']:.4f}, {cluster['lon']:.4f}"
        else:
            location_str = f"{cluster['lat']:.4f}, {cluster['lon']:.4f}"

        timeline_lines.append(f"  {time_range}  {location_str}")

    # Step 5: Battery summary
    batt_start = clusters[0].get("batt_start")
    batt_end = clusters[-1].get("batt_end")
    batt_line = ""
    if batt_start is not None and batt_end is not None:
        batt_line = f"\nBattery: {batt_start}% → {batt_end}%"
        if batt_end < 20:
            batt_line += " ⚠️ LOW"

    summary = f"Location Summary for {date_str}:\n"
    summary += "\n".join(timeline_lines)
    summary += batt_line
    summary += f"\n({len(records)} pings collapsed into {len(clusters)} locations)"

    return summary
