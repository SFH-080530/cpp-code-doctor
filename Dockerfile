FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_HOST=0.0.0.0 \
    READ_ONLY_MODE=1

# The app itself has no third-party Python dependencies; g++ is the C++ toolchain
# used inside the container.  ca-certificates is needed for HTTPS to DeepSeek.
RUN apt-get update \
    && apt-get install -y --no-install-recommends g++ ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY app ./app
COPY data ./data
# Preseed the public /review page with the 20 real v2_full experiment outputs
# and the author's 20 evaluations. New public runs are still persisted in the
# container's SQLite during the instance lifetime.
COPY data/seed/experiment_seed.db ./data/cpp_code_doctor.db

RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/tmp /app/data/eval \
    && chown -R appuser:appuser /app

USER appuser
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)" || exit 1

CMD ["python", "app/server.py"]
