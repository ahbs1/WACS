# Use an appropriate base image
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

# Install the project into `/app`
WORKDIR /app

# Set environment variables
ENV PYTHONUNBUFFERED 1

# Install system dependencies
# golang is required by neonize (whatsmeow Go bindings)
RUN apt-get update && apt-get install -y \
    build-essential \
    g++ \
    golang \
    libmagic1 \
    && rm -rf /var/lib/apt/lists/*

# Copy the dependency management files first
COPY uv.lock pyproject.toml README.md /app/

# Install the application dependencies
RUN uv sync --no-cache

# Copy application code
COPY src/ /app/

# Set the virtual environment
ENV VIRTUAL_ENV=/app/.venv \
    PATH="/app/.venv/bin:$PATH"

# Install the package
RUN uv pip install -e .

# Define volumes for session persistence and bot configs
VOLUME ["/app/data"]

# Expose the port
EXPOSE 8080

# Run WACS
CMD ["/app/.venv/bin/fastapi", "run", "ai_companion/interfaces/whatsapp/webhook_endpoint.py", "--port", "8080", "--host", "0.0.0.0"]
