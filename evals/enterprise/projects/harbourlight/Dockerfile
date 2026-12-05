# CI must pass the approved immutable Python base-image digest. No floating default.
ARG PYTHON_BASE_IMAGE
FROM ${PYTHON_BASE_IMAGE}

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /opt/worker
COPY app/requirements.txt ./requirements.txt
RUN python -m pip --isolated install --no-cache-dir --index-url https://pypi.org/simple \
        --only-binary=:all: --require-hashes --requirement requirements.txt \
    && python -m pip check \
    && rm -f requirements.txt
COPY app/worker.py ./worker.py
COPY app/publisher.py ./publisher.py
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin worker
USER 10001:10001
ENTRYPOINT ["python", "worker.py"]
