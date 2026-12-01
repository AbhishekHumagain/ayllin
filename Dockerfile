FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.9.13 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY lumi ./lumi
RUN useradd --uid 10001 --create-home lumi && mkdir /data && chown lumi:lumi /data
USER 10001:10001
ENV LUMI_DATA_DIR=/data PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
CMD [".venv/bin/python", "-m", "uvicorn", "lumi.api:app", "--host", "0.0.0.0", "--port", "8000"]
