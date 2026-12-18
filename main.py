
import os
import time
import logging
import requests

from datetime import datetime, timedelta, timezone
from threading import Lock
from urllib.parse import quote

from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware

# =====================================================
# AS CRICKET API 7.0
# =====================================================

app = FastAPI(
    title="AS Cricket API 7.0",
    description="Live, Recent, Upcoming Cricket Matches",
    version="7.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("AS_CRICKET")

# =====================================================
# CONFIGURATION
# =====================================================

API_KEY = (
    os.getenv("SPORTS_API_KEY")
    or os.getenv("SPORTSSTATS_KEY")
)

BASE_URL = "https://api.bigballsdata.com/v1/cricket"

HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Accept": "application/json",
    "User-Agent": "AS-Cricket/7.0"
}

TIMEOUT = 25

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
    {"name": "Afghanistan", "flag": "🇦🇫"}
]

# =====================================================
# CACHE
# =====================================================

def cache_get(key):
    with CACHE_LOCK:
        item = CACHE.get(key)

        if item is None:
            return None

        data, expiry = item

        if time.time() >= expiry:
            CACHE.pop(key, None)
            return None

        return data


def cache_set(key, data, ttl=30):
    with CACHE_LOCK:
        CACHE[key] = (data, time.time() + ttl)


# =====================================================
# BIG BALL API REQUEST
# =====================================================

def api_get(path, params=None, ttl=30):

    if not API_KEY:
        raise HTTPException(
            status_code=500,
            detail="SPORTS_API_KEY is missing in Render Environment"
        )

    params = params or {}

    cache_key = path + str(sorted(params.items()))

    cached = cache_get(cache_key)

    if cached is not None:
        return cached

    url = BASE_URL + path

    try:
        response = requests.get(
            url,
            headers=HEADERS,
            params=params,
            timeout=TIMEOUT
        )

        if not response.ok:
            try:
                provider_body = response.json()
            except ValueError:
                provider_body = response.text[:1000]

            logger.error(
                "Provider error: status=%s body=%s",
                response.status_code,
                provider_body
            )

            if response.status_code in (401, 403, 429):
                raise HTTPException(
                    status_code=response.status_code,
                    detail={
                        "message": "Big Ball API rejected the request",
                        "provider_status": response.status_code,
                        "provider_response": provider_body
                    }
                )

            raise HTTPException(
                status_code=502,
                detail={
                    "message": "Big Ball API returned an error",
                    "provider_status": response.status_code,
                    "provider_response": provider_body
                }
            )

        result = response.json()

        cache_set(cache_key, result, ttl)

        return result

    except HTTPException:
        raise

    except requests.Timeout:
        logger.exception("Big Ball API timeout")

        raise HTTPException(
            status_code=504,
            detail="Big Ball API request timed out"
        )

    except requests.RequestException as error:
        logger.exception("Big Ball connection error")

        raise HTTPException(
            status_code=502,
            detail={
                "message": "Could not connect to Big Ball API",
                "error": str(error)
            }
        )

    except ValueError:
        raise HTTPException(
            status_code=502,
            detail="Big Ball API returned invalid JSON"
        )


# =====================================================
# RESPONSE HELPERS
# =====================================================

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


def get_team_name(value):

    if isinstance(value, dict):
        return (
            value.get("name")
            or value.get("team_name")
            or value.get("short_name")
            or "Unknown"
        )

    return str(value or "Unknown")


def get_match_date(match):
    return (
        match.get("date")
        or match.get("start_time")
        or match.get("scheduled_at")
        or match.get("datetime")
        or match.get("kickoff_utc")
        or match.get("kickoff")
        or ""
    )


def get_match_status(match):

    return str(
        match.get("status")
        or match.get("state")
        or match.get("match_status")
        or ""
    ).lower().strip()


def normalize_match(match):

    result = dict(match)

    home = get_team_name(
        match.get("home")
        or match.get("home_team")
    )

    away = get_team_name(
        match.get("away")
        or match.get("away_team")
    )

    score = match.get("score") or {}

    if not isinstance(score, dict):
        score = {}

    scores = match.get("scores") or {}

    if isinstance(scores, dict) and isinstance(
        scores.get("value"), dict
    ):
        scores = scores["value"]

    home_score = (
        score.get("home")
        or scores.get("home")
        or match.get("home_score")
    )

    away_score = (
        score.get("away")
        or scores.get("away")
        or match.get("away_score")
    )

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
    result["status"] = get_match_status(match)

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


# =====================================================
# DATE HELPERS
# =====================================================

def parse_date(value):

    if not value:
        return None

    try:
        parsed = datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return parsed

    except (ValueError, TypeError):
        return None


def date_range(start_date, end_date):

    return f"{start_date.isoformat()}:{end_date.isoformat()}"


# =====================================================
# TEAM FILTER
# =====================================================

def filter_team(matches, team):

    if not team or team.lower() == "all":
        return matches

    selected = team.lower().strip()

    output = []

    for match in matches:

        home = str(match.get("home", "")).lower()
        away = str(match.get("away", "")).lower()

        if selected in home or selected in away:
            output.append(match)

    return output


# =====================================================
# STATUS FILTER
# =====================================================

def is_live(match):

    status = get_match_status(match)

    keywords = [
        "live",
        "in progress",
        "in_progress",
        "in-progress",
        "innings break"
    ]

    return any(word in status for word in keywords)


