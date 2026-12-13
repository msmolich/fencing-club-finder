"""FastAPI web application serving the Fencing Club & NCAA Program Finder API and UI."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.db import get_stats, query_clubs
from src.geo import resolve_location
from src.ingest import DEFAULT_DB_PATH, ingest

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
DB_PATH = Path(os.environ.get("FENCING_DB_PATH", str(BASE_DIR / DEFAULT_DB_PATH)))

app = FastAPI(
    title="Fencing Club & NCAA Program Finder",
    description="Geospatial directory and proximity search API for NCAA fencing teams and NC fencing clubs.",
    version="1.0.0",
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.on_event("startup")
def ensure_database() -> None:
    """Ensure SQLite database exists on startup (auto-ingests live or seed data)."""
    if not DB_PATH.exists():
        ingest(DB_PATH)


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Frontend index.html not found.")
    return FileResponse(str(index_file))


@app.get("/api/health")
def health_check() -> dict:
    return {"status": "ok", "db_exists": DB_PATH.exists()}


@app.get("/api/stats")
def club_stats() -> dict:
    return get_stats(DB_PATH)


@app.get("/api/clubs")
def list_clubs(
    category: Optional[str] = Query(None, description="'ncaa', 'nc_club', or 'all'"),
    sub_category: Optional[str] = Query(None, description="Division (1/2/3) or Region (Mountain/Piedmont/Coastal)"),
    q: Optional[str] = Query(None, description="Search club name, address, or abbreviation"),
    location: Optional[str] = Query(None, description="City name or ZIP code for proximity search (e.g., 27514 or Raleigh)"),
    lat: Optional[float] = Query(None, ge=-90, le=90),
    lon: Optional[float] = Query(None, ge=-180, le=180),
    radius_miles: Optional[float] = Query(None, gt=0, le=5000),
    limit: int = Query(200, ge=1, le=500),
) -> dict:
    search_lat, search_lon = lat, lon
    if location and (search_lat is None or search_lon is None):
        coords = resolve_location(location)
        if coords is None:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown location '{location}'. Try a major NC/US city or ZIP (e.g., 27514, Durham, Raleigh, Charlotte) or pass lat/lon.",
            )
        search_lat, search_lon = coords

    clubs = query_clubs(
        db_path=DB_PATH,
        category=category,
        sub_category=sub_category,
        search=q,
        lat=search_lat,
        lon=search_lon,
        radius_miles=radius_miles,
        limit=limit,
    )
    return {
        "count": len(clubs),
        "origin": {"lat": search_lat, "lon": search_lon} if search_lat is not None else None,
        "clubs": clubs,
    }
