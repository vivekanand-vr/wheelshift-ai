FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY ./app /app/app

RUN useradd --system --no-create-home appuser
USER appuser

# Production unless .env or the environment says otherwise
ENV ENV=production

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=5)"

# Set WEB_CONCURRENCY to run more than one worker process
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
