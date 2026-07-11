"""
GCS Telemetry and Air Quality Retrieval Tool.
Abstracts the date-based (YYYY-mm-dd/hhmmss.json) folder structure.

Telemetry JSON Schema (per ping, sourced from OwnTracks):
  {
    "lat": 44.2942296,      # WGS-84 latitude
    "lon": 28.6244837,      # WGS-84 longitude
    "batt": 32,             # Device battery percentage (0-100)
    "tst": 1782678457,      # Unix timestamp in seconds
    "heart_rate": "N/A"     # Optional health metric (string or number)
  }

Storage layout:
  telemetry/live_location.json           — latest real-time snapshot
  telemetry/history/YYYY-MM-DD/HHMMSS.json  — ~100+ pings per day,
                                              capturing significant location changes only
"""

import os
import json
from datetime import datetime
from google.cloud import storage

BUCKET_NAME = os.getenv("GCP_BUCKET_NAME", "agent-bucket-atli")

def _get_storage_client():
    """Initializes a read-only GCS client using environment credentials."""
    return storage.Client()

def read_live_location() -> str:
    """
    Fetches the current real-time location snapshot from the root of the telemetry directory.
    """
    try:
        client = _get_storage_client()
        bucket = client.bucket(BUCKET_NAME)
        blob = bucket.blob("telemetry/live_location.json")
        
        if not blob.exists():
            return "No live location snapshot found."
            
        return blob.download_as_text()
    except Exception as e:
        return f"Error reading live location: {str(e)}"

def read_daily_logs(data_type: str, date_str: str) -> str:
    """
    Scans and reads chronological logs for a specific date string (YYYY-mm-dd).
    """
    if data_type not in ["air_quality", "telemetry"]:
        return "Error: data_type must be 'air_quality' or 'telemetry'."
        
    try:
        client = _get_storage_client()
        bucket = client.bucket(BUCKET_NAME)
        
        prefix = f"{data_type}/{date_str}/"
        blobs = list(bucket.list_blobs(prefix=prefix))
        
        if not blobs:
            return f"No logs found for category '{data_type}' on date {date_str}."
            
        combined_records = []
        
        # Chronological sort
        for blob in sorted(blobs, key=lambda b: b.name):
            # Checking for both .json and .jsonl files
            if blob.name.endswith('.json') or blob.name.endswith('.jsonl'):
                content = blob.download_as_text().strip()
                if content:
                    combined_records.append(content)
                
        return "\n".join(combined_records)
        
    except Exception as e:
        return f"Error reading logs for {data_type} on {date_str}: {str(e)}"