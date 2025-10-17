#!/usr/bin/env python3
"""
Online Evaluation Script for Movie Recommendation System

This script runs continuously, evaluating online metrics every hour:
1. Reads recommendation logs from the Docker container
2. Monitors Kafka stream for user rating events
3. Matches recommendations to ratings to compute online metrics
4. Outputs metrics for monitoring dashboard

Usage:
    python3 online_evaluation.py                    # Run once
    python3 online_evaluation.py --continuous       # Run hourly forever
    nohup python3 online_evaluation.py --continuous &  # Run in background
"""

import subprocess
import json
import re
import time
import argparse
from datetime import datetime, timedelta
from collections import defaultdict
from kafka import KafkaConsumer


def load_recommendations_from_container(container_name='movie-rec'):
    """
    Load recommendation logs from Docker container.
    """
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Loading recommendations from container...")

    try:
        result = subprocess.run(
            ['docker', 'exec', container_name, 'grep', '^{', '/app/recommendations.log'],
            capture_output=True,
            text=True,
            check=True
        )

        recommendations = {}

        for line in result.stdout.strip().split('\n'):
            if not line:
                continue

            try:
                log = json.loads(line)

                if log.get('status') == 'success':
                    user_id = log['user_id']
                    timestamp = datetime.fromisoformat(log['timestamp'])
                    movie_ids = log['movie_ids']

                    if user_id not in recommendations or timestamp > recommendations[user_id]['timestamp']:
                        recommendations[user_id] = {
                            'timestamp': timestamp,
                            'movie_ids': set(movie_ids),
                            'tmdb_ids': log.get('tmdb_ids', [])
                        }

            except (json.JSONDecodeError, KeyError) as e:
                continue

        print(f"  → Loaded {len(recommendations)} user recommendations")
        return recommendations

    except subprocess.CalledProcessError as e:
        print(f"Error reading from container: {e}")
        return {}
    except Exception as e:
        print(f"Unexpected error: {e}")
        return {}


def collect_ratings_from_kafka(duration_seconds=60, kafka_server='fall2025-comp585.cs.mcgill.ca:9092'):
    """
    Collect rating events from Kafka stream.
    """
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Collecting ratings from Kafka ({duration_seconds}s)...")

    user_ratings = defaultdict(list)

    try:
        consumer = KafkaConsumer(
            'movielog2',
            bootstrap_servers=[kafka_server],
            auto_offset_reset='latest',
            value_deserializer=lambda x: x.decode('utf-8') if x else None
        )

        count = 0
        start_time = time.time()

        # Poll for messages until duration expires
        while time.time() - start_time < duration_seconds:
            # Poll with 1 second timeout
            message_batch = consumer.poll(timeout_ms=1000)

            for topic_partition, messages in message_batch.items():
                for message in messages:
                    if not message.value:
                        continue

                    # Match rating events: timestamp,user_id,GET /rate/movie_id=rating
                    rating_match = re.match(r'^([^,]+),(\d+),GET /rate/([^=]+)=([0-9.]+)', message.value)

                    if rating_match:
                        timestamp_str, user_id_str, movie_id, rating_str = rating_match.groups()

                        try:
                            user_id = int(user_id_str)
                            rating = float(rating_str)
                            # Parse timestamp
                            timestamp = datetime.fromisoformat(timestamp_str.replace('T', ' ').split('.')[0])

                            user_ratings[user_id].append((movie_id, rating, timestamp))
                            count += 1

                        except (ValueError, IndexError):
                            continue

        consumer.close()
        print(f"  → Collected {count} ratings from {len(user_ratings)} users")
        return dict(user_ratings)

    except Exception as e:
        print(f"  ⚠ Error collecting from Kafka: {e}")
        return {}


def compute_metrics(recommendations, ratings, time_window_hours=24):
    """
    Compute online evaluation metrics.
    """
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Computing metrics...")

    metrics = {
        'total_users_with_recommendations': len(recommendations),
        'total_users_with_ratings': len(ratings),
        'movies_recommended': 0,
        'movies_rated': 0,
        'positive_ratings': 0,  # ratings >= 4.0
        'total_rating_value': 0.0,
        'users_who_rated_recommendations': 0
    }

    time_window = timedelta(hours=time_window_hours)

    for user_id, rec_data in recommendations.items():
        rec_timestamp = rec_data['timestamp']
        rec_movies = rec_data['movie_ids']

        metrics['movies_recommended'] += len(rec_movies)

        if user_id not in ratings:
            continue
        rated_recommendations = []

        for movie_id, rating, rating_timestamp in ratings[user_id]:
            if (rating_timestamp > rec_timestamp and
                rating_timestamp - rec_timestamp <= time_window and
                movie_id in rec_movies):

                rated_recommendations.append((movie_id, rating))
                metrics['movies_rated'] += 1
                metrics['total_rating_value'] += rating

                if rating >= 4.0:
                    metrics['positive_ratings'] += 1

        if rated_recommendations:
            metrics['users_who_rated_recommendations'] += 1

    # Compute derived metrics
    if metrics['movies_recommended'] > 0:
        metrics['rating_rate'] = metrics['movies_rated'] / metrics['movies_recommended']
    else:
        metrics['rating_rate'] = 0.0

    if metrics['movies_rated'] > 0:
        metrics['positive_rating_rate'] = metrics['positive_ratings'] / metrics['movies_rated']
        metrics['average_rating'] = metrics['total_rating_value'] / metrics['movies_rated']
    else:
        metrics['positive_rating_rate'] = 0.0
        metrics['average_rating'] = 0.0

    if metrics['total_users_with_recommendations'] > 0:
        metrics['user_engagement_rate'] = metrics['users_who_rated_recommendations'] / metrics['total_users_with_recommendations']
    else:
        metrics['user_engagement_rate'] = 0.0

    return metrics


