FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 \
        libglu1-mesa \
        libglib2.0-0 \
        libgomp1 \
        libsm6 \
        libxext6 \
        libxrender1 \
        libxi6 \
        libfontconfig1 \
        libfreetype6 \
        libexpat1 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir cadquery

WORKDIR /app

COPY test.py /app/test.py

CMD ["python", "test.py"]
