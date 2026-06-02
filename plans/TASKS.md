# Billy Tasks

## Status: V2.1 Complete ✓

Core terminal (V1) + deep analysis (V1.1) + per-game matchups (V1.2) + news wire (V1.3) + collector-based news V2 (V2.0) + automated contracts (V2.1).

---

## V1 — Core Terminal ✓

### Phase 1: Foundation ✓
- [x] Set up Python project structure
- [x] Create virtual environment + requirements.txt
- [x] Load environment variables (.env)
- [x] Integrate nba_api — basic player/team lookups
- [x] Load Spotrac CSV — parse contract data
- [x] Integrate Odds API — fetch betting lines
- [x] Set up Claude agent with tool calling
- [x] Add scratchpad logging (`.billy/scratchpad/`)
- [x] Add step limits (max 10 tool calls per query)

### Phase 2: Core Terminal ✓
- [x] `get_player_stats` — season averages from nba_api
- [x] `get_player_contract` — salary/years from Spotrac CSV
- [x] `get_game_log` — last N games for a player
- [x] `get_team_roster` — current roster with positions
- [x] `get_team_salaries` — all contracts for a team
- [x] `get_odds` — spreads, totals, moneylines
- [x] `get_props` — player prop lines (limited on free tier)
- [x] Player comparison (via Claude synthesis)

### Phase 3: Quant Tools ✓
- [x] `compute_trend` — last N games vs season average
- [x] `compute_splits` — home/away performance
- [x] `compute_splits` — vs specific team history
- [x] `compute_splits` — recent form comparison

### Phase 4: Trade Machine ✓
- [x] CBA salary matching engine (125% + $100K rule)
- [x] `find_trade_pieces` — identify matching salaries on a team
- [x] `check_trade_salary` — validate a proposed trade

### Phase 5: Polish ✓
- [x] Basic error handling in all tools
- [x] Response formatting (via system prompt)
- [x] Scratchpad logging for debugging
- [ ] Edge case testing (requires local env)
- [x] README with setup instructions

## V1.1 — Deep Analysis ✓

- [x] `get_league_leaders` — base + advanced stats, min_mpg filter
- [x] `get_quarter_stats` — per-quarter stats, totals mode with min_fga
- [x] `get_clutch_stats` — clutch time leaders
- [x] `get_shot_zone_leaders` — shooting by court zone
- [x] `get_matchup_stats` — player-vs-player defense with team enrichment

## V1.2 — Per-Game Data ✓

- [x] `get_game_matchups` — per-game player-vs-player matchups (BoxScoreMatchupsV3)

## V1.3 — News Wire ✓

- [x] `get_news` — X API v2 search/recent
- [x] `search_insiders` / `search_topic` — curated + topic search
- [x] `get_tweet_detail` — single tweet detail view
- [x] NEWS REPL sub-mode with pagination
- [x] Haiku TL;DR in detail view
- [x] `data/news_sources.json` — 10 curated insiders

## V2.0 — News V2 (Collector + Multi-Source + Digest) ✓

### Phase 1: Entity Tagger + SQLite + Collector ✓
- [x] `utils/entities.py` — tag_entities() using nba_api static data
- [x] `collector.py` — standalone collector with SQLite schema
- [x] `data/news_sources.json` — restructured to tiered multi-source format
- [x] SQLite schema: items, item_entities, digests, collector_state (WAL mode, 4 indexes)
- [x] X API fetcher with since_id incremental fetching
- [x] Beat reporter support (6 reporters for NYK/PHI/LAL/BOS)

### Phase 2: SQLite-First News + Detail View Rework ✓
- [x] `news.py` reads from SQLite first, falls back to live X API
- [x] Team-aware filtering via entity join (e.g., "news knicks" → NYK items)
- [x] Free-text LIKE search for non-team topics
- [x] Detail view reworked: removed auto-Haiku, added [s]ummarize on-demand
- [x] Both old (flat accounts) and new (tiered) news_sources.json formats supported

### Phase 3: RSS + Reddit Sources ✓
- [x] `_fetch_rss()` — feedparser with graceful skip if not installed
- [x] `_fetch_reddit()` — Reddit JSON API with min_score filter
- [x] `feedparser>=6.0.0` added to requirements.txt
- [x] Source type display in REPL (r/ prefix for Reddit, feed name for RSS)

