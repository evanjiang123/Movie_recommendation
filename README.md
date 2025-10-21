# Team 2

Members: Élodie Côté-Gauthier, Daria Vorsina, Ziling Cheng, Sarah Al Taleb, Evan Jiang

## Movie Recommendation System

This repository contains a collaborative filtering–based movie recommender system. The project demonstrates training, evaluation, and deployment of recommendation models using the Surprise library


We containerize the inference service with Docker. To do a health check on the container, and obtain a recommendation:

curl http://fall2025-comp585-2.cs.mcgill.ca:8080/health
curl http://fall2025-comp585-2.cs.mcgill.ca:8080/recommend/{USER-ID}


## To get started
- Clone the repository
- Install the pre-push hook to run tests automatically before pushing:
    ./scripts/setup-hooks.sh
