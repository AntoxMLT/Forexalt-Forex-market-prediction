ARG PYTHON_VERSION=3.13
FROM python:${PYTHON_VERSION}-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV UV_LINK_MODE=copy

# 👉 venv interne au conteneur, pas dans /app
ENV UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /app

# (optionnel mais utile) deps système
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential git \
  && rm -rf /var/lib/apt/lists/*

# Copie deps + code src (pour que uv puisse le voir si besoin)
COPY pyproject.toml uv.lock ./
COPY src ./src

# Installe uv + dépendances (sans installer le projet)
RUN python -m pip install --upgrade pip \
 && pip install --no-cache-dir uv \
 && uv sync --frozen --no-dev --no-install-project

# Venv dans /opt/venv
ENV PATH="/opt/venv/bin:${PATH}"

# Copie le reste (config, .streamlit, data, tests, etc.)
COPY . .

EXPOSE 8501

CMD ["uv", "run", "streamlit", "run", "src/forexalt/main.py", "--server.port=8501"]
