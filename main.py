
import os
import re
import requests
from datetime import datetime, timedelta, timezone
from fastapi import FastAPI, HTTPException, Query

app = FastAPI(title="AS Cricket API 3.0")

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
            timeout=25
        )
        r.raise_for_status()
        return r.json()

    except requests.RequestException as e:
        raise HTTPException(502, str(e))


def normalize(value):
    return re.sub(
        r"[^a-z0-9]+",
        " ",
        str(value or "").lower()
    ).strip()


def get_team_name(value):
    if isinstance(value, dict):
        return (
            value.get("display_name")
            or value.get("name")
            or value.get("team_name")
            or ""
        )

    if isinstance(value, str):
        return value

    return ""


def is_mens_match(match):
    """
    Reject women's, girls and youth matches.
    """

    words = []

    def scan(obj):
        if isinstance(obj, dict):
            for key, value in obj.items():
                if isinstance(value, str):
                    words.append(value)
                elif isinstance(value, (dict, list)):
                    scan(value)

        elif isinstance(obj, list):
            for item in obj:
                scan(item)

    scan(match)

    text = normalize(" ".join(words))

    excluded = [
        "women",
        "woman",
        "female",
        "girls",
        "girl",
        "under 19",
        "u19",
        "u 19",
        "youth"
    ]

    for word in excluded:
        if word in text:
            return False

    return True


def belongs_to_team(match, team_name):
    home = normalize(get_team_name(match.get("home_team")))
    away = normalize(get_team_name(match.get("away_team")))

    target = normalize(team_name)

    allowed_names = [
        target,
        target + " men"
    ]

    return home in allowed_names or away in allowed_names


def filter_matches(matches, team_name):
    filtered = []

    for match in matches:
        if not isinstance(match, dict):
            continue

        if not belongs_to_team(match, team_name):
            continue

        if not is_mens_match(match):
            continue

        filtered.append(match)

    return filtered


@app.get("/")
def home():
    return {
        "app": "AS Cricket",
        "version": "3.0",
        "status": "Online",
        "category": "Men's Cricket Only"
    }


def get_team_id(team_name):
    result = api_get(
        "teams",
        {"q": team_name, "limit": 100}
    )

    teams = result.get("data", [])

    for team in teams:
        name = normalize(team.get("name", ""))

        if name in [
            normalize(team_name),
            normalize(team_name + " Men")
        ]:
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

    matches = result.get("data", [])

    return filter_matches(matches, team_name), result


@app.get("/teams")
def all_teams():
    return {
        "success": True,
        "teams": TEAMS
    }


@app.get("/live")
def live_matches(team: str = Query(default="India")):
    result = api_get("matches/live")
    matches = result.get("data", [])

    matches = filter_matches(matches, team)

    return {
        "success": True,
        "team": team,
        "category": "live",
        "type": "men",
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

    matches, result = get_team_matches(team, start, now)

    return {
        "success": True,
        "team": team,
        "category": "recent",
        "type": "men",
        "data": matches,
        "total": len(matches),
        "attribution": result.get("attribution", "")
    }


@app.get("/upcoming")
def upcoming_matches(
    team: str = Query(default="India"),
    days: int = Query(default=30, ge=1, le=90)
):
    now = datetime.now(timezone.utc)
    end = now + timedelta(days=days)

    matches, result = get_team_matches(team, now, end)

    return {
        "success": True,
        "team": team,
        "category": "upcoming",
        "type": "men",
        "data": matches,
        "total": len(matches),
        "attribution": result.get("attribution", "")
    }
