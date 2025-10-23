#!/usr/bin/env python3
"""
Online Evaluation Script for Movie Recommendation System

This script evaluates online metrics on-demand:
1. Reads recommendation logs from the Docker container
2. Reads all user rating events from Kafka stream (from the beginning)
3. Matches recommendations to ratings to compute online metrics
4. Outputs metrics and saves to JSON files

Usage:
    python3 online_evaluation.py
"""

import subprocess
import json
import re
import time
from datetime import datetime, timedelta
from collections import defaultdict
import os
from kafka import KafkaConsumer

CONTAINER_NAME = os.getenv("RECS_CONTAINER", "movie-rec")
KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "fall2025-comp585.cs.mcgill.ca:9092")
MAX_KAFKA_SECONDS = int(os.getenv("MAX_KAFKA_SECONDS", "300"))


def load_recommendations_from_container(container_name=CONTAINER_NAME):
    """
    Load recommendation logs from Docker container.
    """
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Loading recommendations from container...")

    try:
        result = subprocess.run(
            ["docker", "exec", container_name, "grep", "^{", "/app/recommendations.log"],
            capture_output=True,
            text=True,
            check=True,
        )

        recommendations = {}

        for line in result.stdout.strip().split("\n"):
            if not line:
                continue
            try:
                log = json.loads(line)
                if log.get("status") == "success":
                    user_id = log["user_id"]
                    timestamp = datetime.fromisoformat(log["timestamp"])
                    movie_ids = log["movie_ids"]
                    if user_id not in recommendations or timestamp > recommendations[user_id]["timestamp"]:
                        recommendations[user_id] = {
                            "timestamp": timestamp,
                            "movie_ids": set(movie_ids),
                            "tmdb_ids": log.get("tmdb_ids", []),
                        }
            except (json.JSONDecodeError, KeyError):
                continue

        print(f"  → Loaded {len(recommendations)} user recommendations")
        return recommendations

    except subprocess.CalledProcessError as e:
        print(f"Error reading from container: {e}")
        return {}
    except Exception as e:
        print(f"Unexpected error: {e}")
        return {}


def collect_ratings_from_kafka(max_duration_seconds=MAX_KAFKA_SECONDS, kafka_server=KAFKA_BOOTSTRAP):
    """
    Collect all rating events from Kafka stream from the beginning.
    Reads until no new messages for 5 seconds or max duration reached.
    """
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Collecting all ratings from Kafka (from beginning)...")

    user_ratings = defaultdict(list)

    try:
        consumer = KafkaConsumer(
            "movielog2",
            bootstrap_servers=[kafka_server],
            auto_offset_reset="earliest",  # Start from the very beginning
            enable_auto_commit=False,      # Don't save position
            value_deserializer=lambda x: x.decode("utf-8") if x else None,
        )

        count = 0
        start_time = time.time()
        last_message_time = time.time()
        idle_threshold = 5  # Stop if no messages for 5 seconds

        while time.time() - start_time < max_duration_seconds:
            message_batch = consumer.poll(timeout_ms=1000)
            if message_batch:
                last_message_time = time.time()
                for _, messages in message_batch.items():
                    for message in messages:
                        if not message.value:
                            continue
                        # Match rating events: timestamp,user_id,GET /rate/movie_id=rating
                        m = re.match(r"^([^,]+),(\d+),GET /rate/([^=]+)=([0-9.]+)", message.value)
                        if not m:
                            continue
                        timestamp_str, user_id_str, movie_id, rating_str = m.groups()
                        try:
                            user_id = int(user_id_str)
                            rating = float(rating_str)
                            # Parse timestamp
                            timestamp = datetime.fromisoformat(timestamp_str.replace("T", " ").split(".")[0])
                            user_ratings[user_id].append((movie_id, rating, timestamp))
                            count += 1
                            if count % 1000 == 0:
                                print(f"  → Processed {count} ratings so far...")
                        except (ValueError, IndexError):
                            continue
            else:
                if time.time() - last_message_time > idle_threshold:
                    print(f"  → No new messages for {idle_threshold}s, finished reading stream")
                    break

        consumer.close()
        print(f"  → Collected {count} ratings from {len(user_ratings)} users")
        return dict(user_ratings)

    except Exception as e:
        print(f"   Error collecting from Kafka: {e}")
        return {}


