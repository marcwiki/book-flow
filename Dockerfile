# --- Stage 1: Build SvelteKit Frontend ---
FROM node:22-bookworm-slim AS frontend-builder
WORKDIR /build/studio-ui

COPY studio-ui/package.json studio-ui/package-lock.json ./
RUN npm ci

COPY studio-ui/ ./
RUN npm run build

# --- Stage 2: Fetch Official Typst CLI Binary ---
FROM debian:bookworm-slim AS typst-fetcher
ARG TARGETARCH
ARG TYPST_VERSION=0.13.1

RUN apt-get update && apt-get install -y --no-install-recommends curl xz-utils ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN ARCH=$([ "$TARGETARCH" = "arm64" ] && echo "aarch64" || echo "x86_64") \
    && curl -fsSL "https://github.com{TYPST_VERSION}/typst-${ARCH}-unknown-linux-musl.tar.xz" \
       -o /tmp/typst.tar.xz \
    && tar -xJf /tmp/typst.tar.xz -C /tmp \
    && mv /tmp/typst-${ARCH}-unknown-linux-musl/typst /usr/local/bin/typst \
    && chmod +x /usr/local/bin/typst

# --- Stage 3: Python 3.12 + FastAPI + Typst Runtime ---
FROM python:3.12-slim-bookworm AS runtime
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    BOOKFLOW_WORKSPACE_ROOT=/app \
    BOOKFLOW_HOST=0.0.0.0 \
    BOOKFLOW_PORT=8000

# System fonts (Liberation / Noto) so Typst renders clean typography out of the box
RUN apt-get update && apt-get install -y --no-install-recommends \
        fonts-liberation \
        fonts-noto-core \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY --from=typst-fetcher /usr/local/bin/typst /usr/local/bin/typst

# Install Python package and dependencies
COPY pyproject.toml ./
COPY source/ ./source/
RUN pip install --no-cache-dir .

# Copy built SvelteKit SPA so FastAPI serves `/`, `/shop`, `/library`, `/admin`
COPY --from=frontend-builder /build/studio-ui/build ./studio-ui/build

# Copy default catalog & books (will be overlaid by persistent volumes in compose)
COPY books/ ./books/
RUN mkdir -p /app/data /app/workspace/bundles /app/workspace/locks /app/out
COPY workspace/shop_catalog.yaml* ./workspace/

EXPOSE 8000

CMD ["bookflow-server"]
