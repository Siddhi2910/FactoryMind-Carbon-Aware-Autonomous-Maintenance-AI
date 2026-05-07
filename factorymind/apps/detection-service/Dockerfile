FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /workspace

COPY packages/shared-types/python ./packages/shared-types/python
COPY apps/detection-service ./apps/detection-service

RUN pip install --no-cache-dir -U pip && \
    pip install --no-cache-dir -e packages/shared-types/python && \
    pip install --no-cache-dir -r apps/detection-service/requirements.txt

WORKDIR /workspace/apps/detection-service
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8002"]
