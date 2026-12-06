FROM python:3.12-slim AS base

WORKDIR /app

# Install Node.js for building the React frontend
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates gnupg \
    && mkdir -p /etc/apt/keyrings \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Build frontend
COPY frontend/package.json frontend/package-lock.json* ./frontend/
RUN cd frontend && npm ci --prefer-offline || npm install
COPY frontend/ ./frontend/
RUN cd frontend && npm run build

# Copy backend and project assets
COPY backend/ ./backend/
COPY docs/ ./docs/
COPY run.py .
COPY README.md LICENSE .env.example ./

# Ensure data/results directories exist
RUN mkdir -p data/generated_charts data/datasets data/questions results

# Pre-generate an initial 10-chart / 50-question reproducible benchmark dataset (zero fake evaluations)
RUN python -c "from backend.pipeline import generate_benchmark_batch; generate_benchmark_batch(num_charts=10, complexity='medium', seed=42, questions_per_chart=5, persist=True)"

EXPOSE 8000

CMD ["python", "run.py"]
