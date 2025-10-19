from surprise import Reader, Dataset
import pandas as pd
from surprise import Dataset, Reader, SVD, KNNBasic, accuracy
from surprise.model_selection import train_test_split
import pickle
from surprise.model_selection import GridSearchCV

ratings = pd.read_csv('../data/explicit_ratings_from_kafka.csv')
movies = pd.read_csv("movies.csv")
movies = movies[movies['message']!="movie not found"]
ratings.head()

# Surprise needs: user, item, rating
reader = Reader(rating_scale=(0.5, 5.0))  # adjust if your ratings are 1–5 or 0–5
data = Dataset.load_from_df(ratings[['user_id', 'movie_id', 'rating']], reader)

trainset, testset = train_test_split(data, test_size=0.2, random_state=42)

# SVD (Matrix Factorization)
svd = SVD()
svd.fit(trainset)
predictions_svd = svd.test(testset)
with open('../models/svd_model.pkl', 'wb') as f:
    pickle.dump(svd, f)

# Item-based CF
sim_options = {'name': 'cosine', 'user_based': False}   # for collaborative filtering
knn_item = KNNBasic(sim_options=sim_options)
knn_item.fit(trainset)
predictions_knn = knn_item.test(testset)
with open('knn_model.pkl', 'wb') as f:
    pickle.dump(knn_item, f)


def evaluate(predictions, name="Model"):
    rmse = accuracy.rmse(predictions, verbose=False)
    mae = accuracy.mae(predictions, verbose=False)
    print(f"{name} -> RMSE: {rmse:.4f}, MAE: {mae:.4f}")
    return rmse, mae

evaluate(predictions_svd, "SVD")
evaluate(predictions_knn, "Item-based KNN")

def recommend_new_user(movies, ratings, n=10):
    # Compute average ratings per movie
    avg_ratings = ratings.groupby('movie_id')['rating'].mean().sort_values(ascending=False)
    top_movies = avg_ratings.head(n).index
    return movies[movies['tmdb_id'].isin(top_movies)][['title','genres','overview']]


def recommend(model, user_id, movies, ratings, n=10):
	# Check if user exists
    if user_id not in ratings['user_id'].unique():
        print("New user detected! Using popularity-based recommendations.")
        return recommend_new_user(movies, ratings, n)

    # Get all movie ids
    all_movie_ids = movies['tmdb_id'].unique()
    
    # Movies already rated
    rated_ids = ratings[ratings['user_id'] == user_id]['movie_id'].tolist()
    
    # Predict ratings for unseen movies
    predictions = []
    for movie_id in all_movie_ids:
        if movie_id not in rated_ids:
            pred = model.predict(user_id, movie_id)
            predictions.append((movie_id, pred.est))
    
    # Sort by predicted rating
    predictions.sort(key=lambda x: x[1], reverse=True)
    
    # Return top-N
    top_movies = [m for m, _ in predictions[:n]]
    return movies[movies['tmdb_id'].isin(top_movies)][['title', 'genres', 'overview']]


user_id = 45198
print(recommend(svd, user_id, movies, ratings, n=5))


# evaluation based on ranking?
