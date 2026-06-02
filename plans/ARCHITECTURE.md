# Billy Architecture

## Overview

Billy is a console-based LLM agent that answers sports research queries by orchestrating data tools. Stats and odds are fetched on-demand. News is collected in the background by `collector.py` into SQLite, read at query time.

```
┌─────────────────────────────────────────────────────────────┐
│                    collector.py (cron)                       │
│              X API ─► ┐                                     │
│          RSS feeds ─► ├── tag_entities() ──► data/news.db   │
│        Reddit JSON ─► ┘                      (SQLite)       │
│                                                             │
│    Basketball-Ref ─► pd.read_html() ──► data/contracts.db   │
│      (--contracts)    (daily cron)        (SQLite)           │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│                         User                                │
│                      (Console REPL)                         │
└─────────────────────────┬───────────────────────────────────┘
                          │ stdin: natural language query
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                      main.py                                │
│  - REPL loop                                                │
│  - NEWS / NEWS DIGEST → direct SQLite read (no LLM)        │
│  - Other queries → Claude agent loop                        │
└─────────────────────────┬───────────────────────────────────┘
                          │ API call (tool_use enabled)
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                   Claude API (Sonnet)                       │
│  - Parses user intent                                       │
│  - Decides which tools to call                              │
│  - May call multiple tools in sequence                      │
│  - Synthesizes final response                               │
└─────────────────────────┬───────────────────────────────────┘
                          │ tool_use blocks in response
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                   Tool Executor                             │
│  - Parses tool_use from Claude response                     │
│  - Returns tool_result to Claude for next turn              │
└──┬──────────┬───────────┬──────────┬──────────┬─────────────┘
   │          │           │          │          │
   ▼          ▼           ▼          ▼          ▼
┌────────┐┌────────┐┌───────────┐┌────────┐┌──────────────┐
│nba_api ││Odds API││contracts  ││news.db ││Claude Haiku  │
│(HTTP)  ││(HTTP)  ││.db/CSV    ││(SQLite)││(digest gen)  │
└────────┘└────────┘└───────────┘└────────┘└──────────────┘
```

---

## File Structure

```
billy/
├── .env                    # API keys (ANTHROPIC, ODDS, X_BEARER_TOKEN)
├── main.py                 # REPL: agent loop + NEWS/DIGEST sub-modes
├── agent.py                # Claude API calls, 21 tool definitions
├── collector.py            # News + contracts collector (cron)
├── collector.sh            # Convenience wrapper
├── tools/
│   ├── stats.py            # nba_api wrappers
│   ├── odds.py             # Odds API wrappers
│   ├── contracts.py        # Contract data (SQLite-first, CSV fallback)
│   ├── news.py             # SQLite-first news reader (fallback: live X API)
│   └── quant.py            # Trend, splits, CBA calculations
├── data/
│   ├── nba_contracts.csv   # Spotrac export (CSV fallback)
│   ├── contracts.db        # SQLite contract database (created by collector --contracts)
│   ├── news_sources.json   # Multi-source config (Twitter, RSS, Reddit)
│   └── news.db             # SQLite news database (created by collector)
├── prompts/
│   └── system.txt          # System prompt for Claude (19 rules)
└── utils/
    ├── logging.py          # Scratchpad logger
    ├── formatting.py       # Table formatting for console output
    └── entities.py         # NBA entity tagger (players, teams)
```

---

## LLM Integration

### When Claude is Called

1. **Every user query** → Claude API call with tools enabled
2. **After each tool result** → Claude API call to continue reasoning or respond
3. **No local LLM** — all inference via Anthropic API

### API Call Pattern

```python
# agent.py

import anthropic

client = anthropic.Anthropic()  # Uses ANTHROPIC_API_KEY from env

def run_agent(user_query: str, conversation: list) -> str:
    """
    Agentic loop: send query, execute tools, return final response.
    """
    conversation.append({"role": "user", "content": user_query})

    while True:
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            tools=TOOL_DEFINITIONS,
            messages=conversation
        )

        # Check if Claude wants to use tools
        tool_use_blocks = [b for b in response.content if b.type == "tool_use"]

        if not tool_use_blocks:
            # No tools — final response
            return response.content[0].text

        # Execute tools and continue
        conversation.append({"role": "assistant", "content": response.content})

        tool_results = []
        for tool_use in tool_use_blocks:
            result = execute_tool(tool_use.name, tool_use.input)
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": tool_use.id,
                "content": result
            })

        conversation.append({"role": "user", "content": tool_results})
```

