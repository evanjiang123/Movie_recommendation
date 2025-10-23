import os
import tempfile
import pickle
import pandas as pd
import sys
from surprise import Trainset
# Ensure we can import from sibling 'scripts/' directory
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "scripts"))
from split_train_test_set import prepare_surprise_data


def sample_csv():
    """Creates a small temporary ratings CSV file."""
    df = pd.DataFrame({
        "user_id": [1, 1, 2, 2, 3, 3, 4, 5],
        "movie_id": [10, 11, 10, 12, 11, 13, 14, 15],
        "rating": [4.0, 5.0, 3.0, 2.0, 5.0, 4.5, 3.5, 2.5],
    })
    tmp_file = tempfile.NamedTemporaryFile(suffix=".csv", delete=False)
    df.to_csv(tmp_file.name, index=False)
    yield tmp_file.name
    os.remove(tmp_file.name)


def test_prepare_surprise_data_basic(sample_csv):
    """Test that data splits correctly and returns valid train/test objects."""
    with tempfile.TemporaryDirectory() as tmpdir:
        train_path = os.path.join(tmpdir, "train.pkl")
        test_path = os.path.join(tmpdir, "test.pkl")

        trainset, testset, ratings = prepare_surprise_data(
            csv_path=sample_csv,
            test_size=0.25,
            random_state=42,
            trainset_output_path=train_path,
            testset_output_path=test_path
        )

        # Check types
        assert isinstance(trainset, Trainset)
        assert isinstance(testset, list)
        assert isinstance(ratings, pd.DataFrame)

        # Check rating scale detection
        assert ratings["rating"].min() == 2.0
        assert ratings["rating"].max() == 5.0

        # Check split roughly correct
        total_ratings = len(ratings)
        assert trainset.n_ratings + len(testset) == total_ratings

        # Check pickle files exist and can be loaded
        assert os.path.exists(train_path)
        assert os.path.exists(test_path)
        with open(train_path, "rb") as f:
            loaded_train = pickle.load(f)
        assert isinstance(loaded_train, Trainset)


def test_random_state_reproducibility(sample_csv):
    """Ensure that using the same random_state yields identical splits."""
    train1, test1, _ = prepare_surprise_data(sample_csv, 0.3, random_state=123)
    train2, test2, _ = prepare_surprise_data(sample_csv, 0.3, random_state=123)

    # Compare testset tuples (user, item, rating)
    assert test1 == test2
    assert train1.n_ratings == train2.n_ratings


def test_different_random_state_changes_split(sample_csv):
    """Different random_state values should lead to different test splits."""
    _, test1, _ = prepare_surprise_data(sample_csv, 0.3, random_state=1)
    _, test2, _ = prepare_surprise_data(sample_csv, 0.3, random_state=2)

    # Ensure that at least one element differs
    assert test1 != test2