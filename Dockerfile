FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY apps/web/package*.json ./
RUN npm ci --ignore-scripts
COPY apps/web/ ./
RUN npm run build

FROM python:3.12-slim AS runtime
COPY --from=ghcr.io/astral-sh/uv:0.9.13 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY apps/api/src ./apps/api/src
RUN uv sync --frozen --no-dev --extra voice
COPY --from=web /web/dist ./apps/web/dist
COPY docs/STATUS.md ./docs/STATUS.md
COPY ops/hostinger ./ops/hostinger
RUN useradd --uid 10001 --create-home ayllin && mkdir /data && chown ayllin:ayllin /data
USER 10001:10001
ENV AYLLIN_DATA_DIR=/data PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
CMD [".venv/bin/python", "-m", "uvicorn", "ayllin.api:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers"]
