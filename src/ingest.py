"""Ingest live NCAA & NC fencing datasets from Google Sheets CSVs (with offline seed fallback)."""

from __future__ import annotations

import argparse
import csv
import io
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

from src.db import upsert_clubs

NCAA_CSV_URL = (
    "https://docs.google.com/spreadsheets/d/e/"
    "2PACX-1vTBWxeooxKTS2kTi9bgTVFoQo0z5kMCHHLzJ18x1bpAJ_sgh4lNbCPEFqKc2hy4dEyC-JoP_gPMwmiC"
    "/pub?output=csv"
)

NC_CLUBS_CSV_URL = (
    "https://docs.google.com/spreadsheets/d/e/"
    "2PACX-1vRGuf3HQsLrJBPutvVLhRALGcdahg0iVD-15cUxIMdlo97GuiCji-FAFQqLO8eGJUAwMP180TQgGTKo"
    "/pub?output=csv"
)

DEFAULT_DB_PATH = Path("data/fencing_clubs.db")

# Representative offline seed records so local dev, Docker builds, and tests work without network
SEED_RECORDS: List[Dict[str, Any]] = [
    {
        "name": "University of North Carolina at Chapel Hill",
        "category": "ncaa",
        "sub_category": "Division 1",
        "address": "Chapel Hill, NC 27514",
        "teams": "Men and Women",
        "latitude": 35.9049,
        "longitude": -79.0469,
        "source": "seed",
    },
    {
        "name": "Duke University",
        "category": "ncaa",
        "sub_category": "Division 1",
        "address": "Durham, NC 27708",
        "teams": "Men and Women",
        "latitude": 36.0014,
        "longitude": -78.9382,
        "source": "seed",
    },
    {
        "name": "Columbia University",
        "category": "ncaa",
        "sub_category": "Division 1",
        "address": "New York, NY 10027",
        "teams": "Men and Women",
        "latitude": 40.8075,
        "longitude": -73.9626,
        "source": "seed",
    },
    {
        "name": "University of Notre Dame",
        "category": "ncaa",
        "sub_category": "Division 1",
        "address": "Notre Dame, IN 46556",
        "teams": "Men and Women",
        "latitude": 41.7056,
        "longitude": -86.2353,
        "source": "seed",
    },
    {
        "name": "Johns Hopkins University",
        "category": "ncaa",
        "sub_category": "Division 3",
        "address": "Baltimore, MD 21218",
        "teams": "Men and Women",
        "latitude": 39.3299,
        "longitude": -76.6205,
        "source": "seed",
    },
    {
        "name": "Apex Fencing Academy",
        "category": "nc_club",
        "sub_category": "Piedmont",
        "abbreviation": "AFA",
        "address": "Apex, NC 27502",
        "contact": "info@apexfencing.example",
        "latitude": 35.7327,
        "longitude": -78.8503,
        "source": "seed",
    },
    {
        "name": "Mid-South Fencers' Club",
        "category": "nc_club",
        "sub_category": "Piedmont",
        "abbreviation": "MSFC",
        "address": "Durham, NC 27707",
        "contact": "info@midsouthfencers.example",
        "latitude": 35.9519,
        "longitude": -78.9522,
        "source": "seed",
    },
    {
        "name": "Charlotte Fencing Academy",
        "category": "nc_club",
        "sub_category": "Piedmont",
        "abbreviation": "CFA",
        "address": "Charlotte, NC 28217",
        "contact": "info@charlottefencing.example",
        "latitude": 35.1640,
        "longitude": -80.8920,
        "source": "seed",
    },
    {
        "name": "Asheville Fencing Club",
        "category": "nc_club",
        "sub_category": "Mountain",
        "abbreviation": "AFC",
        "address": "Asheville, NC 28801",
        "contact": "info@ashevillefencing.example",
        "latitude": 35.5951,
        "longitude": -82.5515,
        "source": "seed",
    },
    {
        "name": "Cape Fear Fencing Association",
        "category": "nc_club",
        "sub_category": "Coastal",
        "abbreviation": "CFFA",
        "address": "Wilmington, NC 28403",
        "contact": "info@capefearfencing.example",
        "latitude": 34.2104,
        "longitude": -77.8868,
        "source": "seed",
    },
]


def fetch_csv_rows(url: str, timeout: int = 15) -> List[Dict[str, str]]:
    """Download and parse a UTF-8 CSV from a public Google Sheets URL."""
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        text = resp.read().decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(text)))


def normalize_ncaa_rows(rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    return [
        {
            "name": r.get("Club", ""),
            "category": "ncaa",
            "sub_category": r.get("division", "Unknown"),
            "address": r.get("Address", ""),
            "teams": r.get("Men or Women", ""),
            "latitude": r.get("Latitude"),
            "longitude": r.get("Longitude"),
            "source": "google_sheets_ncaa",
        }
        for r in rows
    ]


def normalize_nc_club_rows(rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    return [
        {
            "name": r.get("Club", ""),
            "category": "nc_club",
            "sub_category": r.get("Region", "Unknown"),
            "abbreviation": r.get("Abbreviation", ""),
            "address": r.get("Address", ""),
            "contact": r.get("Contact", ""),
            "latitude": r.get("Latitude"),
            "longitude": r.get("Longitude"),
            "source": "google_sheets_nc_clubs",
        }
        for r in rows
    ]


def ingest(db_path: Path = DEFAULT_DB_PATH, use_seed_only: bool = False) -> Dict[str, int]:
    """Populate SQLite from live Google Sheets CSVs, falling back to offline seed data."""
    if use_seed_only:
        return upsert_clubs(db_path, SEED_RECORDS)

    records: List[Dict[str, Any]] = []
    try:
        records.extend(normalize_ncaa_rows(fetch_csv_rows(NCAA_CSV_URL)))
        records.extend(normalize_nc_club_rows(fetch_csv_rows(NC_CLUBS_CSV_URL)))
    except Exception as exc:
        print(f"Live CSV fetch failed ({exc}); loading offline seed records.")
        records = SEED_RECORDS

    return upsert_clubs(db_path, records)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest fencing clubs into SQLite.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--seed", action="store_true", help="Load offline seed records only")
    args = parser.parse_args()
    result = ingest(args.db, use_seed_only=args.seed)
    print(f"Ingestion complete: {result}")


if __name__ == "__main__":
    main()
