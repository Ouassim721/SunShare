# SunShare en un conteneur (facultatif : « make demo » suffit sur la machine de soutenance).
#   docker compose -f docker/docker-compose.yml --profile app up --build     puis http://localhost:8000

# 1. L'interface est compilée avec Node...
FROM node:24-slim AS interface
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-fund --no-audit
COPY frontend/ ./
RUN npm run build

# 2. ... puis servie par l'API Python, sans les bibliothèques d'apprentissage (les modèles sont déjà entraînés).
FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUTF8=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src
COPY pyproject.toml README.md ./
COPY src/ src/
RUN pip install --no-cache-dir -e .
COPY configs/ configs/
COPY data/processed/ data/processed/
COPY models/ models/
COPY experiments/results/ experiments/results/
COPY --from=interface /app/frontend/dist frontend/dist
RUN useradd --create-home sunshare
USER sunshare
EXPOSE 8000
CMD ["python", "-m", "sunshare.api.server", "--host", "0.0.0.0", "--port", "8000"]
