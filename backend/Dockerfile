FROM python:3.11-slim

WORKDIR /app

# System dependencies needed by OpenCV / PaddleOCR
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    libgl1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# ── Core dependencies (cached layer) ─────────────────────────────────────────
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── OCR dependencies (separate layer — large but optional) ───────────────────
# Comment this out if you don't need OCR in Docker (extraction will be skipped).
COPY requirements-ocr.txt .
RUN pip install --no-cache-dir -r requirements-ocr.txt || \
    echo "WARNING: OCR packages failed to install — document extraction will be unavailable."

# ── Application code ──────────────────────────────────────────────────────────
COPY . .

RUN mkdir -p /app/uploads

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
