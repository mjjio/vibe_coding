FROM node:22-alpine AS frontend
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS runtime
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 UV_COMPILE_BYTECODE=1
WORKDIR /app
RUN pip install --no-cache-dir uv
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --extra agent
COPY vulnagent ./vulnagent
COPY run.py ./run.py
COPY scripts ./scripts
COPY examples ./examples
COPY --from=frontend /build/dist ./frontend/dist
RUN mkdir -p /app/data && useradd --system --uid 10001 --home /app appuser && chown -R appuser:appuser /app
USER appuser
EXPOSE 7400
CMD ["uv", "run", "uvicorn", "vulnagent.main:app", "--host", "0.0.0.0", "--port", "7400"]
