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

# Install Python dependencies
# requirements.txt is UTF-16 encoded (Windows), convert to UTF-8 first, then filter pywin32
COPY requirements.txt .
RUN python3 -c "open('/tmp/req-utf8.txt','w',encoding='utf-8').write(open('requirements.txt','r',encoding='utf-16').read())" \
    && grep -iv 'pywin32' /tmp/req-utf8.txt > /tmp/requirements-linux.txt \
    && pip install --no-cache-dir -r /tmp/requirements-linux.txt

# Copy application code
COPY . .

# Copy and set up entrypoint (sed strips Windows \r line endings)
COPY entrypoint.sh /entrypoint.sh
RUN sed -i 's/\r//' /entrypoint.sh && chmod +x /entrypoint.sh

EXPOSE 8000

ENTRYPOINT ["/entrypoint.sh"]

