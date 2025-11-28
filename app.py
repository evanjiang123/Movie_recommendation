from flask import Flask, request, jsonify
import requests
import pickle
import pandas as pd
import logging
from logging.handlers import TimedRotatingFileHandler
import json
from datetime import datetime
import time
import os

# ---- Prometheus ----
from prometheus_client import (
    Counter,
    Histogram,
    Gauge,
    Info,
    generate_latest,
    CONTENT_TYPE_LATEST,
)

app = Flask(__name__)

# Configure logging with 7-day rotation
# Create logs directory if it doesn't exist
import os
os.makedirs('/app/logs', exist_ok=True)

handler = TimedRotatingFileHandler(
    '/app/logs/recommendations.log',
    when='midnight',       # Rotate at midnight
    interval=1,            # Every 1 day
    backupCount=7          # Keep 7 days of logs
)
handler.setFormatter(logging.Formatter('%(message)s'))

logging.basicConfig(
    level=logging.INFO,
    handlers=[
        handler,
        logging.StreamHandler()
    ]
)

# -----------------------------------------------------------------------------
# Load model & data (kept from your version)
# -----------------------------------------------------------------------------
with open("models/svd_model.pkl", "rb") as f:
    model = pickle.load(f)

ratings = pd.read_csv("data/explicit_ratings_from_kafka.csv")
movies = pd.read_csv("data/movies.csv")
movies = movies[movies["message"] != "movie not found"]

PROV_PATH = f"models/{os.getenv('MODEL_VERSION')}_provenance.json"
try:
    with open(PROV_PATH, "r") as f:
        PROVENANCE = json.load(f)
except Exception:
    PROVENANCE = {}

# -----------------------------------------------------------------------------
# Prometheus metrics
# -----------------------------------------------------------------------------
REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total HTTP requests by method, endpoint, and status",
    ["method", "endpoint", "http_status"],
)
REQUEST_LATENCY = Histogram(
    "http_request_latency_seconds",
    "Request latency (seconds) by endpoint",
    ["endpoint"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5),
)
RECS_SERVED = Counter(
    "recommendations_served_total",
    "Number of recommendations served",
    ["model_version"],
)
RECS_SIZE = Histogram(
    "recommendation_list_size",
    "Length of the recommendation list",
    buckets=(1, 3, 5, 10, 20, 50),
)
POS_RATE = Gauge(
    "pos_rate",
    "Positive rating rate (fraction 0..1)"
)
MODEL_INFO = Info("model_build_info", "Model metadata")
MODEL_INFO.info({
    "model_name": os.getenv("MODEL_NAME", "svd"),
    "model_version": os.getenv("MODEL_VERSION", "v1"),
})

def _observe_latency(endpoint_name: str, start_time: float):
    elapsed = time.time() - start_time
    REQUEST_LATENCY.labels(endpoint=endpoint_name).observe(elapsed)

def _inc_request(method: str, endpoint: str, status_code: int):
    REQUEST_COUNT.labels(method=method, endpoint=endpoint, http_status=str(status_code)).inc()

