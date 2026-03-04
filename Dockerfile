FROM python:3.12-slim

WORKDIR /app

# Prevent Python from buffering stdout (better logs in Docker)
ENV PYTHONUNBUFFERED=1

# Copy dependency list first (better layer caching)
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the project
COPY . .

# Default command (overridden by compose services)
CMD ["python"]
