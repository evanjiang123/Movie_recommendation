# Team 2

Members: Élodie Côté-Gauthier, Daria Vorsina, Ziling Cheng, Sarah Al Taleb, Evan Jiang

Movie Recommendation System

This repository contains a collaborative filtering–based movie recommender system. The project demonstrates training, evaluation, and deployment of recommendation models using the Surprise library

TEAM-2/
│
├── data/                       # Raw input data (CSV files)
│   ├── explicit_ratings_from_kafka.csv   # User–movie rating interactions
│   ├── movies.csv                        # Metadata for movies
│   └── users.csv                         # Metadata for users
│
├── models/                     # Saved model artifacts
    |
│   └── svd_model.pkl           # Trained SVD model
│
├── recommender/                   # Training and preprocessing scripts
│   ├── collaborative_filtering.py        # Model training (SVD, KNN-based CF)
│   ├── get_user_movie_interaction.py     # Extracts user–movie interaction data
│   └── app.py                             # Main application / API entry point
│
├── Dockerfile                  # Containerization for reproducibility
├── README.md                   # Project documentation (this file)
├── requirements.txt            # Python dependencies
└── workflow.md                 # High-level description of project workflow
