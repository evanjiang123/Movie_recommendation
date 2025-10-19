# Testing training data for User-item interaction matrix correctness, completeness, no missing values, duplicate/aggregation handling
import pandas as pd
import json
import subprocess
from types import SimpleNamespace
from pathlib import Path
import sys, os
<<<<<<< HEAD
#sys.path.append(os.path.dirname(os.path.dirname(__file__)))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
=======

root_dir = os.path.dirname(os.path.dirname(__file__))
scripts_dir = os.path.join(root_dir, "scripts")
sys.path.extend([root_dir, scripts_dir])

>>>>>>> 4f7d50b (changed file path used so tests can run)
import get_user_movie_interaction as get_interaction
#from get_user_movie_interaction import get_user_info


# Helper to simulate subprocess.CompletedProcess returned by subprocess.run(...)
def completed_process(stdout_str="{}"):
    return SimpleNamespace(stdout=stdout_str)

#successful curl call returning JSON
def test_success_get_user(monkeypatch):
    fake_json = {"user_id": 20002, "name": "Alex", "age": 66}
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: completed_process(json.dumps(fake_json)))
    out = get_interaction.get_user_info(20002)
    assert isinstance(out, dict)
    assert out.get("name") == "Alex"
    assert out.get("age") == 66

 # curl failure, raising CalledProcessError
 # should return empty dict
def test_fail_get_user(monkeypatch):
    def raise_called(*args, **kwargs):
        raise subprocess.CalledProcessError(1, cmd="curl")
    monkeypatch.setattr(subprocess, "run", raise_called)
    out = get_interaction.get_user_info(99999)
    assert out == {}

# retrieving movie info
#test success and failure - in case of invalid json
def test_success_fail_get_movie(monkeypatch):
    fake_movie = {"movie_id": 1001, "title": "Shrek"}
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: completed_process(json.dumps(fake_movie)))
    m = get_interaction.get_movie_info(10)
    assert m["title"] == "Shrek"

    # case of invalid JSON
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: completed_process("not-a-json"))
    m2 = get_interaction.get_movie_info(10)
    assert m2 == {}
#monkeypatch = pytest fixture used to temporarily replace attributes
def test_build_users_and_movies_csvs(tmp_path, monkeypatch):
    
    # get_interaction.get_user_info and get_movie_info to dicts
    #define stubs based on schema
    #user info looks like this: user_id,age,occupation,gender
    def user_stub(user_id):
        return {
        "user_id": user_id,
        "age": 30,
        "occupation": "homemaker",
        "gender": "M"
    }
    #movie info looks like this:
    # message,id,tmdb_id,imdb_id,title,original_title,adult,belongs_to_collection,
    #budget,genres,homepage,original_language,overview,popularity,poster_path,
    #production_companies,production_countries,release_date,revenue,runtime,
    #spoken_languages,status,vote_average,vote_count,movie_id
    def movie_stub(movie_id):
        # simulate TMDB response
        if movie_id==11:
            return {
                "message": "",
                "id": movie_id,
                "tmdb_id": movie_id,
                "imdb_id": f"tt{str(movie_id)[-4:]}",
                "title": f"movie_{movie_id}",
                "original_title": f"movie_{movie_id}",
                "adult": False,
                "belongs_to_collection": "",
                "budget": 10000000,
                "genres": "Sci-Fi, Thriller",
                "homepage": "",
                "original_language": "en",
                "overview": f"Overview for {movie_id}",
                "popularity": 8.8,
                "poster_path": f"/poster_{movie_id}.jpg",
                "production_companies": "Fake Studio",
                "production_countries": "USA",
                "release_date": "2010-07-16",
                "revenue": 800000000,
                "runtime": 148,
                "spoken_languages": "English",
                "status": "Released",
                "vote_average": 8.5,
                "vote_count": 20000,
                "movie_id": movie_id
            }
        else:
            return {
                "message": "movie not found",
                "id": "",
                "tmdb_id": "",
                "imdb_id": "",
                "title": "",
                "original_title": "",
                "adult": "",
                "belongs_to_collection": "",
                "budget": "",
                "genres": "",
                "homepage": "",
                "original_language": "",
                "overview": "",
                "popularity": "",
                "poster_path": "",
                "production_companies": "",
                "production_countries": "",
                "release_date": "",
                "revenue": "",
                "runtime": "",
                "spoken_languages": "",
                "status": "",
                "vote_average": "",
                "vote_count": "",
                "movie_id": movie_id
            }

    monkeypatch.setattr(get_interaction, "get_user_info", user_stub)
    monkeypatch.setattr(get_interaction, "get_movie_info", movie_stub)

    # simulate the script logic
    df = get_interaction.pd.read_csv("explicit_ratings_from_kafka.csv")
    
    user_info_df = pd.DataFrame([get_interaction.get_user_info(uid) for uid in df["user_id"]])
    users_out = tmp_path/"users.csv"
    user_info_df.to_csv(users_out, index=False)

    movie_info_df = pd.DataFrame([get_interaction.get_movie_info(mid) for mid in df["movie_id"]])
    movies_out = tmp_path / "movies.csv"
    movie_info_df.to_csv(movies_out, index=False)

    # read and assert consistency
    read_users = pd.read_csv(users_out)
    read_movies = pd.read_csv(movies_out)

    expected_user_cols = ["user_id", "age", "occupation", "gender"]
    assert set(read_users.columns) == set(expected_user_cols), \
        f"users.csv columns mismatch: expected {expected_user_cols}, got {list(read_users.columns)}"

    expected_movie_cols = [
        "message", "id", "tmdb_id", "imdb_id", "title", "original_title", "adult",
        "belongs_to_collection", "budget", "genres", "homepage", "original_language",
        "overview", "popularity", "poster_path", "production_companies",
        "production_countries", "release_date", "revenue", "runtime",
        "spoken_languages", "status", "vote_average", "vote_count", "movie_id"
    ]
    assert set(read_movies.columns) == set(expected_movie_cols), \
        f"movies.csv columns mismatch: expected {expected_movie_cols}, got {list(read_movies.columns)}"
