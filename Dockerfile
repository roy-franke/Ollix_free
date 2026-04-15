FROM python:3.11-slim

WORKDIR /app

# Install system dependencies needed for tokenizers, cryptography, grpcio, lxml
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    libssl-dev \
    libffi-dev \
    libxml2-dev \
    libxslt1-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies (filter out pywin32 — Windows only, not available on Linux)
COPY requirements.txt .
RUN grep -iv 'pywin32' requirements.txt > /tmp/requirements-linux.txt \
    && pip install --no-cache-dir -r /tmp/requirements-linux.txt

# Copy application code
COPY . .

# Copy and set up entrypoint (sed strips Windows \r line endings)
COPY entrypoint.sh /entrypoint.sh
RUN sed -i 's/\r//' /entrypoint.sh && chmod +x /entrypoint.sh

EXPOSE 8000

ENTRYPOINT ["/entrypoint.sh"]