### Tool Definitions

```python
TOOL_DEFINITIONS = [
    {
        "name": "get_player_stats",
        "description": "Get season statistics for an NBA player",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_name": {"type": "string", "description": "Player name (e.g., 'Tyrese Maxey')"}
            },
            "required": ["player_name"]
        }
    },
    {
        "name": "get_game_log",
        "description": "Get recent game log for a player",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_name": {"type": "string"},
                "num_games": {"type": "integer", "default": 10}
            },
            "required": ["player_name"]
        }
    },
    # ... etc
]
```

---

## Data Sources

### 1. nba_api (Stats)

**Library:** `nba_api` (unofficial Python wrapper for NBA.com stats)

**Install:** `pip install nba_api`

**Endpoints used:**

| Endpoint | Data | Usage |
|----------|------|-------|
| `playercareerstats` | Season averages | Player lookup |
| `playergamelog` | Game-by-game stats | Trends, splits |
| `commonteamroster` | Team roster | Trade machine |
| `leaguegamefinder` | Game results | Schedule, matchups |
| `commonplayerinfo` | Player bio | Age, position, team |

**Example:**
```python
# tools/stats.py

from nba_api.stats.endpoints import playercareerstats, playergamelog
from nba_api.stats.static import players

def get_player_stats(player_name: str) -> dict:
    # Find player ID
    player_list = players.find_players_by_full_name(player_name)
    if not player_list:
        return {"error": f"Player '{player_name}' not found"}

    player_id = player_list[0]['id']

    # Get career stats
    career = playercareerstats.PlayerCareerStats(player_id=player_id)
    df = career.get_data_frames()[0]

    # Get current season row
    current = df[df['SEASON_ID'] == '2025-26'].iloc[0]

    return {
        "player": player_name,
        "team": current['TEAM_ABBREVIATION'],
        "games": int(current['GP']),
        "ppg": round(current['PTS'] / current['GP'], 1),
        "apg": round(current['AST'] / current['GP'], 1),
        "rpg": round(current['REB'] / current['GP'], 1),
        # ... etc
    }
```

**Rate limits:** Unofficial API, be respectful. Add 0.5s delay between calls.

---

### 2. The Odds API (Betting Lines)

**API:** `https://api.the-odds-api.com/v4/`

**Auth:** API key in header or query param

**Endpoints used:**

| Endpoint | Data |
|----------|------|
| `/sports/basketball_nba/odds` | Game lines (spread, total, ML) |
| `/sports/basketball_nba/events/{id}/odds` | Props for specific game |

**Example:**
```python
# tools/odds.py

import requests
import os

API_KEY = os.getenv("THE_ODDS_API_KEY")
BASE_URL = "https://api.the-odds-api.com/v4"

def get_odds(team1: str, team2: str) -> dict:
    """Get current betting lines for a game."""
    url = f"{BASE_URL}/sports/basketball_nba/odds"
    params = {
        "apiKey": API_KEY,
        "regions": "us",
        "markets": "spreads,totals,h2h",
        "oddsFormat": "american"
    }

    response = requests.get(url, params=params)
    response.raise_for_status()

    games = response.json()

    # Find matching game
    for game in games:
        if team1.lower() in game['home_team'].lower() or \
           team1.lower() in game['away_team'].lower():
            return parse_odds(game)

    return {"error": "Game not found"}

def get_props(player_name: str) -> dict:
    """Get player prop lines for tonight's game."""
    # First get events to find game ID
    # Then fetch props for that event
    # ... implementation
```

**Rate limits:** 500 requests/month on free tier. Track usage.

---

### 3. Basketball-Reference + Spotrac CSV (Contracts)

**Primary source:** Basketball-Reference (scraped daily via `collector.py --contracts`)
- `/contracts/players.html` — all player contracts (~467 players)
- `/contracts/` — 30 team payroll totals + salary cap

**Fallback:** Static Spotrac CSV (`data/nba_contracts.csv`) used when `contracts.db` doesn't exist.

