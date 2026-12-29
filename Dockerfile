FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir pillow

WORKDIR /app
COPY app.py xiaozhi_gw.py assets_packer.py grok_eyes.py ./
COPY data/ ./data/

EXPOSE 8080
CMD ["python3", "app.py"]
