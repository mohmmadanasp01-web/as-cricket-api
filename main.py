
import os
import re
import time
import requests

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from threading import Lock

from fastapi import FastAPI, HTTPException, Query

app = FastAPI(title="AS Cricket API 4.0")

# ---------------- CONFIG ----------------

API_KEY = (
    os.getenv("SPORTS_API_KEY")
    or os.getenv("SPORTSSTATS_KEY")
)

BASE = "https://api.bigballsdata.com/v1/cricket"

TEAMS = [
    "India",
    "Australia",
    "England",
    "Pakistan",
    "New Zealand",
    "South Africa",
    "Sri Lanka",
    "Bangladesh",
    "Afghanistan",
    "West Indies",
    "Ireland",
    "Zimbabwe"
]

IST = ZoneInfo("Asia/Kolkata")

# ---------------- CACHE ----------------

CACHE = {}
CACHE_LOCK = Lock()


def cache_get(key, allow_expired=False):
    with CACHE_LOCK:
        item = CACHE.get(key)

        if not item:
            return None

        if not allow_expired and time.time() > item["expires"]:
            return None

        return item["data"]


def cache_set(key, data, ttl):
    with CACHE_LOCK:
        CACHE[key] = {
            "data": data,
            "expires": time.time() + ttl
        }


# ---------------- API REQUEST ----------------

def api_get(endpoint, params=None, cache_ttl=60):

    if not API_KEY:
        raise HTTPException(
            status_code=500,
            detail="SPORTS_API_KEY missing in Render Environment"
        )

    params = params or {}

    key = (
        endpoint,
        tuple(sorted(params.items()))
    )

    cached = cache_get(key)

    if cached is not None:
        return cached

    stale = cache_get(key, allow_expired=True)

    headers = {
        "x-api-key": API_KEY,
        "Accept": "application/json"
    }

    try:
        response = requests.get(
            f"{BASE}/{endpoint}",
            headers=headers,
            params=params,
            timeout=25
        )

        if response.status_code == 429:
            if stale is not None:
                return stale

            retry_after = response.headers.get(
                "Retry-After", "unknown"
            )

            raise HTTPException(
                status_code=429,
                detail=f"Big Ball API rate limit reached. Retry after: {retry_after}"
            )

        if response.status_code in (401, 403):
            raise HTTPException(
                status_code=response.status_code,
                detail="API authentication or plan access failed. Check API key and plan."
            )

        response.raise_for_status()

        data = response.json()

        if not isinstance(data, dict):
            raise HTTPException(
                status_code=502,
                detail="Invalid Big Ball API response"
            )

        if "error" in data and not isinstance(data.get("data"), (list, dict)):
            raise HTTPException(
                status_code=502,
                detail=str(data["error"])
            )

        cache_set(key, data, cache_ttl)

        return data

    except HTTPException:
        raise

    except requests.RequestException as error:

        if stale is not None:
            return stale

        raise HTTPException(
            status_code=502,
            detail=f"Big Ball API connection failed: {str(error)}"
        )

    except ValueError:
        raise HTTPException(
            status_code=502,
            detail="Big Ball API returned invalid JSON"
        )


# ---------------- HELPERS ----------------

def normalize(value):

    return re.sub(
        r"[^a-z0-9]+",
        " ",
        str(value or "").lower()
    ).strip()


def get_team_name(value):

    if isinstance(value, dict):
        return value.get("name", "")

    if isinstance(value, str):
        return value

    return ""


# ---------------- MEN'S FILTER ----------------

def is_mens_match(match):

    words = []

    def scan(obj):

        if isinstance(obj, dict):
            for value in obj.values():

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

    return not any(word in text for word in excluded)


# ---------------- TEAM FILTER ----------------

def belongs_to_team(match, team_name):

    home = normalize(
        get_team_name(match.get("home"))
    )

    away = normalize(
        get_team_name(match.get("away"))
    )

    target = normalize(team_name)

    allowed = [
        target,
        target + " men"
    ]

    return home in allowed or away in allowed


def filter_matches(matches, team_name=None):

    output = []

    for match in matches:

        if not isinstance(match, dict):
            continue

        if not is_mens_match(match):
            continue

        if team_name and not belongs_to_team(match, team_name):
            continue

        output.append(match)

    return output


# ---------------- DATE HELPERS ----------------

def today_ist():
    return datetime.now(IST).date()


def date_range(days, upcoming=False):

    today = today_ist()

    if upcoming:
        start = today
        end = today + timedelta(days=days)

    else:
        start = today - timedelta(days=days - 1)
        end = today

    return (
        start.strftime("%Y-%m-%d"),
        end.strftime("%Y-%m-%d")
    )


# ---------------- MATCH FETCH ----------------

