FROM python:3.12-slim

WORKDIR /app

# Install dependencies first (separate layer for better cache reuse)
COPY pyproject.toml .
RUN pip install --no-cache-dir .

# Copy application source
COPY app.py models.py reddit_client.py state.py ./

EXPOSE 8000

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
