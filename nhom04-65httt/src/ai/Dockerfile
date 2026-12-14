
FROM python:3.11-slim

LABEL maintainer="Nguyen Van Hieu - Nhom 04"
LABEL description="HTKDTM AI Service - Phase 4"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    BLIS_NUM_THREADS=1

WORKDIR /app

# Install dependencies before copying source code.
# This allows Docker to reuse the dependency layer.

COPY requirements.txt .

RUN python -m pip install -r requirements.txt \
    && python -m pip check

# Run the service as a non-root user.

RUN useradd --create-home --user-group --uid 10001 aiuser

COPY --chown=aiuser:aiuser *.py ./
COPY --chown=aiuser:aiuser tests/ ./tests/

USER aiuser

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]
