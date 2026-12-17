
import os
import requests
from datetime import datetime, timedelta, timezone
from fastapi import FastAPI, HTTPException, Query

app = FastAPI(title="AS Cricket API")

SPORTSSTATS_KEY = os.getenv("SPORTSSTATS_KEY")

BASE_URL = "https://api.sportstatsapi.com/api/v1/cricket"


@app.get("/")
def home():
    return {
        "app": "AS Cricket",
        "status": "Online",
        "version": "2.0"
    }


def get_api_data(endpoint, params=None):
    if not SPORTSSTATS_KEY:
        raise HTTPException(
            status_code=500,
            detail="API key is not configured"
        )

    try:
        response = requests.get(
            f"{BASE_URL}/{endpoint}",
            headers={
                "Authorization": f"Bearer {SPORTSSTATS_KEY}"
            },
            params=params,
            timeout=20
        )

        response.raise_for_status()
        return response.json()

    except requests.RequestException as e:
        raise HTTPException(
            status_code=502,
            detail=f"Cricket API request failed: {str(e)}"
        )


@app.get("/live")
def live_matches():
    return get_api_data("matches/live")


def parse_date(match):
    date_value = (
        match.get("start_at")
        or match.get("start_date")
        or match.get("start_time")
    )

    if not date_value:
        return None

    try:
        date_value = date_value.replace("Z", "+00:00")
        parsed = datetime.fromisoformat(date_value)

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return parsed.astimezone(timezone.utc)

    except (ValueError, TypeError):
        return None


def is_india_match(match):
    india_names = {
        "india",
        "india women",
        "india a",
        "india women a",
        "india u19",
        "india u-19",
        "india under-19"
    }

    home = match.get("home_team") or {}
    away = match.get("away_team") or {}

    home_name = home.get("name", "").strip().lower()
    away_name = away.get("name", "").strip().lower()

    return (
        home_name in india_names
        or away_name in india_names
    )


def get_matches_between(start, end):
    result = get_api_data(
        "matches",
        params={
            "date_from": start.strftime("%Y-%m-%d"),
            "date_to": end.strftime("%Y-%m-%d"),
            "limit": 100,
            "order": "desc"
        }
    )

    if not isinstance(result, dict):
        raise HTTPException(
            status_code=502,
            detail="Invalid cricket API response"
        )

    matches = result.get("data", [])

    if not isinstance(matches, list):
        raise HTTPException(
            status_code=502,
            detail="Invalid match data"
        )

    return result, matches


@app.get("/recent")
def recent_matches(
    days: int = Query(default=2, ge=1, le=7)
):
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=days)

    result, matches = get_matches_between(start, now)

    filtered = []

    for match in matches:
        match_date = parse_date(match)

        if (
            match_date
            and start <= match_date <= now
            and is_india_match(match)
        ):
            filtered.append(match)

    return {
        "success": True,
        "category": "recent",
        "team": "India",
        "data": filtered,
        "total": len(filtered),
        "attribution": result.get("attribution", "")
    }


@app.get("/upcoming")
def upcoming_matches(
    days: int = Query(default=30, ge=1, le=90)
):
    now = datetime.now(timezone.utc)
    end = now + timedelta(days=days)

    result, matches = get_matches_between(now, end)

    filtered = []

    for match in matches:
        match_date = parse_date(match)

        if (
            match_date
            and now < match_date <= end
            and is_india_match(match)
        ):
            filtered.append(match)

    filtered.sort(
        key=lambda m: parse_date(m) or end
    )

    return {
        "success": True,
        "category": "upcoming",
        "team": "India",
        "data": filtered,
        "total": len(filtered),
        "attribution": result.get("attribution", "")
    }

