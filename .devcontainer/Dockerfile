ARG PYTHON_VERSION=3.13
FROM python:${PYTHON_VERSION}-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV UV_LINK_MODE=copy

ENV UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential git \
  && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml uv.lock ./
COPY src ./src

RUN python -m pip install --upgrade pip \
 && pip install --no-cache-dir uv \
 && uv sync --frozen --no-dev --no-install-project

ENV PATH="/opt/venv/bin:${PATH}"

COPY . .

ENV PATH="/app/.venv/bin:${PATH}"

EXPOSE 8501

CMD ["uv", "run", "streamlit", "run", "src/forexalt/main.py", "--server.port=8501"]
