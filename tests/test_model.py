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

def test_model_file_predict_method():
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

    def test_model_file_predict_est():
    with open('models/svd_model.pkl','rb') as f:
        model = pickle.load(f)
    pred = model.predict(1,'test_movie')
    assert hasattr(pred, 'est')