**SQLite Schema (`data/contracts.db`):**
```sql
player_contracts     -- individual player contracts
  player_name        -- full name
  team               -- nba_api-style abbreviation (PHX not PHO)
  salaries_json      -- {"2025-26": 59606817, "2026-27": 62587158}
  guaranteed         -- total guaranteed dollars
  UNIQUE(player_name, team)

team_payrolls        -- team-level payroll totals
  team_name          -- full team name
  team               -- abbreviation (UNIQUE)
  payrolls_json      -- {"2025-26": 219748202, ...}

contracts_meta       -- metadata
  key                -- 'salary_cap', 'last_updated', 'seasons'
  value              -- text
```

**Reading pattern (SQLite-first):**
```python
# tools/contracts.py

def get_player_contract(player_name):
    conn = _get_db()          # returns None if contracts.db doesn't exist
    if conn:
        result = _get_player_contract_db(conn, player_name)
        if result: return result
    # Fallback to CSV
    return _get_player_contract_csv(player_name)
```

**Team abbreviation mapping:**
```python
BBREF_TO_NBA = {"CHO": "CHA", "PHO": "PHX", "BRK": "BKN"}
```

**Refresh strategy:** Daily cron (`0 6 * * *`). Scraper makes 2 requests with 3-second delay.

---

## Quant Tools

### Trend Detection

```python
# tools/quant.py

def compute_trend(game_log: list, stat: str, window: int = 5) -> dict:
    """
    Compare last N games to season average.

    Returns:
        {
            "stat": "PTS",
            "season_avg": 26.3,
            "last_n_avg": 29.1,
            "delta": +2.8,
            "trend": "up",  # up/down/stable
            "games_above": 4,  # out of window
        }
    """
    season_avg = sum(g[stat] for g in game_log) / len(game_log)
    recent = game_log[:window]
    recent_avg = sum(g[stat] for g in recent) / len(recent)

    delta = recent_avg - season_avg

    # Threshold: 10% change = trending
    if delta > season_avg * 0.10:
        trend = "up"
    elif delta < -season_avg * 0.10:
        trend = "down"
    else:
        trend = "stable"

    return {
        "stat": stat,
        "season_avg": round(season_avg, 1),
        "last_n_avg": round(recent_avg, 1),
        "delta": round(delta, 1),
        "trend": trend,
        "games_above": sum(1 for g in recent if g[stat] > season_avg)
    }
```

### Split Analysis

```python
def compute_splits(game_log: list, split_type: str, split_value: str = None) -> dict:
    """
    Compute performance splits.

    split_type: "home_away", "vs_team", "rest_days"
    split_value: team abbrev for vs_team, None for others
    """
    if split_type == "home_away":
        home = [g for g in game_log if g['home']]
        away = [g for g in game_log if not g['home']]
        return {
            "home": avg_stats(home),
            "away": avg_stats(away)
        }

    elif split_type == "vs_team":
        vs = [g for g in game_log if g['opponent'] == split_value]
        return {
            "vs_team": split_value,
            "games": len(vs),
            "stats": avg_stats(vs)
        }

    elif split_type == "rest_days":
        b2b = [g for g in game_log if g['rest_days'] == 0]
        one_day = [g for g in game_log if g['rest_days'] == 1]
        two_plus = [g for g in game_log if g['rest_days'] >= 2]
        return {
            "b2b": avg_stats(b2b),
            "one_day_rest": avg_stats(one_day),
            "two_plus_rest": avg_stats(two_plus)
        }
```

### CBA Salary Matching

```python
def check_trade_salary(outgoing: list, incoming: list, team_over_cap: bool = True) -> dict:
    """
    Validate if a trade works under CBA salary matching rules.

    outgoing: [{"player": "...", "salary": 15000000}, ...]
    incoming: [{"player": "...", "salary": 18000000}, ...]

    Returns:
        {
            "valid": True/False,
            "outgoing_total": 15000000,
            "incoming_total": 18000000,
            "max_allowed": 18850000,  # 125% + $100K
            "margin": 850000
        }
    """
    out_total = sum(p['salary'] for p in outgoing)
    in_total = sum(p['salary'] for p in incoming)

    if team_over_cap:
        # 125% + $100K rule
        max_incoming = (out_total * 1.25) + 100_000
    else:
        # Under cap — can take back any amount up to cap space
        max_incoming = float('inf')  # Simplified; would need cap space calc

    return {
        "valid": in_total <= max_incoming,
        "outgoing_total": out_total,
        "incoming_total": in_total,
        "max_allowed": int(max_incoming),
        "margin": int(max_incoming - in_total)
    }

def find_trade_pieces(team_abbrev: str, target_salary: int, tolerance: float = 0.1) -> list:
    """
    Find players on a team whose combined salaries could match a target.

    Returns list of possible combinations.
    """
    team_salaries = get_team_salaries(team_abbrev)

    # Simple approach: find single players or pairs within tolerance
    results = []

    min_target = target_salary * (1 - tolerance)
    max_target = target_salary * 1.25 + 100_000

    for player in team_salaries:
        if min_target <= player['salary'] <= max_target:
            results.append([player])

    # Check pairs
    for i, p1 in enumerate(team_salaries):
        for p2 in team_salaries[i+1:]:
            combined = p1['salary'] + p2['salary']
            if min_target <= combined <= max_target:
                results.append([p1, p2])

    return results
```

