#!/usr/bin/env python3
"""
Billy News Collector — fetches from X API, RSS, and Reddit into SQLite.
Also scrapes contract data from Basketball-Reference.

Usage:
    python collector.py              # fetch all news sources
    python collector.py --verbose    # fetch with detailed logging
    python collector.py --digest     # fetch + generate Haiku digest
    python collector.py --contracts  # scrape contract data from Basketball-Reference

Cron:
    */5 * * * * cd /path/to/billy && .venv/bin/python collector.py >> .billy/collector.log 2>&1
    0 * * * * cd /path/to/billy && .venv/bin/python collector.py --digest >> .billy/collector.log 2>&1
    0 6 * * * cd /path/to/billy && .venv/bin/python collector.py --contracts >> .billy/collector.log 2>&1
"""

import os
import sys
import json
import re
import time
import sqlite3
import argparse
import requests
from datetime import datetime, timezone

from dotenv import load_dotenv

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils.entities import tag_entities

load_dotenv()

BEARER_TOKEN = os.getenv("X_BEARER_TOKEN", "")
BASE_URL = "https://api.x.com/2"
DB_PATH = os.path.join(os.path.dirname(__file__), "data", "news.db")
SOURCES_PATH = os.path.join(os.path.dirname(__file__), "data", "news_sources.json")
CONTRACTS_DB_PATH = os.path.join(os.path.dirname(__file__), "data", "contracts.db")

VERBOSE = False


def log(msg):
    """Print timestamped log message."""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] {msg}")


def vlog(msg):
    """Print verbose log message."""
    if VERBOSE:
        log(msg)


# ---------------------------------------------------------------------------
# SQLite setup
# ---------------------------------------------------------------------------

def init_db():
    """Create database and tables if they don't exist."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS items (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            source_type   TEXT NOT NULL,
            source_id     TEXT NOT NULL UNIQUE,
            source_handle TEXT,
            source_name   TEXT,
            source_tier   TEXT DEFAULT 'national',
            title         TEXT,
            body          TEXT NOT NULL,
            url           TEXT,
            published_at  TEXT NOT NULL,
            collected_at  TEXT NOT NULL,
            likes         INTEGER DEFAULT 0,
            shares        INTEGER DEFAULT 0,
            comments      INTEGER DEFAULT 0,
            meta_json     TEXT
        );

        CREATE TABLE IF NOT EXISTS item_entities (
            item_id     INTEGER NOT NULL REFERENCES items(id),
            entity_type TEXT NOT NULL,
            entity_name TEXT NOT NULL,
            PRIMARY KEY (item_id, entity_type, entity_name)
        );

        CREATE TABLE IF NOT EXISTS digests (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at   TEXT NOT NULL,
            scope        TEXT DEFAULT 'league',
            storylines   TEXT NOT NULL,
            item_ids     TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS collector_state (
            key   TEXT PRIMARY KEY,
            value TEXT
        );

        CREATE INDEX IF NOT EXISTS idx_items_published
            ON items(published_at DESC);
        CREATE INDEX IF NOT EXISTS idx_items_source_type
            ON items(source_type, published_at DESC);
        CREATE INDEX IF NOT EXISTS idx_items_source_handle
            ON items(source_handle);
        CREATE INDEX IF NOT EXISTS idx_item_entities_name
            ON item_entities(entity_name, entity_type);
    """)

    conn.commit()
    return conn


def get_state(conn, key):
    """Get a value from collector_state."""
    row = conn.execute(
        "SELECT value FROM collector_state WHERE key = ?", (key,)
    ).fetchone()
    return row[0] if row else None


def set_state(conn, key, value):
    """Set a value in collector_state."""
    conn.execute(
        "INSERT OR REPLACE INTO collector_state (key, value) VALUES (?, ?)",
        (key, value),
    )
    conn.commit()


