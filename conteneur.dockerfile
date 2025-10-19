# 1️⃣ Base légère
FROM python:3.11-slim

# 2️⃣ Dépendances système (Poetry + Tk/Tcl + libs X pour tkinter/customtkinter)
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      curl git ca-certificates \
      python3-tk tk tcl \
      libx11-6 libxext6 libxrender1 libxft2 libxinerama1 libxcursor1 libxrandr2 libxi6 libgl1 \
 && rm -rf /var/lib/apt/lists/*

# 3️⃣ Envs Poetry
ENV POETRY_VERSION=2.2.1 \
    POETRY_VIRTUALENVS_CREATE=false \
    POETRY_NO_INTERACTION=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PATH="/root/.local/bin:${PATH}"

# 4️⃣ Installer Poetry
RUN python -m pip install --upgrade pip \
 && curl -sSL https://install.python-poetry.org | python -

# 5️⃣ Répertoire de travail
WORKDIR /app

ENV PYTHONPATH="/app/src"

# 6️⃣ Copier uniquement les manifests d'abord (cache friendly)
COPY pyproject.toml poetry.lock* ./

# 7️⃣ Synchroniser le lock si besoin puis installer les deps
#    --no-update préserve les versions; si le lock est trop obsolète on fait un lock complet.
RUN poetry lock --no-update || poetry lock \
 && poetry install --no-root --no-ansi

# 8️⃣ Copier le reste du projet
COPY . .

# 9️⃣ Commande par défaut (shell interactif)
CMD ["bash"]