def save_metrics(metrics, output_file='online_metrics.json'):
    """Save metrics to JSON file for monitoring dashboard."""

    metrics_output = {
        'timestamp': datetime.utcnow().isoformat(),
        'metrics': metrics
    }

    with open(output_file, 'w') as f:
        json.dump(metrics_output, f, indent=2)

    print(f"  → Metrics saved to {output_file}")


def append_metrics_history(metrics, history_file='online_metrics_history.jsonl'):
    """Append metrics to history file (one JSON per line)."""

    metrics_entry = {
        'timestamp': datetime.utcnow().isoformat(),
        'metrics': metrics
    }

    with open(history_file, 'a') as f:
        f.write(json.dumps(metrics_entry) + '\n')


def print_metrics(metrics):
    """Pretty print metrics."""

    print("\n" + "💩"*30)
    print("ONLINE EVALUATION METRICS")
    print("💩"*60)

    print(f"\n💩 Coverage:")
    print(f"  # of unique users who received recommendation: {metrics['total_users_with_recommendations']}")
    print(f"  # of unique users whos rated movies: {metrics['total_users_with_ratings']}")
    print(f"  Users who rated our recommendations: {metrics['users_who_rated_recommendations']}")

    print(f"\n💩 Engagement (how much users interated with our recommendation):")
    print(f"  Movies recommended: {metrics['movies_recommended']}")
    print(f"  Movies rated: {metrics['movies_rated']}")
    print(f"  Rating rate: {metrics['rating_rate']:.2%}")
    print(f"  Percentage of users who engaged with our recommendation: {metrics['user_engagement_rate']:.2%}")

    print(f"\n💩 Quality:")
    print(f"  Positive ratings (>=4.0): {metrics['positive_ratings']}")
    print(f"  Positive rating rate: {metrics['positive_rating_rate']:.2%}")
    print(f"  Average rating: {metrics['average_rating']:.2f}")

    print("="*60 + "\n")


def run_evaluation_cycle():
    """Run one complete evaluation cycle."""

    print("\n" + "🔄 " + "="*58)
    print(f"Starting evaluation cycle at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*60)

    # Step 1: Load recommendations
    recommendations = load_recommendations_from_container()

    if not recommendations:
        print("⚠ No recommendations found. Waiting for next cycle...")
        return

    # Step 2: Collect ratings from Kafka (60 seconds)
    ratings = collect_ratings_from_kafka(duration_seconds=60)

    # Step 3: Compute metrics
    metrics = compute_metrics(recommendations, ratings)

    # Step 4: Display and save metrics
    print_metrics(metrics)
    save_metrics(metrics)
    append_metrics_history(metrics)

    print("✅ Evaluation cycle complete\n")


def main():
    """Main execution function."""

    parser = argparse.ArgumentParser(description='Online Evaluation for Movie Recommendation System')
    parser.add_argument('--continuous', action='store_true',
                        help='Run continuously every hour')
    parser.add_argument('--interval', type=int, default=3600,
                        help='Interval in seconds between evaluations (default: 3600 = 1 hour)')

    args = parser.parse_args()

    print("="*60)
    print("Movie Recommendation System - Online Evaluation")
    print("="*60)

    if args.continuous:
        print(f"🔁 Running in CONTINUOUS mode (every {args.interval//60} minutes)")
        print("Press Ctrl+C to stop\n")

        try:
            while True:
                run_evaluation_cycle()

                # Wait for next cycle
                next_run = datetime.now() + timedelta(seconds=args.interval)
                print(f"⏳ Next evaluation at {next_run.strftime('%Y-%m-%d %H:%M:%S')}")
                print(f"   Sleeping for {args.interval} seconds...\n")

                time.sleep(args.interval)

        except KeyboardInterrupt:
            print("\n\n Stopped by user. Exiting...")
            return

    else:
        # Run once
        print("▶ Running SINGLE evaluation\n")
        run_evaluation_cycle()
        print("To run continuously, use: python3 online_evaluation.py --continuous")


if __name__ == "__main__":
    main()
