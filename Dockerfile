FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY static/ ./static/

# Populate SQLite database on image build (uses live sheets with offline seed fallback)
RUN python -m src.ingest --db /app/data/fencing_clubs.db

ENV FENCING_DB_PATH=/app/data/fencing_clubs.db
EXPOSE 8000

CMD ["uvicorn", "src.app:app", "--host", "0.0.0.0", "--port", "8000"]
