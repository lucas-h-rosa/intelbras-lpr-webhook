# 🚗 Intelbras LPR Webhook

<p align="center">
  <a href="https://github.com/lucas-h-rosa/intelbras-lpr-webhook">
    <img src="https://img.shields.io/badge/GitHub-intelbras--lpr--webhook-181717?style=for-the-badge&logo=github">
  </a>
  <a href="https://www.linkedin.com/in/lucas-hochmann-rosa">
    <img src="https://img.shields.io/badge/LinkedIn-Lucas_Hochmann_Rosa-0A66C2?style=for-the-badge&logo=linkedin">
  </a>
  <a href="docs/intelbras-lpr-push-webhook.md">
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

> I developed this project to consolidate my experience with webhook integrations: I receive LPR readings from an Intelbras camera, persist the data in PostgreSQL, and expose a web dashboard and REST API to monitor entries in real time.

---

## ⚡ Quick start

```bash
git clone https://github.com/lucas-h-rosa/intelbras-lpr-webhook.git
cd intelbras-lpr-webhook
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env    # edit the environment variables (PostgreSQL is required)
python main.py
```

Details for each step below.

---

## 📌 Overview

**intelbras-lpr-webhook** receives `POST` events pushed by an Intelbras LPR camera, validates and deduplicates the reads, stores the metadata and the capture image in PostgreSQL, and exposes everything through a REST API and a responsive web dashboard (light/dark theme).

---

## ✨ Key Features

