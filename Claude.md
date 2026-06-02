# Billy — Claude Context Document

Context document for agents working on Billy.

---

## Quick Reference

| Item | Value |
|------|-------|
| **Status** | V2.3 — game insights: odds, props, injuries overlaid on scores REPL |
| **What** | NBA research terminal with natural language interface |
| **Stack** | Python + Claude API + nba_api + Odds API + X API v2 + SQLite |
| **Run** | `./start.sh` (uses `.venv`) |
| **Model** | `claude-sonnet-4-20250514` (set in `agent.py`) |

---

## Project Overview

**Billy** is an AI-powered sports quant terminal — a natural language interface to real-time NBA data for fans, fantasy players, and bettors.

**Tagline:** Your personal sports quant.

**Name origin:** Billy Beane (Moneyball)

---

## File Structure

```
billy/
├── .env                      # API keys
├── CLAUDE.md                 # This file
├── README.md                 # User-facing docs
├── main.py                   # REPL entry point
├── agent.py                  # Claude agent + tools
├── collector.py              # News + contracts collector (cron)
├── collector.sh              # Convenience wrapper for collector
├── requirements.txt
├── prompts/
│   └── system.txt            # System prompt (19 rules)
├── tools/
│   ├── stats.py              # nba_api wrappers (core analysis)
│   ├── scores.py             # Scoreboard, box scores, standings
│   ├── contracts.py          # Contract data (SQLite-first, CSV fallback)
│   ├── odds.py               # Odds API wrappers
│   ├── news.py               # SQLite-first news (fallback: live X API)
│   └── quant.py              # Trends, splits, CBA
├── utils/
│   ├── logging.py            # Scratchpad logger
│   ├── formatting.py         # Output formatting
│   └── entities.py           # NBA entity tagger (players, teams)
├── data/
│   ├── nba_contracts.csv     # Spotrac export (CSV fallback)
│   ├── contracts.db          # SQLite contract database (created by collector --contracts)
│   ├── news_sources.json     # Multi-source config (Twitter, RSS, Reddit)
│   └── news.db               # SQLite news database (created by collector)
└── plans/
    ├── PRD.md                # Product requirements
    ├── ARCHITECTURE.md       # Technical architecture
    ├── TASKS.md              # Implementation tracking
    ├── features/
    │   └── trade_machine.md  # Trade machine status & known issues
    └── research/
        └── storychase-reference.md
```

---

## Tools Implemented

### Core (V1)

| Tool | Source | Function |
|------|--------|----------|
| `get_player_info` | nba_api `CommonPlayerInfo` | Bio: height, weight, draft, college |
| `get_player_stats` | nba_api `PlayerCareerStats` | Season averages (PTS, AST, REB, etc.). Optional `season` param for previous seasons. Returns `career_summary` with all seasons. |
| `get_game_log` | nba_api `PlayerGameLog` | Recent game-by-game stats. Optional `season` param for previous seasons. |
| `get_team_roster` | nba_api `CommonTeamRoster` | Current roster |
| `get_player_contract` | SQLite (CSV fallback) | Salary, years remaining, year-by-year breakdown |
| `get_team_salaries` | SQLite (CSV fallback) | All team contracts + cap space |
| `get_team_cap_info` | SQLite | Team payroll, salary cap, cap space, multi-year outlook |
| `get_odds` | Odds API | Spreads, totals, moneylines |
| `get_events` | Odds API | NBA event list with IDs (needed for props endpoint) |
| `get_game_odds` | Odds API | Spreads/totals/moneyline for single event by ID |
| `get_props` | Odds API (paid tier) | Player props by event ID, grouped by player. Markets: points, assists, rebounds. |
| `compute_trend` | Built-in | Recent vs season avg (↑/↓/→) |
| `compute_splits` | Built-in | Home/away, vs team, recent form |
| `check_trade_salary` | Built-in | CBA 125% rule validation |
| `find_trade_pieces` | Built-in | Salary matching combos |

### Deep Analysis (V1.1)