def insert_item(conn, item):
    """Insert a news item and its entities. Returns True if new, False if duplicate."""
    try:
        cur = conn.execute(
            """INSERT OR IGNORE INTO items
               (source_type, source_id, source_handle, source_name, source_tier,
                title, body, url, published_at, collected_at,
                likes, shares, comments, meta_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                item["source_type"],
                item["source_id"],
                item.get("source_handle"),
                item.get("source_name"),
                item.get("source_tier", "national"),
                item.get("title"),
                item["body"],
                item.get("url"),
                item["published_at"],
                datetime.now(timezone.utc).isoformat(),
                item.get("likes", 0),
                item.get("shares", 0),
                item.get("comments", 0),
                json.dumps(item.get("meta")) if item.get("meta") else None,
            ),
        )
        if cur.rowcount == 0:
            return False  # duplicate

        item_id = cur.lastrowid

        # Tag entities on combined title + body
        text = f"{item.get('title', '')} {item['body']}"
        entities = tag_entities(text)

        for player in entities["players"]:
            conn.execute(
                "INSERT OR IGNORE INTO item_entities (item_id, entity_type, entity_name) VALUES (?, ?, ?)",
                (item_id, "player", player),
            )
        for team in entities["teams"]:
            conn.execute(
                "INSERT OR IGNORE INTO item_entities (item_id, entity_type, entity_name) VALUES (?, ?, ?)",
                (item_id, "team", team),
            )

        return True

    except sqlite3.Error:
        return False


# ---------------------------------------------------------------------------
# X (Twitter) API fetcher
# ---------------------------------------------------------------------------

def _x_headers():
    return {"Authorization": f"Bearer {BEARER_TOKEN}"}


def _fetch_twitter(conn, sources_config):
    """Fetch tweets from national + beat reporters."""
    if not BEARER_TOKEN:
        log("X_BEARER_TOKEN not set — skipping Twitter")
        return 0

    twitter_cfg = sources_config.get("twitter", {})
    national = twitter_cfg.get("national", [])
    beat = twitter_cfg.get("beat", [])

    # Build handle -> metadata map
    handle_meta = {}
    for acc in national:
        handle_meta[acc["handle"]] = {"name": acc["name"], "tier": "national"}
    for acc in beat:
        handle_meta[acc["handle"]] = {
            "name": acc["name"],
            "tier": "beat",
            "teams": acc.get("teams", []),
        }

    all_handles = list(handle_meta.keys())
    if not all_handles:
        return 0

    # X API search/recent has a 512-char query limit.
    # Split handles into batches if needed.
    batches = _build_twitter_query_batches(all_handles)

    since_id = get_state(conn, "twitter_since_id")
    total_new = 0
    max_id_seen = since_id

    for query in batches:
        params = {
            "query": query,
            "max_results": 100,
            "tweet.fields": "created_at,public_metrics,author_id",
            "expansions": "author_id",
            "user.fields": "username,name",
            "sort_order": "recency",
        }
        if since_id:
            params["since_id"] = since_id

        try:
            resp = requests.get(
                f"{BASE_URL}/tweets/search/recent",
                headers=_x_headers(),
                params=params,
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json()
        except requests.exceptions.RequestException as e:
            log(f"Twitter API error: {e}")
            continue

        if "data" not in data:
            vlog(f"  No tweets in batch")
            continue

        # Build user lookup
        users = {}
        for user in data.get("includes", {}).get("users", []):
            users[user["id"]] = {
                "handle": user["username"],
                "name": user["name"],
            }

        for tweet in data["data"]:
            author = users.get(tweet["author_id"], {"handle": "unknown", "name": "Unknown"})
            handle = author["handle"]
            meta_info = handle_meta.get(handle, {"name": author["name"], "tier": "national"})
            metrics = tweet.get("public_metrics", {})

            item = {
                "source_type": "twitter",
                "source_id": f"twitter:{tweet['id']}",
                "source_handle": handle,
                "source_name": meta_info["name"],
                "source_tier": meta_info["tier"],
                "title": None,
                "body": tweet["text"],
                "url": f"https://x.com/{handle}/status/{tweet['id']}",
                "published_at": tweet["created_at"],
                "likes": metrics.get("like_count", 0),
                "shares": metrics.get("retweet_count", 0),
                "comments": metrics.get("reply_count", 0),
                "meta": {"tweet_id": tweet["id"]},
            }

            if insert_item(conn, item):
                total_new += 1
                vlog(f"  + @{handle}: {tweet['text'][:60]}...")

            # Track highest ID for since_id
            if max_id_seen is None or tweet["id"] > max_id_seen:
                max_id_seen = tweet["id"]

        conn.commit()

    # Update since_id
    if max_id_seen and max_id_seen != since_id:
        set_state(conn, "twitter_since_id", max_id_seen)

    return total_new


def _build_twitter_query_batches(handles, max_query_len=500):
    """Split handles into query batches that fit X API 512-char limit."""
    batches = []
    current_clauses = []
    current_len = 0

    for handle in handles:
        clause = f"from:{handle}"
        # " OR " = 4 chars, plus clause length, plus wrapping parens and " -is:retweet"
        added_len = len(clause) + (4 if current_clauses else 0)

        if current_clauses and (current_len + added_len + len(" -is:retweet") + 2) > max_query_len:
            query = f"({' OR '.join(current_clauses)}) -is:retweet"
            batches.append(query)
            current_clauses = []
            current_len = 0

        current_clauses.append(clause)
        current_len += added_len

    if current_clauses:
        query = f"({' OR '.join(current_clauses)}) -is:retweet"
        batches.append(query)

    return batches


# ---------------------------------------------------------------------------
# RSS fetcher
# ---------------------------------------------------------------------------

def _fetch_rss(conn, sources_config):
    """Fetch items from RSS feeds."""
    try:
        import feedparser
    except ImportError:
        log("feedparser not installed — skipping RSS (pip install feedparser)")
        return 0

    rss_feeds = sources_config.get("rss", [])
    if not rss_feeds:
        return 0

    total_new = 0
    for feed_cfg in rss_feeds:
        url = feed_cfg["url"]
        name = feed_cfg.get("name", url)
        tier = feed_cfg.get("tier", "national")
        vlog(f"  Fetching RSS: {name}")

        try:
            feed = feedparser.parse(url)
        except Exception as e:
            log(f"RSS error ({name}): {e}")
            continue

        for entry in feed.entries:
            guid = entry.get("id") or entry.get("link") or entry.get("title", "")
            source_id = f"rss:{guid}"

            # Parse published time
            published = None
            if hasattr(entry, "published_parsed") and entry.published_parsed:
                from calendar import timegm
                published = datetime.fromtimestamp(
                    timegm(entry.published_parsed), tz=timezone.utc
                ).isoformat()
            elif hasattr(entry, "updated_parsed") and entry.updated_parsed:
                from calendar import timegm
                published = datetime.fromtimestamp(
                    timegm(entry.updated_parsed), tz=timezone.utc
                ).isoformat()
            else:
                published = datetime.now(timezone.utc).isoformat()

            body = entry.get("summary", entry.get("description", entry.get("title", "")))
            # Strip HTML tags from RSS body
            import re
            body = re.sub(r"<[^>]+>", "", body)

            item = {
                "source_type": "rss",
                "source_id": source_id,
                "source_handle": name,
                "source_name": name,
                "source_tier": tier,
                "title": entry.get("title"),
                "body": body,
                "url": entry.get("link"),
                "published_at": published,
                "likes": 0,
                "shares": 0,
                "comments": 0,
            }

            if insert_item(conn, item):
                total_new += 1
                vlog(f"  + RSS ({name}): {entry.get('title', '')[:60]}")

        conn.commit()

    return total_new


# ---------------------------------------------------------------------------
# Reddit fetcher
# ---------------------------------------------------------------------------

def _fetch_reddit(conn, sources_config):
    """Fetch posts from Reddit."""
    reddit_configs = sources_config.get("reddit", [])
    if not reddit_configs:
        return 0

    total_new = 0
    headers = {"User-Agent": "billy-nba-terminal/1.0"}

    for cfg in reddit_configs:
        subreddit = cfg["subreddit"]
        sort = cfg.get("sort", "hot")
        limit = cfg.get("limit", 25)
        min_score = cfg.get("min_score", 50)
        tier = cfg.get("tier", "community")

        url = f"https://www.reddit.com/r/{subreddit}/{sort}.json?limit={limit}"
        vlog(f"  Fetching Reddit: r/{subreddit}/{sort}")

        try:
            resp = requests.get(url, headers=headers, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except requests.exceptions.RequestException as e:
            log(f"Reddit error (r/{subreddit}): {e}")
            continue

        posts = data.get("data", {}).get("children", [])
        for post_wrapper in posts:
            post = post_wrapper.get("data", {})
            score = post.get("score", 0)
            if score < min_score:
                continue

            post_id = post.get("id", "")
            source_id = f"reddit:{post_id}"
            created_utc = post.get("created_utc", 0)
            published = datetime.fromtimestamp(created_utc, tz=timezone.utc).isoformat()

            title = post.get("title", "")
            selftext = post.get("selftext", "")
            body = f"{title}\n{selftext}".strip() if selftext else title
            permalink = post.get("permalink", "")

            item = {
                "source_type": "reddit",
                "source_id": source_id,
                "source_handle": f"r/{subreddit}",
                "source_name": f"r/{subreddit}",
                "source_tier": tier,
                "title": title,
                "body": body,
                "url": f"https://www.reddit.com{permalink}" if permalink else None,
                "published_at": published,
                "likes": score,
                "shares": 0,
                "comments": post.get("num_comments", 0),
                "meta": {
                    "flair": post.get("link_flair_text"),
                    "subreddit": subreddit,
                },
            }

            if insert_item(conn, item):
                total_new += 1
                vlog(f"  + Reddit: {title[:60]}")

        conn.commit()

    return total_new


# ---------------------------------------------------------------------------
# Digest generation
# ---------------------------------------------------------------------------

def generate_digest(conn, scope=None):
    """Generate a Haiku-powered digest of recent headlines."""
    try:
        import anthropic
    except ImportError:
        log("anthropic not installed — cannot generate digest")
        return

    # Pull last 50 items (optionally filtered by scope/team)
    if scope:
        rows = conn.execute(
            """SELECT i.id, i.source_type, i.source_handle, i.title, i.body, i.published_at
               FROM items i
               JOIN item_entities ie ON i.id = ie.item_id
               WHERE ie.entity_name = ? AND ie.entity_type = 'team'
               ORDER BY i.published_at DESC LIMIT 50""",
            (scope.upper(),),
        ).fetchall()
    else:
        rows = conn.execute(
            """SELECT id, source_type, source_handle, title, body, published_at
               FROM items ORDER BY published_at DESC LIMIT 50"""
        ).fetchall()

    if not rows:
        log("No items for digest")
        return

    # Build headline list for Haiku
    headlines_text = ""
    item_ids = []
    for row in rows:
        item_id, src_type, handle, title, body, pub_at = row
        item_ids.append(item_id)
        display = title if title else body[:120]
        headlines_text += f"- [{handle}] {display}\n"

    scope_label = scope.upper() if scope else "NBA"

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

    try:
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
        log(f"Digest generation failed: {e}")
        return

    # Store digest
    scope_val = scope.upper() if scope else "league"
    conn.execute(
        """INSERT INTO digests (created_at, scope, storylines, item_ids)
           VALUES (?, ?, ?, ?)""",
        (
            datetime.now(timezone.utc).isoformat(),
            scope_val,
            json.dumps(storylines),
            json.dumps(item_ids),
        ),
    )
    conn.commit()
    log(f"Digest generated: {len(storylines)} storylines ({scope_val})")


# ---------------------------------------------------------------------------
# Contract scraping (Basketball-Reference)
# ---------------------------------------------------------------------------

BBREF_TO_NBA = {"CHO": "CHA", "PHO": "PHX", "BRK": "BKN"}
BBREF_BASE = "https://www.basketball-reference.com"
BBREF_HEADERS = {"User-Agent": "billy-nba-terminal/1.0"}


def init_contracts_db():
    """Create contracts database and tables if they don't exist."""
    os.makedirs(os.path.dirname(CONTRACTS_DB_PATH), exist_ok=True)
    conn = sqlite3.connect(CONTRACTS_DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS player_contracts (
            player_name   TEXT NOT NULL,
            team          TEXT NOT NULL,
            salaries_json TEXT NOT NULL,
            guaranteed    INTEGER DEFAULT 0,
            updated_at    TEXT NOT NULL,
            UNIQUE(player_name, team)
        );

        CREATE TABLE IF NOT EXISTS team_payrolls (
            team_name     TEXT NOT NULL,
            team          TEXT NOT NULL UNIQUE,
            payrolls_json TEXT NOT NULL,
            updated_at    TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS contracts_meta (
            key   TEXT PRIMARY KEY,
            value TEXT
        );

        CREATE INDEX IF NOT EXISTS idx_player_contracts_team
            ON player_contracts(team);
        CREATE INDEX IF NOT EXISTS idx_player_contracts_name
            ON player_contracts(player_name);
    """)

    conn.commit()
    return conn


def _normalize_team_abbrev(abbrev):
    """Convert Basketball-Reference team abbreviation to nba_api style."""
    return BBREF_TO_NBA.get(abbrev, abbrev)


def _parse_salary(s):
    """Parse salary string like '$59,606,817' to int. Returns 0 for non-salary values."""
    if not s or not isinstance(s, str):
        return 0
    cleaned = re.sub(r'[$,]', '', s.strip())
    try:
        return int(cleaned)
    except ValueError:
        return 0


def _build_nba_team_map():
    """Build a map from team full name / city to nba_api abbreviation."""
    try:
        from nba_api.stats.static import teams as nba_teams
        team_map = {}
        for t in nba_teams.get_teams():
            abbrev = t['abbreviation']
            team_map[t['full_name'].lower()] = abbrev
            team_map[t['city'].lower()] = abbrev
            team_map[t['nickname'].lower()] = abbrev
            team_map[abbrev.lower()] = abbrev
        return team_map
    except ImportError:
        return {}


def _fetch_contracts(conn, verbose=False):
    """Scrape contract data from Basketball-Reference."""
    import pandas as pd
    from io import StringIO

    now = datetime.now(timezone.utc).isoformat()

    # --- 1. Player contracts ---
    url = f"{BBREF_BASE}/contracts/players.html"
    vlog(f"  Fetching {url}")

    try:
        resp = requests.get(url, headers=BBREF_HEADERS, timeout=30)
        resp.raise_for_status()
    except requests.exceptions.RequestException as e:
        log(f"Failed to fetch player contracts: {e}")
        return

    try:
        tables = pd.read_html(StringIO(resp.text))
    except Exception as e:
        log(f"Failed to parse player contracts HTML: {e}")
        return

    if not tables:
        log("No tables found on player contracts page")
        return

    df = tables[0]
    vlog(f"  Player contracts table: {len(df)} rows, columns: {list(df.columns)}")

    # Flatten multi-level columns (Basketball-Reference uses grouped headers)
    if isinstance(df.columns, pd.MultiIndex):
        # Use the most specific (lowest) level that has useful names
        flat_cols = []
        for col in df.columns:
            # col is a tuple like ('Salary', '2025-26') or ('Unnamed: 1_level_0', 'Player')
            # Take the last element which has the actual column name
            flat_cols.append(col[-1] if isinstance(col, tuple) else col)
        df.columns = flat_cols
        vlog(f"  Flattened columns: {list(df.columns)}")

    # Drop header rows that repeat column names (Rk == 'Rk')
    if 'Rk' in df.columns:
        df = df[df['Rk'] != 'Rk'].copy()
        df = df.drop(columns=['Rk'])

    # Identify salary columns (they look like '2025-26', '2026-27', etc.)
    salary_cols = [c for c in df.columns if re.match(r'\d{4}-\d{2}', str(c))]
    vlog(f"  Salary columns: {salary_cols}")

    # Find Guaranteed column
    guaranteed_col = None
    for c in df.columns:
        if 'guaranteed' in str(c).lower():
            guaranteed_col = c
            break

    # Insert player contracts
    conn.execute("DELETE FROM player_contracts")
    player_count = 0

    for _, row in df.iterrows():
        player_name = str(row.get('Player', '')).strip()
        team_raw = str(row.get('Tm', '')).strip()

        if not player_name or not team_raw or player_name == 'Player':
            continue

        team = _normalize_team_abbrev(team_raw)

        # Build salary JSON
        salaries = {}
        for col in salary_cols:
            val = _parse_salary(str(row.get(col, '')))
            if val > 0:
                salaries[col] = val

        if not salaries:
            continue

        guaranteed = _parse_salary(str(row.get(guaranteed_col, ''))) if guaranteed_col else 0

        conn.execute(
            """INSERT OR REPLACE INTO player_contracts
               (player_name, team, salaries_json, guaranteed, updated_at)
               VALUES (?, ?, ?, ?, ?)""",
            (player_name, team, json.dumps(salaries), guaranteed, now),
        )
        player_count += 1

    conn.commit()
    log(f"Player contracts: {player_count} players stored")

    # --- 2. Team payrolls (after respectful delay) ---
    time.sleep(3)

    url2 = f"{BBREF_BASE}/contracts/"
    vlog(f"  Fetching {url2}")

    try:
        resp2 = requests.get(url2, headers=BBREF_HEADERS, timeout=30)
        resp2.raise_for_status()
    except requests.exceptions.RequestException as e:
        log(f"Failed to fetch team payrolls: {e}")
        return

    # Extract salary cap from page
    salary_cap = None
    cap_match = re.search(r'Salary Cap:(?:</strong>)?\s*\$([0-9,]+)', resp2.text)
    if cap_match:
        salary_cap = int(cap_match.group(1).replace(',', ''))
        vlog(f"  Salary cap: ${salary_cap:,}")

    try:
        tables2 = pd.read_html(StringIO(resp2.text))
    except Exception as e:
        log(f"Failed to parse team payrolls HTML: {e}")
        return

    if not tables2:
        log("No tables found on team payrolls page")
        return

    # The team payroll summary table — find the one with team names and salary columns
    payroll_df = None
    for t in tables2:
        # Flatten multi-level columns first for checking
        if isinstance(t.columns, pd.MultiIndex):
            flat = [col[-1] if isinstance(col, tuple) else col for col in t.columns]
        else:
            flat = list(t.columns)
        if any('team' in str(c).lower() for c in flat):
            payroll_df = t
            break

    if payroll_df is None:
        payroll_df = tables2[0]

    # Flatten multi-level columns
    if isinstance(payroll_df.columns, pd.MultiIndex):
        flat_cols = []
        for col in payroll_df.columns:
            flat_cols.append(col[-1] if isinstance(col, tuple) else col)
        payroll_df.columns = flat_cols

    vlog(f"  Team payrolls table: {len(payroll_df)} rows, columns: {list(payroll_df.columns)}")

    # Drop Rk column if present
    if 'Rk' in payroll_df.columns:
        payroll_df = payroll_df[payroll_df['Rk'] != 'Rk'].copy()
        payroll_df = payroll_df.drop(columns=['Rk'])

    # Identify salary columns in payroll table
    payroll_salary_cols = [c for c in payroll_df.columns if re.match(r'\d{4}-\d{2}', str(c))]

    # Build team name -> abbreviation map
    nba_map = _build_nba_team_map()

    conn.execute("DELETE FROM team_payrolls")
    team_count = 0

    for _, row in payroll_df.iterrows():
        # Try to find the team name column
        team_name = None
        for col in payroll_df.columns:
            if 'team' in str(col).lower():
                team_name = str(row[col]).strip()
                break

        if not team_name or team_name.lower() in ('team', 'league average', 'nan'):
            continue

        # Map team name to abbreviation
        team_abbrev = nba_map.get(team_name.lower())
        if not team_abbrev:
            # Try partial match
            for key, val in nba_map.items():
                if key in team_name.lower() or team_name.lower() in key:
                    team_abbrev = val
                    break

        if not team_abbrev:
            vlog(f"  Could not map team: {team_name}")
            continue

        # Build payroll JSON
        payrolls = {}
        for col in payroll_salary_cols:
            val = _parse_salary(str(row.get(col, '')))
            if val > 0:
                payrolls[col] = val

        if not payrolls:
            continue

        conn.execute(
            """INSERT OR REPLACE INTO team_payrolls
               (team_name, team, payrolls_json, updated_at)
               VALUES (?, ?, ?, ?)""",
            (team_name, team_abbrev, json.dumps(payrolls), now),
        )
        team_count += 1

    conn.commit()
    log(f"Team payrolls: {team_count} teams stored")

    # --- 3. Store metadata ---
    if salary_cap:
        conn.execute(
            "INSERT OR REPLACE INTO contracts_meta (key, value) VALUES (?, ?)",
            ("salary_cap", str(salary_cap)),
        )
    conn.execute(
        "INSERT OR REPLACE INTO contracts_meta (key, value) VALUES (?, ?)",
        ("last_updated", now),
    )
    # Store the season columns for reference
    if salary_cols:
        conn.execute(
            "INSERT OR REPLACE INTO contracts_meta (key, value) VALUES (?, ?)",
            ("seasons", json.dumps(salary_cols)),
        )
    conn.commit()

    log(f"Contracts scrape complete: {player_count} players, {team_count} teams"
        + (f", cap=${salary_cap:,}" if salary_cap else ""))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Billy News Collector")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    parser.add_argument("--digest", action="store_true", help="Generate digest after fetching")
    parser.add_argument("--contracts", action="store_true", help="Scrape contract data from Basketball-Reference")
    args = parser.parse_args()

    global VERBOSE
    VERBOSE = args.verbose

    log("Collector starting...")

    if args.contracts:
        # Contracts-only mode
        conn = init_contracts_db()
        try:
            _fetch_contracts(conn, verbose=VERBOSE)
        finally:
            conn.close()
        log("Collector done.")
        return

    # Load sources config
    try:
        with open(SOURCES_PATH, "r") as f:
            sources_config = json.load(f)
    except Exception as e:
        log(f"Failed to load sources config: {e}")
        sys.exit(1)

    conn = init_db()

    try:
        # Fetch from all sources
        twitter_new = _fetch_twitter(conn, sources_config)
        log(f"Twitter: {twitter_new} new items")

        rss_new = _fetch_rss(conn, sources_config)
        log(f"RSS: {rss_new} new items")

        reddit_new = _fetch_reddit(conn, sources_config)
        log(f"Reddit: {reddit_new} new items")

        total = twitter_new + rss_new + reddit_new
        log(f"Total: {total} new items collected")

        if args.digest:
            generate_digest(conn)

    finally:
        conn.close()

    log("Collector done.")


if __name__ == "__main__":
    main()
