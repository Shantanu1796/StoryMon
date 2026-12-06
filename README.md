# StoryMon

## What is StoryMon?

StoryMon is a family storytelling experience that turns everyday photos and memories into personalized adventures. Families choose a few meaningful photos, answer a short guided interview, and select a story world. StoryMon's creative companion, **Story Sprout**, is designed to turn those details into a keepsake story that helps families preserve, revisit, and share childhood moments.

The long-term vision is to grow StoryMon from a story creator into a private family memory library, where stories can become illustrated books, cinematic mini-films, and lasting records of the moments that matter.

This repository contains a React frontend, a FastAPI service, and local PostgreSQL infrastructure. Account authentication and story metadata are persisted through the API. Story text, illustration, photo storage, and film generation remain future integrations.

## Local development credentials

These credentials are intentionally limited to local development. Change them before deploying any environment.

| Service | Value |
| --- | --- |
| PostgreSQL database | `storymon` |
| PostgreSQL user | `storymon` |
| PostgreSQL password | `storymon_dev_password` |
| PostgreSQL port | `5432` |
| Demo user email | `shantanu.seth@coditation.com` |
| Demo user password | `Bloodhound@12345` |

The demo account is created when the FastAPI service starts and `SEED_DEMO_USER=true`. Set it to `false` outside local development.

## Run locally

### 1. Start PostgreSQL

```bash
docker compose -f infra/compose.yaml up -d
```

Docker Desktop will show a `storymon` stack containing the `storymon-postgres` container.

### 2. Start the API in your terminal

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.example .env
uvicorn app.main:app --reload
```

The API runs at `http://localhost:8000`, and its interactive documentation is available at `http://localhost:8000/docs`.

### 3. Start the frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Open `http://localhost:5173`, then sign up or use the demo account above.

## API endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Check API and database health |
| `POST` | `/api/v1/auth/signup` | Create a family account |
| `POST` | `/api/v1/auth/login` | Log in and receive a JWT |
| `GET` | `/api/v1/auth/me` | Get the authenticated profile |
| `GET` | `/api/v1/stories` | List the current user's stories |
| `POST` | `/api/v1/stories` | Save a new story blueprint |
| `GET` | `/api/v1/stories/{story_id}` | Get one owned story |
| `PATCH` | `/api/v1/stories/{story_id}` | Update one owned story |
| `DELETE` | `/api/v1/stories/{story_id}` | Delete one owned story |

## Repository structure

```text
StoryMon/
├── frontend/  # React and Vite web application
├── backend/   # FastAPI application and PostgreSQL models
├── infra/     # Docker Compose development infrastructure
└── resources/ # Shared project resources and assets
```

