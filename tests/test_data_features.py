# tests/test_data_specific.py
#Dataset-specific quality checks for project's real CSVs

import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta
import re
import numpy as np

DATA_DIR = Path("data")      # use "/app/data" if running tests inside Docker image
RATINGS_P = DATA_DIR / "explicit_ratings_from_kafka.csv"
MOVIES_P  = DATA_DIR / "movies.csv"
USERS_P   = DATA_DIR / "users.csv"

# movie_id: words joined by + and often end with year 4 digits
MOVIEID_YEAR_RE = re.compile(r".*\+\d{4}$")
# format
def test_movie_id_string_format_and_most_end_with_year():
    df = pd.read_csv(RATINGS_P, dtype={"movie_id": str})
    total = len(df["movie_id"].unique())
    with_year = sum(1 for m in df["movie_id"].unique() if MOVIEID_YEAR_RE.match(m))
    # Expect majority (e.g. >70%) of movie_ids to end with a 4-digit year in this dataset
    assert total > 0, "No movie_ids found in ratings"
    frac = with_year / total
    assert frac >= 0.70, f"Only {frac:.2%} of movie_id values end with a year — unexpected for this dataset"
#handling of "movie not found"
#Takes the average fraction of empty cells across all those rows.
#If on average more than 90% of the columns are empty, the data looks clean
# If less than 90% are empty, fail test 
#“movie not found” placeholders have too many filled metadata fields
#some data isn not appearing, not loaded well
def test_movie_not_found_rows_have_only_message_and_movie_id_populated():
    movies = pd.read_csv(MOVIES_P, dtype=str)
    mnf = movies["message"] == "movie not found"
    if mnf.any():
        non_empty_counts = movies.loc[mnf].notna().sum(axis=1)
        # Require at least 90% of metadata columns to be empty
        fraction_empty = 1 - (non_empty_counts / len(movies.columns))
        assert fraction_empty.mean() > 0.9, "Too many non-empty fields for 'movie not found' rows"

def test_runtime_outliers_reasonable():
    movies = pd.read_csv(MOVIES_P)
    runtimes = pd.to_numeric(movies["runtime"], errors="coerce").dropna()
    upper = runtimes.quantile(0.999)
    assert upper < 600, f"Runtime outlier too extreme: {upper}"
#numeric bounds for TMDB numeric fields
def test_tmdb_ids_and_imdb_ids_parseable_when_present():
    movies = pd.read_csv(MOVIES_P, dtype=str)

    # Exclude "movie not found" rows entirely
    valid_rows = ~movies["message"].fillna("").str.contains("not found", case=False)

    present_tmdb = valid_rows & movies["tmdb_id"].notna() & movies["tmdb_id"].astype(str).str.strip().ne("")
    if present_tmdb.any():
        tmdb_vals = movies.loc[present_tmdb, "tmdb_id"].astype(str)
        coerced = pd.to_numeric(tmdb_vals, errors="coerce")
        valid_fraction = coerced.notna().mean()
        assert valid_fraction > 0.95, f"Only {valid_fraction:.2%} of tmdb_id values are numeric"


def test_timestamps_parseable_fraction():
    df = pd.read_csv(RATINGS_P)
    ts = pd.to_datetime(df["timestamp"], errors="coerce")
    valid_fraction = ts.notna().mean()
    assert valid_fraction > 0.97, f"Only {valid_fraction:.2%} of timestamps parsed correctly"

#see if entires comply with average
def test_votecount_vs_voteaverage_relationship():
    movies = pd.read_csv(MOVIES_P)
    if "vote_count" in movies.columns and "vote_average" in movies.columns:
        vc = pd.to_numeric(movies["vote_count"], errors="coerce").fillna(0)
        va = pd.to_numeric(movies["vote_average"], errors="coerce").fillna(0)
        # If vote_count == 0, often vote_average will be 0.0 in this dataset; check consistency
        zero_vote_mask = vc == 0
        if zero_vote_mask.any():
            assert (va[zero_vote_mask] == 0.0).all(), "Found movies with vote_count==0 but non-zero vote_average"
        # For movies with many votes, average should be within 0-10
        many_votes = vc > 100
        if many_votes.any():
            assert va[many_votes].between(0, 10).all(), "vote_average out of 0-10 for high-vote movies"
# valid ages for users
def test_user_ages_reasonable_fraction():
    users = pd.read_csv(USERS_P)
    ages = pd.to_numeric(users["age"], errors="coerce")
    valid_fraction = ages.between(10, 100).mean()
    assert valid_fraction > 0.95, f"Only {valid_fraction:.2%} of ages in 10–100 range"

