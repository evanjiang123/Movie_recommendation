from flask import Flask
import requests
import pickle
import pandas as pd
import logging
from logging.handlers import TimedRotatingFileHandler
import json
from datetime import datetime
import time

app = Flask(__name__)

# Configure logging with 7-day rotation
handler = TimedRotatingFileHandler(
    'recommendations.log',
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

with open('models/svd_model.pkl', 'rb') as f:                      # load trained model
    model = pickle.load(f)

ratings = pd.read_csv('data/explicit_ratings_from_kafka.csv')    # load collected data
movies = pd.read_csv("data/movies.csv")
movies = movies[movies['message']!="movie not found"]


@app.route("/recommend/<int:user_id>")
def recommend(user_id):
    start_time = time.time()

    try:
        user_response = requests.get(f'http://fall2025-comp585.cs.mcgill.ca:8080/user/{user_id}', timeout=5)        # fetch user information from the API

        if user_response.status_code == 200:
            user_data = user_response.json()

            if 'user_id' in user_data:
                rated_strings = ratings[ratings['user_id'] == user_id]['movie_id'].tolist()                           # get the movies the user has already rated
                movie_strings = movies['movie_id'].dropna().unique()                                                  # get all available movies

                predictions = []
                for movie_string in movie_strings:
                    if movie_string not in rated_strings:
                        pred = model.predict(user_id, movie_string)
                        predictions.append((movie_string,pred.est))

                predictions.sort(key=lambda x: x[1], reverse=True)                                                    # sort by predicted rating (highest to lowest)

                top_movie_strings = [m for m, _ in predictions[:20]]                                                  # get top 20 movie strings recommendations
                tmdb_ids = movies[movies['movie_id'].isin(top_movie_strings)]['tmdb_id'].drop_duplicates().tolist()   # map string movie IDs to numeric tmdb IDs
                tmdb_ids = [int(x) for x in tmdb_ids]

                # Log successful recommendation
                latency_ms = (time.time() - start_time) * 1000
                logging.info(json.dumps({
                    'timestamp': datetime.utcnow().isoformat(),
                    'user_id': user_id,
                    'movie_ids': top_movie_strings,
                    'tmdb_ids': tmdb_ids,
                    'latency_ms': latency_ms,
                    'status': 'success'
                }))

                return ','.join(top_movie_strings)

            elif 'message' in user_data:
                # Log user not found
                latency_ms = (time.time() - start_time) * 1000
                logging.warning(json.dumps({
                    'timestamp': datetime.utcnow().isoformat(),
                    'user_id': user_id,
                    'status': 'user_not_found',
                    'latency_ms': latency_ms,
                    'message': user_data['message']
                }))
                return user_data['message']

        # Log error
        latency_ms = (time.time() - start_time) * 1000
        logging.error(json.dumps({
            'timestamp': datetime.utcnow().isoformat(),
            'user_id': user_id,
            'status': 'error',
            'latency_ms': latency_ms,
            'error': 'API call failed'
        }))
        return "Error!"

    except Exception as e:
        # Log exception
        latency_ms = (time.time() - start_time) * 1000
        logging.error(json.dumps({
            'timestamp': datetime.utcnow().isoformat(),
            'user_id': user_id,
            'status': 'exception',
            'latency_ms': latency_ms,
            'error': str(e)
        }))
        return "Error!"


@app.route("/health")
def health_check():                  # verify if the service is running
    return "Service is running!"

@app.route("/")
def home():                          # basic service information
    return "Movie Recommendation Service - Use /recommend/user_id"

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080, debug=False)
