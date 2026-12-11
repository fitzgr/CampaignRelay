FROM python:3.13-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 AS base
RUN apt-get update && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

FROM base AS builder
WORKDIR /build
COPY pyproject.toml requirements-pilot.txt ./
COPY src ./src
RUN python -m venv --without-pip /opt/venv \
    && python -m pip --python /opt/venv install --no-cache-dir --require-hashes -r requirements-pilot.txt \
    && python -m pip --python /opt/venv install --no-cache-dir --no-deps . \
    && python -m pip --python /opt/venv check

FROM base AS runtime
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=8080 \
    PATH="/opt/venv/bin:$PATH" \
    CAMPAIGNRELAY_RUNTIME=pilot CAMPAIGNRELAY_GA4_MODE=fixture \
    CAMPAIGNRELAY_WEB_ARTIFACT=/app/web CAMPAIGNRELAY_BACKEND_BUILD=/app/web/backend.json
WORKDIR /app
RUN python -m pip uninstall -y setuptools wheel pip \
    && rm -rf /usr/local/lib/python3.13/ensurepip \
    && useradd --uid 10001 --no-create-home campaignrelay
COPY --from=builder /opt/venv /opt/venv
COPY dist/index.html dist/onboarding.js dist/campaign.js dist/ads.js dist/advertising-ui.js dist/marketing.js dist/marketing-ui.js dist/organic.js dist/discoverability.js dist/market.js dist/market-ui.js dist/growth-advisor.js dist/history.html dist/growth.html dist/build.json dist/backend.json dist/history.json ./web/
RUN test -s web/build.json && test -s web/backend.json && test -s web/history.html && test -s web/growth.html
USER 10001
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn campaignrelay.app:app --host 0.0.0.0 --port \"$PORT\" --no-proxy-headers --no-access-log --limit-concurrency 12 --timeout-keep-alive 5"]
