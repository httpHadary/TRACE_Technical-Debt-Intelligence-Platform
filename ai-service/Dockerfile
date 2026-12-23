# syntax=docker/dockerfile:1.7
FROM python:3.12-slim

# SATD extracts source comments from the selected revision in the shared clone.
RUN apt-get update && apt-get install -y --no-install-recommends git && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /srv/ai-service
COPY requirements.txt ./requirements.txt
# Install CPU-only PyTorch to avoid downloading CUDA/NVIDIA dependencies.
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install \
        --timeout=1000 \
        --retries=10 \
        --index-url https://download.pytorch.org/whl/cpu \
        torch
RUN sed '/^[[:space:]]*torch[[:space:]]*$/d' requirements.txt > /tmp/runtime-requirements.txt \
    && python -m pip install \
        --no-cache-dir \
        --force-reinstall \
        --timeout=1000 \
        --retries=10 \
        -r /tmp/runtime-requirements.txt
COPY . .

RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /var/lib/trace/file-risk /var/lib/trace/td-forecasts \
    && chown -R appuser:appuser /var/lib/trace
USER 10001:10001
ENV HOME=/home/appuser \
    TMPDIR=/tmp \
    HF_HOME=/tmp/huggingface \
    TORCH_HOME=/tmp/torch
RUN python -c "import importlib.metadata as metadata; import app.api, fastapi, pydantic, requests, urllib3, uvicorn; from uuid_utils.compat import uuid7; from uvicorn.main import main; assert metadata.version('uvicorn') and metadata.version('urllib3') and metadata.version('uuid-utils') and callable(main) and callable(uuid7); assert fastapi.FastAPI and pydantic.BaseModel and requests.get and urllib3.PoolManager"

EXPOSE 8000
CMD ["uvicorn", "app.api:app", "--host", "0.0.0.0", "--port", "8000"]
