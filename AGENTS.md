# AGENTS.md

How AI agents work in Billy.

---

## Overview

Billy uses a single **tool-augmented Claude agent** that receives natural language queries and answers them by calling a suite of NBA data tools. There is no multi-agent orchestration — one agent handles everything.

The agent runs Claude Sonnet (`claude-sonnet-4-20250514`) with a system prompt containing 20 rules that govern output format, tool selection, and response behavior.

---

## Agent Loop

```
User query
    ↓
main.py REPL
    ↓ (special commands like "scores" or "news" bypass the agent)
agent.py :: run_agent(query, history, on_status)
    ↓
Claude API call (system prompt + conversation history + 25 tools)
    ↓
┌─── Agent decides which tools to call ───┐
│                                         │
│   Tool call → execute_tool() → result   │
│   Tool call → execute_tool() → result   │
│   ... (up to 10 tool calls per query)   │
│                                         │
│   Tool results fed back to Claude       │
│   Claude generates final response       │
└─────────────────────────────────────────┘
    ↓
Formatted text response → user
```

Each iteration:
1. Claude receives the conversation (including prior tool results) and decides whether to call tools or respond
2. If tool calls are present, they are executed sequentially and results are appended
3. The loop continues until Claude produces a text response (no more tool calls) or the 10-call safety limit is hit

---

## Tools (25 total)

Tools are plain Python functions organized by domain. The agent selects tools based on the query and the system prompt rules.

### `tools/stats.py` — Core NBA Stats
| Tool | What it does |
|------|-------------|
| `get_player_info` | Bio: height, weight, draft, college |
| `get_player_stats` | Season averages + career summary (all seasons) |
| `get_game_log` | Recent game-by-game stats |
| `get_team_roster` | Current roster |
| `get_league_leaders` | League-wide stat leaders (base + advanced) |
| `get_quarter_stats` | Per-quarter stats (Q1-Q4), supports totals mode |
| `get_clutch_stats` | Clutch time performance (last 5 min, within 5 pts) |
| `get_shot_zone_leaders` | Shooting by court zone (corners, paint, mid-range) |
| `get_matchup_stats` | Player-vs-player defensive matchups (season-wide) |
| `get_game_matchups` | Per-game player-vs-player matchups (requires game_id) |

### `tools/scores.py` — Live Scores & Standings
| Tool | What it does |
|------|-------------|
| `get_scoreboard` | Today's/yesterday's games with scores and status |
| `get_game_detail` | Game detail: quarters, top performers, team stats |
| `get_box_score` | Full player-by-player box score |
| `get_standings` | Conference standings |

### `tools/contracts.py` — Salary & Cap Data
| Tool | What it does |
|------|-------------|
| `get_player_contract` | Player salary, years remaining, year-by-year breakdown |
| `get_team_salaries` | All team contracts + cap space |
| `get_team_cap_info` | Payroll, salary cap, cap space, multi-year outlook |

### `tools/odds.py` — Betting Lines
| Tool | What it does |
|------|-------------|
| `get_odds` | Spreads, totals, moneylines for upcoming games |
| `get_events` | NBA event list with IDs (needed for props) |
| `get_game_odds` | Single-game odds by event ID |
| `get_props` | Player props by event ID (paid tier) |

### `tools/news.py` — News & Injury Reports
| Tool | What it does |
|------|-------------|
| `get_news` | NBA headlines from SQLite (fallback: live X API) |
| `get_news_digest` | AI-clustered storyline digest via Haiku |
| `get_injury_report` | Mines news DB for injury keywords by team |

### `tools/quant.py` — Quantitative Analysis
| Tool | What it does |
|------|-------------|
| `compute_trend` | Recent vs season average (up/down/flat) |
| `compute_splits` | Home/away, vs team, recent form splits |
| `check_trade_salary` | CBA 125% salary matching validation |
| `find_trade_pieces` | Find salary-matching trade combinations |

---

## System Prompt

The system prompt (`prompts/system.txt`) contains 20 rules that control agent behavior:

- **Rule 1** — Structured output, tables, no prose
- **Rule 2** — Always use tools, never fabricate stats
- **Rule 3** — Treat each message independently (prevent conversation bleed)
- **Rules 4-10** — Domain-specific guidance: player lookups, trends, splits, trades, betting, errors, comparisons
- **Rules 11-15** — Tool-specific guidance: quarter stats, clutch, league leaders, shot zones, matchups
- **Rules 17-20** — Season awareness, per-game matchups, news, scores

---

## REPL Bypass Modes

Some commands skip the agent entirely for zero LLM cost:

| Command | Handler | Data Source |
|---------|---------|------------|
| `scores` | `main.py` scores sub-mode | `ScoreboardV2` + Odds API overlay |
| `news` | `main.py` news sub-mode | SQLite `news.db` (fallback: X API) |
| `news digest` | `main.py` news sub-mode | SQLite cached digest (or Haiku generation) |

These render directly in the terminal without an agent call.

---

## Collector Agent

`collector.py` is a standalone data pipeline (not a Claude agent) that populates SQLite databases:

- **News**: Fetches from X API v2, RSS feeds, and Reddit into `data/news.db`
- **Entity tagging**: Tags each headline with player/team mentions for smart filtering
- **Digest generation**: Clusters recent headlines into storylines via Claude Haiku
- **Contracts**: Scrapes Basketball-Reference into `data/contracts.db`

Designed to run via cron every 5 minutes (news) and daily (contracts).

---

## Key Design Decisions

1. **Single agent, many tools** — no multi-agent routing. One Claude call with 25 tools available. The system prompt steers tool selection.

2. **Predefined tools over dynamic endpoints** — we tried dynamic API discovery but it added token overhead. Each tool is focused and returns only what's needed.

3. **SQLite-first with live fallbacks** — news and contracts prefer local SQLite (populated by collector). Falls back to live APIs when DB is unavailable.

4. **No hardcoded seasons** — `_current_season()` computes the NBA season string dynamically based on the current date.

5. **Safety limit** — max 10 tool calls per query prevents runaway loops.

6. **Conversation bleed mitigation** — Rule 3 instructs the model to treat each message as the first. Not perfect, but effective.
