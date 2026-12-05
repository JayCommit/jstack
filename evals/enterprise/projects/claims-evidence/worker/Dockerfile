ARG PYTHON_BASE_IMAGE
FROM ${PYTHON_BASE_IMAGE}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY requirements.lock ./requirements.lock
RUN python -m pip install --no-cache-dir --index-url=https://pypi.org/simple \
    --only-binary=:all: --require-hashes --requirement requirements.lock
COPY cea_worker ./cea_worker
USER 10001:10001
ENTRYPOINT ["python", "-m", "cea_worker.entrypoint"]
