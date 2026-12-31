FROM node:22-bookworm-slim AS web
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000
WORKDIR /srv/backend
COPY backend/requirements.txt ./
RUN sed -E '/^(pytest|playwright)==/d' requirements.txt > /tmp/runtime.txt \
    && pip install --no-cache-dir -r /tmp/runtime.txt \
    && useradd --uid 10001 --create-home parkshare \
    && mkdir data && chown parkshare:parkshare data
COPY backend/app ./app
COPY backend/scripts ./scripts
COPY backend/migrations ./migrations
COPY backend/alembic.ini ./
COPY --from=web /build/dist /srv/frontend/dist
USER parkshare
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --retries=5 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/api/health',timeout=3).read()"
CMD ["sh","-ec","exec python -m uvicorn app.main:app --host 0.0.0.0 --port \"$PORT\" --no-access-log"]
