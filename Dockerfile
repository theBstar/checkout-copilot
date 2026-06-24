FROM python:3.12-slim

# Non-root user — the agent's whole world is this container (the Codex "sandbox" made literal)
RUN useradd --create-home --uid 1000 agent

WORKDIR /app

# Install deps first for layer caching
COPY pyproject.toml ./
COPY checkout/__init__.py ./checkout/__init__.py
RUN pip install --no-cache-dir -e ".[dev]"

# Copy the rest of the source
COPY . .
RUN chown -R agent:agent /app

USER agent

ENTRYPOINT ["python", "cli.py"]
