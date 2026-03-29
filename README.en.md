# 🚗 Intelbras LPR Webhook

<p align="center">
  <a href="https://github.com/lucas-h-rosa/intelbras-lpr-webhook">
    <img src="https://img.shields.io/badge/GitHub-intelbras--lpr--webhook-181717?style=for-the-badge&logo=github">
  </a>
  <a href="https://www.linkedin.com/in/lucas-hochmann-rosa">
    <img src="https://img.shields.io/badge/LinkedIn-Lucas_Hochmann_Rosa-0A66C2?style=for-the-badge&logo=linkedin">
  </a>
  <a href="docs/LPR.md">
    <img src="https://img.shields.io/badge/Docs-LPR-0369a1?style=for-the-badge&logo=readthedocs">
  </a>
  <a href="#-tech-stack">
    <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white">
  </a>
  <a href="#-tech-stack">
    <img src="https://img.shields.io/badge/Flask-3.x-000000?style=for-the-badge&logo=flask&logoColor=white">
  </a>
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/License-MIT-2ea44f?style=for-the-badge">
  </a>
</p>

<p align="center"><a href="README.md">🇧🇷 Português</a> · 🇺🇸 English</p>

> I built this project to consolidate my hands-on experience with real-world webhook integrations: it receives LPR (license plate recognition) reads from an Intelbras camera, persists the data in PostgreSQL (with a local SQLite fallback) and exposes a web dashboard + REST API to follow the entries in real time.

---

## ⚡ Quick start

```bash
git clone https://github.com/lucas-h-rosa/intelbras-lpr-webhook.git
cd intelbras-lpr-webhook
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env    # edit the environment variables
python main.py
```

Details for each step below.

---

## 📌 Overview

**intelbras-lpr-webhook** receives `POST` events pushed by an Intelbras LPR camera, validates and deduplicates the reads, stores the metadata and the capture image, and exposes everything through a REST API and a responsive web dashboard (light/dark theme).

---

## ✨ Key Features

- Receives the LPR webhook (`/NotificationInfo/TollgateInfo` and Intelbras compatibility routes).
- Persists to PostgreSQL via SQLAlchemy, with automatic fallback to a local SQLite database when PostgreSQL is unavailable.
- Automatically migrates locally-stored records to PostgreSQL as soon as it becomes reachable again.
- Deduplicates repeated reads of the same plate within a 30-second window.
- Stores capture images on disk, with automatic cleanup of the oldest ones.
- REST API to query the entry history (`/api/records`) with plate and date-range filters.
- Web dashboard with filters, a live table, image preview and an unread-entries indicator.
- IP-based access control for the dashboard.

---

## 🧭 Table of Contents

