from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import json
import os

app = FastAPI()

DATA_PATH = os.path.join(os.path.dirname(__file__), 'sample_data', 'bookings.sample.json')

@app.get('/ollama/bookings')
def get_bookings():
    with open(DATA_PATH, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return JSONResponse(content=data)

@app.post('/ollama/bookings')
def post_bookings(request: Request):
    body = request.json()
    with open(DATA_PATH, 'w', encoding='utf-8') as f:
        json.dump(body, f, indent=2)
    return {"status": "success", "message": "Bookings updated."}
