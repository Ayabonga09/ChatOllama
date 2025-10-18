# AI Venue Conflict Detector (FastAPI)

Detects overlapping venue bookings from CSV, blocks conflicting inserts, and suggests open time windows.

## Files
- `main.py` — FastAPI app, CSV upload, conflict detection, propose slots.
- `requirements.txt` — dependencies.
- `Dockerfile` — optional container build.
- `.vscode/launch.json` — Run & Debug config for VS Code on Windows.
- `sample_data/bookings.sample.csv` — sample data to test.

## Quick Start (Windows PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```
Open http://localhost:8000/docs to test.

## Endpoints
- `POST /load_csv` (multipart `file`) — load CSV
- `GET /bookings` — list bookings (filters: `venue`, `start_from`, `end_before`)
- `GET /conflicts` — overlapping pairs
- `GET /explain_conflicts` — human-friendly summaries
- `POST /add_booking` — insert with conflict check (409 on overlap)
- `POST /propose` — suggest next available windows

## CSV Schema (flexible headers)
Required: `venue`, `start`, `end`  
Optional: `id`, `club`, `description`  
Headers like `room`→`venue`, `from`→`start`, `to`→`end` are normalized.

## Sample curl
```powershell
curl.exe -F "file=@sample_data/bookings.sample.csv;type=text/csv" http://localhost:8000/load_csv
curl.exe http://localhost:8000/conflicts
```

## Troubleshooting
If you see `ModuleNotFoundError: ssl`, install the official Python (python.org 3.11/3.12), then recreate the venv, or use Docker.
