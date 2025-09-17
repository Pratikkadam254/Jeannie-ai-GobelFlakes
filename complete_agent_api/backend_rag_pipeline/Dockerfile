# Use Python 3.11 slim image for smaller size
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Environment variables with defaults from our new config structure
ENV RUN_MODE=continuous
ENV CHECK_INTERVAL=300
ENV LOG_LEVEL=INFO
ENV PYTHONUNBUFFERED=1

# Entrypoint to run the main application
CMD ["python", "main.py"]