def is_recent(match):

    status = get_match_status(match)

    keywords = [
        "finished",
        "complete",
        "completed",
        "result",
        "abandoned",
        "cancelled"
    ]

    return any(word in status for word in keywords)


def is_upcoming(match):

    status = get_match_status(match)

    keywords = [
        "scheduled",
        "upcoming",
        "not started",
        "not_started",
        "fixture",
        "preview"
    ]

    return any(word in status for word in keywords)


# =====================================================
# FETCH MATCHES USING DATE RANGE
# =====================================================

def fetch_matches(start_date, end_date, ttl=30):

    params = {
        "date": date_range(start_date, end_date),
        "limit": 200
    }

    response = api_get(
        "/matches",
        params=params,
        ttl=ttl
    )

    return extract_data(response)


# =====================================================
# LIVE MATCHES
# =====================================================

@app.get("/live")
def live_matches(
    team: str = Query(default="all"),
    limit: int = Query(default=100, ge=1, le=200)
):

    today = datetime.now(timezone.utc).date()

    start = today - timedelta(days=1)
    end = today + timedelta(days=1)

    raw = fetch_matches(start, end, ttl=20)

    matches = [
        normalize_match(m)
        for m in raw
        if isinstance(m, dict)
    ]

    matches = [m for m in matches if is_live(m)]

    matches = filter_team(matches, team)

    matches = matches[:limit]

    return {
        "success": True,
        "team": team,
        "category": "live",
        "data": matches,
        "total": len(matches),
        "provider": "Big Ball Sports API"
    }


# =====================================================
# RECENT MATCHES
# =====================================================

@app.get("/recent")
def recent_matches(
    team: str = Query(default="all"),
    days: int = Query(default=2, ge=1, le=365),
    limit: int = Query(default=100, ge=1, le=200)
):

    today = datetime.now(timezone.utc).date()

    start = today - timedelta(days=days)
    end = today

    raw = fetch_matches(start, end, ttl=120)

    matches = [
        normalize_match(m)
        for m in raw
        if isinstance(m, dict)
    ]

    matches = [m for m in matches if is_recent(m)]

    matches = filter_team(matches, team)

    matches = matches[:limit]

    return {
        "success": True,
        "team": team,
        "category": "recent",
        "days": days,
        "data": matches,
        "total": len(matches),
        "provider": "Big Ball Sports API"
    }


# =====================================================
# UPCOMING MATCHES
# =====================================================

@app.get("/upcoming")
def upcoming_matches(
    team: str = Query(default="all"),
    days: int = Query(default=30, ge=1, le=365),
    limit: int = Query(default=100, ge=1, le=200)
):

    today = datetime.now(timezone.utc).date()

    start = today
    end = today + timedelta(days=days)

    raw = fetch_matches(start, end, ttl=300)

    matches = [
        normalize_match(m)
        for m in raw
        if isinstance(m, dict)
    ]

    matches = [m for m in matches if is_upcoming(m)]

    matches = filter_team(matches, team)

    matches = matches[:limit]

    return {
        "success": True,
        "team": team,
        "category": "upcoming",
        "days": days,
        "data": matches,
        "total": len(matches),
        "provider": "Big Ball Sports API"
    }


# =====================================================
# TEAMS
# =====================================================

@app.get("/teams")
def get_teams():

    return {
        "success": True,
        "total": len(TEAMS),
        "data": TEAMS
    }


# =====================================================
# MATCH DETAILS
# =====================================================

@app.get("/match/{match_id}")
def match_details(match_id: str):

    if not match_id.strip():
        raise HTTPException(
            status_code=400,
            detail="Match ID is required"
        )

    safe_id = quote(match_id, safe="")

    result = api_get(
        f"/matches/{safe_id}",
        ttl=30
    )

    return {
        "success": True,
        "data": result.get("data", result),
        "meta": result.get("meta", {})
    }


# =====================================================
# SCORECARD
# =====================================================

@app.get("/scorecard/{match_id}")
def match_scorecard(match_id: str):

    safe_id = quote(match_id, safe="")

    result = api_get(
        f"/matches/{safe_id}/scorecard",
        ttl=60
    )

    return {
        "success": True,
        "match_id": match_id,
        "data": result.get("data", result),
        "meta": result.get("meta", {})
    }


# =====================================================
# MATCH STATE
# =====================================================

@app.get("/state/{match_id}")
def match_state(match_id: str):

    safe_id = quote(match_id, safe="")

    result = api_get(
        f"/matches/{safe_id}/state",
        ttl=15
    )

    return {
        "success": True,
        "match_id": match_id,
        "data": result.get("data", result),
        "meta": result.get("meta", {})
    }


# =====================================================
# SERIES
# =====================================================

@app.get("/series")
def get_series():

    result = api_get(
        "/series",
        ttl=600
    )

    data = extract_data(result)

    return {
        "success": True,
        "data": data,
        "total": len(data),
        "meta": result.get("meta", {})
    }


# =====================================================
# API HEALTH
# =====================================================

@app.get("/health")
def health():

    return {
        "success": True,
        "status": "healthy",
        "service": "AS Cricket API",
        "version": "7.0"
    }


# =====================================================
# PROVIDER CONNECTION TEST
# =====================================================

@app.get("/test-api")
def test_api():

    result = api_get(
        "/series",
        ttl=0
    )

    return {
        "success": True,
        "message": "Big Ball API connection successful",
        "series_found": len(extract_data(result)),
        "provider": "Big Ball Sports API"
    }
