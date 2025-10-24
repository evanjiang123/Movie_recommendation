from flask import Flask
import requests
import pickle
import pandas as pd
import time

# --- Prometheus ---
from prometheus_client import (
    Counter,
    Histogram,
    generate_latest,
    CONTENT_TYPE_LATEST,
)

app = Flask(__name__)

# -----------------------------
# Load model & data (unchanged)
# -----------------------------
with open('svd_model.pkl', 'rb') as f:                      # load trained model
    model = pickle.load(f)

ratings = pd.read_csv('explicit_ratings_from_kafka.csv')    # load collected data
movies = pd.read_csv("movies.csv")
movies = movies[movies['message']!="movie not found"]

# -----------------------------
# Prometheus metrics (new)
# -----------------------------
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
    "Number of recommendations served"
)

def _observe_ok(endpoint_start_time, endpoint_name):
    REQUEST_LATENCY.labels(endpoint=endpoint_name).observe(time.time() - endpoint_start_time)
    REQUEST_COUNT.labels(method="GET", endpoint=endpoint_name, http_status="200").inc()

def _observe_error(endpoint_start_time, endpoint_name, http_status="200"):
    # Keep status flexible, but we won’t change the actual response status (stays 200 as before)
    REQUEST_LATENCY.labels(endpoint=endpoint_name).observe(time.time() - endpoint_start_time)
    REQUEST_COUNT.labels(method="GET", endpoint=endpoint_name, http_status=http_status).inc()

# -----------------------------
# Endpoints (original behavior)
# -----------------------------
@app.route("/recommend/<int:user_id>")
def recommend(user_id):
    endpoint = "/recommend"
    start_t = time.time()

    try:
        # fetch user information from the API (unchanged)
        user_response = requests.get(
            f'http://fall2025-comp585.cs.mcgill.ca:8080/user/{user_id}',
            timeout=5
        )

        if user_response.status_code == 200:
            user_data = user_response.json()

            if 'user_id' in user_data:
                rated_strings = ratings[ratings['user_id'] == user_id]['movie_id'].tolist()   # already rated
                movie_strings = movies['movie_id'].dropna().unique()                           # all available

                predictions = []
                for movie_string in movie_strings:
                    if movie_string not in rated_strings:
                        pred = model.predict(user_id, movie_string)
                        predictions.append((movie_string, pred.est))

                predictions.sort(key=lambda x: x[1], reverse=True)                             # top predicted

                top_movie_strings = [m for m, _ in predictions[:20]]
                tmdb_ids = movies[movies['movie_id'].isin(top_movie_strings)]['tmdb_id'].drop_duplicates().tolist()
                tmdb_ids = [int(x) for x in tmdb_ids]

                # monitoring: count served recs (new) + latency + request count
                RECS_SERVED.inc()
                _observe_ok(start_t, endpoint)

                # IMPORTANT: keep the original return (string body, implicit 200)
                return ','.join(map(str, tmdb_ids))

            elif 'message' in user_data:
                _observe_ok(start_t, endpoint)  # still 200 as in original
                return user_data['message']

        # API non-200 → original code returns "Error!" (implicit 200)
        _observe_error(start_t, endpoint, http_status=str(user_response.status_code))
        return "Error!"

    except Exception:
        # Any exception → original code returns "Error!" (implicit 200)
        _observe_error(start_t, endpoint, http_status="500")
        return "Error!"


@app.route("/health")
def health_check():                  # verify if the service is running
    return "Service is running!"     # unchanged


@app.route("/")
def home():                          # basic service information
    return "Movie Recommendation Service - Use /recommend/user_id"  # unchanged


# --- Prometheus scrape endpoint (new) ---
@app.route("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


if __name__ == '__main__':
    # unchanged
    app.run(host='0.0.0.0', port=8080, debug=False)
