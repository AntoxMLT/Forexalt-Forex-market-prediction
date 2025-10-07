# 1️⃣ Use a lightweight official Python image
FROM python:3.11-slim

# 2️⃣ Install system dependencies
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl git ca-certificates \
 && rm -rf /var/lib/apt/lists/*

# 3️⃣ Set Poetry-related environment variables
ENV POETRY_VERSION=2.2.1 \
    POETRY_VIRTUALENVS_CREATE=false \
    POETRY_NO_INTERACTION=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PATH="/root/.local/bin:${PATH}"

# 4️⃣ Upgrade pip and install Poetry
RUN python -m pip install --upgrade pip \
 && curl -sSL https://install.python-poetry.org | python -

# 5️⃣ Set working directory
WORKDIR /app

# 6️⃣ Copy only dependency manifests first (better caching)
COPY pyproject.toml poetry.lock* ./

# 7️⃣ Install dependencies (no-root since package-mode=false)
RUN poetry install --no-root

# 8️⃣ Copy the rest of the project
COPY . .

# 9️⃣ (Optional) Run as a non-root user
# RUN useradd -m appuser && chown -R appuser:appuser /app
# USER appuser

# 10️⃣ Default command (interactive shell)
CMD ["bash"]
