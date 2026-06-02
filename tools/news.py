"""
News tools — SQLite-first with live X API fallback.

Data flow:
  1. Check data/news.db (populated by collector.py)
  2. If DB has results → return them
  3. If no DB or empty → fall back to live X API (original V1.3 path)
"""

import os
import json
import sqlite3
import requests
from datetime import datetime, timezone, timedelta

from nba_api.stats.static import teams as nba_teams

# Bearer token (used as-is — %2B/%3D are literal characters, not URL encoding)
BEARER_TOKEN = os.getenv("X_BEARER_TOKEN", "")

BASE_URL = "https://api.x.com/2"

# Paths
_DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'news.db')
_SOURCES_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'news_sources.json')

# Cached sources
_sources = None
# Cached headlines (updated by get_news, read by REPL for detail view)
_cached_headlines = []

# Team name/abbrev lookup for topic → team matching
_TEAM_ABBREVS = {}
for _t in nba_teams.get_teams():
    _abbrev = _t["abbreviation"]
    _TEAM_ABBREVS[_t["nickname"].lower()] = _abbrev
    _TEAM_ABBREVS[_t["city"].lower()] = _abbrev
    _TEAM_ABBREVS[_abbrev.lower()] = _abbrev
    _TEAM_ABBREVS[_t["full_name"].lower()] = _abbrev


def _topic_to_team(topic):
    """If topic matches an NBA team, return its abbreviation. Otherwise None."""
    if not topic:
        return None
    return _TEAM_ABBREVS.get(topic.lower().strip())


# ---------------------------------------------------------------------------
# SQLite reader
# ---------------------------------------------------------------------------

