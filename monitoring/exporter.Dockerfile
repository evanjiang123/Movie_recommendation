FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir prometheus-client && \
    (pip install --no-cache-dir -r requirements.txt || true)
COPY scripts/metrics_exporter.py /app/scripts/metrics_exporter.py
EXPOSE 9108
CMD ["python", "/app/scripts/metrics_exporter.py"]
