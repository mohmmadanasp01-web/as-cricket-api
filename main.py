
import os
import time
import logging
import requests

from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Optional

from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware

# ==================================================
# AS CRICKET API 6.0
# ==================================================

app = FastAPI(
    title="AS Cricket API 6.0",
    description="AS Cricket - Live, Recent and Upcoming Matches",
    version="6.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("AS_CRICKET")

# ==================================================
# CONFIG
# ==================================================

API_KEY = (
    os.getenv("SPORTS_API_KEY")
    or os.getenv("SPORTSSTATS_KEY")
)

BASE_URL = "https://api.bigballsdata.com/v1/cricket"

HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Accept": "application/json",
    "User-Agent": "AS-Cricket/6.0"
}

TIMEOUT = 20
CACHE = {}
CACHE_LOCK = Lock()

TEAMS = [
    {"name": "India", "flag": "🇮🇳"},
    {"name": "Pakistan", "flag": "🇵🇰"},
    {"name": "England", "flag": "🏴"},
    {"name": "Sri Lanka", "flag": "🇱🇰"},
    {"name": "New Zealand", "flag": "🇳🇿"},
    {"name": "Ireland", "flag": "🇮🇪"},
    {"name": "Zimbabwe", "flag": "🇿🇼"},
    {"name": "Bangladesh", "flag": "🇧🇩"},
    {"name": "Australia", "flag": "🇦🇺"},
    {"name": "Afghanistan", "flag": "🇦🇫"},
]

# ==================================================
# CACHE
# ==================================================

def cache_get(key):
    with CACHE_LOCK:
        item = CACHE.get(key)

        if not item:
            return None

        data, expiry = item

        if time.time() > expiry:
            CACHE.pop(key, None)
            return None

        return data


def cache_set(key, data, ttl=30):
    with CACHE_LOCK:
        CACHE[key] = (data, time.time() + ttl)


# ==================================================
# API REQUEST
# ==================================================

def api_get(path, params=None, ttl=30):

    if not API_KEY:
        raise HTTPException(
            status_code=500,
            detail="SPORTS_API_KEY environment variable is missing"
        )

    cache_key = path + str(sorted((params or {}).items()))

    cached = cache_get(cache_key)

    if cached is not None:
        return cached

    url = f"{BASE_URL}{path}"

    try:
        response = requests.get(
            url,
            headers=HEADERS,
            params=params or {},
            timeout=TIMEOUT
        )

        if response.status_code == 401:
            raise HTTPException(
                status_code=401,
                detail="Invalid or missing Big Ball API key"
            )

        if response.status_code == 403:
            raise HTTPException(
                status_code=403,
                detail="API plan does not allow this request"
            )

        if response.status_code == 429:
            raise HTTPException(
                status_code=429,
                detail="API request limit reached. Try again later."
            )

        response.raise_for_status()

        result = response.json()

        cache_set(cache_key, result, ttl)

        return result

    except HTTPException:
        raise

    except requests.Timeout:
        raise HTTPException(
            status_code=504,
            detail="Sports API request timed out"
        )

    except requests.RequestException as error:
        logger.error("API request failed: %s", error)

        raise HTTPException(
            status_code=502,
            detail="Sports API connection failed"
        )

    except ValueError:
        raise HTTPException(
            status_code=502,
            detail="Invalid JSON received from Sports API"
        )


# ==================================================
# DATA HELPERS
# ==================================================

def extract_data(response):

    if isinstance(response, list):
        return response

    if isinstance(response, dict):
        data = response.get("data", [])

        if isinstance(data, list):
            return data

        if isinstance(data, dict):
            return [data]

    return []


def team_name(value):

    if isinstance(value, dict):
        return (
            value.get("name")
            or value.get("team_name")
            or value.get("short_name")
            or "Unknown"
        )

    return str(value or "Unknown")


def get_teams(match):

    home = team_name(
        match.get("home")
        or match.get("home_team")
    )

    away = team_name(
        match.get("away")
        or match.get("away_team")
    )

    return home, away


def get_status(match):

    return str(
        match.get("status")
        or match.get("state")
        or match.get("match_status")
        or ""
    ).lower().strip()


def get_match_date(match):

    return (
        match.get("date")
        or match.get("start_time")
        or match.get("scheduled_at")
        or match.get("datetime")
        or ""
    )


def get_score(match):

    score = match.get("score") or {}

    if not isinstance(score, dict):
        score = {}

    home_score = (
        score.get("home")
        or match.get("home_score")
        or match.get("home_runs")
    )

    away_score = (
        score.get("away")
        or match.get("away_score")
        or match.get("away_runs")
    )

    return home_score, away_score


def normalize_match(match):

    home, away = get_teams(match)
    home_score, away_score = get_score(match)

    result = dict(match)

    result["id"] = (
        match.get("id")
        or match.get("match_id")
        or match.get("code")
        or ""
    )

    result["home"] = home
    result["away"] = away

    result["home_score"] = home_score
    result["away_score"] = away_score

    result["date"] = get_match_date(match)
    result["status"] = get_status(match)

    result["venue"] = (
        match.get("venue")
        or match.get("ground")
        or ""
    )

    result["league"] = (
        match.get("league")
        or match.get("series")
        or match.get("competition")
        or ""
    )

    return result


def filter_team(matches, team):

    if not team or team.lower() == "all":
        return matches

    selected = team.lower().strip()

    output = []

    for match in matches:

        home, away = get_teams(match)

        if (
            selected in home.lower()
            or selected in away.lower()
        ):
            output.append(match)

    return output


