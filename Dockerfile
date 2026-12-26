FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci --no-fund --no-audit
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
ENV BIND_HOST=0.0.0.0 DATA_DIR=/data PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN pip install --no-cache-dir uv==0.13.6
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
RUN useradd --create-home worker && mkdir /data && chown worker /data
COPY app.py ./
COPY backend/ ./backend/
COPY frontend/legacy/ ./frontend/legacy/
COPY --from=web /web/dist/ ./frontend/dist/
USER worker
EXPOSE 8312
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8312/health',timeout=3)"
CMD ["/app/.venv/bin/python", "app.py"]
