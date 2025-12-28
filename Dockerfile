# Use Python 3.11 slim image
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Download spaCy model (if needed)
RUN python -m spacy download en_core_web_sm || true

# Copy application files
COPY review_dashboard.py .
COPY extracted_definitions_candidates_refined.csv* ./

# Expose Streamlit port
EXPOSE 8501

# Health check (using Python instead of curl)
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')" || exit 1

# Run Streamlit
CMD ["streamlit", "run", "review_dashboard.py", "--server.port=8501", "--server.address=0.0.0.0"]

