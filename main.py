
import os
import requests
from fastapi import FastAPI, HTTPException

app = FastAPI(title="AS Cricket API")

SPORTSSTATS_KEY = os.getenv("SPORTSSTATS_KEY")

@app.get("/")
def home():
    return {
        "app": "AS Cricket",
        "status": "Online"
    }

@app.get("/live")
def live_matches():
    if not SPORTSSTATS_KEY:
        raise HTTPException(
            status_code=500,
            detail="API key is not configured"
        )

    url = "https://api.sportstatsapi.com/api/v1/cricket/matches/live"

    try:
        response = requests.get(
            url,
            headers={
                "Authorization": f"Bearer {SPORTSSTATS_KEY}"
            },
            timeout=20
        )

        response.raise_for_status()
        return response.json()

    except requests.RequestException:
        raise HTTPException(
            status_code=502,
            detail="Cricket API request failed"
        )
