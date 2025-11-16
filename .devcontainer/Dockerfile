ARG PYTHON_VERSION=3.13
FROM python:${PYTHON_VERSION}-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv

WORKDIR /app

# Copy dependency files first (uv.lock optionnel)
COPY pyproject.toml uv.lock* ./

RUN python -m pip install --upgrade pip
RUN pip install --no-cache-dir uv

# Installe les dépendances du projet (avec dev deps pour le devcontainer)
RUN uv sync --frozen --no-install-project


# Copie du code source
COPY . .

# On met la venv dans le PATH pour le confort en shell
ENV PATH="/app/.venv/bin:${PATH}"

EXPOSE 8501

CMD ["bash", "-c", "uv run streamlit run src/forexalt/main.py --server.port=8501 --server.address=0.0.0.0"]
