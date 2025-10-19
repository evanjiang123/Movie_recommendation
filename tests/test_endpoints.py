import sys
import os
import pickle
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from app import app

def test_health_endpoint():
    client = app.test_client()
    response = client.get('/health')
    assert response.status_code == 200

def test_home_endpoint():
    client = app.test_client()
    response = client.get('/')
    assert response.status_code == 200

def test_recommend_endpoint():
    client = app.test_client()
    response = client.get('/recommend/100')
    assert response.status_code == 200

def test_recommend_returns():
    client = app.test_client()
    response = client.get('/recommend/100')
    assert len(response.data) > 0

def test_model_file_exists():
    assert os.path.exists('models/svd_model.pkl')

def test_model_file_loads():
    with open('models/svd_model.pkl','rb') as f:
        model = pickle.load(f)
    assert model is not None

def test_kafka_file_exists():
    assert os.path.exists('data/explicit_ratings_from_kafka.csv')

def test_movie_file_exists():
    assert os.path.exists('data/movies.csv')

def test_movie_file_empty():
    df = pd.read_csv('data/movies.csv')
    assert len(df) > 0

def test_kafka_file_empty():
    df = pd.read_csv('data/explicit_ratings_from_kafka.csv')
    assert len(df) > 0

def test_user_integer():
    client = app.test_client()
    response = client.get('/recommend/100')
    assert response.status_code == 200

def test_user_id_float():
    client = app.test_client()
    response = client.get('/recommend/100.5')
    assert response.status_code == 404

def test_user_id_string():
    client = app.test_client()
    response = client.get('/recommend/abc')
    assert response.status_code == 404

def test_user_id_zero():
    client = app.test_client()
    response = client.get('/recommend/0')
    assert response.status_code == 200
    assert len(response.data) > 0

def test_user_id_positive():
    client = app.test_client()
    response = client.get('/recommend/-1')
    assert response.status_code == 404

def test_user_id_large():
    client = app.test_client()
    response = client.get('/recommend/999999999999')
    assert response.status_code == 200
    assert len(response.data) > 0


def test_valid_recommendation_format():
    client = app.test_client()
    response = client.get('/recommend/100')
    assert ',' in response.data.decode('utf-8')

def test_valid_recommendation_count_maximum():
    client = app.test_client()
    response = client.get('/recommend/100')
    data = response.data.decode('utf-8')
    if 'Error' in data:
        return
    data = data.split(',')
    assert len(data) <= 20

def test_valid_recommendation_count_minimum():
    client = app.test_client()
    response = client.get('/recommend/100')
    data = response.data.decode('utf-8')
    if 'Error' in data:
        return
    data = data.split(',')
    assert len(data) > 0

def test_recommendation_duplicate():
    client = app.test_client()
    response = client.get('/recommend/100')
    data = response.data.decode('utf-8')
    if 'Error' in data:
        return
    data = data.split(',')
    assert len(data) == len(set(data))

def test_recommendation_movie_empty():
    client = app.test_client()
    response = client.get('/recommend/100')
    data = response.data.decode('utf-8')
    if 'Error' in data:
        return
    data = data.split(',')
    for d in data:
        assert len(d.strip()) > 0

def test_consistent_recommendation():
    client = app.test_client()
    response1 = client.get('/recommend/100')
    response2 = client.get('/recommend/100')
    assert response1.data == response2.data