def compute_metrics(recommendations, ratings, time_window_hours=168):
    """
    Compute online evaluation metrics.
    """
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Computing metrics...")

    metrics = {
        "total_users_with_recommendations": len(recommendations),
        "total_users_with_ratings": len(ratings),
        "movies_recommended": 0,
        "movies_rated": 0,
        "positive_ratings": 0,  # ratings >= 4.0
        "total_rating_value": 0.0,
        "users_who_rated_recommendations": 0,
    }

    time_window = timedelta(hours=time_window_hours)

    for user_id, rec_data in recommendations.items():
        rec_timestamp = rec_data["timestamp"]
        rec_movies = rec_data["movie_ids"]
        metrics["movies_recommended"] += len(rec_movies)

        if user_id not in ratings:
            continue

        rated_recommendations = []
        for movie_id, rating, rating_timestamp in ratings[user_id]:
            if (
                rating_timestamp > rec_timestamp
                and rating_timestamp - rec_timestamp <= time_window
                and movie_id in rec_movies
            ):
                rated_recommendations.append((movie_id, rating))
                metrics["movies_rated"] += 1
                metrics["total_rating_value"] += rating
                if rating >= 4.0:
                    metrics["positive_ratings"] += 1

        if rated_recommendations:
            metrics["users_who_rated_recommendations"] += 1

    # Derived metrics
    metrics["rating_rate"] = (
        metrics["movies_rated"] / metrics["movies_recommended"] if metrics["movies_recommended"] > 0 else 0.0
    )
    if metrics["movies_rated"] > 0:
        metrics["positive_rating_rate"] = metrics["positive_ratings"] / metrics["movies_rated"]
        metrics["average_rating"] = metrics["total_rating_value"] / metrics["movies_rated"]
    else:
        metrics["positive_rating_rate"] = 0.0
        metrics["average_rating"] = 0.0

    # (Fixed broken line wrap) engagement rate
    if metrics["total_users_with_recommendations"] > 0:
        metrics["user_engagement_rate"] = (
            metrics["users_who_rated_recommendations"] / metrics["total_users_with_recommendations"]
        )
    else:
        metrics["user_engagement_rate"] = 0.0

    return metrics


def save_metrics(metrics, output_file="online_metrics.json"):
    """Save metrics to JSON file for monitoring dashboard."""
    metrics_output = {
        "timestamp": datetime.utcnow().isoformat(),
        "metrics": metrics,
    }
    with open(output_file, "w") as f:
        json.dump(metrics_output, f, indent=2)
    print(f"  → Metrics saved to {output_file}")


def append_metrics_history(metrics, history_file="online_metrics_history.jsonl"):
    """Append metrics to history file (one JSON per line)."""
    metrics_entry = {
        "timestamp": datetime.utcnow().isoformat(),
        "metrics": metrics,
    }
    with open(history_file, "a") as f:
        f.write(json.dumps(metrics_entry) + "\n")


def print_metrics(metrics):
    """Pretty print metrics."""
    print("ONLINE EVALUATION METRICS")

    print(f"\n Coverage:")
    print(f"  # of unique users who received recommendation: {metrics['total_users_with_recommendations']}")
    print(f"  # of unique users whos rated movies: {metrics['total_users_with_ratings']}")
    print(f"  Users who rated our recommendations: {metrics['users_who_rated_recommendations']}")

    print(f"\n Engagement (how much users interated with our recommendation):")
    print(f"  Movies recommended: {metrics['movies_recommended']}")
    print(f"  Movies rated: {metrics['movies_rated']}")
    print(f"  Rating rate: {metrics['rating_rate']:.2%}")
    print(f"  Percentage of users who engaged with our recommendation: {metrics['user_engagement_rate']:.2%}")

    print(f"\n Quality:")
    print(f"  Positive ratings (>=4.0): {metrics['positive_ratings']}")
    print(f"  Positive rating rate: {metrics['positive_rating_rate']:.2%}")
    print(f"  Average rating: {metrics['average_rating']:.2f}")

    print("=" * 60 + "\n")


def _write_zero_artifacts():
    """Ensure artifacts exist even if we had no data (helps CI)."""
    zero = {
        "total_users_with_recommendations": 0,
        "total_users_with_ratings": 0,
        "movies_recommended": 0,
        "movies_rated": 0,
        "positive_ratings": 0,
        "total_rating_value": 0.0,
        "users_who_rated_recommendations": 0,
        "rating_rate": 0.0,
        "positive_rating_rate": 0.0,
        "average_rating": 0.0,
        "user_engagement_rate": 0.0,
    }
    save_metrics(zero)
    append_metrics_history(zero)


def main():
    """Main execution function."""
    print("=" * 60)
    print("Movie Recommendation System - Online Evaluation")
    print("=" * 60)
    print(f"Started at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

    # Step 1: Load recommendations from container
    recommendations = load_recommendations_from_container()
    if not recommendations:
        print(" No recommendations found in container logs.")
        _write_zero_artifacts()
        print(" Evaluation complete (zero artifacts written)\n")
        return

    # Step 2: Collect all ratings from Kafka (from beginning)
    ratings = collect_ratings_from_kafka()
    if not ratings:
        print(" No ratings found in Kafka stream.")
        _write_zero_artifacts()
        print(" Evaluation complete (zero artifacts written)\n")
        return

    # Step 3: Compute metrics
    metrics = compute_metrics(recommendations, ratings)

    # Step 4: Display and save metrics
    print_metrics(metrics)
    save_metrics(metrics)
    append_metrics_history(metrics)

    print(" Evaluation complete\n")


if __name__ == "__main__":
    main()
