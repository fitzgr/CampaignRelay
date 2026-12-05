FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=8080 \
    CAMPAIGNRELAY_RUNTIME=pilot CAMPAIGNRELAY_GA4_MODE=fixture \
    CAMPAIGNRELAY_WEB_ARTIFACT=/app/web CAMPAIGNRELAY_BACKEND_BUILD=/app/web/backend.json
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir . && useradd --uid 10001 --no-create-home campaignrelay
COPY dist ./web
RUN test -s web/build.json && test -s web/backend.json && test -s web/history.html
USER 10001
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn campaignrelay.app:app --host 0.0.0.0 --port \"$PORT\" --no-proxy-headers --no-access-log --limit-concurrency 12 --timeout-keep-alive 5"]
