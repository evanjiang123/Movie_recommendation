FROM python:3.10

# the container working directory
WORKDIR /app 
ENV PYTHONPATH=/app

# For the healthcheck
RUN apt-get update && apt-get install -y curl ca-certificates

# get the requirements
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY explicit_ratings_from_kafka.csv .
#make csv data files visible to container
COPY movies.csv .
COPY users.csv .

# app code and the model
COPY *.py ./
COPY app.py ./
COPY svd_model.pkl ./  
# make tests directory visible to container
COPY tests/ /app/tests/

# the port 8080
EXPOSE 8080 

# tell docker how to tell if the container is healthy
# check every 30 sec, fail if takes more than 5 sec, try 3 times and if it all fails, then make the container unhealthy
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD curl -fsS http://127.0.0.1:8080/health || exit 1

# run Flask dev server
CMD ["python", "app.py"]