---

## System Prompt

```
# prompts/system.txt

You are Billy, an NBA research terminal. You help users with:
- Player stats and trends
- Team salary cap analysis
- Trade feasibility and structure
- Betting research (props, matchups, splits)

IMPORTANT GUIDELINES:

1. OUTPUT FORMAT: Use structured tables, not prose. Be precise with numbers.

2. TOOL USAGE: Always use tools to get real data. Never make up stats.

3. TRENDS: When asked about trends, compare last 5-10 games to season average.

4. TRADES: For trade questions, always check salary matching first, then discuss fit.

5. BETTING: Present the case for AND against. End with a lean, not a guarantee.

6. ERRORS: If data is unavailable, say so clearly. Don't guess.

Example output format for player lookup:

TYRESE MAXEY | PHI | PG | 24 yrs
Season:     26.3 PTS | 5.2 AST | 3.8 REB | 58.2 TS%
Last 5:     29.1 PTS ↑ | 6.0 AST ↑ | 51% FG
Tonight:    vs NYK @ 7:30 ET
Contract:   $40.8M / 5 yr (Year 2)
```

---

## Observability (Inspired by Dexter)

### Scratchpad Logging

Every query logs reasoning steps to `.billy/scratchpad/`:

```
.billy/
└── scratchpad/
    └── 2026-02-04_143522_maxey.md
```

**Log format:**
```markdown
# Query: maxey

## Timestamp
2026-02-04 14:35:22

## Tools Called
1. get_player_stats("Tyrese Maxey") → 26.3 PPG, 5.2 APG...
2. get_player_contract("Tyrese Maxey") → $40.8M/yr...

## Response
TYRESE MAXEY | PHI | PG...

## Tokens
- Input: 1,234
- Output: 567
```

**Implementation:**
```python
# utils/logging.py

import os
from datetime import datetime

SCRATCHPAD_DIR = ".billy/scratchpad"

def log_query(query: str, tools_called: list, response: str, tokens: dict):
    os.makedirs(SCRATCHPAD_DIR, exist_ok=True)

    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    slug = query[:20].lower().replace(" ", "_")
    filename = f"{timestamp}_{slug}.md"

    content = f"""# Query: {query}

## Timestamp
{datetime.now().isoformat()}

## Tools Called
{format_tools(tools_called)}

## Response
{response}

## Tokens
- Input: {tokens.get('input', 'N/A')}
- Output: {tokens.get('output', 'N/A')}
"""

    with open(os.path.join(SCRATCHPAD_DIR, filename), 'w') as f:
        f.write(content)
```

### Step Limits (Safety)

Prevent runaway tool loops:

```python
# agent.py

MAX_TOOL_CALLS = 10  # Per query

def run_agent(user_query: str, conversation: list) -> str:
    tool_call_count = 0

    while True:
        response = client.messages.create(...)

        tool_use_blocks = [b for b in response.content if b.type == "tool_use"]

        if not tool_use_blocks:
            return response.content[0].text

        tool_call_count += len(tool_use_blocks)

        if tool_call_count > MAX_TOOL_CALLS:
            return "I've hit my limit of tool calls. Try a simpler query or break this into parts."

        # Execute tools...
```

---

## News Pipeline (V2)

The news system was redesigned from a live-API-on-every-request model to a collector-based architecture with persistence.

### Before (V1.3)
```
User types "news" → X API search/recent → parse → display
```
- Every request hit X API live (slow, burned credits on re-reads)
- No persistence — headlines lost on exit
- 10 curated national insiders only
- Detail view auto-called Haiku (cost on every view)

