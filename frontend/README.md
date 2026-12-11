# UrbanHeatAI frontend

React + Vite dashboard for the UrbanHeatAI FastAPI backend.

## Run locally

1. Install backend requirements from the project root:

   ```powershell
   cd backend
   $env:PYTHONPATH = '.;..'
   python -m pip install -r requirements.txt
   cd ..
   ```

   From the project root, refresh the snapshot only if it is missing or you
   want to update the OSM data:

   ```powershell
   python scripts\update_osm_city_places.py
   ```

   Build the local search index from the saved snapshot:

   ```powershell
   python scripts\build_osm_city_places.py
   ```

   If `data\raw\osm\india_15cities.json` already exists, skip the update
   command. Snapshot refresh requires an internet connection.

   Start the backend:

   ```powershell
   cd backend
   $env:PYTHONPATH = '.;..'
   python -m uvicorn main:app --reload --host 127.0.0.1 --port 8001
   ```

2. In another terminal, start the frontend:

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

3. Open the Vite URL shown in the terminal (normally `http://localhost:5173`).
   The development server proxies `/api` and `/health` to `http://127.0.0.1:8001`.

The backend Swagger UI is available at `http://127.0.0.1:8001/docs`. For a
deployed backend, set `VITE_API_BASE_URL` to its base URL before building the
frontend. Leave it unset for local development.

## Connected features

- Live weather and Indian location search
- Hourly forecast and air quality
- Backend heat-risk calculation and recommendations
- Live city heat map, cool-zone, microclimate, and comparison analysis
- Historical analysis of locally saved or user-provided observations
- Backend health check in Settings

Historical observations are saved in this browser's local storage. The heat-risk
and heat-map categories are preliminary project estimates, not official health
warnings.
