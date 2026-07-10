FROM python:3.12-slim

# Install system dependencies needed by Antigravity IDE / VS Code server
RUN apt-get update && apt-get install -y --no-install-recommends \
    wget \
    ca-certificates \
    procps \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /workspace/agent

# Note: Python dependencies will be installed and run via command or copy.
# To keep behavior close to original, we let docker-compose mount the volumes and install/run.