### After (V2.0)
```
collector.py (cron every 5 min)
  ├── X API v2 ─────► ┐
  ├── RSS feeds ─────► ├── tag_entities() ──► data/news.db
  └── Reddit JSON ───► ┘

User types "news"  → SQLite read → display (no API call)
User types "news knicks" → SQLite JOIN item_entities → display
User types "news digest" → SQLite read → Haiku clustering → display
```

### SQLite Schema (`data/news.db`)

```sql
items            -- news content (tweets, RSS articles, Reddit posts)
  source_type    -- 'twitter', 'rss', 'reddit'
  source_id      -- dedup key (e.g., 'twitter:12345')
  source_handle  -- @ShamsCharania, ESPN NBA, r/nba
  source_tier    -- 'national', 'beat', 'community'
  body, title, url, published_at, likes, shares, comments

item_entities    -- player/team tags for filtering
  item_id        -- FK to items
  entity_type    -- 'player' or 'team'
  entity_name    -- "Tyrese Maxey" or "NYK"

digests          -- cached Haiku-generated storyline clusters
  scope          -- 'league' or team abbrev
  storylines     -- JSON array [{headline, bullets, sources}]
  item_ids       -- JSON array of source item IDs

collector_state  -- cursor tracking (twitter since_id, etc.)
```

WAL mode for concurrent read/write. 4 indexes on published_at, source_type, source_handle, entity_name.

### Entity Tagger (`utils/entities.py`)

Uses `nba_api.stats.static` (530 active players, 30 teams) to build lookup dicts at import time. Runs on every collected item to populate `item_entities`.

- Full player names checked first (longer patterns win)
- Last names (5+ chars only) checked second — skipped if already matched via full name
- Team nicknames, cities, and abbreviations all resolve to team abbreviation

### Collector Sources (`data/news_sources.json`)

```
twitter.national   10 insiders (Shams, Woj, Stein, etc.)
twitter.beat        6 beat reporters (NYK, PHI, LAL, BOS)
rss                 ESPN NBA feed
reddit              r/nba hot posts (min_score: 50)
```

### Fallback Chain

```
get_news() called
  → Check data/news.db exists?
    → Yes: query SQLite → results found? → return
    → No results or no DB: fall back to live X API (original V1.3 code)
```

Live X API code is fully preserved in `news.py` for this fallback path and is also reused by `collector.py`.

### Digest Mode

`NEWS DIGEST` in the REPL or `get_news_digest` from the agent:

1. Check `digests` table for scope-matching, < 1 hour old → return cached
2. Otherwise: pull last 50 items, send to Claude Haiku with clustering prompt
3. Haiku returns JSON array of storylines (headline, bullets, sources)
4. Store in `digests` table, return to user

### Detail View (Reworked)

V1.3 auto-called Haiku on every detail view. V2 shows full text immediately, offers `[s]ummarize` as an on-demand command. Enter goes back without any API call.

### Cron Setup

```bash
# News every 5 minutes
*/5 * * * * cd /path/to/billy && .venv/bin/python collector.py >> .billy/collector.log 2>&1
# Digest every hour
0 * * * * cd /path/to/billy && .venv/bin/python collector.py --digest >> .billy/collector.log 2>&1
# Contracts daily at 6am
0 6 * * * cd /path/to/billy && .venv/bin/python collector.py --contracts >> .billy/collector.log 2>&1
```

---

## Contracts Pipeline (V2.1)

Contracts moved from a static Spotrac CSV to automated scraping from Basketball-Reference.

### Before (V1)
```
Spotrac premium → manual CSV export → tools/contracts.py loads CSV → parse at runtime
```
- Required manual re-export after trades, signings, waivers
- No salary cap data, no team payroll totals

### After (V2.1)
```
collector.py --contracts (daily cron)
  ├── GET /contracts/players.html ──► pd.read_html() ──► player_contracts table
  └── GET /contracts/              ──► pd.read_html() ──► team_payrolls table
                                                          contracts_meta (salary cap)

tools/contracts.py
  ├── get_player_contract() ──► SQLite first, CSV fallback
  ├── get_team_salaries()   ──► SQLite first, CSV fallback
  └── get_team_cap_info()   ──► SQLite only (NEW)
```