# -----------------------------------------------------------------------------
# Endpoints
# -----------------------------------------------------------------------------
@app.route("/recommend/<int:user_id>", methods=["GET"])
def recommend(user_id: int):
    """
    Returns comma-separated top movie_ids for the user.
    Logs the request as before, and now also emits Prometheus metrics.
    """
    endpoint_name = "/recommend"
    start_time = time.time()

    try:
        user_response = requests.get(
            f"http://fall2025-comp585.cs.mcgill.ca:8080/user/{user_id}",
            timeout=5
        )

        if user_response.status_code == 200:
            user_data = user_response.json()

            if "user_id" in user_data:
                rated_strings = ratings[ratings["user_id"] == user_id]["movie_id"].tolist()
                movie_strings = movies["movie_id"].dropna().unique()

                predictions = []
                for movie_string in movie_strings:
                    if movie_string not in rated_strings:
                        pred = model.predict(user_id, movie_string)
                        predictions.append((movie_string, pred.est))

                predictions.sort(key=lambda x: x[1], reverse=True)

                top_movie_strings = [m for m, _ in predictions[:20]]
                tmdb_ids = movies[movies["movie_id"].isin(top_movie_strings)]["tmdb_id"].drop_duplicates().tolist()
                tmdb_ids = [int(x) for x in tmdb_ids]

                # business logging (unchanged)
                latency_ms = (time.time() - start_time) * 1000
                logging.info(json.dumps({
                    "timestamp": datetime.utcnow().isoformat(),
                    "user_id": user_id,
                    "movie_ids": top_movie_strings,
                    "tmdb_ids": tmdb_ids,
                    "latency_ms": latency_ms,
                    "status": "success",
                    "model_version": os.getenv("MODEL_VERSION"),
                    "deployment_color": os.getenv("DEPLOYMENT_COLOR"),
                    "pipeline_git_sha": PROVENANCE.get("pipeline_git_sha"),
                    "training_data": PROVENANCE.get("training_data"),
                    "framework_versions": PROVENANCE.get("framework_versions")
                }))

                # prometheus metrics
                RECS_SERVED.labels(model_version=os.getenv("MODEL_VERSION", "v1")).inc()
                RECS_SIZE.observe(len(top_movie_strings))
                _observe_latency(endpoint_name, start_time)
                _inc_request("GET", endpoint_name, 200)

                return ",".join(top_movie_strings), 200

            elif "message" in user_data:
                latency_ms = (time.time() - start_time) * 1000
                logging.warning(json.dumps({
                    "timestamp": datetime.utcnow().isoformat(),
                    "user_id": user_id,
                    "status": "user_not_found",
                    "latency_ms": latency_ms,
                    "message": user_data["message"],
                }))
                _observe_latency(endpoint_name, start_time)
                _inc_request("GET", endpoint_name, 404)
                return user_data["message"], 404

        # API call failed
        latency_ms = (time.time() - start_time) * 1000
        logging.error(json.dumps({
            "timestamp": datetime.utcnow().isoformat(),
            "user_id": user_id,
            "status": "error",
            "latency_ms": latency_ms,
            "error": "API call failed"
        }))
        _observe_latency(endpoint_name, start_time)
        _inc_request("GET", endpoint_name, 502)
        return "Error!", 502

    except Exception as e:
        latency_ms = (time.time() - start_time) * 1000
        logging.error(json.dumps({
            "timestamp": datetime.utcnow().isoformat(),
            "user_id": user_id,
            "status": "exception",
            "latency_ms": latency_ms,
            "error": str(e)
        }))
        _observe_latency(endpoint_name, start_time)
        _inc_request("GET", endpoint_name, 500)
        return "Error!", 500

@app.route("/telemetry/online_quality", methods=["POST"])
def update_online_quality():
    """
    Optional: your pipeline (or a cron job) can POST {"value": <float>}
    to push an online quality metric (e.g., positive_rating_rate).
    """
    endpoint_name = "/telemetry/online_quality"
    start_time = time.time()
    try:
        data = request.get_json(force=True) or {}
        value = float(data.get("value", 0.0))
        ONLINE_QUALITY.set(value)
        _observe_latency(endpoint_name, start_time)
        _inc_request("POST", endpoint_name, 200)
        return jsonify({"ok": True}), 200
    except Exception as e:
        _observe_latency(endpoint_name, start_time)
        _inc_request("POST", endpoint_name, 400)
        return jsonify({"ok": False, "error": str(e)}), 400

@app.route("/metrics", methods=["GET"])
def metrics():
    """Prometheus scrape endpoint."""
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}

@app.route("/health", methods=["GET"])
def health_check():
    """Healthcheck endpoint for load balancer and monitoring."""
    return jsonify({
        "status": "ok",
        "model_version": os.getenv("MODEL_VERSION", "v1"),
        "deployment_color": os.getenv("DEPLOYMENT_COLOR", "unknown")
    }), 200

@app.route("/version", methods=["GET"])
def version():
    """Version information endpoint."""
    return jsonify({
        "model_name": os.getenv("MODEL_NAME", "svd"),
        "model_version": os.getenv("MODEL_VERSION", "v1"),
        "deployment_color": os.getenv("DEPLOYMENT_COLOR", "unknown"),
        "python_version": "3.10",
        "service": "movie-recommender"
    }), 200

@app.route("/", methods=["GET"])
def home():
    version_info = f"v{os.getenv('MODEL_VERSION', 'v1')}"
    color = os.getenv('DEPLOYMENT_COLOR', 'unknown')
    return f"Movie Recommendation Service [{version_info}/{color}] - Use /recommend/<user_id>", 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)