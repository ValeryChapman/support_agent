FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH="/src" \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /src/app

RUN pip install --no-cache-dir uv

COPY src/app/pyproject.toml src/app/uv.lock ./
RUN uv sync --frozen --no-dev

# Copy application source code.
COPY src/app /src/app
