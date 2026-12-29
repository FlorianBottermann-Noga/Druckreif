# Druckreif - Linux-Referenzbild: Python, Pango fuer WeasyPrint, die Anwendung.
# Dient der CI als Massstab fuer den Satz; die Programme fuer Windows und Linux muessen Seite fuer Seite gleich setzen.
ARG BASIS=python:3.12-slim-bookworm
FROM ${BASIS}

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    DRUCKREIF_DATEN=/daten DRUCKREIF_EINGANG=/daten/eingang \
    DRUCKREIF_ADRESSE=0.0.0.0 DRUCKREIF_PORT=8091

RUN apt-get update \
 && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core curl \
 && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 10001 druckreif
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY druckreif ./druckreif
COPY vorlagen ./vorlagen
COPY statisch ./statisch

ARG DRUCKREIF_STAND=lokal
ENV DRUCKREIF_STAND=${DRUCKREIF_STAND}
LABEL org.opencontainers.image.title="Druckreif" \
      org.opencontainers.image.description="Buchsatz fuer eigene Texte" \
      org.opencontainers.image.revision="${DRUCKREIF_STAND}"

RUN mkdir -p /daten/eingang && chown -R druckreif /daten
USER druckreif
VOLUME ["/daten"]
EXPOSE 8091
HEALTHCHECK --interval=30s --timeout=5s CMD curl -fsS http://127.0.0.1:8091/gesund || exit 1
CMD ["python", "-m", "druckreif.app"]