| Tool | Source | Function |
|------|--------|----------|
| `get_league_leaders` | nba_api `LeagueDashPlayerStats` | League-wide leaders. Base stats (pts, ast, reb, blk, stl, stocks) AND advanced (def_rating, off_rating, net_rating, ts_pct, usg_pct). Has `min_mpg` filter. |
| `get_quarter_stats` | nba_api `LeagueDashPlayerStats` (period param) | Per-quarter stats (Q1-Q4). Supports `totals=true` with `min_fga` for actual attempt filtering. |
| `get_clutch_stats` | nba_api `LeagueDashPlayerClutch` | Clutch time stats (last 5 min, within 5 pts) |
| `get_shot_zone_leaders` | nba_api `LeagueDashPlayerShotLocations` | Shooting by court zone: left/right corner 3, above the break, mid-range, paint, restricted area. Zone='all' for full breakdown. |
| `get_matchup_stats` | nba_api `LeagueSeasonMatchups` | Player-vs-player defense. mode='offense': who defends this player. mode='defense': who does this player guard. Enriched with current team. |

### Per-Game Data (V1.2)

| Tool | Source | Function |
|------|--------|----------|
| `get_game_matchups` | nba_api `BoxScoreMatchupsV3` | Per-game player-vs-player matchups. Use for "who defended X last night". Requires game_id. |

### Scores & Standings (V2.2)

| Tool | Source | Function |
|------|--------|----------|
| `get_scoreboard` | nba_api `ScoreboardV2` | Today's/yesterday's games with scores, status, quarters. Powers REPL `SCORES` command. |
| `get_game_detail` | nba_api `BoxScoreSummaryV3` + `BoxScoreTraditionalV3` | Game detail: quarters, top performers, team stats, attendance. |
| `get_box_score` | nba_api `BoxScoreTraditionalV3` | Full player-by-player box score with starters/bench split. |
| `get_standings` | nba_api `LeagueStandingsV3` | Conference standings: W-L, PCT, GB, L10, streak. |

### News V2 (V2.0) + Injury Report (V2.3)

| Tool | Source | Function |
|------|--------|----------|
| `get_news` | SQLite (fallback: X API v2) | Multi-source NBA news. SQLite-first with live X API fallback. Team-aware filtering via entity tags. Powers REPL `NEWS` command. |
| `get_news_digest` | SQLite + Claude Haiku | Clusters recent headlines into 3-7 storylines. Cached for 1 hour. Optional team scope. Powers REPL `NEWS DIGEST` command. |
| `get_injury_report` | SQLite (news DB) | Mines injury-related headlines for a team. Keyword search on news items joined through `item_entities`. Default 48h lookback. |

### Collector (`collector.py`)

Standalone script run via cron. Fetches from X API, RSS, and Reddit into `data/news.db`. Also scrapes contract data from Basketball-Reference into `data/contracts.db`.

| Function | Purpose |
|----------|---------|
| `_fetch_twitter(conn, config)` | Fetches tweets from national + beat reporters, uses `since_id` for incremental fetches |
| `_fetch_rss(conn, config)` | Parses RSS feeds via `feedparser` (graceful skip if not installed) |
| `_fetch_reddit(conn, config)` | Fetches from Reddit JSON API, filters by `min_score` |
| `generate_digest(conn, scope)` | Generates Haiku-powered digest, stores in `digests` table |
| `init_db()` | Creates news SQLite schema (WAL mode, 4 tables, 4 indexes) |
| `init_contracts_db()` | Creates contracts SQLite schema (WAL mode, 3 tables, 2 indexes) |
| `_fetch_contracts(conn, verbose)` | Scrapes Basketball-Reference player contracts + team payrolls |

### Entity Tagger (`utils/entities.py`)

| Function | Purpose |
|----------|---------|
| `tag_entities(text)` | Returns `{"players": [...], "teams": [...]}` from text. Uses nba_api static data. |

### Shared Helpers in `news.py`

| Helper | Purpose |
|--------|---------|
| `_read_from_db(topic, limit)` | Queries SQLite. Team-aware if topic matches a known team. |
| `_format_db_row(row)` | Maps SQLite row to headline dict format |
| `_topic_to_team(topic)` | Maps team name/nickname/abbrev to abbreviation |
| `get_digest(scope)` | Reads cached digest or generates on-demand via Haiku |
| `get_injury_report(team, hours)` | Mines news DB for injury keywords by team. Joins `item_entities`. |
| `search_insiders(limit)` | Builds `from:handle` OR query for curated insiders, calls X search/recent |
| `search_topic(topic, limit)` | Searches `(topic) (NBA OR basketball) -is:retweet` |
| `get_tweet_detail(tweet_id)` | Fetches single tweet by ID for detail view |
| `_load_sources()` | Lazy-loads `news_sources.json` (cached) |
| `_parse_tweets(data)` | Parses X API v2 response, joins `includes.users` by `author_id` |
| `_format_time_ago(iso_timestamp)` | Relative timestamps (`"2h ago"`, `"15m ago"`) |
| `_headers()` | Returns `{"Authorization": "Bearer <token>"}` |
| `_INJURY_KEYWORDS` | Hardcoded list of injury-related terms for `get_injury_report` filtering |

