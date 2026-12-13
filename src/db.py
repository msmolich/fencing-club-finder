"""SQLite storage, parameterized queries, proximity search, and summary stats."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional

from src.geo import haversine_miles, is_valid_lat_lon, parse_coordinate

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS clubs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    category TEXT NOT NULL,          -- 'ncaa' or 'nc_club'
    sub_category TEXT NOT NULL,      -- e.g., 'Division 1', 'Piedmont'
    abbreviation TEXT DEFAULT '',
    address TEXT DEFAULT '',
    contact TEXT DEFAULT '',
    teams TEXT DEFAULT '',
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    source TEXT DEFAULT '',
    UNIQUE(name, category)
);

CREATE INDEX IF NOT EXISTS idx_clubs_category_sub
    ON clubs(category, sub_category);
"""


@contextmanager
def get_connection(db_path: Path) -> Iterator[sqlite3.Connection]:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db(db_path: Path) -> None:
    """Initialize SQLite schema and indexes."""
    with get_connection(db_path) as conn:
        conn.executescript(SCHEMA_SQL)


def upsert_clubs(db_path: Path, records: Iterable[Dict[str, Any]]) -> Dict[str, int]:
    """Validate coordinates and upsert club records into SQLite.

    Returns counts of inserted/updated rows and skipped invalid rows.
    """
    init_db(db_path)
    upserted = 0
    skipped = 0

    sql = """
    INSERT INTO clubs (
        name, category, sub_category, abbreviation, address,
        contact, teams, latitude, longitude, source
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(name, category) DO UPDATE SET
        sub_category = excluded.sub_category,
        abbreviation = excluded.abbreviation,
        address = excluded.address,
        contact = excluded.contact,
        teams = excluded.teams,
        latitude = excluded.latitude,
        longitude = excluded.longitude,
        source = excluded.source
    """

    with get_connection(db_path) as conn:
        for rec in records:
            name = str(rec.get("name", "")).strip()
            lat = parse_coordinate(rec.get("latitude"))
            lon = parse_coordinate(rec.get("longitude"))
            if not name or not is_valid_lat_lon(lat, lon):
                skipped += 1
                continue

            conn.execute(
                sql,
                (
                    name,
                    str(rec.get("category", "nc_club")).strip().lower(),
                    str(rec.get("sub_category", "Unknown")).strip(),
                    str(rec.get("abbreviation", "")).strip(),
                    str(rec.get("address", "")).strip(),
                    str(rec.get("contact", "")).strip(),
                    str(rec.get("teams", "")).strip(),
                    lat,
                    lon,
                    str(rec.get("source", "")).strip(),
                ),
            )
            upserted += 1

    return {"upserted": upserted, "skipped": skipped}


def query_clubs(
    db_path: Path,
    category: Optional[str] = None,
    sub_category: Optional[str] = None,
    search: Optional[str] = None,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    radius_miles: Optional[float] = None,
    limit: int = 200,
) -> List[Dict[str, Any]]:
    """Query clubs with parameterized SQL filters and optional Haversine proximity search."""
    clauses: List[str] = []
    params: List[Any] = []

    if category and category.lower() != "all":
        clauses.append("LOWER(category) = ?")
        params.append(category.strip().lower())

    if sub_category and sub_category.lower() != "all":
        clauses.append("LOWER(sub_category) = ?")
        params.append(sub_category.strip().lower())

    if search and search.strip():
        like = f"%{search.strip().lower()}%"
        clauses.append("(LOWER(name) LIKE ? OR LOWER(address) LIKE ? OR LOWER(abbreviation) LIKE ?)")
        params.extend([like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"SELECT * FROM clubs {where_sql} ORDER BY name ASC"

    with get_connection(db_path) as conn:
        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]

    if lat is not None and lon is not None and is_valid_lat_lon(lat, lon):
        enriched: List[Dict[str, Any]] = []
        for row in rows:
            dist = haversine_miles(lat, lon, row["latitude"], row["longitude"])
            row["distance_miles"] = round(dist, 2)
            if radius_miles is None or dist <= radius_miles:
                enriched.append(row)
        enriched.sort(key=lambda item: item["distance_miles"])
        return enriched[:limit]

    return rows[:limit]


def get_stats(db_path: Path) -> Dict[str, Any]:
    """Return SQL GROUP BY summary statistics across categories and sub-categories."""
    with get_connection(db_path) as conn:
        total = conn.execute("SELECT COUNT(*) FROM clubs").fetchone()[0]
        by_category = [
            dict(r)
            for r in conn.execute(
                "SELECT category, sub_category, COUNT(*) AS count "
                "FROM clubs GROUP BY category, sub_category ORDER BY category, count DESC"
            ).fetchall()
        ]
    return {"total_clubs": total, "breakdown": by_category}
