FROM node:22-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends chromium ca-certificates \
    && rm -rf /var/lib/apt/lists/*
RUN npm install --global --ignore-scripts lighthouse@13.0.0
COPY check-network.mjs /audit/check-network.mjs
ENV CHROME_PATH=/usr/bin/chromium HOME=/tmp
USER node