### Shared Helpers in `odds.py`

| Helper | Purpose |
|--------|---------|
| `_team_matches(query, name)` | Matches team query to Odds API name. Supports abbreviations via `_ABBREV_TO_FULL`. |
| `_match_event_to_teams(events, t1, t2)` | Finds Odds API event ID matching two teams. Used by scores REPL to get props. |
| `_ABBREV_TO_FULL` | Dict mapping NBA abbreviations → full team names (built from nba_api static data). |

### Shared Helpers in `stats.py`

| Helper | Purpose |
|--------|---------|
| `_current_season()` | Computes NBA season string dynamically (e.g., '2025-26'). NBA seasons start in Oct. |
| `_find_player_id()` | Player name → ID lookup (exact then partial match) |
| `_find_team_id()` | Team name/abbrev → ID lookup |
| `_add_computed_columns(df)` | Adds derived columns (STOCKS = STL + BLK) to DataFrames |
| `_safe_float(row, col)` | Robust column extraction for Base/Advanced DataFrames |
| `_extract_player_row(row)` | Standardized output from league dash data. Handles both Base and Advanced measure types. |
| `_build_team_map()` | Builds player_id → current team_abbreviation map. Used by matchup tool. |
| `_extract_matchup_row(row, team_map)` | Standardized output from matchup data with team enrichment. |
| `STAT_COLUMNS` | Maps user-friendly stat names to DataFrame columns |
| `ADVANCED_STAT_COLUMNS` | Maps advanced stat names requiring `measure_type_detailed_defense="Advanced"` |
| `LOWER_IS_BETTER` | Set of stats where ascending sort is correct (DEF_RATING) |
| `SHOT_ZONES` | Maps user-friendly zone names to API column names |

### Shared Helpers in `contracts.py`

| Helper | Purpose |
|--------|---------|
| `_current_season_key()` | Computes season key (e.g., '2025-26') for JSON salary lookups. Same logic as stats.py. |
| `_get_db()` | Returns SQLite connection if `data/contracts.db` exists, else `None` |
| `_get_player_contract_db(conn, name)` | SQLite reader: player contract with year-by-year breakdown |
| `_get_team_salaries_db(conn, abbrev)` | SQLite reader: all team contracts + cap info |
| `_get_player_contract_csv(name)` | CSV fallback: original Spotrac loader |
| `_get_team_salaries_csv(abbrev)` | CSV fallback: original Spotrac loader |
| `_load_contracts_csv()` | Lazy-loads and caches Spotrac CSV DataFrame |

---

## Data Sources

| Source | Data | Status |
|--------|------|--------|
| **nba_api** | Stats, game logs, rosters, shot zones, matchups, advanced | ✓ Integrated |
| **The Odds API** | Betting lines + player props (paid tier) | ✓ Key in .env |
| **Basketball-Reference** | Contracts, team payrolls, salary cap | ✓ Scraped daily via `collector.py --contracts` |
| **Spotrac CSV** | Contracts, salaries (fallback) | ✓ Static CSV, used when contracts.db unavailable |
| **X API v2** | NBA insider tweets (national + beat reporters) | ✓ Bearer token in .env |
| **RSS feeds** | ESPN NBA news | ✓ Via collector (feedparser) |
| **Reddit** | r/nba hot posts (min 50 score) | ✓ Via collector (JSON API) |
| **SQLite** | News items + entity tags + digests; contracts + payrolls | ✓ `data/news.db`, `data/contracts.db` |

---

## System Prompt Rules (prompts/system.txt)

20 numbered rules. Key ones:

| Rule | Purpose |
|------|---------|
| 1. OUTPUT FORMAT | Structured output, tables, no prose |
| 2. TOOL USAGE | Always use tools, never make up stats |
| 3. FOCUS ON CURRENT QUERY | **Critical:** Treat each message as first message. No conversation bleed. |
| 4-10 | Player lookup (with career history awareness), trends, splits, trades, betting, errors, comparisons |
| 11. QUARTER STATS | When to use `get_quarter_stats`. Use `totals=true` with `min_fga` for attempt filters. |
| 12. CLUTCH STATS | When to use `get_clutch_stats` |
| 13. LEAGUE LEADERS & AWARDS | Low min_gp, cross-reference stocks + def_rating, note GP pacing |
| 14. SHOT ZONES | `get_shot_zone_leaders`, call multiple times for multi-zone queries |
| 15. MATCHUPS | `get_matchup_stats` for defensive matchups |
| 17. SEASON AWARENESS | Check game log dates before projecting |
| 18. PER-GAME MATCHUPS | `get_game_matchups` for specific game matchup data (requires game_id) |
| 19. NEWS | `get_news` for specific news, `get_news_digest` for overview/digest |
| 20. SCORES & STANDINGS | `get_scoreboard`, `get_game_detail`, `get_box_score`, `get_standings` |

