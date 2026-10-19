"""Tests for GCS telemetry and Geopy location tools."""

import json
from unittest.mock import MagicMock, patch

from agent.config import settings
from agent.tools.location import (
    check_location,
    read_daily_logs,
    read_live_location,
    reverse_geocode,
    summarize_location_day,
)


def test_check_location_missing_bucket(monkeypatch) -> None:
    monkeypatch.setattr(settings, "gcp_bucket_name", "")
    ok, msg = check_location()
    assert not ok
    assert "GCP_BUCKET_NAME" in msg


@patch("agent.tools.location._get_storage_client")
def test_read_live_location(mock_get_client: MagicMock, monkeypatch) -> None:
    monkeypatch.setattr(settings, "gcp_bucket_name", "test-bucket")
    mock_blob = MagicMock()
    mock_blob.exists.return_value = True
    mock_blob.download_as_text.return_value = '{"lat": 44.17, "lon": 28.63, "batt": 85}'
    mock_get_client.return_value.bucket.return_value.blob.return_value = mock_blob

    result = read_live_location()
    assert '"batt": 85' in result


@patch("agent.tools.location._get_storage_client")
def test_read_daily_logs_validation_and_fetch(mock_get_client: MagicMock, monkeypatch) -> None:
    monkeypatch.setattr(settings, "gcp_bucket_name", "test-bucket")
    assert "Error: data_type" in read_daily_logs("invalid", "2026-10-17")

    b1 = MagicMock()
    b1.name = "telemetry/2026-10-17/080000.json"
    b1.download_as_text.return_value = '{"lat": 44.1, "lon": 28.6, "tst": 1700000000}'
    mock_get_client.return_value.bucket.return_value.list_blobs.return_value = [b1]

    out = read_daily_logs("telemetry", "2026-10-17")
    assert '"lat": 44.1' in out


@patch("agent.tools.location._geocoder.reverse")
def test_reverse_geocode_formats_address(mock_reverse: MagicMock) -> None:
    mock_loc = MagicMock()
    mock_loc.address = "Strada Soveja 10, Constanța, Romania"
    mock_loc.raw = {
        "display_name": "Strada Soveja 10, Constanța, Romania",
        "address": {
            "road": "Strada Soveja",
            "house_number": "10",
            "city": "Constanța",
            "country": "Romania",
        },
    }
    mock_reverse.return_value = mock_loc

    res = json.loads(reverse_geocode(44.20, 28.63))
    assert res["concise_address"] == "Strada Soveja 10, Constanța, Romania"
    assert res["structured"]["city"] == "Constanța"


@patch("agent.tools.location.time.sleep")
@patch("agent.tools.location.reverse_geocode")
@patch("agent.tools.location.read_daily_logs")
def test_summarize_location_day_clusters_pings(
    mock_read_logs: MagicMock,
    mock_rev_geo: MagicMock,
    mock_sleep: MagicMock,
) -> None:
    pings = [
        json.dumps({"lat": 44.2000, "lon": 28.6300, "tst": 1700035200, "batt": 90}),
        json.dumps({"lat": 44.2001, "lon": 28.6301, "tst": 1700038800, "batt": 85}),
        json.dumps({"lat": 44.2002, "lon": 28.6302, "tst": 1700042400, "batt": 80}),
        json.dumps({"lat": 44.3000, "lon": 28.7000, "tst": 1700046000, "batt": 15}),
    ]
    mock_read_logs.return_value = "\n".join(pings)
    mock_rev_geo.return_value = json.dumps({"concise_address": "Home, Constanța"})

    summary = summarize_location_day("2026-10-17")
    assert "Home, Constanța" in summary
    assert "Transit" in summary
    assert "Battery: 90% → 15% ⚠️ LOW" in summary
    assert "(4 pings collapsed into 2 locations)" in summary
