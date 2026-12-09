# A Dockerfile is a recipe for building an "image": a snapshot containing
# Linux + Python + our code + its libraries. Anyone (Render, a teammate,
# GitHub Actions) can run that image and get exactly the same app.

# 1. Start from an official small Linux image that already has Python 3.12.
FROM python:3.12-slim

# 2. All following commands run inside /app in the image.
WORKDIR /app

# 3. Copy ONLY requirements first and install them. Docker caches each step,
#    so if requirements.txt hasn't changed, this slow step is skipped on
#    rebuilds even when our code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 4. Now copy our application code.
COPY app/ ./app/

# 5. Store the SQLite file in /data inside the container.
ENV DB_PATH=/data/favorites.db
RUN mkdir -p /data

# 6. Document which port the app listens on.
EXPOSE 8000

# 7. The command that runs when the container starts.
#    Render tells the app which port to use via the PORT environment variable;
#    ${PORT:-8000} means "use $PORT if set, otherwise 8000".
#    --host 0.0.0.0 = accept connections from outside the container.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
