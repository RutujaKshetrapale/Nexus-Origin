FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl gnupg2 unixodbc unixodbc-dev gcc g++ \
    && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
    && echo "deb [arch=amd64,arm64 signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" > /etc/apt/sources.list.d/mssql-release.list \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 libgssapi-krb5-2 \
    && apt-get purge -y gcc g++ gnupg2 curl \
    && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/libs/nexus-contracts /app/backend/libs/nexus-contracts
COPY backend/libs/nexus-common /app/backend/libs/nexus-common
COPY backend/services/ai-orchestration-service/pyproject.toml /app/backend/services/ai-orchestration-service/pyproject.toml
COPY backend/services/ai-orchestration-service/src /app/backend/services/ai-orchestration-service/src
COPY database/ai-orchestration-service/alembic.ini /app/database/ai-orchestration-service/alembic.ini
COPY database/ai-orchestration-service/alembic /app/database/ai-orchestration-service/alembic

RUN pip install --upgrade pip \
    && pip install /app/backend/libs/nexus-contracts /app/backend/libs/nexus-common /app/backend/services/ai-orchestration-service

RUN useradd --create-home --shell /bin/bash appuser
USER appuser

EXPOSE 8008
CMD ["uvicorn", "ai_orchestration_service.main:app", "--host", "0.0.0.0", "--port", "8008"]
