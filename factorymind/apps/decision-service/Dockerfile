FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /workspace

COPY packages/shared-types/python ./packages/shared-types/python
COPY apps/decision-service ./apps/decision-service

RUN pip install --no-cache-dir -U pip && \
    pip install --no-cache-dir -e packages/shared-types/python && \
    pip install --no-cache-dir -r apps/decision-service/requirements.txt

WORKDIR /workspace/apps/decision-service
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8003"]
