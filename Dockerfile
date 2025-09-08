# Use Python 3.12 slim image as base
FROM python:3.12-slim

# Set working directory
WORKDIR /app

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV FLASK_APP=run.py
ENV FLASK_ENV=production
ENV FLASK_CONFIG=production
ENV BASE_URL=https://ilinkexam.redhill-8f94919a.westus2.azurecontainerapps.io

# Install system dependencies including SQLite3 for WAL support and essential fonts
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    curl \
    sqlite3 \
    fontconfig \
    fonts-liberation \
    fonts-dejavu-core \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* \
    && rm -rf /tmp/* \
    && rm -rf /var/tmp/* \
    && fc-cache -fv

# Copy requirements first to leverage Docker cache
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy the entire application
COPY . .

# Make scripts executable
RUN chmod +x scripts/*.sh

# Initialize database and sync to Azure on build
RUN python manage_db.py deploy-setup

# Create necessary directories and set permissions for concurrency
RUN mkdir -p /app/flask_session /tmp/exam_portal && \
    chmod 755 /app/flask_session /tmp/exam_portal

# Create a non-root user for security
RUN adduser --disabled-password --gecos '' appuser && \
    chown -R appuser:appuser /app && \
    chown -R appuser:appuser /tmp/exam_portal
USER appuser

# Expose port 5000
EXPOSE 5000

# Health check
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:5000/ || exit 1

# Use startup script that includes Azure sync and optimized Gunicorn
CMD ["scripts/start-with-sync.sh"]
