# Team 2

Members: Élodie Côté-Gauthier, Daria Vorsina, Ziling Cheng, Sarah Al Taleb, Evan Jiang

## Movie Recommendation System

This repository contains a collaborative filtering–based movie recommender system. The project demonstrates training, evaluation, and deployment of recommendation models using the Surprise library

### Project Structure  
```text
TEAM-2/
│
├── data/                       
│   ├── explicit_ratings_from_kafka.csv   # User ratings
│   ├── movies.csv                        # Movie metadata
│   └── users.csv                         # User metadata
│
├── models/                     
│   └── svd_model.pkl                     # Trained model, knn is too large to upload on gitlab
│
├── recommender/                
│   ├── collaborative_filtering.py        # CF models (SVD, KNN)
│   ├── get_user_movie_interaction.py     # User–movie interactions
│   └── app.py                            # Main app entry point
│
├── Dockerfile                  
├── README.md                   
├── requirements.txt            
└── workflow.md    