### Phase 4: Digest Mode ✓
- [x] `NEWS DIGEST` REPL command with optional team scope
- [x] `get_digest()` in news.py — cached (1hr) or on-demand via Haiku
- [x] `generate_digest()` in collector.py — cron-based pre-generation
- [x] `--digest` flag for collector.py
- [x] Storyline display format (headline, bullets, sources)

### Phase 5: Agent Integration + Docs ✓
- [x] `get_news_digest` tool in agent.py (tool #20)
- [x] System prompt rule 19 updated for digest
- [x] CLAUDE.md updated to V2.0
- [x] `collector.sh` convenience wrapper

## V2.1 — Automated Contracts (Basketball-Reference) ✓

### Phase 1: Scraper + SQLite Schema ✓
- [x] `init_contracts_db()` — SQLite schema with WAL mode (player_contracts, team_payrolls, contracts_meta)
- [x] `_fetch_contracts()` — scrapes Basketball-Reference player contracts + team payrolls
- [x] `--contracts` CLI flag for collector.py
- [x] Multi-level column flattening for `pd.read_html()` tables
- [x] Salary cap extraction from page HTML
- [x] Team abbreviation mapping (CHO→CHA, PHO→PHX, BRK→BKN)
- [x] JSON salary columns for year-by-year data (no schema migration on season change)
- [x] `lxml>=4.9.0` added to requirements.txt

### Phase 2: SQLite-First Reader ✓
- [x] `contracts.py` rewritten: SQLite-first with CSV fallback
- [x] `get_player_contract()` — year-by-year breakdown, guaranteed money
- [x] `get_team_salaries()` — now includes salary cap and cap space
- [x] `get_team_cap_info()` — new tool: payroll, cap, cap space, multi-year outlook
- [x] `_current_season_key()` — dynamic season detection
- [x] Backward compatible with `quant.py` trade machine (`aav_int`, `player` keys preserved)

### Phase 3: Agent Integration ✓
- [x] `get_team_cap_info` tool #21 in agent.py
- [x] Updated descriptions for `get_player_contract` and `get_team_salaries`
- [x] Status message for new tool

### Phase 4: Docs ✓
- [x] CLAUDE.md updated (tools table, file structure, data sources, helpers, architecture notes)
- [x] README.md updated (data sources, cron, project structure, known limitations)
- [x] TASKS.md updated (this section)
- [x] ARCHITECTURE.md updated (diagram, contracts pipeline, file structure, deps)

---

## Data Sources Status
- [x] nba_api — integrated
- [x] The Odds API — key configured
- [x] Basketball-Reference — contracts scraped daily via `collector.py --contracts`
- [x] Spotrac contracts — CSV kept as fallback
- [x] X API v2 — bearer token in .env (national + beat reporters)
- [x] RSS feeds — ESPN NBA via feedparser
- [x] Reddit — r/nba hot posts via JSON API
- [x] SQLite — news.db (news, entities, digests) + contracts.db (player contracts, team payrolls, cap)

---

## Known Limitations

| Issue | Impact | Workaround |
|-------|--------|------------|
| nba_api rate limits | Slow responses | 0.6s delay between calls |
| Odds API free tier | 500 req/month | Monitor usage |
| Contract data | Position field unavailable from BBRef | Agent uses `get_player_info` for position |
| Props limited | Free tier restriction | Upgrade Odds API if needed |
| Entity tagger | Short last names excluded (Fox, Ball) | Only 5+ char last names indexed |
| Reddit unauthenticated | Rate limited by User-Agent | Collector runs every 5 min, not continuous |
| RSS feeds limited | Only ESPN NBA currently | Add more feeds to news_sources.json |

---

## Future Roadmap

### Production Deployment
- [ ] Auto-install collector schedule (`--install-cron` flag or systemd unit file)
- [ ] Log rotation for `.billy/collector.log`
- [ ] Health check / alerting if collector stops running
- [ ] Docker setup

### Features
- [ ] News push notifications via Telegram
- [ ] Local LLM for cost optimization
- [ ] Response caching layer (extend SQLite to stats)
- [ ] Extended CBA rules (trade exceptions, aggregation)
- [ ] Rest days split analysis
- [ ] Streamlit web UI (optional)
- [ ] More beat reporters in news_sources.json
- [ ] Sentiment analysis on collected news items
