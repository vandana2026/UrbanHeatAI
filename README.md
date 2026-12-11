# 🌡️ UrbanHeatAI — AI-Based Urban Micro-Climate Forecasting and Dynamic Heat-Zone Prediction System

UrbanHeatAI is an AI-powered urban micro-climate intelligence project designed to analyze weather and environmental conditions, assess heat-related risks, and visualize heat zones through an interactive dashboard.

The project aims to help users understand urban heat conditions using weather data, environmental indicators, geospatial information, and forecasting techniques.

## 🎯 Project Objectives

- Analyze temperature and other environmental parameters.
- Identify and classify urban heat zones.
- Provide weather and heat-risk insights for selected locations.
- Visualize heat-related information through an interactive map and dashboard.
- Explore forecasting and historical weather patterns.
- Support better awareness of urban heat and environmental conditions.

## ✨ Key Features

- **Weather Analysis:** Analyze temperature, humidity, wind, and other available weather parameters.
- **Heat-Zone Analysis:** Classify heat conditions into different risk levels.
- **Interactive Heat Map:** Visualize location-based heat information.
- **Air Quality Insights:** Explore air quality and environmental risk indicators.
- **Forecasting:** Support weather and heat-related forecast analysis, subject to available data and model integration.
- **Historical Analysis:** Examine historical weather datasets and trends.
- **Cool-Zone Insights:** Explore comparatively cooler areas.
- **Location Services:** Support location search and geospatial analysis.
- **Dashboard:** Present environmental information through a React-based interface.

*Feature availability depends on the configuration, data sources, and successful execution of the corresponding backend services.*

## 🧠 Heat-Zone Classification

The initial temperature-based classification uses the following thresholds:

| Temperature | Heat Zone |
|---|---|
| Below 32°C | Low |
| 32°C to below 35°C | Moderate |
| 35°C to below 38°C | High |
| 38°C and above | Extreme |

These thresholds are project-defined temperature categories. They should not be interpreted as official medical or government heat-warning thresholds.

## 🛠️ Technology Stack

### Frontend
- React
- Vite
- JavaScript
- CSS
- React Leaflet
- Recharts

### Backend
- Python
- FastAPI
- REST APIs

### Data and Geospatial Processing
- Pandas
- Geospatial datasets
- OpenStreetMap data
- GeoNames geographic data
- Open-Meteo weather and air-quality services

### Machine Learning
The project includes temperature-model training scripts and forecasting-related components. The model training and prediction pipeline should be verified before claiming production-ready prediction accuracy.

## 📁 Project Structure

```text
UrbanHeatAI/
├── backend/
│   ├── main.py
│   ├── settings.py
│   ├── requirements.txt
│   ├── .env.example
│   └── ... environmental and geospatial services
├── data/
│   ├── raw/
│   └── processed/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── App.jsx
│   │   ├── api.js
│   │   └── main.jsx
│   ├── package.json
│   └── vite.config.js
├── scripts/
│   └── ... data processing and training scripts
├── tests/
│   └── ... automated tests
├── requirements-training.txt
└── README.md
```

## ⚙️ Prerequisites

Install the following software before running the project:

- Python compatible with the backend dependencies
- Node.js and npm
- Git

Check your installations:

```powershell
python --version
node --version
npm --version
git --version
```

## 🚀 Installation and Setup

### 1. Clone the Repository

```powershell
git clone https://github.com/vandana2026/UrbanHeatAI.git
cd UrbanHeatAI
```

### 2. Set Up the Backend

Create a Python virtual environment:

```powershell
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install the backend dependencies:

```powershell
pip install -r backend/requirements.txt
```

### 3. Configure Environment Variables

Copy the sample configuration:

```powershell
Copy-Item backend/.env.example backend/.env
```

Review the settings and update them if required by the application.

Never commit private credentials, passwords, tokens, or your actual `.env` file to GitHub.

### 4. Start the Backend

The following command assumes `backend/main.py` exposes a FastAPI application named `app`:

```powershell
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

If the application uses a different module path or import structure, follow the actual configuration in `backend/main.py`.

When the backend starts successfully, check:

- API root: `http://127.0.0.1:8000/`
- Interactive API documentation: `http://127.0.0.1:8000/docs`
- Health endpoint: `http://127.0.0.1:8000/health` (if configured)

### 5. Start the Frontend

Open a second PowerShell terminal from the project root:

```powershell
cd frontend
npm install
npm run dev
```

Open the local URL printed by Vite in the terminal, usually:

`http://localhost:5173`

Make sure the backend is running and the frontend API configuration points to the correct backend address.

## 🧪 Testing

The repository includes automated tests under the `tests/` directory.

From the project root, install any additional test dependencies required by the project and run:

```powershell
python -m pytest tests/ -v
```

The test results should be reviewed before treating the application as fully verified.

## 📊 Data Sources

The project contains weather datasets and geographic data used for analysis and location-related functionality.

Potential external data services include:

- [Open-Meteo](https://open-meteo.com/)
- [OpenStreetMap](https://www.openstreetmap.org/)
- [GeoNames](https://www.geonames.org/)

Availability and coverage depend on the relevant service, network access, local datasets, and application configuration.

## 🔮 Future Improvements

- Validate forecasting models using MAE, RMSE, and R².
- Improve city-level heat-zone prediction.
- Expand historical weather coverage.
- Optimize geospatial processing and data storage.
- Add automated model evaluation and retraining.
- Improve deployment, monitoring, and API reliability.
- Deploy the application to a Linux server.

## 🎓 Academic Project

**Project Title:** AI-Based Urban Micro-Climate Forecasting and Dynamic Heat-Zone Prediction System

**Domain:** Artificial Intelligence, Machine Learning, Data Science, and Environmental Analytics

**Developer:** Vandana Prajapati

**GitHub:** [vandana2026/UrbanHeatAI](https://github.com/vandana2026/UrbanHeatAI)

## ⚠️ Disclaimer

UrbanHeatAI is an academic and experimental project. Its outputs depend on the available data, implemented algorithms, and external services. Predictions and heat-zone classifications should not be treated as official weather warnings or medical advice.

## 📄 License

No license has been specified yet. Unless a license is added to the repository, reuse and redistribution are subject to the applicable copyright rules.
