from flask import Flask
import requests

app = Flask(__name__)

# Load trained model

@app.route("/recommend/<int:user_id>")
def recommend(user_id):

    try:
        user_response = requests.get(f'http://fall2025-comp585.cs.mcgill.ca:8080/user/{user_id}', timeout=5)

        if user_response.status_code == 200:
            user_data = user_response.json()

            if 'user_id' in user_data:
                movie_ids = [1034, 2045, 3021]   # Change this to ask trained model for recommendations
                return ','.join(map(str, movie_ids))
            
            elif 'message' in user_data:
                return user_data['message']

        return "Error!"
        
    except Exception as e:
        return "Error!"


@app.route("/health")
def health_check():
    return "Service is running!"

@app.route("/")
def home():
    return "Movie Recommendation Service - Use /recommend/user_id"

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080, debug=False)