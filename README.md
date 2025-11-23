# Team 2

Members: Élodie Côté-Gauthier, Daria Vorsina, Ziling Cheng, Sarah Al Taleb, Evan Jiang


## Movie Recommendation System Project Overview

This repository contains a collaborative filtering–based movie recommender system. The project demonstrates training, evaluation, and deployment of recommendation models using the Surprise library.

We containerize the inference service with Docker.

## Project Structure

- **data/** – Contains extracted datasets (`explicit_ratings_from_kafka.csv`, `users.csv`, `movies.csv`).
- **models/** – Stores trained recommendation models (`svd_model.pkl`).
- **monitoring/** – Includes Grafana, Prometheus, alert configurations for online evaluation and system metrics.
- **reports/** – Contains milestone reports.
- **scripts/** – Scripts for model training, offline and online evaluation.
- **tests/** – Data quality and integration tests.
- **app.py** – Flask inference API for movie recommendations.
- **Dockerfile** – Builds containerized deployment environment.
- **requirements.txt** – Lists Python dependencies.


## To get started
- Clone the repository:
``` bash
    git clone https://gitlab.cs.mcgill.ca/comp585_2025f/team-2
    cd team-2
```
- Set up:
```bash
# Build the Docker image
docker build -t comp585-recommender:m2 .
```

- Set pre-push hook locally to run tests automatically before pushing:
```bash
    ./scripts/setup-hooks.sh
```

## Start recommender service inside Docker container with:
```bash 
docker run -p 8080:8080 comp585-recommender:m2
```
- Open in browser or run commands:

 To do a health check on the container, and obtain a recommendation:

## Get Recommendations
```bash
curl http://fall2025-comp585-2.cs.mcgill.ca:8080/recommend/{USER-ID}
```
Or
## Health check
curl http://fall2025-comp585-2.cs.mcgill.ca:8080/health

# Run all tests inside the container
```bash
docker run --rm comp585-recommender:m2 pytest -q tests/
```

## Automated retraining & deployment

Use the orchestration script to pull new Kafka ratings, retrain SVD, run offline evaluation, and (optionally) deploy a canary release automatically:

```bash
# Dry-run (prints the steps without executing)
python scripts/automate_release.py

# Execute the full pipeline with health-checked canary deployment
python scripts/automate_release.py --execute --append-data
```

Key options:

- `--skip-ingest` – leave existing `data/explicit_ratings_from_kafka.csv` untouched.
- `--skip-deploy` – stop after evaluation (useful for CI checks).
- `--rmse-max`, `--precision-min`, etc. – gate releases on offline metrics.
- `--release-log reports/release_history.jsonl` – JSONL log of successful and aborted releases.

The script builds a timestamped Docker image, runs a canary container on port `18080`, polls `/health`, and only replaces the stable container if health checks succeed. Schedule the same command (with `--execute`) via cron or CI to satisfy the “every 3 days” automated update requirement.
