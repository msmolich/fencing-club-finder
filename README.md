# Fencing Club & NCAA Program Finder

Full-stack geospatial web application and REST API unifying **NCAA collegiate fencing programs (Divisions 1–3)** and **North Carolina fencing clubs** into a single searchable SQLite-backed directory with Haversine proximity search and Docker support.

## Architecture & Tech Stack
- **Backend:** Python 3.11, FastAPI, Uvicorn, SQLite (`sqlite3` with parameterized SQL queries & composite indexing)
- **Geospatial Search:** Pure-Python Haversine great-circle distance calculation + coordinate validation & edge-case filtering
- **Frontend:** Responsive HTML/CSS/JavaScript with **Leaflet.js** + OpenStreetMap interactive markers
- **DevOps & Testing:** `Dockerfile`, `unittest` / `pytest` automated test suite

## API Endpoints
| Endpoint | Description |
| --- | --- |
| `GET /` | Interactive Leaflet.js web map UI |
| `GET /api/clubs` | Filter by `category`, `sub_category`, `q`, `location` (city/ZIP) or `lat`/`lon` + `radius_miles` |
| `GET /api/stats` | SQL `GROUP BY` summary counts by directory and division/region |
| `GET /api/health` | Service and database health check |

## Quickstart

### Local (Python)
```bash
pip install -r requirements.txt
python -m src.ingest                  # pulls live Google Sheets CSVs into data/fencing_clubs.db
uvicorn src.app:app --reload          # open http://127.0.0.1:8000
```

### Docker
```bash
docker build -t fencing-club-finder .
docker run -p 8000:8000 fencing-club-finder
```

### Run Unit Tests
```bash
python -m unittest discover -s tests
```

## Free Deployment (Render / Railway)
1. Push this folder to a public GitHub repository.
2. Connect the repo to **Render** (Web Service → Docker runtime) or **Railway**.
3. Copy your live HTTPS URL onto your resume next to the GitHub link.