def status_matches(match, category):

    status = get_status(match)

    if category == "live":
        return any(word in status for word in [
            "live",
            "in progress",
            "in_progress",
            "innings"
        ])

    if category == "recent":
        return any(word in status for word in [
            "finished",
            "complete",
            "completed",
            "result",
            "abandoned"
        ])

    if category == "upcoming":
        return any(word in status for word in [
            "scheduled",
            "upcoming",
            "not started",
            "fixture",
            "preview"
        ])

    return False


# ==================================================
# MATCH FETCHER
# ==================================================

def fetch_matches(category="live", limit=100):

    response = api_get(
        "/matches",
        params={
            "limit": limit,
            "status": category
        },
        ttl=30 if category == "live" else 120
    )

    return extract_data(response)


def build_match_response(team, category, limit=100):

    try:
        raw_matches = fetch_matches(category, limit)

        matches = [
            normalize_match(match)
            for match in raw_matches
            if isinstance(match, dict)
        ]

        matches = [
            match for match in matches
            if status_matches(match, category)
        ]

        matches = filter_team(matches, team)

        return {
            "success": True,
            "team": team,
            "category": category,
            "data": matches,
            "total": len(matches),
            "provider": "Big Ball Sports API"
        }

    except HTTPException:
        raise

    except Exception as error:
        logger.exception("Match processing failed")

        raise HTTPException(
            status_code=500,
            detail=str(error)
        )


# ==================================================
# HOME
# ==================================================

@app.get("/")
def home():

    return {
        "success": True,
        "assistant": "AS Cricket",
        "version": "6.0",
        "status": "Online",
        "provider": "Big Ball Sports API"
    }


# ==================================================
# LIVE MATCHES
# ==================================================

@app.get("/live")
def live_matches(
    team: str = Query(default="all"),
    limit: int = Query(default=100, ge=1, le=200)
):

    return build_match_response(
        team,
        "live",
        limit
    )


# ==================================================
# RECENT MATCHES
# ==================================================

@app.get("/recent")
def recent_matches(
    team: str = Query(default="all"),
    days: int = Query(default=2, ge=1, le=365),
    limit: int = Query(default=100, ge=1, le=200)
):

    result = build_match_response(
        team,
        "recent",
        limit
    )

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    filtered = []

    for match in result["data"]:

        date_text = match.get("date")

        try:
            match_date = datetime.fromisoformat(
                str(date_text).replace("Z", "+00:00")
            )

            if match_date.tzinfo is None:
                match_date = match_date.replace(
                    tzinfo=timezone.utc
                )

            if match_date >= cutoff:
                filtered.append(match)

        except (ValueError, TypeError):
            continue

    result["data"] = filtered
    result["total"] = len(filtered)
    result["days"] = days

    return result


# ==================================================
# UPCOMING MATCHES
# ==================================================

@app.get("/upcoming")
def upcoming_matches(
    team: str = Query(default="all"),
    days: int = Query(default=30, ge=1, le=365),
    limit: int = Query(default=100, ge=1, le=200)
):

    result = build_match_response(
        team,
        "upcoming",
        limit
    )

    now = datetime.now(timezone.utc)
    cutoff = now + timedelta(days=days)

    filtered = []

    for match in result["data"]:

        date_text = match.get("date")

        try:
            match_date = datetime.fromisoformat(
                str(date_text).replace("Z", "+00:00")
            )

            if match_date.tzinfo is None:
                match_date = match_date.replace(
                    tzinfo=timezone.utc
                )

            if now <= match_date <= cutoff:
                filtered.append(match)

        except (ValueError, TypeError):
            continue

    result["data"] = filtered
    result["total"] = len(filtered)
    result["days"] = days

    return result


# ==================================================
# TEAMS
# ==================================================

@app.get("/teams")
def get_teams_list():

    return {
        "success": True,
        "total": len(TEAMS),
        "data": TEAMS
    }


# ==================================================
# MATCH DETAILS
# ==================================================

@app.get("/match/{match_id}")
def match_details(match_id: str):

    if not match_id.strip():
        raise HTTPException(
            status_code=400,
            detail="Match ID is required"
        )

    result = api_get(
        f"/matches/{match_id}",
        ttl=30
    )

    data = result.get("data", result)

    if isinstance(data, dict):
        data = normalize_match(data)

    return {
        "success": True,
        "data": data
    }


# ==================================================
# SCORECARD
# ==================================================

@app.get("/scorecard/{match_id}")
def match_scorecard(match_id: str):

    result = api_get(
        f"/matches/{match_id}/scorecard",
        ttl=60
    )

    return {
        "success": True,
        "match_id": match_id,
        "data": result.get("data", result),
        "meta": result.get("meta", {})
    }


# ==================================================
# LIVE MATCH STATE
# ==================================================

@app.get("/state/{match_id}")
def match_state(match_id: str):

    result = api_get(
        f"/matches/{match_id}/state",
        ttl=15
    )

    return {
        "success": True,
        "match_id": match_id,
        "data": result.get("data", result),
        "meta": result.get("meta", {})
    }


# ==================================================
# SERIES
# ==================================================

@app.get("/series")
def get_series():

    result = api_get(
        "/series",
        ttl=600
    )

    return {
        "success": True,
        "data": extract_data(result),
        "total": len(extract_data(result))
    }


# ==================================================
# HEALTH CHECK
# ==================================================

@app.get("/health")
def health():

    return {
        "success": True,
        "status": "healthy",
        "service": "AS Cricket API",
        "version": "6.0"
    }
