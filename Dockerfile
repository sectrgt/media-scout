# ── Build Stage: Frontend ──
FROM node:22-slim AS frontend-builder

WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install
COPY frontend/ .
RUN npm run build

# ── Build Stage: Backend ──
FROM python:3.12-slim AS backend-builder

# Install build tools for C extensions (sqlite-vec, etc.)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app/backend
COPY backend/pyproject.toml ./
COPY backend/app ./app
RUN pip install --no-cache-dir .

# Copy frontend build into the backend for static serving
COPY --from=frontend-builder /app/frontend/dist ./app/frontend_dist

# ── Runtime Stage ──
FROM python:3.12-slim AS runtime

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    sqlite3 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy installed packages and application
COPY --from=backend-builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=backend-builder /app/backend/app ./app
COPY --from=backend-builder /app/backend/pyproject.toml ./

# Create data directory
RUN mkdir -p /data

# Environment defaults
ENV MEDIASCOUT_HOST=0.0.0.0 \
    MEDIASCOUT_PORT=3000 \
    MEDIASCOUT_DATABASE_PATH=/data/media_scout.db \
    PUID=1000 \
    PGID=1000

EXPOSE 3000

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:3000/healthz')" || exit 1

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "3000"]
