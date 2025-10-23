from surprise import accuracy
import os
import pickle
from collections import defaultdict
import pandas as pd
import numpy as np

# ---------- Helper Functions ----------
def load_model(model_path):
	if not os.path.exists(model_path):
		print(f"ERROR: Model file not found at '{model_path}'.")
		return None

	with open(model_path, 'rb') as f:
		model = pickle.load(f)
	
	return model

def load_train_test_set(trainset_path, testset_path):

	loaded_trainset = None
	loaded_testset = None

	if not os.path.exists(trainset_path) or not os.path.exists(testset_path):
		print(f"ERROR: Trainset file not found at '{trainset_path}'/'{testset_path}'.")
		return None, None

	with open(trainset_path, 'rb') as f:
		loaded_trainset = pickle.load(f)
	print("INFO: Trainset loaded successfully.")

	with open(testset_path, 'rb') as f:
		loaded_testset = pickle.load(f)
	print("INFO: Testset loaded successfully.")

	return loaded_trainset, loaded_testset

# ---------- Evaluation Metrics ----------

def evaluate_predicted_ratings(predictions, name="SVD"):

	rmse = accuracy.rmse(predictions, verbose=False)
	mae = accuracy.mae(predictions, verbose=False)
	print(f"{name} -> RMSE: {rmse:.4f}, MAE: {mae:.4f}")
	return rmse, mae

def precision_recall_at_k(predictions, k=10, threshold=4.0):
    """Compute per-user Precision@K and Recall@K."""
    user_est_true = defaultdict(list)
    for uid, _, true_r, est, _ in predictions:
        user_est_true[uid].append((est, true_r))

    precisions, recalls = {}, {}
    for uid, user_ratings in user_est_true.items():
        user_ratings.sort(key=lambda x: x[0], reverse=True)
        n_rel = sum(true_r >= threshold for (_, true_r) in user_ratings)
        n_rec_k = sum(est >= threshold for (est, _) in user_ratings[:k])
        n_rel_and_rec_k = sum(
            (true_r >= threshold and est >= threshold)
            for (est, true_r) in user_ratings[:k]
        )

        precisions[uid] = n_rel_and_rec_k / n_rec_k if n_rec_k else 0
        recalls[uid] = n_rel_and_rec_k / n_rel if n_rel else 0

    return precisions, recalls

def mean_reciprocal_rank(predictions, threshold=4.0):
    """Compute Mean Reciprocal Rank (MRR)."""
    user_est_true = defaultdict(list)
    for uid, _, true_r, est, _ in predictions:
        user_est_true[uid].append((est, true_r))

    rr_total, count = 0, 0
    for uid, user_ratings in user_est_true.items():
        user_ratings.sort(key=lambda x: x[0], reverse=True)
        for rank, (est, true_r) in enumerate(user_ratings, start=1):
            if true_r >= threshold:
                rr_total += 1.0 / rank
                break
        count += 1
    return rr_total / count if count else 0

def hit_rate_at_k(predictions, k=10, threshold=4.0):
    """
    Compute Hit Rate (HR@K).
    A "hit" occurs if at least one relevant item (true rating >= threshold)
    appears in the top-K predictions for a user.
    """
    user_est_true = defaultdict(list)
    for uid, _, true_r, est, _ in predictions:
        user_est_true[uid].append((est, true_r))

    hits = 0
    for uid, user_ratings in user_est_true.items():
        user_ratings.sort(key=lambda x: x[0], reverse=True)
        top_k = user_ratings[:k]
        if any(true_r >= threshold for (_, true_r) in top_k):
            hits += 1

    return hits / len(user_est_true) if user_est_true else 0

if __name__ == "__main__":

	model = load_model("../model/svd_model.pkl")

	trainset_path = "../data/surprise_trainset.pkl"
	testset_path = "../data/surprise_testset.pkl"


	# Load the trainset and testset
	trainset, testset = load_train_test_set(trainset_path, testset_path)

	# Generate predictions on test set
	predictions = model.test(testset)

	# Predictive metrics
	evaluate_predicted_ratings(predictions, "SVD")

	# Ranking metrics
	K = 20
	threshold = 3.5
	precisions, recalls = precision_recall_at_k(predictions, k=K, threshold=threshold)
	mean_precision = sum(precisions.values()) / len(precisions)
	mean_recall = sum(recalls.values()) / len(recalls)
	mrr = mean_reciprocal_rank(predictions, threshold=threshold)
	hr = hit_rate_at_k(predictions, k=K, threshold=threshold)

	print(f"Precision@{K}: {mean_precision:.4f}")
	print(f"Recall@{K}: {mean_recall:.4f}")
	print(f"Hit Rate@{K}: {hr:.4f}")
	print(f"Mean Reciprocal Rank: {mrr:.4f}")