---

## Key Design Decisions & Patterns

### Season handling
- **No hardcoded season strings.** `_current_season()` computes dynamically based on `datetime.now()`.
- `get_player_stats` and `get_game_log` accept optional `season` param (e.g., `"2023-24"`) for previous season lookups.
- `get_player_stats` always returns `career_summary` — a list of all seasons with GP, PPG, APG, RPG, MPG — so the agent can see a player's full history and drill into specific seasons.
- League-wide tools (`get_league_leaders`, `get_quarter_stats`, etc.) remain current-season only.

### Per-game vs Totals mode
- `get_quarter_stats` supports `totals=true` parameter
- When `totals=true`, returns actual FGM/FGA counts instead of per-game averages
- Use with `min_fga` for queries like "best Q4 3pt shooters with 50+ attempts"
- Returns actual makes/attempts (e.g., "33/62") not interpolated values

### Advanced stats
- `LeagueDashPlayerStats` with `measure_type_detailed_defense="Advanced"` returns DEF_RATING, OFF_RATING, etc.
- Advanced mode does NOT include counting stats. `_extract_player_row()` handles both gracefully.
- DEF_RATING is **lower = better** (ascending sort).
- Use `min_mpg` filter for advanced stats — low-minute players can have misleading ratings.

### Matchup data
- `LeagueSeasonMatchups` returns no team abbreviation. `_build_team_map()` enriches with current teams.
- API aggregates across team stints. Traded players display current team correctly.

### Shot zone data
- `LeagueDashPlayerShotLocations` returns multi-level columns (zone name, stat).
- Uses Totals mode for `min_fga` filtering.

### Computed stats
- `STOCKS = STL + BLK` — added via `_add_computed_columns()`.
- Extensible: add new computed columns there.

### Conversation bleed (ongoing)
- Rule 3: "Treat each message as if it were the FIRST message"
- Model occasionally still references prior turns — rule helps but not 100%

### Tool philosophy
- **Predefined tools over dynamic endpoints.** We tried a hybrid approach with dynamic endpoint discovery but it added token overhead and complexity.
- Add specific tools as new use cases emerge (e.g., `get_game_matchups` for per-game data).
- Each tool should be focused and return only what's needed.

---

## Example Queries

```
> maxey                                    # Player lookup
> compare maxey brunson                    # Side-by-side comparison
> is maxey trending up?                    # Trend analysis
> maxey vs knicks                          # Historical splits
> knicks salaries                          # Team cap situation
> how much cap space do the lakers have?   # Cap info (V2.1)
> odds lakers celtics                      # Betting lines
> top 10 4th quarter scorers               # Quarter stats (per-game)
> best Q4 3pt shooters min 50 attempts     # Quarter stats (totals mode)
> clutch scorers                           # Clutch leaders
> top 10 players by stocks                 # League leaders (computed stat)
> all defense team candidates              # Awards analysis (stocks + def_rating)
> best 3pt shooters left corner            # Shot zone leaders
> curry shot chart breakdown               # zone='all' breakdown
> best defenders against brunson           # Defensive matchups
> how does brunson do against daniels      # Head-to-head
> who does wembanyama guard                # Defensive assignments
> pistons knicks matchups last night       # Per-game matchups (V1.2)
> scores                                  # Today's scoreboard (REPL sub-mode)
> scores yesterday                        # Yesterday's games
> scores standings                        # Conference standings
> news                                    # NBA news feed (REPL sub-mode, from SQLite)
> news knicks                             # Team-filtered news (entity-aware)
> news digest                             # Clustered storyline digest
> news digest knicks                      # Team-scoped digest
> any trade rumors about the knicks?      # Agent-powered news search
> what's happening in the NBA?            # Agent calls get_news_digest
```

---

## Known Issues & Future Work

### Trade Machine (see plans/features/trade_machine.md)
- CBA rules oversimplified (125% + $100K only, no apron logic)
- No apron/tax tracking
- Missing: trade exceptions, sign-and-trades, 3-team trades
- **Status:** Contract data now automated via Basketball-Reference; CBA rule complexity still deferred

