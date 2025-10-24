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
