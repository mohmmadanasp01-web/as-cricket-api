
import os
import requests
from datetime import datetime, timedelta, timezone
from fastapi import FastAPI, HTTPException, Query

app = FastAPI(title="AS Cricket API 2.0")

API_KEY = os.getenv("SPORTSSTATS_KEY")
BASE = "https://api.sportstatsapi.com/api/v1/cricket"

HEADERS = {
    "Authorization": f"Bearer {API_KEY}"
}

TEAMS = [
    "India", "Australia", "England", "Pakistan",
    "New Zealand", "South Africa", "Sri Lanka",
    "Bangladesh", "Afghanistan", "West Indies",
    "Ireland", "Zimbabwe"
]


def api_get(endpoint, params=None):
    if not API_KEY:
        raise HTTPException(500, "API key missing")

    try:
        r = requests.get(
            f"{BASE}/{endpoint}",
            headers=HEADERS,
            params=params,
            timeout=20
        )
        r.raise_for_status()
        return r.json()

    except requests.RequestException as e:
        raise HTTPException(502, str(e))


@app.get("/")
def home():
    return {
        "app": "AS Cricket",
        "version": "2.0",
        "status": "Online"
    }


def get_team_id(team_name):
    result = api_get(
        "teams",
        {"q": team_name, "limit": 100}
    )

    teams = result.get("data", [])

    for team in teams:
        if team.get("name", "").lower() == team_name.lower():
            return team.get("id")

    raise HTTPException(
        404,
        f"Team not found: {team_name}"
    )


def get_team_matches(team_name, start, end):
    team_id = get_team_id(team_name)

    result = api_get(
        "matches",
        {
            "team_id": team_id,
            "date_from": start.strftime("%Y-%m-%d"),
            "date_to": end.strftime("%Y-%m-%d"),
            "limit": 100,
            "order": "desc"
        }
    )

    return result


@app.get("/teams")
def all_teams():
    return {
        "success": True,
        "teams": TEAMS
    }


@app.get("/live")
def live_matches(team: str = Query(default="")):
    result = api_get("matches/live")
    matches = result.get("data", [])

    if team:
        matches = [
            m for m in matches
            if team.lower() in (
                (m.get("home_team") or {}).get("name", "").lower()
            ) or team.lower() in (
                (m.get("away_team") or {}).get("name", "").lower()
            )
        ]

    return {
        "success": True,
        "category": "live",
        "data": matches,
        "total": len(matches),
        "attribution": result.get("attribution", "")
    }


@app.get("/recent")
def recent_matches(
    team: str = Query(default="India"),
    days: int = Query(default=2, ge=1, le=7)
):
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=days)

    result = get_team_matches(team, start, now)

    return {
        "success": True,
        "team": team,
        "category": "recent",
        "data": result.get("data", []),
        "total": len(result.get("data", [])),
        "attribution": result.get("attribution", "")
    }


@app.get("/upcoming")
def upcoming_matches(
    team: str = Query(default="India"),
    days: int = Query(default=30, ge=1, le=90)
):
    now = datetime.now(timezone.utc)
    end = now + timedelta(days=days)

    result = get_team_matches(team, now, end)

    return {
        "success": True,
        "team": team,
        "category": "upcoming",
        "data": result.get("data", []),
        "total": len(result.get("data", [])),
        "attribution": result.get("attribution", "")
    }
