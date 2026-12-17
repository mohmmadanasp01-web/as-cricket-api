
import os
import re
import time
import requests
from datetime import datetime, timedelta, timezone
from threading import Lock
from fastapi import FastAPI, HTTPException, Query

app = FastAPI(title="AS Cricket API 3.2")

API_KEY = os.getenv("SPORTSSTATS_KEY")
BASE = "https://api.sportstatsapi.com/api/v1/cricket"

HEADERS = {
    "Authorization": f"Bearer {API_KEY}"
}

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


def make_cache_key(endpoint, params):
    return (
        endpoint,
        tuple(sorted((params or {}).items()))
    )


# ---------------- API REQUEST ----------------

def api_get(endpoint, params=None, cache_ttl=60):

    if not API_KEY:
        raise HTTPException(
            status_code=500,
            detail="SPORTSSTATS_KEY missing"
        )

    key = make_cache_key(endpoint, params)

    cached = cache_get(key)

    if cached is not None:
        return cached

    stale = cache_get(key, allow_expired=True)

    last_error = None

    for attempt in range(3):

        try:
            response = requests.get(
                f"{BASE}/{endpoint}",
                headers=HEADERS,
                params=params,
                timeout=25
            )

            if response.status_code == 429:

                if stale is not None:
                    return stale

                if attempt < 2:
                    retry_after = response.headers.get(
                        "Retry-After"
                    )

                    try:
                        delay = min(
                            max(float(retry_after), 1),
                            10
                        ) if retry_after else 2 ** (attempt + 1)
                    except (ValueError, TypeError):
                        delay = 2 ** (attempt + 1)

                    time.sleep(delay)
                    continue

                raise HTTPException(
                    status_code=429,
                    detail="SportstatsAPI rate limit reached. Please wait before trying again."
                )

            response.raise_for_status()

            data = response.json()

            if not isinstance(data, dict):
                raise HTTPException(
                    status_code=502,
                    detail="Invalid API response"
                )

            cache_set(key, data, cache_ttl)

            return data

        except HTTPException:
            raise

        except requests.RequestException as error:

            last_error = error

            if stale is not None:
                return stale

            if attempt < 2:
                time.sleep(2 ** attempt)

    raise HTTPException(
        status_code=502,
        detail=f"SportstatsAPI connection failed: {last_error}"
    )


# ---------------- NORMALIZE ----------------

def normalize(value):

    return re.sub(
        r"[^a-z0-9]+",
        " ",
        str(value or "").lower()
    ).strip()


# ---------------- TEAM NAME ----------------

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


# ---------------- MEN'S FILTER ----------------

def is_mens_match(match):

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


# ---------------- TEAM MATCH FILTER ----------------

def belongs_to_team(match, team_name):

    home = normalize(
        get_team_name(match.get("home_team"))
    )

    away = normalize(
        get_team_name(match.get("away_team"))
    )

    target = normalize(team_name)

    allowed_names = [
        target,
        target + " men"
    ]

    return (
        home in allowed_names
        or away in allowed_names
    )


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


# ---------------- HOME ----------------

@app.get("/")
def home():

    return {
        "app": "AS Cricket",
        "version": "3.2",
        "status": "Online",
        "category": "Men's Cricket"
    }


# ---------------- TEAMS ----------------

def get_team_id(team_name):

    result = api_get(
        "teams",
        {
            "q": team_name,
            "limit": 100
        },
        cache_ttl=86400
    )

    teams = result.get("data", [])

    for team in teams:

        if not isinstance(team, dict):
            continue

        name = normalize(team.get("name", ""))

        if name in [
            normalize(team_name),
            normalize(team_name + " Men")
        ]:

            return team.get("id")

    raise HTTPException(
        status_code=404,
        detail=f"Team not found: {team_name}"
    )


@app.get("/teams")
def all_teams():

    return {
        "success": True,
        "teams": TEAMS
    }


# ---------------- TEAM MATCHES ----------------

def get_team_matches(
    team_name,
    start,
    end,
    upcoming=False
):

    team_id = get_team_id(team_name)

    params = {
        "team_id": team_id,
        "date_from": start.strftime("%Y-%m-%d"),
        "date_to": end.strftime("%Y-%m-%d"),
        "limit": 100,
        "order": "asc" if upcoming else "desc"
    }

    if upcoming:
        params["future"] = "true"

    result = api_get(
        "matches",
        params,
        cache_ttl=180
    )

    matches = result.get("data", [])

    if not isinstance(matches, list):
        matches = []

    filtered = filter_matches(
        matches,
        team_name
    )

    return filtered, result, len(matches)


# ---------------- LIVE MATCHES ----------------

@app.get("/live")
def live_matches(
    team: str = Query(default="India")
):

    result = api_get(
        "matches/live",
        cache_ttl=20
    )

    matches = result.get("data", [])

    if not isinstance(matches, list):
        matches = []

    filtered = filter_matches(
        matches,
        team
    )

    return {
        "success": True,
        "team": team,
        "category": "live",
        "type": "men",
        "data": filtered,
        "total": len(filtered),
        "api_total": len(matches),
        "attribution": result.get("attribution", "")
    }


# ---------------- RECENT MATCHES ----------------

@app.get("/recent")
def recent_matches(
    team: str = Query(default="India"),
    days: int = Query(default=2, ge=1, le=7)
):

    now = datetime.now(timezone.utc)

    start = now - timedelta(days=days)

    matches, result, api_count = get_team_matches(
        team,
        start,
        now
    )

    return {
        "success": True,
        "team": team,
        "category": "recent",
        "type": "men",
        "data": matches,
        "total": len(matches),
        "api_total": api_count,
        "attribution": result.get("attribution", "")
    }


# ---------------- UPCOMING MATCHES ----------------

@app.get("/upcoming")
def upcoming_matches(
    team: str = Query(default="India"),
    days: int = Query(default=30, ge=1, le=90)
):

    now = datetime.now(timezone.utc)

    end = now + timedelta(days=days)

    matches, result, api_count = get_team_matches(
        team,
        now,
        end,
        upcoming=True
    )

    meta = result.get("meta", {})

    if not isinstance(meta, dict):
        meta = {}

    return {
        "success": True,
        "team": team,
        "category": "upcoming",
        "type": "men",
        "data": matches,
        "total": len(matches),
        "api_total": api_count,
        "api_warnings": meta.get("warnings", []),
        "attribution": result.get("attribution", "")
    }
