FROM node:24-alpine AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 FAMA_MODE=production
COPY backend/requirements*.txt backend/
RUN pip install --no-cache-dir -r backend/requirements-live.txt && useradd -r -u 10001 fama && mkdir -p /srv/runtime/fama && chown -R fama /srv/runtime
COPY backend/app backend/app
COPY --from=web /web/dist frontend/dist
USER fama
EXPOSE 8000
CMD ["python","-m","uvicorn","backend.app.fama.api:app","--host","0.0.0.0","--port","8000","--workers","1","--no-access-log"]
