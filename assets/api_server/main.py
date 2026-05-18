import uvicorn
import os
import json
import random
import string
import boto3

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, HttpUrl

HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8080"))
FILE_PATH = os.environ.get("FILE_PATH", "urls.json")
SHORT_CODE_LENGTH = int(os.environ.get("SHORT_CODE_LENGTH", "6"))

app = FastAPI(title="URL Shortener", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# pydantic model for request body
class URLRequest(BaseModel):
    url: HttpUrl
# Helper function to generate a random short code
def load_urls() -> dict:
    if not os.path.exists(FILE_PATH):
        return {}
    try:
        with open(FILE_PATH, "r") as f:
            return json.load(f)
    except json.JSONDecodeError:
        return {}

def save_urls(urls: dict) -> None:
    parent = os.path.dirname(FILE_PATH)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(FILE_PATH, "w") as f:
        json.dump(urls, f, indent=2)


def generate_id(existing: dict) -> str:
    while True:
        code = "".join(random.choices(string.ascii_letters + string.digits, k=SHORT_CODE_LENGTH))
        if code not in existing:
            return code
# Endpoints

@app.get("/health")
def root():
    return {
        "status": "healthy"
    }

@app.get("/hello")
def root():
    return {"message": "Welcome to the Simple URL shortener server!"}

@app.post("/shorten")
def shorten(body: URLRequest, request: Request):
    urls = load_urls()
    short_id = generate_id(urls)
    urls[short_id] = str(body.url)
    save_urls(urls)

    base_url = str(request.base_url).rstrip("/")
    short_url = f"{base_url}/{short_id}"

    return {"short_id": short_id, "short_url": short_url}
   

@app.get("/expand/{short_id}")
def expand(short_id: str):
    urls = load_urls()
    if short_id not in urls:
        raise HTTPException(status_code=404, detail="Short URL not found")
    return {"short_id": short_id, "original_url": urls[short_id]}


@app.delete("/delete/{short_id}")
def delete(short_id: str):
    urls = load_urls()
    if short_id not in urls:
        raise HTTPException(status_code=404, detail="Short URL not found")
    del urls[short_id]
    save_urls(urls)
    return {"message": f"{short_id} deleted"}

@app.post("/monitor")
def trigger_monitor():
    
    ecs_client = boto3.client("ecs", region_name=os.environ.get("AWS_REGION", "eu-west-1"))
    
    response = ecs_client.run_task(
        cluster=os.environ["CLUSTER_NAME"],
        taskDefinition=os.environ["MONITORING_TASK_DEF_ARN"],
        launchType="EC2",
        count=1,
    )
    
    # response['tasks'] is a list of started tasks
    if response.get("failures"):
        return {"status": "error", "details": response["failures"]}
    
    task_arn = response["tasks"][0]["taskArn"]
    return {"status": "monitoring task launched", "task_arn": task_arn}
if __name__ == "__main__":
    uvicorn.run(app, host=HOST, port=PORT)
