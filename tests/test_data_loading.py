import pytest
import pandas as pd
import pickle
import os
from pathlib import Path

def test_kafka_file_exists():
    assert os.path.exists('data/explicit_ratings_from_kafka.csv')

def test_movie_file_exists():
    assert os.path.exists('data/movies.csv')

def test_movie_file_empty():
    df = pd.read_csv('data/movies.csv')
    assert len(df) > 0

def test_movie_file_movie_id():
    df = pd.read_csv('data/movies.csv')
    assert 'movie_id' in df.columns

def test_movie_file_title():
    df = pd.read_csv('data/movies.csv')
    assert 'title' in df.columns

def test_kafka_file_empty():
    df = pd.read_csv('data/explicit_ratings_from_kafka.csv')
    assert len(df) > 0

def test_kafka_file_user_id():
    df = pd.read_csv('data/explicit_ratings_from_kafka.csv')
    assert 'user_id' in df.columns

def test_kafka_file_movie_id():
    df = pd.read_csv('data/explicit_ratings_from_kafka.csv')
    assert 'movie_id' in df.columns

def test_kafka_file_rating():
    df = pd.read_csv('data/explicit_ratings_from_kafka.csv')
    assert 'rating' in df.columns

def test_kafka_file_timestamp():
    df = pd.read_csv('data/explicit_ratings_from_kafka.csv')
    assert 'timestamp' in df.columns
