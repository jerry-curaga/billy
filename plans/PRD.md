# Billy PRD
## Product Requirements Document — V1 (Research Terminal)

**Last Updated:** February 4, 2026
**Owner:** Jerry
**Status:** Draft

---

## 1. Overview

Billy is a console-based sports quant terminal — a natural language interface to real-time NBA data that helps fans, fantasy players, and bettors make informed decisions.

**Tagline:** Your personal sports quant.

**V1 Scope:** Research terminal only. No bet execution, no fantasy lineup management, no accounts.

---

## 2. Problem Statement

Sports fans, fantasy players, and bettors are drowning in data but starving for insight:

- **Fantasy players** check 5+ apps daily, still miss key news
- **Bettors** manually research props across multiple sites
- **Fans** can't evaluate trade feasibility without understanding the salary cap

The tools exist (stats databases, odds trackers, salary cap sites) but they're fragmented, static, and require users to do all the synthesis work.

**Nobody has time to be a full-time sports quant. But everyone wants the benefits of one.**

---

## 3. Solution

Billy is an LLM-powered terminal with real-time sports data and quant tools.

| Component | What It Does |
|-----------|--------------|
| **LLM (Claude)** | Understands questions, orchestrates tools, synthesizes answers |
| **Data Layer** | Real-time access to stats, odds, contracts |
| **Quant Tools** | CBA salary matching, trend detection, split analysis |

**The LLM is the interface. The data and tools are the product.**

---

## 4. Target Users (V1)

All three segments, with Jerry as primary dogfood user:

| Segment | Primary Use Cases |
|---------|-------------------|
| **Fantasy players** | Waiver decisions, player trends, start/sit research |
| **NBA fans** | Trade speculation, team cap analysis, player comparisons |
| **Bettors** | Prop research, matchup analysis, historical splits |

---

## 5. V1 Features

### 5.1 Core Terminal (Lookups)

Basic queries with structured output:

| Command Pattern | Output |
|-----------------|--------|
| `[player]` | Stats, contract, injury status, tonight's game |
| `compare [player] [player]` | Side-by-side comparison table |
| `[team] cap` | Team salary situation, cap space |
| `odds [team] [team]` | Current spreads, totals, moneylines |
| `[player] props` | Tonight's prop lines |
| `[player] last [N] games` | Recent game log |
| `[player] vs [team]` | Historical splits against opponent |
| `[player] home/away` | Home vs away splits |
| `[player] on [rest days] rest` | Performance by rest days |

**Example session:**
```
> maxey

TYRESE MAXEY | PHI | PG | 24 yrs
Season:     26.3 PTS | 5.2 AST | 3.8 REB | 58.2 TS%
Last 5:     29.1 PTS ↑ | 6.0 AST ↑ | 51% FG
Tonight:    vs NYK @ 7:30 ET | GTD (ankle)
Contract:   $40.8M / 5 yr (Year 2)

> compare maxey brunson

            MAXEY       BRUNSON
PTS         26.3        28.1
AST         5.2         7.4
TS%         58.2%       59.1%
Salary      $40.8M      $39.1M
Trend       ↑ Hot       → Steady
```

### 5.2 Trade Machine with Reasoning

Not just salary validation — explains WHY a trade makes sense.

**Input:** `Can the Knicks trade for [player]?`

**Output:**
1. Feasible trade structure (salary matching)
2. What each team sends/receives
3. Why it makes sense for each side
4. Fit analysis (stats, play style)
5. Concerns or risks

**Example:**
```
> Can the Knicks trade for Trae Young?

Yes, here's a structure that works:

KNICKS send: Donte DiVincenzo, Miles McBride, 2 FRPs
HAWKS receive: Salary relief, young assets, draft capital

Salary math: ✓ Within 125% ($31.2M out, $37.8M in)

WHY IT MAKES SENSE:

For Knicks:
- Adds elite playmaker (28.5 AST%, top 5 in NBA)
- Competing now — picks are late firsts anyway

For Hawks:
- Full rebuild mode — need picks and prospects
- McBride is cost-controlled, fits timeline

CONCERNS:
- Defensive fit: Trae + Brunson both minus defenders
- Depth: Knicks lose key rotation pieces
```

**Requires:**
- Contract/salary database ✓ (Spotrac CSV)
- CBA rules engine (build: salary matching thresholds)
- Team roster data (nba_api)
- Player stats for fit analysis (nba_api)

### 5.3 Betting Research

Synthesizes form + matchup + situation for prop analysis.

**Input:** `Should I take [player] over [line] [stat] tonight?`

**Output:**
1. The line and current odds
2. Recent form (last 5-10 games vs season)
3. Matchup analysis (opponent defense, historical vs team)
4. Situational factors (home/away, rest, teammate status)
5. Verdict with reasoning