### Contract Data
- SQLite-first from Basketball-Reference scraper (`collector.py --contracts`)
- CSV fallback if `contracts.db` doesn't exist
- `_current_season_key()` computes season dynamically (same pattern as stats.py)
- Position field not available from Basketball-Reference — returned as `None`, agent uses `get_player_info`/`get_team_roster` instead

### Conversation Bleed
- System prompt rule 3 addresses this but model occasionally still references prior turns

### News Pipeline
- Entity tagger uses simple `in` matching — short last names (< 5 chars) excluded to avoid false positives (Fox, Ball, etc.)
- If a full-name match is found, the last name won't also match a different player
- `feedparser` import is try/except wrapped — collector still runs X + Reddit if not installed
- Reddit uses unauthenticated JSON endpoint (`/r/nba/hot.json`) — no API key needed, rate-limited by User-Agent
- Digest cache TTL is 1 hour — stale digests are regenerated on-demand

### Production Deployment (Not Yet Done)
- Collector runs manually or via user-configured cron — no auto-install of cron/systemd yet
- Need a `collector.py --install-cron` or systemd unit file for one-command scheduling
- No log rotation on `.billy/collector.log`
- No health check / alerting if collector stops running
- No Docker setup

### Odds API
- `basketball_nba` sport may not be active during All-Star break or offseason — `get_events()` returns empty, odds/props show "unavailable"
- Props require paid tier API key
- `get_game_detail()` can fail for upcoming games (no box score data); scores REPL falls back to scoreboard data
- NaN broadcast values from `ScoreboardV2` are filtered out (pandas NaN → string "nan" check)

### Future Ideas (Deferred)
- News push notifications via Telegram
- Local LLM for cost optimization
- Caching layer for API responses
- Streamlit UI

---

## Architecture Notes

- **Agent loop:** Query → Claude → Tool calls → Claude → Response
- **Safety:** Max 10 tool calls per query
- **Logging:** All queries logged to `.billy/scratchpad/`
- **Rate limits:** 0.6s delay between nba_api calls
- **Team map:** One extra API call per `get_matchup_stats` invocation
- **Tool count:** 25 predefined tools (add more as needed for new use cases)
- **News collector:** `collector.py` fetches from X API, RSS, Reddit into `data/news.db` every 5 min via cron. Uses `since_id` for incremental Twitter fetches.
- **News sub-mode:** `NEWS` REPL command bypasses agent loop (zero LLM cost). Reads from SQLite, falls back to live X API. Detail view has on-demand `s` for Haiku summary.
- **Digest mode:** `NEWS DIGEST` clusters recent headlines into storylines via Haiku. Cached in SQLite for 1 hour.
- **Scores sub-mode:** `SCORES` REPL command bypasses agent loop (zero LLM cost). Uses `ScoreboardV2` for game list, `BoxScoreSummaryV3`/`BoxScoreTraditionalV3` for detail/box scores, `LeagueStandingsV3` for standings. Overlays odds + props from The Odds API and injury notes from news DB. Completed games show odds with O/U result (OVER/UNDER/PUSH). Box scores overlay props hit/miss per player.
- **Odds team matching:** `_team_matches()` in `odds.py` supports abbreviations (NYK, DET) via `_ABBREV_TO_FULL` map built from nba_api static teams. Needed because scoreboard uses abbreviations but Odds API uses full names ("New York Knicks").
- **Props (V2.3):** `get_props(event_id)` takes an Odds API event ID (from `get_events()`), returns player props grouped by player. Requires paid tier API key. `_match_event_to_teams()` maps scoreboard teams to event IDs.
- **Injury report:** `get_injury_report(team_abbrev)` mines `news.db` for injury keywords (injury, ruled out, questionable, DNP, etc.) filtered by team via `item_entities` join. Used in scores sub-mode for both upcoming and completed game views.
- **Contracts collector:** `collector.py --contracts` scrapes Basketball-Reference (2 pages: player contracts + team payrolls) into `data/contracts.db`. Uses `pd.read_html()` + `lxml`. 3-second delay between requests. Team abbreviations mapped via `BBREF_TO_NBA` (CHO→CHA, PHO→PHX, BRK→BKN).
- **Bearer token:** X API bearer token in `.env` contains literal `%2B`/`%3D` characters — these are NOT URL encoding and must NOT be decoded. Used as-is.

See [plans/ARCHITECTURE.md](./plans/ARCHITECTURE.md) for full technical details.
