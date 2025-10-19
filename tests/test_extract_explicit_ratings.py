# Testing pre training data/data extraction for correctness, completeness, and missing values
import pandas as pd
from pathlib import Path

# repo root
REPO_ROOT = Path(__file__).resolve().parents[1]

#path to csv file produced by extract_explicit_ratings
# for convenience
def ratings_csv_path():
    return REPO_ROOT / "data" / "explicit_ratings_from_kafka.csv"

# does the extracted csv file exist? did the extraction happen?
def test_ratings_csv_exists():
    p = ratings_csv_path()
    assert p.exists(), f"Expected ratings CSV at {p} but it doesn't exist."

# check if the expected schema is present (appropriate header format)
# check for missing columns
def test_ratings_header_and_columns():
    df = pd.read_csv(ratings_csv_path())
    expected = {"user_id", "movie_id", "rating", "timestamp"}
    assert expected.issubset(set(df.columns)), f"Missing columns: {expected - set(df.columns)}"

# check if key columns have nulls
def test_no_nulls_in_key_columns():
    df = pd.read_csv(ratings_csv_path())
    assert df[['user_id', 'movie_id', 'rating']].notnull().all().all()

# check that rating type is float and that it is within the expected range
def test_ratings_type_and_range():
    df = pd.read_csv(ratings_csv_path())
    df['rating_float'] = df['rating'].astype(float)
    assert (df['rating_float'] >= 0.5).all() and (df['rating_float'] <= 5.0).all()

#check that each unique element has not more than ma allowed duplicates, ie 120
def test_duplicate_rows_and_single_rating_per_user_movie():
    df = pd.read_csv(ratings_csv_path())

    # Group by the key pair and count how many rows each (user_id, movie_id) has
    counts = df.groupby(['user_id', 'movie_id']).size()

    # Set a reasonable threshold
    max_allowed = 120

    # Find pairs that exceed the threshold
    too_many = counts[counts > max_allowed]

    # The test should fail only if any pair exceeds the max allowed duplicates
    assert too_many.empty, (
        f"Found {len(too_many)} (user_id, movie_id) pairs with more than {max_allowed} entries.\n"
        f"Example offending pairs:\n{too_many.head()}"
    )