def _get_db():
    """Open read-only connection to news DB. Returns None if DB doesn't exist."""
    if not os.path.exists(_DB_PATH):
        return None
    conn = sqlite3.connect(f"file:{_DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _read_from_db(topic=None, limit=50):
    """Query SQLite for headlines. Team-aware if topic matches a known team."""
    conn = _get_db()
    if conn is None:
        return None

    try:
        team_abbrev = _topic_to_team(topic)

        if team_abbrev:
            # Team-specific: join through item_entities
            rows = conn.execute(
                """SELECT i.id, i.source_type, i.source_id, i.source_handle,
                          i.source_name, i.source_tier, i.title, i.body, i.url,
                          i.published_at, i.likes, i.shares, i.comments
                   FROM items i
                   JOIN item_entities ie ON i.id = ie.item_id
                   WHERE ie.entity_name = ? AND ie.entity_type = 'team'
                   ORDER BY i.published_at DESC
                   LIMIT ?""",
                (team_abbrev, limit),
            ).fetchall()
        elif topic:
            # Free-text search on body and title
            like_pattern = f"%{topic}%"
            rows = conn.execute(
                """SELECT id, source_type, source_id, source_handle,
                          source_name, source_tier, title, body, url,
                          published_at, likes, shares, comments
                   FROM items
                   WHERE body LIKE ? OR title LIKE ?
                   ORDER BY published_at DESC
                   LIMIT ?""",
                (like_pattern, like_pattern, limit),
            ).fetchall()
        else:
            # General feed — all recent items
            rows = conn.execute(
                """SELECT id, source_type, source_id, source_handle,
                          source_name, source_tier, title, body, url,
                          published_at, likes, shares, comments
                   FROM items
                   ORDER BY published_at DESC
                   LIMIT ?""",
                (limit,),
            ).fetchall()

        if not rows:
            return None

        return [_format_db_row(row) for row in rows]

    finally:
        conn.close()


def _format_db_row(row):
    """Map a SQLite row to the headline dict format used by the REPL."""
    source_type = row["source_type"]
    handle = row["source_handle"] or "unknown"
    name = row["source_name"] or handle
    published = row["published_at"]

    # For twitter items, the source_id contains the tweet ID
    item_id = row["source_id"]
    if source_type == "twitter" and item_id.startswith("twitter:"):
        tweet_id = item_id[len("twitter:"):]
    else:
        tweet_id = str(row["id"])

    # Use title if available (RSS/Reddit), otherwise body
    text = row["title"] if row["title"] else row["body"]

    return {
        "id": tweet_id,
        "text": text,
        "author_handle": handle,
        "author_name": name,
        "created_at": published,
        "time_ago": _format_time_ago(published),
        "source_type": source_type,
        "url": row["url"],
        "metrics": {
            "like_count": row["likes"] or 0,
            "retweet_count": row["shares"] or 0,
        },
    }


# ---------------------------------------------------------------------------
# Digest reader
# ---------------------------------------------------------------------------

def get_digest(scope=None):
    """
    Get a news digest — cached from DB if fresh, otherwise generate on-demand.

    Args:
        scope: Optional team name/abbrev. None for league-wide.

    Returns:
        Dict with digest data or error.
    """
    team_abbrev = _topic_to_team(scope) if scope else None
    scope_key = team_abbrev if team_abbrev else "league"

    conn = _get_db()
    if conn is None:
        return {"error": "News database not found. Run collector.py first."}

    try:
        # Check for a fresh digest (< 1 hour old)
        row = conn.execute(
            """SELECT id, created_at, scope, storylines, item_ids
               FROM digests
               WHERE scope = ?
               ORDER BY created_at DESC
               LIMIT 1""",
            (scope_key,),
        ).fetchone()

        if row:
            created = datetime.fromisoformat(row["created_at"].replace("Z", "+00:00"))
            age_seconds = (datetime.now(timezone.utc) - created).total_seconds()

            if age_seconds < 3600:
                return {
                    "digest": json.loads(row["storylines"]),
                    "created_at": row["created_at"],
                    "age_minutes": int(age_seconds / 60),
                    "scope": scope_key,
                    "cached": True,
                }

    finally:
        conn.close()

    # No fresh digest — generate on-demand
    return _generate_digest_on_demand(scope_key)


def _generate_digest_on_demand(scope_key):
    """Pull recent items and generate a digest via Haiku."""
    try:
        import anthropic
    except ImportError:
        return {"error": "anthropic package not installed"}

    conn = _get_db()
    if conn is None:
        return {"error": "News database not found."}

    try:
        if scope_key != "league":
            rows = conn.execute(
                """SELECT i.id, i.source_handle, i.title, i.body, i.published_at
                   FROM items i
                   JOIN item_entities ie ON i.id = ie.item_id
                   WHERE ie.entity_name = ? AND ie.entity_type = 'team'
                   ORDER BY i.published_at DESC LIMIT 50""",
                (scope_key,),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT id, source_handle, title, body, published_at
                   FROM items ORDER BY published_at DESC LIMIT 50"""
            ).fetchall()

        if not rows:
            return {"error": "No recent items to digest."}

        # Build headline text for Haiku
        headlines_text = ""
        item_ids = []
        for row in rows:
            item_ids.append(row["id"])
            handle = row["source_handle"] or "unknown"
            display = row["title"] if row["title"] else row["body"][:120]
            headlines_text += f"- [{handle}] {display}\n"

        scope_label = scope_key if scope_key != "league" else "NBA"

        prompt = f"""Analyze these recent {scope_label} news headlines and group them into 3-7 storylines.
For each storyline, provide:
1. A short headline (ALL CAPS, max 6 words)
2. 2-3 bullet points summarizing the key details
3. Which sources reported it (use @handle format)

Return ONLY valid JSON in this format:
[
  {{
    "headline": "STORYLINE HEADLINE",
    "bullets": ["detail 1", "detail 2"],
    "sources": ["@handle1", "@handle2"]
  }}
]

Headlines:
{headlines_text}"""

        client = anthropic.Anthropic()
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=1000,
            messages=[{"role": "user", "content": prompt}],
        )
        result_text = response.content[0].text

        # Parse JSON from response (handle markdown code blocks)
        json_text = result_text.strip()
        if json_text.startswith("```"):
            json_text = json_text.split("\n", 1)[1]
            json_text = json_text.rsplit("```", 1)[0]

        storylines = json.loads(json_text)

    except Exception as e:
        return {"error": f"Digest generation failed: {e}"}

    finally:
        conn.close()

    # Store the digest (open writable connection)
    try:
        wconn = sqlite3.connect(_DB_PATH)
        wconn.execute(
            """INSERT INTO digests (created_at, scope, storylines, item_ids)
               VALUES (?, ?, ?, ?)""",
            (
                datetime.now(timezone.utc).isoformat(),
                scope_key,
                json.dumps(storylines),
                json.dumps(item_ids),
            ),
        )
        wconn.commit()
        wconn.close()
    except sqlite3.Error:
        pass  # Non-fatal — we still have the digest to return

    return {
        "digest": storylines,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "age_minutes": 0,
        "scope": scope_key,
        "cached": False,
    }


# ---------------------------------------------------------------------------
# X API helpers (kept for live fallback + collector reuse)
# ---------------------------------------------------------------------------

def _headers():
    """Return auth headers for X API v2."""
    return {"Authorization": f"Bearer {BEARER_TOKEN}"}


def _load_sources():
    """Lazy-load news_sources.json (cached)."""
    global _sources
    if _sources is None:
        with open(_SOURCES_PATH, 'r') as f:
            _sources = json.load(f)
    return _sources


def _format_time_ago(iso_timestamp):
    """Convert ISO timestamp to relative time string."""
    try:
        created = datetime.fromisoformat(iso_timestamp.replace('Z', '+00:00'))
        now = datetime.now(timezone.utc)
        diff = now - created
        seconds = int(diff.total_seconds())

        if seconds < 60:
            return f"{seconds}s ago"
        elif seconds < 3600:
            return f"{seconds // 60}m ago"
        elif seconds < 86400:
            return f"{seconds // 3600}h ago"
        else:
            days = seconds // 86400
            return f"{days}d ago"
    except Exception:
        return iso_timestamp


def _parse_tweets(data):
    """Parse X API v2 response into headline list."""
    if not data or "data" not in data:
        return []

    # Build user lookup from includes
    users = {}
    for user in data.get("includes", {}).get("users", []):
        users[user["id"]] = {
            "handle": user["username"],
            "name": user["name"]
        }

    headlines = []
    for tweet in data["data"]:
        author = users.get(tweet["author_id"], {"handle": "unknown", "name": "Unknown"})
        metrics = tweet.get("public_metrics", {})

        headlines.append({
            "id": tweet["id"],
            "text": tweet["text"],
            "author_handle": author["handle"],
            "author_name": author["name"],
            "created_at": tweet["created_at"],
            "time_ago": _format_time_ago(tweet["created_at"]),
            "source_type": "twitter",
            "metrics": {
                "like_count": metrics.get("like_count", 0),
                "retweet_count": metrics.get("retweet_count", 0)
            }
        })

    return headlines


def search_insiders(limit=10):
    """Fetch recent tweets from curated NBA insiders (live X API)."""
    sources = _load_sources()
    # Support both old flat format and new tiered format
    if "accounts" in sources:
        handles = [acc["handle"] for acc in sources["accounts"]]
    else:
        twitter = sources.get("twitter", {})
        handles = [acc["handle"] for acc in twitter.get("national", [])]
        handles += [acc["handle"] for acc in twitter.get("beat", [])]

    from_clauses = " OR ".join(f"from:{h}" for h in handles)
    query = f"({from_clauses}) -is:retweet"

    params = {
        "query": query,
        "max_results": min(limit, 100),
        "tweet.fields": "created_at,public_metrics,author_id",
        "expansions": "author_id",
        "user.fields": "username,name",
        "sort_order": "recency"
    }

    try:
        response = requests.get(
            f"{BASE_URL}/tweets/search/recent",
            headers=_headers(),
            params=params,
            timeout=10
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        return {"error": str(e)}


def search_topic(topic, limit=10):
    """Search for NBA tweets on a specific topic (live X API)."""
    query = f"({topic}) (NBA OR basketball) -is:retweet"

    params = {
        "query": query,
        "max_results": min(max(limit, 10), 100),
        "tweet.fields": "created_at,public_metrics,author_id",
        "expansions": "author_id",
        "user.fields": "username,name",
        "sort_order": "recency"
    }

    try:
        response = requests.get(
            f"{BASE_URL}/tweets/search/recent",
            headers=_headers(),
            params=params,
            timeout=10
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        return {"error": str(e)}


def get_tweet_detail(tweet_id):
    """Fetch a single tweet by ID for detail view (live X API)."""
    params = {
        "tweet.fields": "created_at,public_metrics,author_id",
        "expansions": "author_id",
        "user.fields": "username,name"
    }

    try:
        response = requests.get(
            f"{BASE_URL}/tweets/{tweet_id}",
            headers=_headers(),
            params=params,
            timeout=10
        )
        response.raise_for_status()
        data = response.json()

        if "data" not in data:
            return {"error": "Tweet not found"}

        users = {}
        for user in data.get("includes", {}).get("users", []):
            users[user["id"]] = {
                "handle": user["username"],
                "name": user["name"]
            }

        tweet = data["data"]
        author = users.get(tweet["author_id"], {"handle": "unknown", "name": "Unknown"})
        metrics = tweet.get("public_metrics", {})

        return {
            "id": tweet["id"],
            "text": tweet["text"],
            "author_handle": author["handle"],
            "author_name": author["name"],
            "created_at": tweet["created_at"],
            "time_ago": _format_time_ago(tweet["created_at"]),
            "source_type": "twitter",
            "metrics": {
                "like_count": metrics.get("like_count", 0),
                "retweet_count": metrics.get("retweet_count", 0)
            },
            "url": f"https://x.com/{author['handle']}/status/{tweet['id']}"
        }

    except requests.exceptions.RequestException as e:
        return {"error": f"Failed to fetch tweet: {str(e)}"}


# ---------------------------------------------------------------------------
# Main API — SQLite-first with X API fallback
# ---------------------------------------------------------------------------

def get_news(topic=None, limit=10):
    """
    Get recent NBA news. Reads from SQLite (populated by collector.py),
    falls back to live X API if DB is missing or empty.

    Args:
        topic: Optional topic/team to filter (e.g., 'knicks', 'trade rumors').
        limit: Number of items to return (default 10)

    Returns:
        Dict with headlines list or error
    """
    global _cached_headlines

    # Try SQLite first
    db_headlines = _read_from_db(topic, limit)
    if db_headlines:
        _cached_headlines = db_headlines
        return {
            "headlines": db_headlines,
            "count": len(db_headlines),
            "source": "database",
        }

    # Fallback to live X API
    if not BEARER_TOKEN:
        return {"error": "No news database found and X_BEARER_TOKEN not set. Run collector.py first."}

    if topic:
        raw = search_topic(topic, limit)
        source = "topic"
    else:
        raw = search_insiders(limit)
        source = "insiders"

    if "error" in raw:
        return {"error": f"Failed to fetch news: {raw['error']}"}

    headlines = _parse_tweets(raw)

    if not headlines:
        if topic:
            return {"error": f"No recent NBA news found for '{topic}'"}
        return {"error": "No recent insider tweets found"}

    _cached_headlines = headlines

    return {
        "headlines": headlines,
        "count": len(headlines),
        "source": source
    }


def get_cached_headlines():
    """Return cached headlines from the last get_news() call."""
    return _cached_headlines


def clear_cached_headlines():
    """Clear the cached headlines."""
    global _cached_headlines
    _cached_headlines = []


# ---------------------------------------------------------------------------
# Injury report — mine from news DB
# ---------------------------------------------------------------------------

_INJURY_KEYWORDS = [
    'injury', 'injured', 'out ', 'doubtful', 'questionable',
    'probable', 'day-to-day', 'ruled out', 'DNP', 'miss ',
    'sidelined', 'return', 'cleared', 'concussion', 'sprain',
    'strain', 'fracture', 'surgery', 'rehab', 'IL ', 'GTD',
    'game-time', 'inactive', 'available',
]


def get_injury_report(team_abbrev: str, hours: int = 48) -> list:
    """
    Get injury-related news items for a team from the news database.

    Args:
        team_abbrev: Team abbreviation (e.g., 'NYK')
        hours: How far back to look (default 48h)

    Returns:
        List of dicts: [{"headline": ..., "time_ago": ..., "source": ...}, ...]
    """
    conn = _get_db()
    if conn is None:
        return []

    try:
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()

        # Build OR condition for injury keywords (hardcoded, not user input)
        keyword_conditions = " OR ".join(
            f"i.body LIKE '%{kw}%' OR i.title LIKE '%{kw}%'"
            for kw in _INJURY_KEYWORDS
        )

        rows = conn.execute(
            f"""SELECT DISTINCT i.id, i.source_handle, i.title, i.body,
                       i.published_at
                FROM items i
                JOIN item_entities ie ON i.id = ie.item_id
                WHERE ie.entity_name = ? AND ie.entity_type = 'team'
                  AND i.published_at > ?
                  AND ({keyword_conditions})
                ORDER BY i.published_at DESC
                LIMIT 10""",
            (team_abbrev, cutoff),
        ).fetchall()

        results = []
        for row in rows:
            text = row["title"] if row["title"] else row["body"][:120]
            results.append({
                "headline": text,
                "time_ago": _format_time_ago(row["published_at"]),
                "source": row["source_handle"] or "unknown",
            })
        return results

    finally:
        conn.close()