- Receives the LPR webhook - accepts both route prefixes named in the camera's official documentation (`/NotificationInfo/...` and `/Notification/...`), avoiding `404`s regardless of firmware.
- Persists to PostgreSQL via SQLAlchemy.
- Deduplicates repeated reads of the same plate within a 30-second window.
- Stores capture images on disk, with automatic cleanup of the oldest ones.
- REST API to query the entry history (`/api/records`) with plate and date-range filters.
- Web dashboard with filters, a live table, image preview and an unread-entries indicator.
- IP-based access control for the dashboard.
- Organized terminal output via [Rich](https://github.com/Textualize/rich): banner, configuration summary and ready-to-use URLs at boot; structured JSON Lines logging to disk.

---

## 🧭 Table of Contents

- [Architecture](#-architecture)
- [Module Map](#-module-map)
- [Tech Stack](#-tech-stack)
- [How the Webhook Works](#-how-the-webhook-works)
- [Logging and Terminal](#-logging-and-terminal)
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
│   └── intelbras-lpr-push-webhook.md  # Technical reference for the camera payloads
├── scripts/
│   └── send_test_plate.py          # Webhook simulator for local testing
└── src/
    └── lpr_webhook/
        ├── app.py                  # Application factory (Flask + CORS + blueprints)
        ├── config.py               # Reads and validates environment variables
        ├── logging_setup.py        # Colored console (Rich) + JSON Lines file log
        ├── terminal.py              # Banner, configuration summary and URLs (Rich)
        ├── database.py              # PostgreSQL engine (no local fallback)
        ├── models.py                 # ORM model (PlateReading)
        ├── repository.py             # Read queries over the history
        ├── network.py                 # Local IP, client IP and allowlist
        ├── services/
        │   ├── plate_capture.py        # Validates, deduplicates and persists a read
        │   └── image_cleanup.py        # Cleans up old capture images
        ├── routes/
        │   ├── camera.py                # Endpoints called by the camera (webhook)
        │   ├── api.py                    # Read REST API (/api/records)
        │   └── web.py                     # Dashboard and favicon
        ├── templates/
        │   └── index.html                 # Web dashboard
        └── static/
            ├── camera.png                  # Dashboard favicon
            └── captures/                    # Saved capture images (runtime)
```

### Organization

- **main.py**: service bootstrap - loads the environment, connects to PostgreSQL and starts the Waitress server.
- **src/lpr_webhook/app.py**: application factory, builds the Flask app with CORS and registers the blueprints.
- **src/lpr_webhook/routes/**: HTTP layer, split by responsibility (camera, API, web).
- **src/lpr_webhook/services/**: business logic (read capture, image cleanup).
- **src/lpr_webhook/database.py** + **models.py** + **repository.py**: persistence layer.
- **src/lpr_webhook/logging_setup.py** + **terminal.py**: observability - structured logs and terminal output.

---

## 🧰 Tech Stack

**Runtime:** Python 3.10+

**Web:** Flask, Flask-CORS, Waitress (production WSGI server)

**Persistence:** SQLAlchemy + psycopg2-binary (PostgreSQL)

**Observability:** [Rich](https://github.com/Textualize/rich) (colored console and readable tracebacks) + structured JSON Lines logging

**Configuration:** python-dotenv

**Frontend:** plain HTML + CSS ([Inter](https://fonts.google.com/specimen/Inter) font via Google Fonts), no JS framework - served by Flask itself via Jinja

---

## 📡 How the Webhook Works

The Intelbras camera uses the **Push** function: as soon as it detects a read, it sends a `POST` with the JSON payload to the endpoint configured on the device - the application stays passive, only receiving and answering `HTTP 200`.

The official documentation is inconsistent about the route prefix: the code examples use `/NotificationInfo/...`, while the glossary tables list `/Notification/...` (without the "Info" suffix). This project registers **both prefixes** for all three endpoints, so it doesn't matter which form the camera's firmware actually uses:

1. `POST /NotificationInfo/TollgateInfo` (and `/Notification/TollgateInfo`) - main event, carrying the plate, vehicle and (optionally) a base64 snapshot.
2. `POST /NotificationInfo/KeepAlive` (and `/Notification/KeepAlive`) - the device's periodic heartbeat.
3. `POST /NotificationInfo/DeviceInfo` (and `/Notification/DeviceInfo`) - device metadata.

Responses follow the camera's official contract (a flat object with `Result`/`DeviceID`/`PlateNumber` for `TollgateInfo`, an empty body for `KeepAlive`). See [`docs/intelbras-lpr-push-webhook.md`](docs/intelbras-lpr-push-webhook.md) for the full payload reference, including HTTP Digest authentication and the alternative Subscribe mode.

---

## 🖥️ Logging and Terminal

- **Console:** [`RichHandler`](https://rich.readthedocs.io/en/stable/logging.html) colors output by level (`INFO`/`WARNING`/`ERROR`) and renders readable tracebacks; server boot prints a banner, a summary of the loaded configuration and a table with the ready-to-use URLs.
- **File:** every event is written as a JSON line to `logs/app.jsonl` (auto-rotated at 5 MB, up to 5 files), easy to `grep`, parse, or ship to an observability tool.
- The level (`INFO`/`WARNING`/`ERROR`) and the logger name (e.g. `LPR_WEBHOOK.database`) follow the `logging` module's own English convention; the message text itself - what's actually happening, e.g. "Conectando ao PostgreSQL..." - is in Portuguese, matching the dashboard UI. This is a deliberate choice for a project run and read by a Portuguese-speaking operator.

---

## 📐 Project Ground Rules

- Identifiers, functions and file structure stay in English.
- Log messages stay in Portuguese (level and logger name follow the `logging` module's English convention); the camera's ack response (`Result`/`DeviceID`/`PlateNumber`) follows the official contract, in English, since it's an external protocol.
- Code comments stay in Portuguese, reserved for non-obvious decisions - the "why", not the "what".
- All interaction with the camera is isolated in `src/lpr_webhook/routes/camera.py` and `src/lpr_webhook/services/plate_capture.py`.
- No credentials are committed: `.env` stays out of the repository, only `.env.example` is versioned.

---

## ⚙️ Requirements

- Python >= 3.10
- A reachable PostgreSQL instance - **required**, there is no local fallback

> Without PostgreSQL configured or reachable, the server does not start: `main.py` fails fast with a clear message instead of continuing in a degraded state.

---

## 🔧 Installation

### Windows (PowerShell or CMD)

```powershell
git clone https://github.com/lucas-h-rosa/intelbras-lpr-webhook.git
cd intelbras-lpr-webhook
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

### Linux / macOS

```bash
git clone https://github.com/lucas-h-rosa/intelbras-lpr-webhook.git
cd intelbras-lpr-webhook
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

> On Linux, `psycopg2-binary` usually needs PostgreSQL's development libraries to build native dependencies (`libpq`). If the install fails, install them first: Debian/Ubuntu `sudo apt install libpq-dev python3-dev`; Fedora `sudo dnf install libpq-devel python3-devel`; Arch `sudo pacman -S postgresql-libs`.

After installing (on either OS), edit the newly created `.env` with your PostgreSQL credentials before moving on to [Environment Configuration](#-environment-configuration).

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
```

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | - | Full PostgreSQL URL; takes priority over the `POSTGRES_*` variables when set |
| `POSTGRES_HOST` / `POSTGRES_PORT` / `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | - | PostgreSQL credentials. **Required** (either through these or through `DATABASE_URL`) |
| `WEBHOOK_PORT` | - | HTTP port the server listens on. **Required** |
| `WEBHOOK_HOST` | `127.0.0.1` | Informational host used in the logs |
| `FRONTEND_ALLOWED_IPS` | empty | IPs/networks allowed to reach the dashboard, comma-separated. Empty allows everyone |

Important: never publish a `.env` file with real credentials - it's already covered by `.gitignore`.

---

## ▶️ Usage

```bash
python main.py
```

- Dashboard: `http://localhost:WEBHOOK_PORT/`
- API: `http://localhost:WEBHOOK_PORT/api/records`
- Webhook: `http://localhost:WEBHOOK_PORT/NotificationInfo/TollgateInfo` (and the camera's other routes)

---

## 📡 Main Endpoints

| Method | Route | Description |
| ------ | ----- | ----------- |
| GET | `/` | Web monitoring dashboard |
| POST | `/NotificationInfo/TollgateInfo`, `/Notification/TollgateInfo` | Main endpoint for camera events |
| POST | `/NotificationInfo/KeepAlive`, `/Notification/KeepAlive` | Camera keep-alive |
| POST | `/NotificationInfo/DeviceInfo`, `/Notification/DeviceInfo` | Device information |
| GET | `/api/records` | Lists reads, filterable by `plate`, `start_date` and `end_date` |

Response to `TollgateInfo` (camera's official contract):

```json
{"Result": true, "DeviceID": "1c11c9c4-8dbc-4391-0dd7-56764ba18dbc", "PlateNumber": "ABC1234"}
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
- No credential is hardcoded - everything comes from `.env`, which is never committed.
- The server fails fast (won't start) if PostgreSQL isn't configured/reachable, instead of running in an inconsistent state.

---

## 🧯 When It Stops Working

| Symptom | Likely cause |
| --- | --- |
| `WEBHOOK_PORT não definido no .env` | Set the port in `.env` before starting (log messages are in Portuguese, see [Logging and Terminal](#-logging-and-terminal)) |
| Server fails to start with a PostgreSQL error | Check `POSTGRES_*`/`DATABASE_URL` in `.env` and whether PostgreSQL is reachable |
| Dashboard returns `Acesso negado` | Your IP isn't listed in `FRONTEND_ALLOWED_IPS` |
| Reads don't show up on the dashboard | Check that the camera is configured to push to `/NotificationInfo/TollgateInfo` (or `/Notification/TollgateInfo`) on the right port |

Full logs are written to `logs/app.jsonl` (JSON Lines, one event per line).

---

## ⚠️ Disclaimer

Personal project built to consolidate hands-on experience with webhook integrations and data persistence in a real environment. Adjust the endpoints and payload to match your exact Intelbras camera model - check the manufacturer's technical manual alongside [`docs/intelbras-lpr-push-webhook.md`](docs/intelbras-lpr-push-webhook.md).

Intelbras is a trademark of its owners and is not related to this project. The guide in `docs/` was written from documentation received from the company's integration support.

---

## 👨‍💻 Author

**Lucas Hochmann Rosa**

- Repository: <https://github.com/lucas-h-rosa/intelbras-lpr-webhook>
- GitHub: <https://github.com/lucas-h-rosa>
- LinkedIn: <https://www.linkedin.com/in/lucas-hochmann-rosa>
- Email: contato.lucashrosa@gmail.com

---

## 📄 License

Licensed under MIT. Feel free to use, modify, and distribute, while keeping the copyright notice and crediting **Lucas Hochmann Rosa**.

---
