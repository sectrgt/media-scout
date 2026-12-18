# 🎬 MediaScout

**AI-powered media recommendation engine for Plex + Overseerr/Radarr/Sonarr**

MediaScout analyzes your Plex watch history, learns your taste, and automatically recommends and requests movies and TV shows through Overseerr — with explainable, deterministic-first scoring and optional LLM enhancement.

## Features

- **Watch History Analysis** — Syncs watch history from Plex for all users
- **Deterministic-First Scoring** — Genre match, cast/director overlap, TMDb rating, recency, and diversity — not just "AI vibes"
- **Explainable Recommendations** — Every recommendation shows a score breakdown and which watched titles influenced it
- **Per-User Taste Profiles** — Inspectable, editable JSON manifests with genre, cast, director, and decade affinities
- **Optional LLM Enhancement** — Supports Ollama, vLLM, llama.cpp, LM Studio, OpenAI, Anthropic Claude, and Google Gemini
- **Dry Run Mode** — Preview candidates and scores before making live requests
- **Duplicate Prevention** — Won't recommend content already in your library, requested, watched, or favorited
- **Outcome Learning** — Tracks what happened with past recommendations and feeds back into scoring
- **Diversity Injection** — Configurable anti-clustering by genre, director, and cast
- **War Room / Decision Log** — Full operational trail of syncs, recommendations, requests, and outcomes
- **Multi-User Household Support** — Tracks all Plex users with aggregate and per-user views
- **Watch Queue** — Save recommendations for later instead of auto-requesting
- **Statistics Dashboard** — Watching trends, genre distribution, approval rates
- **In-App Notifications** — Notification framework extensible to Telegram, Discord, Signal, and webhooks
- **Setup Wizard** — 5-step onboarding with connection testing — no `.env` editing required
- **Dark Mode** — Clean, modern UI with dark mode default
- **REST API** — Full OpenAPI/Swagger docs at `/docs`
- **SQLite + sqlite-vec** — No external database required

## Quick Start

### Prerequisites

- Docker and Docker Compose installed
- A Plex server with watch history
- Overseerr (or Jellyseerr) running and configured with Radarr/Sonarr
- A TMDb API key (free — get one at [themoviedb.org](https://www.themoviedb.org/settings/api))

### Deployment

1. **Download the compose file:**

   ```bash
   wget -O docker-compose.yml https://raw.githubusercontent.com/sectrgt/media-scout/main/docker-compose.yml.example
   ```

2. **Edit the compose file** to match your setup — set URLs for Plex, Overseerr, Radarr, Sonarr, and your TMDb API key. Use environment variables or a `.env` file for secrets.

3. **Create a `.env` file** (or export variables in your shell):

   ```bash
   cp .env.example .env
   # Edit .env with your actual tokens and API keys
   ```

4. **Start the container:**

   ```bash
   docker compose up -d
   ```

5. **Open the setup wizard** at `http://localhost:3000` (or your configured host) and follow the 5-step onboarding to configure your services.

### Building from Source

```bash
# Clone the repository
git clone https://github.com/sectrgt/media-scout.git
cd media-scout

# Build the Docker image
docker build -t media-scout .

# Or use docker-compose (edit the compose file first)
docker compose up -d
```

### Development Setup

**Backend (FastAPI):**

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 3000
```

**Frontend (React + Vite):**

```bash
cd frontend
npm install
npm run dev
```

The frontend dev server proxies API requests to the backend at `localhost:3000`.

## LLM Configuration

MediaScout supports multiple LLM backends for AI-powered recommendations and explanations. The LLM is **optional** — the deterministic scoring engine works without it.

| Provider | Setup | Endpoint Example |
|---|---|---|
| **Ollama** (local) | Just set URL + model | `http://localhost:11434/v1` |
| **vLLM** (local) | Set URL + model | `http://localhost:8000/v1` |
| **llama.cpp** (local) | Set URL + model | `http://localhost:8080/v1` |
| **LM Studio** (local) | Set URL + model | `http://localhost:1234/v1` |
| **OpenAI** | Set API key + model | `https://api.openai.com/v1` |
| **Anthropic Claude** | Set API key + model | Uses Anthropic API directly |
| **Google Gemini** | Set API key + model | Uses Google AI API directly |
| **LiteLLM proxy** | Set URL + key | `http://localhost:4000/v1` |

Configure the LLM during the setup wizard or in Settings → LLM after initial setup.

## How It Works

MediaScout uses a **deterministic-first scoring pipeline**:

1. **Profile Build** — Reads Plex watch history → builds a taste manifest (genres, directors, actors, decades, rating patterns)
2. **Candidate Discovery** — TMDb similar titles, genre-based discovery, trending, and optional LLM-suggested adjacent lanes
3. **Filtering** — Removes already-owned, already-requested, already-watched, favorited, and hard-blocked titles
4. **Scoring** — Deterministic scoring (genre match, cast/director overlap, TMDb rating, recency, diversity bonus) blended with optional LLM score
5. **Ranking** — Diversity rules applied, candidates ranked by total score
6. **Dry Run / Approval** — Preview candidates with score breakdowns before requesting
7. **Request** — Pushes approved requests to Overseerr
8. **Outcome Tracking** — Monitors request status, detects watches, feeds back into the user's profile

## API Documentation

When the server is running, full interactive API docs (Swagger/OpenAPI) are available at:

```
http://localhost:3000/docs
```

Key endpoints:

- `GET /healthz` — Health check
- `GET /api/health` — Full system health with service status
- `POST /api/setup/*` — Setup wizard endpoints
- `GET /api/recommendations` — List recommendations
- `POST /api/recommendations/generate` — Generate new recommendations
- `GET /api/users` — List tracked Plex users
- `GET /api/history` — List watch history
- `GET /api/config/*` — Read/write configuration

## Configuration

All configuration can be done through:

1. **Environment variables** (prefix `MEDIASCOUT_`) — for initial bootstrap
2. **Setup wizard** — web-based 5-step onboarding
3. **Settings page** — edit scoring weights, diversity settings, scheduler config, and LLM settings after setup

No `.env` file editing is required after the initial setup — everything is persisted to the SQLite database.

## Tech Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy, APScheduler
- **Frontend:** React 18, TypeScript, Vite
- **Database:** SQLite + sqlite-vec (vector similarity)
- **Container:** Multi-stage Docker, Docker Compose

## Contributing

Contributions are welcome. Please open an issue first to discuss what you'd like to change.

## License

[MIT](LICENSE)