**Example:**
```
> Should I take Maxey over 25.5 points tonight?

MAXEY vs NYK | O/U 25.5 PTS (-115)

Recent form:
- Last 5: 29.1 PPG (↑ vs 26.3 season avg)
- Hit this line 4 of last 5

Matchup:
- Knicks allow 26.2 PPG to PGs (12th in NBA)
- Last 3 vs NYK: 24, 31, 28 (2 of 3 hit)

Situational:
- Home game ✓ (27.1 PPG at home)
- 1 day rest ✓
- Embiid playing ✓ (normal usage)

VERDICT: Lean OVER
- Recent form + home + favorable matchup
- Risk: Knicks may gameplan for him
```

**Requires:**
- Odds/props API ✓ (The Odds API)
- Historical game logs (nba_api)
- Splits computation (build)
- Trend detection (build)

---

## 6. Technical Architecture

See [ARCHITECTURE.md](./ARCHITECTURE.md) for detailed technical documentation including:
- System diagram and data flow
- LLM integration (Claude API with tool calling)
- Data source implementations (nba_api, Odds API, Basketball-Reference, Spotrac CSV)
- Tool definitions and code examples
- Quant tool logic (trends, splits, CBA matching)
- Error handling patterns

---

## 7. Interface Design

### 7.1 Console UX

- **Input:** Free-form natural language
- **Output:** Structured tables, clear sections
- **No commands to memorize** — just ask questions

### 7.2 Output Principles

1. **Structured over prose** — Tables, not paragraphs
2. **Numbers are precise** — "26.3 PTS" not "around 26"
3. **Sources implicit** — Don't cite every API call
4. **Actionable** — End with verdict/recommendation where appropriate

### 7.3 Error Handling

| Scenario | Response |
|----------|----------|
| Player not found | "I couldn't find [name]. Did you mean [suggestions]?" |
| No odds available | "No lines posted yet for this game." |
| API rate limit | "Data temporarily unavailable. Try again in a few minutes." |
| Ambiguous query | "Did you mean [option A] or [option B]?" |

---

## 8. Success Metrics

### 8.1 Dogfooding Goals

| Metric | Target |
|--------|--------|
| Daily personal usage | Use Billy for real decisions |
| Query success rate | >90% queries return useful data |
| Response time | <5 seconds for simple lookups |
| "Would I use this?" | Yes, replaces manual research |

### 8.2 Quality Bar

Before sharing externally:
- [ ] All core lookups work reliably
- [ ] Trade machine produces sensible structures
- [ ] Betting research matches manual research quality
- [ ] No embarrassing hallucinations about stats

---

## 9. Out of Scope

| Feature | Why Deferred |
|---------|--------------|
| Bet execution | Regulatory complexity |
| Fantasy integration | Platform APIs, auth |
| User accounts | Unnecessary for dogfooding |
| Real-time alerts / push notifications | Infrastructure complexity (Telegram bot) |
| Multi-sport | NBA focus first |
| Mobile/web | Console terminal sufficient |

**Previously deferred, now implemented:**
- ~~News monitoring~~ → V1.3 added X API news wire, V2.0 added collector-based multi-source pipeline (X + RSS + Reddit) with SQLite persistence and digest mode
- ~~Contract data freshness~~ → V2.1 automated daily scraping from Basketball-Reference into SQLite

---

## 10. Open Questions

1. **nba_api reliability** — How stable is it? Need fallback?
2. **Odds API rate limits** — 500/month enough for dogfooding?
3. ~~**Contract data freshness**~~ — **Resolved:** Automated daily scraping from Basketball-Reference via `collector.py --contracts`. Spotrac CSV kept as fallback.
4. **CBA edge cases** — Which rules matter most for V1?

---

## 11. Implementation

See [TASKS.md](./TASKS.md) for detailed implementation tracking.

---

## Appendix A: Sample Queries

**Lookups:**
- "maxey"
- "compare maxey brunson"
- "knicks cap situation"
- "odds lakers celtics"
- "maxey last 10 games"
- "maxey vs knicks"

**Trends:**
- "is maxey trending up?"
- "who's hot on the sixers?"

**Betting:**
- "maxey props tonight"
- "should I take maxey over 25.5 points?"
- "maxey on back to backs"

**Trades:**
- "can the knicks trade for trae young?"
- "what would it take for the lakers to get giannis?"
- "sixers trade scenarios for a center"

---

## Appendix B: Data Samples

**Contract Data (Spotrac CSV):**
```
Player,Pos,Team,Age,Start,End,Yrs,Value,AAV
Tyrese Maxey,PG,PHI,23,2024,2028,5,$203,852,600,$40,770,520
Jalen Brunson,PG,NYK,27,2025,2028,4,$156,549,124,$39,137,281
```

**Odds API Response (example):**
```json
{
  "home_team": "Philadelphia 76ers",
  "away_team": "New York Knicks",
  "bookmakers": [{
    "markets": [{
      "key": "spreads",
      "outcomes": [
        {"name": "76ers", "price": -110, "point": 4.5},
        {"name": "Knicks", "price": -110, "point": -4.5}
      ]
    }]
  }]
}
```
