FROM ghcr.io/typst/typst:latest AS typst-bin
FROM python:3.12-slim

WORKDIR /app

# Typst CLI aus dem offiziellen Container übernehmen
COPY --from=typst-bin /bin/typst /usr/local/bin/typst

# Book-Flow inkl. Server-Abhängigkeiten (FastAPI, Uvicorn) installieren
COPY pyproject.toml README.md ./
COPY source ./source
RUN pip install --no-cache-dir ".[server]"

# Standard-Verzeichnisse für Bücher, Ausgaben und Shop-Bundles
RUN mkdir -p /app/books /app/out /app/workspace/bundles

EXPOSE 8000

CMD ["bookflow-server"]