def fetch_matches(start, end, cache_ttl=120):

    all_matches = []
    api_total = 0

    # API maximum page size is 200.
    # Limit extra requests to control API usage.

    for page in range(3):

        params = {
            "date": f"{start}:{end}",
            "tz": "Asia/Kolkata",
            "limit": 200,
            "offset": page * 200
        }

        result = api_get(
            "matches",
            params,
            cache_ttl=cache_ttl
        )

        data = result.get("data", [])

        if not isinstance(data, list):
            data = []

        meta = result.get("meta", {})

        if not isinstance(meta, dict):
            meta = {}

        api_total = meta.get("total", len(data))

        all_matches.extend(data)

        if len(data) < 200:
            break

        if len(all_matches) >= api_total:
            break

    return all_matches, api_total


# ---------------- HOME ----------------

@app.get("/")
def home():

    return {
        "app": "AS Cricket",
        "version": "4.0",
        "status": "Online",
        "provider": "Big Ball Sports API",
        "category": "Men's Cricket"
    }


# ---------------- TEAMS ----------------

@app.get("/teams")
def all_teams():

    return {
        "success": True,
        "teams": TEAMS
    }


# ---------------- LIVE MATCHES ----------------

@app.get("/live")
def live_matches(
    team: str = Query(default="India")
):

    today = today_ist()

    yesterday = today - timedelta(days=1)

    matches, api_total = fetch_matches(
        yesterday.strftime("%Y-%m-%d"),
        today.strftime("%Y-%m-%d"),
        cache_ttl=30
    )

    live = [
        match for match in matches
        if str(match.get("status", "")).lower()
        in ["live", "in_progress"]
    ]

    filtered = filter_matches(live, team)

    return {
        "success": True,
        "team": team,
        "category": "live",
        "type": "men",
        "data": filtered,
        "total": len(filtered),
        "api_total": api_total,
        "provider": "Big Ball Sports API"
    }


# ---------------- RECENT MATCHES ----------------

@app.get("/recent")
def recent_matches(
    team: str = Query(default="India"),
    days: int = Query(default=2, ge=1, le=7)
):

    start, end = date_range(days)

    matches, api_total = fetch_matches(
        start,
        end,
        cache_ttl=300
    )

    now = datetime.now(IST)

    recent = []

    for match in matches:

        if match.get("status") != "finished":
            continue

        recent.append(match)

    filtered = filter_matches(recent, team)

    filtered.sort(
        key=lambda m: m.get("kickoff_utc", ""),
        reverse=True
    )

    return {
        "success": True,
        "team": team,
        "category": "recent",
        "type": "men",
        "data": filtered,
        "total": len(filtered),
        "api_total": api_total,
        "provider": "Big Ball Sports API"
    }


# ---------------- UPCOMING MATCHES ----------------

@app.get("/upcoming")
def upcoming_matches(
    team: str = Query(default="India"),
    days: int = Query(default=30, ge=1, le=90)
):

    start, end = date_range(
        days,
        upcoming=True
    )

    matches, api_total = fetch_matches(
        start,
        end,
        cache_ttl=300
    )

    upcoming = []

    for match in matches:

        if match.get("status") != "scheduled":
            continue

        upcoming.append(match)

    filtered = filter_matches(upcoming, team)

    filtered.sort(
        key=lambda m: m.get("kickoff_utc", "")
    )

    return {
        "success": True,
        "team": team,
        "category": "upcoming",
        "type": "men",
        "data": filtered,
        "total": len(filtered),
        "api_total": api_total,
        "provider": "Big Ball Sports API"
    }


# ---------------- MATCH DETAILS ----------------

@app.get("/match/{match_id}")
def match_details(match_id: str):

    result = api_get(
        f"matches/{match_id}",
        cache_ttl=120
    )

    return {
        "success": True,
        "data": result.get("data"),
        "provider": "Big Ball Sports API"
    }


# ---------------- SCORECARD ----------------

@app.get("/scorecard/{match_id}")
def scorecard(match_id: str):

    result = api_get(
        f"matches/{match_id}/scorecard",
        cache_ttl=120
    )

    return {
        "success": True,
        "data": result.get("data"),
        "provider": "Big Ball Sports API"
    }


# ---------------- LIVE MATCH STATE ----------------

@app.get("/state/{match_id}")
def match_state(match_id: str):

    result = api_get(
        f"matches/{match_id}/state",
        cache_ttl=30
    )

    return {
        "success": True,
        "data": result.get("data"),
        "meta": result.get("meta", {}),
        "provider": "Big Ball Sports API"
    }


# ---------------- SERIES ----------------

@app.get("/series")
def cricket_series():

    result = api_get(
        "series",
        cache_ttl=3600
    )

    return {
        "success": True,
        "data": result.get("data", []),
        "total": result.get("meta", {}).get("count", 0),
        "provider": "Big Ball Sports API"
    }
