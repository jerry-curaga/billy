# Billy

**Your Personal Sports Quant**

An AI-powered NBA research terminal. Ask questions in plain English — get stats, trends, trade analysis, betting lines, and news back in structured tables.

Named after Billy Beane (Moneyball).

```
╔══════════════════════════════════════════╗
║   ██████╗ ██╗██╗     ██╗  ██╗   ██╗     ║
║   ██╔══██╗██║██║     ██║  ╚██╗ ██╔╝     ║
║   ██████╔╝██║██║     ██║   ╚████╔╝      ║
║   ██╔══██╗██║██║     ██║    ╚██╔╝       ║
║   ██████╔╝██║███████╗███████╗██║        ║
║   ╚═════╝ ╚═╝╚══════╝╚══════╝╚═╝        ║
║                                          ║
║   Your Personal Sports Quant             ║
╚══════════════════════════════════════════╝
```

---

## Quick Start

```bash
# 1. Clone and set up
git clone https://github.com/jerry-curaga/billy.git
cd billy
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2. Add your API keys
cp .env.example .env
# Edit .env with your keys

# 3. Run
./start.sh
# or: python main.py
```

## API Keys

| Key | Source | Required |
|-----|--------|----------|
| `ANTHROPIC_API_KEY` | [console.anthropic.com](https://console.anthropic.com/) | Yes |
| `THE_ODDS_API_KEY` | [the-odds-api.com](https://the-odds-api.com/) | Yes (500 req/mo free) |
| `X_BEARER_TOKEN` | [developer.x.com](https://developer.x.com/) | For news features |

---

## What It Does

**Player research** — stats, bios, contracts, career history
```
> maxey
> compare maxey brunson
> is maxey trending up?
```

**Team analysis** — rosters, salaries, cap space
```
> knicks salaries
> how much cap space do the lakers have?
```

**Deep stats** — quarter splits, clutch performance, shot zones, defensive matchups
```
> top 10 4th quarter scorers
> best Q4 3pt shooters with 50+ attempts
> clutch scorers
> best corner 3 shooters
> best defenders against brunson
> who does wembanyama guard?
```

**Betting** — odds, spreads, totals, player props
```
> odds lakers celtics
> today's nba odds
```

**Trade analysis** — salary matching, CBA validation
```
> can the knicks trade for trae young?
```

**Live scores & standings**
```
> scores
> scores yesterday
> scores standings
```

**News** — aggregated from X, RSS, and Reddit with AI-powered digests
```
> news
> news knicks
> news digest
> any trade rumors about the knicks?
```

---

## Architecture

Billy is a **tool-augmented Claude agent** running in a terminal REPL.

```
User query → REPL (main.py) → Claude agent (agent.py) → Tool calls → Claude → Formatted response
                  ↓
          Special commands (scores, news) bypass the agent for zero LLM cost
```

- **25 tools** across 6 modules: stats, scores, contracts, odds, news, quant
- **Agent loop** with max 10 tool calls per query
- **Collector** (`collector.py`) runs via cron to populate SQLite databases with news and contract data
- **Entity tagger** (`utils/entities.py`) maps player/team names in headlines for smart filtering

See [AGENTS.md](AGENTS.md) for details on the agent architecture.

## Data Sources

| Source | Data |
|--------|------|
| [nba_api](https://github.com/swar/nba_api) | Stats, game logs, rosters, shot zones, matchups, advanced metrics |
| [The Odds API](https://the-odds-api.com/) | Betting lines, player props |
| [Basketball-Reference](https://www.basketball-reference.com/) | Contracts, payrolls, salary cap (scraped daily) |
| X API v2 | NBA insider tweets |
| RSS | ESPN NBA news |
| Reddit | r/nba hot posts |

---

## Collector

Background data pipeline for news and contracts. Run via cron or manually.

```bash
# Fetch news (X, RSS, Reddit → SQLite)
python collector.py --verbose

# Generate AI digest of recent headlines
python collector.py --digest

# Scrape contracts from Basketball-Reference
python collector.py --contracts --verbose
```

Recommended cron schedule:
```
*/5 * * * * cd /path/to/billy && ./collector.sh
0 * * * *   cd /path/to/billy && ./collector.sh --digest
0 6 * * *   cd /path/to/billy && ./collector.sh --contracts
```

Without the collector, news falls back to live X API calls and contracts fall back to the static CSV.

---

## Project Structure

```
billy/
├── main.py              # REPL entry point + scores/news sub-modes
├── agent.py             # Claude agent loop + 25 tool definitions
├── collector.py         # News + contracts collector (cron)
├── prompts/
│   └── system.txt       # System prompt (20 rules)
├── tools/
│   ├── stats.py         # nba_api: stats, quarter, clutch, zones, matchups
│   ├── scores.py        # Scoreboard, box scores, standings
│   ├── contracts.py     # Contract data (SQLite-first, CSV fallback)
│   ├── odds.py          # Odds API: spreads, totals, props
│   ├── news.py          # News reader (SQLite-first, X API fallback)
│   └── quant.py         # Trends, splits, CBA trade engine
├── utils/
│   ├── logging.py       # Query logging to scratchpad
│   ├── formatting.py    # Output formatting
│   └── entities.py      # NBA entity tagger (players, teams)
├── data/
│   ├── nba_contracts.csv    # Spotrac export (fallback)
│   └── news_sources.json    # Multi-source config (X, RSS, Reddit)
└── plans/                   # PRD, architecture, task tracking
```

---

## Known Limitations

- **nba_api** has a 0.6s rate limit between calls
- **Odds API** free tier is 500 requests/month; props require paid tier
- **Trade machine** only supports basic CBA 125% rule (no apron tiers, TPEs, or 3-team trades)
- **Matchup data** is current-season only
- **Entity tagger** excludes short last names (< 5 chars) to avoid false positives

---

## License

MIT
