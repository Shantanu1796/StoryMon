# StoryMon API

FastAPI service for StoryMon authentication and family story records.

## Prerequisites

- Python 3.11 or newer
- PostgreSQL running through the repository's Docker Compose file

From the repository root, start PostgreSQL:

```bash
docker compose -f infra/compose.yaml up -d
```

## Create and activate a virtual environment

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell, activate it with:

```powershell
.venv\Scripts\Activate.ps1
```

## Install dependencies

```bash
python -m pip install --upgrade pip
pip install -e .
```

## Configure the backend

```bash
cp .env.example .env
```

The example configuration connects to the local PostgreSQL container and enables the development demo account:

- Email: `shantanu.seth@coditation.com`
- Password: `Bloodhound@12345`

These credentials are for local development only. Set `SEED_DEMO_USER=false` and replace `JWT_SECRET` before deploying.

## Start the server

```bash
uvicorn app.main:app --reload
```

The backend is then available at:

- API: `http://localhost:8000`
- Interactive documentation: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/api/v1/health`

Stop the server with `Ctrl+C`. Deactivate the virtual environment with:

```bash
deactivate
```

