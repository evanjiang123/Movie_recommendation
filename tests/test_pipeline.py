import pytest
import pandas as pd
import pickle
import os
from pathlib import Path

def test_model_file_exists():
    assert os.path.exists('models/svd_model.pkl')

def test_model_file_loads():
    with open('models/svd_model.pkl','rb') as f:
        model = pickle.load(f)
    assert model is not None

def test_model_file_predict():
    with open('models/svd_model.pkl','rb') as f:
        model = pickle.load(f)
    assert hasattr(model, 'predict')

def test_model_file_trainset():
    with open('models/svd_model.pkl','rb') as f:
        model = pickle.load(f)
    assert hasattr(model, 'trainset')

def test_model_file_can_predict():
    with open('models/svd_model.pkl','rb') as f:
        model = pickle.load(f)
    pred = model.predict(1,'test_movie')
    assert pred is not None
    assert hasattr(pred, 'est')

def test_kafka_file_exists():
    assert os.path.exists('data/explicit_ratings_from_kafka.csv')

def test_movie_file_exists():
    assert os.path.exists('data/movies.csv')

def test_movie_file_empty():
    df = pd.read_csv('data/movies.csv')
    assert len(df) > 0
    assert 'movie_id' in df.columns
    assert 'title' in df.columns

def test_kafka_file_empty():
    df = pd.read_csv('data/explicit_ratings_from_kafka.csv')
    assert len(df) > 0
    assert 'user_id' in df.columns
    assert 'movie_id' in df.columns
    assert 'rating' in df.columns
    assert 'timestamp' in df.columns

