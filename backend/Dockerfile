FROM python:3.12-slim

# HF_HUB_DISABLE_XET: the hf-xet download client can hang forever on the first
# embedding-model download; plain HTTPS downloads are reliable.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    FASTEMBED_CACHE_PATH=/models \
    HF_HUB_DISABLE_XET=1

WORKDIR /app

# system deps for building some wheels + healthcheck curl
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . .

# model cache dir (so re-downloads survive if mounted as a volume)
RUN mkdir -p /models /app/uploads

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
