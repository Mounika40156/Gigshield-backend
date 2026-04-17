# GigShield Backend — FastAPI + MongoDB + ML Models

AI-powered parametric insurance backend for gig delivery workers.
Built with FastAPI, MongoDB, and scikit-learn.

The frontend (React / Vite) is deployed separately on Vercel.
This repository contains **only the backend API and its infrastructure**.

---

## Architecture

```
gig-shield-server/
├── app/
│   ├── main.py              # FastAPI entry point (lifespan: indexes + seed)
│   ├── api/                  # Route handlers
│   │   ├── auth.py           # Registration, login, OTP
│   │   ├── risk.py           # ML risk assessment + premium calculation
│   │   ├── policy.py         # Policy activation + renewal
│   │   ├── claims.py         # Claims processing + fraud detection
│   │   └── weather.py        # Weather, platform status, flood advisory
│   ├── models/
│   │   └── schemas.py        # Pydantic request / response schemas
│   ├── services/
│   │   ├── store.py          # MongoDB data-access layer (pymongo)
│   │   └── business.py       # Business logic (calls store + ML models)
│   ├── ml/
│   │   └── models.py         # 3 scikit-learn models trained at startup
│   └── data/
│       └── mock_data.py      # Static seed data (cities, weather, workers)
├── docker-compose.yml        # Backend + MongoDB
├── Dockerfile
├── requirements.txt
└── README.md                 # This file
```

---

## Database — MongoDB

All application state is persisted in MongoDB.
Data survives server restarts.

### Collections

| Collection | Purpose | Key |
|------------|---------|-----|
| `users` | Registered gig workers | `phone` (unique), `id` (unique) |
| `workers` | Seed demo workers for the fraud panel | `id` (unique) |
| `policies` | Active weekly insurance policies | `user_id` (unique) |
| `claims` | Parametric claim history | `date` (descending index) |
| `otp` | One-time password store | `phone` (unique) |
| `fraud_stats` | Aggregate fraud counters (single doc) | `_id = "global"` |

### Seeding

On first startup the backend automatically:
1. Creates all indexes (`ensure_indexes`)
2. Inserts 3 demo workers into `workers` if the collection is empty
3. Initialises the `fraud_stats` counters document

No manual migrations are needed.

### Connection

The backend reads two environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `MONGO_URI` | `mongodb://mongodb:27017` | Full MongoDB connection string |
| `MONGO_DB` | `gigshield` | Database name |

---

## ML Models

Three scikit-learn models are trained on synthetic data at server startup
(~2 seconds, no external datasets required):

| Model | Algorithm | Purpose | Input Features |
|-------|-----------|---------|----------------|
| **Risk Assessment** | `GradientBoostingClassifier` | Classify workers into LOW / MEDIUM / HIGH risk | City risk multiplier, platform factor, earnings, disruption history, flood risk |
| **Premium Pricing** | `LinearRegression` | Calculate fair weekly premium | Base price, risk multiplier, platform factor, disruption avg, earnings |
| **Fraud Detection** | `RandomForestClassifier` | Binary APPROVE / REJECT on claims | Trust score, GPS match, login active, claim frequency, zone density |

---

## API Endpoints

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/otp/send` | Send OTP to phone (demo: always 1234) |
| POST | `/auth/otp/verify` | Verify OTP code |
| POST | `/auth/register` | Register new worker + ML risk profile |
| POST | `/auth/login` | Login with phone + OTP |

### Risk & Premium
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/risk/assess` | Run ML risk assessment (GBT model) |
| POST | `/risk/premium` | Calculate AI-adjusted premium (LR model) |
| GET | `/risk/disruptions/{city}` | Historical disruption data for charts |

### Policy
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/policy/activate` | Activate a new weekly policy |
| GET | `/policy/{user_id}` | Get active policy |
| POST | `/policy/{user_id}/renew` | Renew for another week |

### Claims & Fraud
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/claims/process` | Full claim pipeline (fraud check + payout) |
| GET | `/claims/history` | All claims history |
| POST | `/claims/fraud-check` | Run 5-layer fraud check (preview only) |
| GET | `/claims/fraud-stats` | Aggregate fraud statistics |
| GET | `/claims/bcr` | Burning Cost Ratio calculation |
| GET | `/claims/workers` | All demo workers for fraud panel |
| GET | `/claims/workers/{id}` | Single worker profile |

