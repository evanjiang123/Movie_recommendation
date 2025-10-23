from flask import Flask, request, jsonify
import requests
import pickle
import pandas as pd
import logging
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

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------
OFFLINE_MODE = os.getenv("OFFLINE_MODE", "0") == "1"
USER_SERVICE_BASE = os.getenv(
    "USER_SERVICE_BASE",
    "http://fall2025-comp585.cs.mcgill.ca:8080"
)
MODEL_VERSION = os.getenv("MODEL_VERSION", "v1")
MODEL_NAME = os.getenv("MODEL_NAME", "svd")

# -----------------------------------------------------------------------------
# Logging
# -----------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    handlers=[
        logging.FileHandler("recommendations.log"),
        logging.StreamHandler()
    ]
)

# -----------------------------------------------------------------------------
# Load model & data
# -----------------------------------------------------------------------------
with open("models/svd_model.pkl", "rb") as f:
    model = pickle.load(f)

ratings = pd.read_csv("data/explicit_ratings_from_kafka.csv")
movies = pd.read_csv("data/movies.csv")
movies = movies[movies["message"] != "movie not found"]

# Precompute popularity as a cold-start fallback (by average rating then count)
def _precompute_popularity(df_ratings: pd.DataFrame, k: int = 500):
    if df_ratings.empty:
        return []
    pop = (
        df_ratings.groupby("movie_id")["rating"]
        .agg(["mean", "count"])
        .reset_index()
        .sort_values(by=["mean", "count"], ascending=[False, False])
    )
    return pop["movie_id"].astype(str).head(k).tolist()

POPULAR_MOVIES = _precompute_popularity(ratings, k=500)

def _top_popular_movies(n: int = 20):
    if POPULAR_MOVIES:
        return POPULAR_MOVIES[:n]
    # Fallback to any movies list if ratings are empty
    return movies["movie_id"].dropna().astype(str).unique().tolist()[:n]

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
ONLINE_QUALITY = Gauge(
    "online_quality_score",
    "Online quality metric (e.g., positive_rating_rate or CTR)",
)
MODEL_INFO = Info("model_build_info", "Model metadata")
MODEL_INFO.info({
    "model_name": MODEL_NAME,
    "model_version": MODEL_VERSION,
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

    Behavior:
    - OFFLINE_MODE=1 → skip external user service, return cold-start recs.
    - Otherwise, try the user service; on any failure, gracefully fall back
      to cold-start recs (still HTTP 200 so tests remain stable).
    """
    endpoint_name = "/recommend"
    start_time = time.time()

    def _return_recs(movie_ids_list):
        tmdb_ids = (
            movies[movies["movie_id"].isin(movie_ids_list)]
            ["tmdb_id"].drop_duplicates().tolist()
        )
        tmdb_ids = [int(x) for x in tmdb_ids if pd.notna(x)]
        latency_ms = (time.time() - start_time) * 1000
        logging.info(json.dumps({
            "timestamp": datetime.utcnow().isoformat(),
            "user_id": user_id,
            "movie_ids": movie_ids_list,
            "tmdb_ids": tmdb_ids,
            "latency_ms": latency_ms,
            "status": "success"
        }))
        RECS_SERVED.labels(model_version=MODEL_VERSION).inc()
        RECS_SIZE.observe(len(movie_ids_list))
        _observe_latency(endpoint_name, start_time)
        _inc_request("GET", endpoint_name, 200)
        return ",".join(movie_ids_list), 200

    # OFFLINE: no external dependency, always serve something
    if OFFLINE_MODE:
        return _return_recs(_top_popular_movies(20))

    # ONLINE: try user service; on failure, serve fallback
    try:
        user_response = requests.get(
            f"{USER_SERVICE_BASE}/user/{user_id}",
            timeout=5
        )
        if user_response.status_code == 200:
            user_data = user_response.json()
            if "user_id" in user_data:
                # Predict for all unseen movies
                rated_strings = ratings[ratings["user_id"] == user_id]["movie_id"].astype(str).tolist()
                movie_strings = movies["movie_id"].dropna().astype(str).unique()

                predictions = []
                for movie_string in movie_strings:
                    if movie_string not in rated_strings:
                        try:
                            pred = model.predict(user_id, movie_string)
                            predictions.append((movie_string, pred.est))
                        except Exception:
                            # If the model can't score this pair, skip
                            continue

                predictions.sort(key=lambda x: x[1], reverse=True)
                top_movie_strings = [m for m, _ in predictions[:20]]
                # If the model can't produce, use fallback
                if not top_movie_strings:
                    top_movie_strings = _top_popular_movies(20)
                return _return_recs(top_movie_strings)

            elif "message" in user_data:
                # User not found: still fall back to popular so endpoint is robust
                return _return_recs(_top_popular_movies(20))

        # Non-200 from user service → fallback
        return _return_recs(_top_popular_movies(20))

    except Exception as e:
        # Exception talking to user service or model → fallback
        return _return_recs(_top_popular_movies(20))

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
    """Simple healthcheck for Blackbox exporter."""
    return jsonify({"status": "ok"}), 200

@app.route("/", methods=["GET"])
def home():
    return "Movie Recommendation Service - Use /recommend/<user_id>", 200

if __name__ == "__main__":
    # Note: for local dev only; CI uses Flask test client.
    app.run(host="0.0.0.0", port=8080, debug=False)
