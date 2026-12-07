FROM python:3.11-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src
WORKDIR /app
COPY src/dashboard/requirements.txt /app/src/dashboard/requirements.txt
RUN pip install --no-cache-dir -r src/dashboard/requirements.txt && useradd --uid 10001 --create-home ankh
COPY src /app/src
COPY pyproject.toml uv.lock README.md /app/
COPY configs /app/configs
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=2)"
CMD ["uvicorn", "dashboard.app:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--limit-concurrency", "8", "--timeout-keep-alive", "5"]

# Optional image-inference target; trusted checkpoints stay outside the image.
FROM base AS vision
USER root
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir -r /app/src/vision/requirements.txt
USER 10001:10001

FROM base AS research