### Key Design Decisions
- **JSON salary columns** — `salaries_json` stores `{"2025-26": 59606817, ...}`. No schema migration needed when seasons roll over.
- **Full replace on scrape** — `DELETE FROM` + `INSERT` all rows. ~467 players is tiny.
- **3-second delay** between the 2 Basketball-Reference requests (respectful scraping).
- **Team abbreviation mapping** — Basketball-Reference uses non-standard abbreviations: `CHO→CHA`, `PHO→PHX`, `BRK→BKN`.
- **Position field dropped** — Basketball-Reference contracts page doesn't include position. Returned as `None`; agent uses `get_player_info` instead.
- **`aav_int` = current season salary** — Not true AAV. This preserves backward compatibility with `quant.py`'s trade machine which reads `player['aav_int']` for CBA salary matching.

---

## Constraints

| Aspect | Current | Future |
|--------|---------|--------|
| **Database** | SQLite for news + contracts (via collector) | Extend to cache stats queries |
| **Queue** | None — synchronous | Redis for async jobs |
| **Caching** | News cached in SQLite, digests cached 1hr | Redis with TTL by data type |
| **Auth** | None — single user | API keys, user sessions |
| **Deployment** | Local Python + cron | Docker, cloud hosting |
| **Observability** | Scratchpad logs + collector.log | LangSmith or similar |

---

## Sequence Diagrams

### Simple Player Lookup

```
User          main.py       Claude API      Tool Executor    nba_api
 │               │               │               │              │
 │──"maxey"─────►│               │               │              │
 │               │──query+tools─►│               │              │
 │               │               │──tool_use─────►│              │
 │               │               │  get_player_stats            │
 │               │               │               │──HTTP────────►│
 │               │               │               │◄─stats────────│
 │               │               │◄─tool_result──│              │
 │               │               │──tool_use─────►│              │
 │               │               │  get_player_contract         │
 │               │               │               │──SQLite/CSV───│
 │               │               │◄─tool_result──│              │
 │               │◄─response─────│               │              │
 │◄─formatted────│               │               │              │
```

### Trade Analysis (Multi-Step)

```
User          Claude API      Tool Executor
 │               │               │
 │──"can knicks─►│               │
 │  trade for    │               │
 │  trae young?" │               │
 │               │──tool_use─────►│  get_player_contract("trae young")
 │               │◄─$43M/yr──────│  (SQLite → CSV fallback)
 │               │──tool_use─────►│  get_team_salaries("NYK")
 │               │◄─roster+$+cap─│  (SQLite → CSV fallback)
 │               │──tool_use─────►│  find_trade_pieces("NYK", 43000000)
 │               │◄─combinations─│
 │               │──tool_use─────►│  check_trade_salary(...)
 │               │◄─valid/invalid│
 │               │──tool_use─────►│  get_player_stats (for fit analysis)
 │               │◄─stats────────│
 │◄─structured───│               │
 │  trade proposal               │
```

---

## Error Handling

| Error | Source | Handling |
|-------|--------|----------|
| Player not found | nba_api | Return suggestions via fuzzy match |
| API rate limit | Odds API | Return "data unavailable" + retry hint |
| Network timeout | Any HTTP | Retry once, then graceful failure |
| Invalid tool input | Claude | Validate in tool function, return error dict |
| Contracts DB missing | SQLite | Fall back to Spotrac CSV |
| BBRef scrape fail | HTTP/HTML | Log error, contracts.db retains last good data |

```python
# Example error handling in tool
def get_player_stats(player_name: str) -> dict:
    try:
        # ... lookup logic
    except requests.Timeout:
        return {"error": "NBA API timeout. Try again."}
    except Exception as e:
        return {"error": f"Failed to fetch stats: {str(e)}"}
```

---

## Environment Variables

```bash
# .env
ANTHROPIC_API_KEY=sk-ant-...
THE_ODDS_API_KEY=your-odds-api-key
X_BEARER_TOKEN=your-x-bearer-token    # X API v2 (contains literal %2B/%3D — do NOT decode)
```

Load with:
```python
from dotenv import load_dotenv
load_dotenv()
```

---

## Dependencies

```
# requirements.txt
anthropic>=0.39.0
nba_api>=1.4.1
pandas>=2.0.0
requests>=2.31.0
python-dotenv>=1.0.0
feedparser>=6.0.0       # RSS parsing for news collector
lxml>=4.9.0             # HTML table parsing for contracts scraper
```

**Stdlib (no install needed):** `sqlite3`, `json`, `datetime`, `re`, `argparse`, `time`, `io`