- [Architecture](#-architecture)
- [Module Map](#-module-map)
- [Tech Stack](#-tech-stack)
- [How the Webhook Works](#-how-the-webhook-works)
- [Project Ground Rules](#-project-ground-rules)
- [Requirements](#-requirements)
- [Installation](#-installation)
- [Environment Configuration](#-environment-configuration)
- [Usage](#-usage)
- [Main Endpoints](#-main-endpoints)
- [Quick Local Tests](#-quick-local-tests)
- [Security](#-security)
- [When It Stops Working](#-when-it-stops-working)
- [Disclaimer](#-disclaimer)
- [Author](#-author)
- [License](#-license)

---

## 🏗️ Architecture

```text
intelbras-lpr-webhook/
├── main.py                         # Entrypoint: loads .env, initializes the database and starts the server
├── requirements.txt
├── .env.example
├── docs/
│   └── LPR.md                      # Technical reference for the camera payloads
├── scripts/
│   └── send_test_plate.py          # Webhook simulator for local testing
└── src/
    └── lpr_webhook/
        ├── app.py                  # Application factory (Flask + CORS + blueprints)
        ├── config.py               # Reads and validates environment variables
        ├── logging_setup.py        # Central logging configuration
        ├── database.py             # PostgreSQL/SQLite engine, fallback and migration
        ├── models.py                # ORM model (PlateReading)
        ├── repository.py            # Read queries over the history
        ├── network.py                # Local IP, client IP and allowlist
        ├── sync.py                    # SQLite -> PostgreSQL sync thread
        ├── services/
        │   ├── plate_capture.py       # Validates, deduplicates and persists a read
        │   └── image_cleanup.py       # Cleans up old capture images
        ├── routes/
        │   ├── camera.py               # Endpoints called by the camera (webhook)
        │   ├── api.py                   # Read REST API (/api/records)
        │   └── web.py                    # Dashboard and favicon
        ├── templates/
        │   └── index.html                # Web dashboard
        └── static/
            ├── camera.png                 # Dashboard favicon
            └── captures/                   # Saved capture images (runtime)
```

### Organization

- **main.py**: service bootstrap — loads the environment, initializes the database, starts the sync thread and the Waitress server.
- **src/lpr_webhook/app.py**: application factory, builds the Flask app with CORS and registers the blueprints.
- **src/lpr_webhook/routes/**: HTTP layer, split by responsibility (camera, API, web).
- **src/lpr_webhook/services/**: business logic (read capture, image cleanup).
- **src/lpr_webhook/database.py** + **models.py** + **repository.py**: persistence layer.

---

## 🧰 Tech Stack

**Runtime:** Python 3.10+

**Web:** Flask, Flask-CORS, Waitress (production WSGI server)

**Persistence:** SQLAlchemy + psycopg2-binary (PostgreSQL), SQLite as a local fallback

**Configuration:** python-dotenv

**Frontend:** HTML + Bootstrap 5, no framework — served by Flask itself via Jinja

---

## 📡 How the Webhook Works

The Intelbras camera uses the **Push** function: as soon as it detects a read, it sends a `POST` with the JSON payload to the endpoint configured on the device — the application stays passive, only receiving and answering `HTTP 200`.

1. `POST /NotificationInfo/TollgateInfo` — main event, carrying the plate, vehicle and (optionally) a base64 snapshot.
2. `POST /NotificationInfo/KeepAlive` and `POST /NotificationInfo/DeviceInfo` — compatibility endpoints the camera also calls.

See [`docs/LPR.md`](docs/LPR.md) for the full payload reference, including HTTP Digest authentication and the alternative Subscribe mode.

---

## 📐 Project Ground Rules

- Identifiers, functions and file structure stay in English.
- Code comments stay in Portuguese, reserved for non-obvious decisions — the "why", not the "what".
- All interaction with the camera is isolated in `src/lpr_webhook/routes/camera.py` and `src/lpr_webhook/services/plate_capture.py`.
- No credentials are committed: `.env` stays out of the repository, only `.env.example` is versioned.

---

## ⚙️ Requirements

- Python >= 3.10
- A reachable PostgreSQL instance (recommended in production)

> Without PostgreSQL configured, the system automatically starts on local SQLite and migrates the records as soon as PostgreSQL becomes reachable.

---

## 🔧 Installation

```bash
git clone https://github.com/lucas-h-rosa/intelbras-lpr-webhook.git
cd intelbras-lpr-webhook
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

---

## 🔐 Environment Configuration

Create `.env` based on `.env.example`:

```env
DATABASE_URL=
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=intelbras_lpr_webhook
POSTGRES_USER=postgres
POSTGRES_PASSWORD=your_password_here

WEBHOOK_PORT=8000
WEBHOOK_HOST=127.0.0.1

FRONTEND_ALLOWED_IPS=127.0.0.1,::1
DB_SYNC_INTERVAL_SECONDS=30
```

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | - | Full PostgreSQL URL; takes priority over the `POSTGRES_*` variables when set |
| `POSTGRES_HOST` / `POSTGRES_PORT` / `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | - | PostgreSQL credentials |
| `WEBHOOK_PORT` | - | HTTP port the server listens on. **Required** |
| `WEBHOOK_HOST` | `127.0.0.1` | Informational host used in the logs |
| `FRONTEND_ALLOWED_IPS` | empty | IPs/networks allowed to reach the dashboard, comma-separated. Empty allows everyone |
| `DB_SYNC_INTERVAL_SECONDS` | `30` | Interval between attempts to promote the active database to PostgreSQL |

Important: never publish a `.env` file with real credentials — it's already covered by `.gitignore`.

---

## ▶️ Usage

```bash
python main.py
```

- Dashboard: `http://localhost:WEBHOOK_PORT/`
- API: `http://localhost:WEBHOOK_PORT/api/records`
- Webhook: `http://localhost:WEBHOOK_PORT/NotificationInfo/TollgateInfo`

---

## 📡 Main Endpoints

| Method | Route | Description |
| ------ | ----- | ----------- |
| GET | `/` | Web monitoring dashboard |
| POST | `/NotificationInfo/TollgateInfo` | Main endpoint for camera events |
| POST | `/NotificationInfo/KeepAlive` | Camera keep-alive |
| POST | `/NotificationInfo/DeviceInfo` | Device information |
| GET | `/api/records` | Lists reads, filterable by `plate`, `start_date` and `end_date` |

Required response for the camera webhook:

```json
{"Response":{"Status":0,"Message":"Success"}}
```

---

## 🧪 Quick Local Tests

To simulate camera reads and validate the dashboard without depending on the hardware:

```bash
python scripts/send_test_plate.py
```

---

## 🔒 Security

- `FRONTEND_ALLOWED_IPS` restricts dashboard access by IP/network; leave it empty only for local testing.
- No credential is hardcoded — everything comes from `.env`, which is never committed.
- The SQLite fallback guarantees no read is lost even while PostgreSQL is down.

---

## 🧯 When It Stops Working

| Symptom | Likely cause |
| --- | --- |
| `WEBHOOK_PORT não definido no .env` | Set the port in `.env` before starting |
| Dashboard returns `Acesso negado` | Your IP isn't listed in `FRONTEND_ALLOWED_IPS` |
| Reads don't show up on the dashboard | Check that the camera is configured to push to `/NotificationInfo/TollgateInfo` on the right port |
| The active database stays on SQLite | Check `POSTGRES_*`/`DATABASE_URL` in `.env` and whether PostgreSQL is reachable; the automatic promotion retries every `DB_SYNC_INTERVAL_SECONDS` |

Error logs are written to `logs/erros.log`.

---

## ⚠️ Disclaimer

Personal project built to consolidate hands-on experience with webhook integrations and data persistence in a real environment. Adjust the endpoints and payload to match your exact Intelbras camera model — check the manufacturer's technical manual alongside [`docs/LPR.md`](docs/LPR.md).

---

## 👨‍💻 Author

**Lucas Hochmann Rosa** — Full Stack Developer

- GitHub: <https://github.com/lucas-h-rosa>
- LinkedIn: <https://www.linkedin.com/in/lucas-hochmann-rosa>

---

## 📄 License

Licensed under MIT. Feel free to use, modify, and distribute, while keeping the copyright notice and crediting **Lucas Hochmann Rosa**.

---
