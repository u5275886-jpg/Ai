# Multi-stage build for ultimate security and micro footprint
FROM python:3.12-slim as builder

WORKDIR /app

# Prevent python from buffering stdout/stderr
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir --user -r requirements.txt

# Final target stage
FROM python:3.12-slim

WORKDIR /app

# Copy dependency packages from the builder stage
COPY --from=builder /root/.local /root/.local
COPY . /app

ENV PATH=/root/.local/bin:$PATH \
    PYTHONUNBUFFERED=1

EXPOSE 8000

# Run with secure configuration
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