### Weather & Monitoring (mock downstream)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/weather/current/{city}` | Mock OpenWeatherMap + CPCB AQI |
| GET | `/weather/platform/{platform}` | Mock Swiggy / Zomato status API |
| GET | `/weather/flood/{city}` | Mock NDMA flood advisory |
| GET | `/weather/all?city=X&platform=Y` | Combined monitoring data |

### System
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check (ML + DB status) |
| GET | `/docs` | Swagger UI |
| GET | `/redoc` | ReDoc documentation |

---

## How to Run

### Option 1 — Docker Compose (recommended)

From the **`gig-shield-server/`** directory (where `docker-compose.yml` lives):

```bash
cd gig-shield-server
docker-compose up --build
```

This starts two containers:

| Container | Port | Description |
|-----------|------|-------------|
| `gigshield-mongodb` | 27017 | MongoDB 7 with persistent volume |
| `gigshield-backend` | 8000 | FastAPI + ML models |

The backend waits for MongoDB to be healthy before starting.

Open `http://localhost:8000/docs` for the interactive Swagger UI.

To stop:

```bash
docker-compose down
```

To wipe the database and start fresh:

```bash
docker-compose down -v
```

### Option 2 — Local Development

**Prerequisites:** Python 3.11, MongoDB running locally on port 27017.

```bash
cd gig-shield-server

# Create a virtual environment
python3.11 -m venv venv
source venv/bin/activate        # macOS / Linux
# venv\Scripts\activate         # Windows

# Install dependencies
pip install -r requirements.txt

# Point to your local MongoDB
export MONGO_URI=mongodb://localhost:27017
export MONGO_DB=gigshield

# Start the server
uvicorn app.main:app --reload --port 8000
```

The API is now at `http://localhost:8000`.

### Option 3 — Backend Only with Docker (no local Python)

```bash
# Start just MongoDB
docker run -d --name gigshield-mongo -p 27017:27017 mongo:7

# Build and run the backend
cd gig-shield-server
docker build -t gigshield-api .
docker run --rm -p 8000:8000 \
  -e MONGO_URI=mongodb://host.docker.internal:27017 \
  -e MONGO_DB=gigshield \
  gigshield-api
```

---

## How It Works — Request Flow

```
Vercel (React frontend)
    │
    ├── POST /auth/register     → FastAPI → ML Risk Model → MongoDB (users)
    ├── POST /risk/premium      → FastAPI → ML Premium Model → response
    ├── POST /claims/process    → FastAPI → ML Fraud Model → 5-layer check
    │                                                       → MongoDB (claims)
    ├── GET  /weather/all       → FastAPI → Mock downstream APIs → response
    └── GET  /claims/fraud-stats→ FastAPI → MongoDB (fraud_stats) → response
```

### Claim Processing Pipeline

1. Frontend sends `POST /claims/process` with trigger type and worker ID
2. Backend loads the worker document from MongoDB
3. Runs the **5-layer fraud detection pipeline**:
   - Layer 1: GPS Signal Validation (rule-based)
   - Layer 2: Platform Login Check (rule-based)
   - Layer 3: Device Fingerprint Check (rule-based)
   - Layer 4: Behavioral Baseline Match (ML Random Forest)
   - Layer 5: Trust Score Evaluation (combined rule + ML)
4. If all layers pass: payout = `daily_earnings x severity x 1.5`
5. If any layer fails: claim blocked with reason
6. Claim document inserted into MongoDB `claims` collection
7. Fraud counters atomically incremented in `fraud_stats`

### Mock Downstream APIs

| Mocked API | Returns | Real Equivalent |
|-----------|---------|-----------------|
| OpenWeatherMap | Temperature, rainfall for 8 Indian cities | `api.openweathermap.org` |
| CPCB AQI | Air quality index per city | `api.data.gov.in` |
| NDMA Flood | Flood advisory level | `ndma.gov.in` |
| Swiggy / Zomato Status | Platform uptime + outage | Internal platform APIs |

---

## Environment Variables

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `MONGO_URI` | `mongodb://mongodb:27017` | No | MongoDB connection string |
| `MONGO_DB` | `gigshield` | No | Database name |
| `PYTHONUNBUFFERED` | `1` | No | Set by Docker for clean logs |

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| API framework | FastAPI 0.115 |
| Database | MongoDB 7 (via pymongo 4.8) |
| ML models | scikit-learn 1.5 (GBT, Random Forest, Linear Regression) |
| Data processing | NumPy 1.26, Pandas 2.2 |
| Containerisation | Docker, Docker Compose |
| Frontend hosting | Vercel (separate deployment) |
