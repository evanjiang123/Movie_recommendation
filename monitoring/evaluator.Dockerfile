
FROM python:3.11-slim
WORKDIR /app

# system deps + docker cli (so we can docker exec into 'movie-rec')
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl gnupg && \
    rm -rf /var/lib/apt/lists/* && \
    mkdir -p /etc/apt/keyrings && \
    curl -fsSL https://download.docker.com/linux/debian/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg && \
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/debian bookworm stable" >
 /etc/apt/sources.list.d/docker.list && \
    apt-get update && apt-get install -y docker-ce-cli && \
    rm -rf /var/lib/apt/lists/*

COPY monitoring/requirements-evaluator.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY scripts/online_evaluation.py /app/scripts/online_evaluation.py

ENV KAFKA_BROKER=fall2025-comp585.cs.mcgill.ca:9092
ENV RECO_CONTAINER=recommender
VOLUME ["/metrics-data"]

# run every 5 minutes; write JSON into /metrics-data (so exporter can read it)
CMD bash -lc 'while true; do \
    cd /metrics-data && \
    KAFKA_BROKER=${KAFKA_BROKER} RECO_CONTAINER=${RECO_CONTAINER} \
    python -u /app/scripts/online_evaluation.py || true; \
    sleep 300; \
  done'