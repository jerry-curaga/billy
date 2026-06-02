# Billy: Claude Code for Sports

An autonomous agent for sports research — performs analysis, research real-time and historical data, plans tasks, and creates reports.

---

## Table of Contents

1. [Inspiration & Core Concept](#inspiration--core-concept)
2. [Market Research](#market-research)
3. [User Segments & Use Cases](#user-segments--use-cases)
4. [Agentic Features & Differentiation](#agentic-features--differentiation)
5. [Data Landscape](#data-landscape)
6. [Real-Time News Research](#real-time-news-research)
7. [Technical Approaches for News Monitoring](#technical-approaches-for-news-monitoring)
8. [Open Questions & Next Steps](#open-questions--next-steps)

---

## Inspiration & Core Concept

### Reference Project: Dexter

Inspired by [Dexter](https://github.com/virattt/dexter) — a financial research agent that:
- Uses Claude with tool-calling for autonomous reasoning
- Integrates multiple data APIs (Financial Modeling Prep, Polygon, etc.)
- Performs specific financial analyses on demand (DCF, comparable companies, sentiment)
- Has a clean Streamlit UI for interaction

### Core Insight

Domain-specific agentic research — not a general assistant, but deeply capable within sports.

### Sports Equivalent Tools/Analyses

| Dexter (Finance) | Billy (Sports) |
|------------------|----------------|
| DCF valuation | Player value / WAR analysis |
| Comparable companies | Player/team comparisons |
| Sentiment analysis | Media/social sentiment |
| Financial statements | Box scores, play-by-play |
| Stock prices | Odds movements, betting lines |
| Earnings transcripts | Press conferences, injury reports |

---

## Market Research

### Categories & Keywords

**Primary verticals:**
- Sports betting analytics / handicapping tools
- Fantasy sports optimization
- Team/player performance analytics
- Sports media & content intelligence
- Scouting & recruitment analytics
- Fan engagement platforms

**Search keywords:**
- AI sports prediction, sports betting API, fantasy sports tools, player prop modeling
- Sports data API, real-time odds API, historical sports database
- Sports analytics platform, AI handicapping, predictive sports modeling

### Current Market Offerings

**Data Providers (picks and shovels):**
- **Sportradar** — dominant B2B player, powers most sportsbooks and media (based in Switzerland)
- **Stats Perform (Opta)** — deep historical data, especially soccer
- **Stathead / Sports Reference** — historical stats, beloved by researchers
- **The Odds API** — aggregated betting lines
- **API-Football, Balldontlie, MySportsFeeds** — developer-friendly APIs at various price points

**Analytics Platforms:**
- **Sharp** — AI-driven betting insights for consumers
- **Action Network** — media + tools for bettors
- **PFF (Pro Football Focus)** — premium NFL/college analysis
- **Second Spectrum** — advanced tracking data (NBA partnership)
- **Catapult / STATSports** — wearables + performance analytics for teams

**AI/ML in Sports (emerging):**
- **Zelus Analytics** — acquired by DraftKings, AI for team decision-making
- **Rithmm** — AI betting predictions
- **BettorEdge** — social + AI betting
- Most sportsbooks building proprietary ML models internally

**Fantasy/DFS Tools:**
- **FantasyPros, RotoWire, PrizePicks tools** — projections and lineup optimizers
- **Stokastic, SaberSim** — DFS simulation and optimization

### Market Gap

All existing tools are either:
- Raw data APIs (you build everything)
- Closed platforms with fixed analysis (no customization)
- Spreadsheet-heavy workflows requiring manual assembly

**No dominant agentic sports research tool exists.**

---

## User Segments & Use Cases

### Initial Focus: NBA Basketball

Chosen because: rich data, passionate fan bases, long season with daily games.

### Segment 1: Fantasy Players

**Pain points:**
- Information overload — too many sources, hard to synthesize
- Timing matters — knowing about rotation changes before they're priced in
- "Expert consensus" scattered across podcasts, Twitter, articles
- Waiver wire decisions need quick research

**Billy could offer:**
- "Who's trending up in the last 7 days that's still widely available?"
- "What are experts saying about [player] ROS outlook?"
- "Compare [player A] vs [player B] for my roster needs"
- Aggregated injury/news feed with fantasy impact analysis
- Minutes trend detection

### Segment 2: Fans / Team Enthusiasts

**Pain points:**
- Salary cap is confusing — hard to evaluate trade feasibility
- Want context on team performance
- Trade deadline / offseason speculation is fun but hard to research

**Billy could offer:**
- Trade machine with salary matching + cap impact (conversational Spotrac)
- "Can my team realistically trade for [star player]?"
- Team trajectory analysis
- Player contract lookups with future cap implications
- Draft pick value analysis

### Segment 3: Bettors / DFS

**Pain points:**
- Props require deep player research (pace, matchup, recent usage)
- Line shopping is tedious
- Want data-driven reasoning, not just picks
- B2Bs, rest days, travel impact NBA heavily

**Billy could offer:**
- "What's the case for/against [player] over/under [stat]?"
- Situational analysis (B2B, home/away splits, vs specific defenses)
- Odds comparison across books
- Historical trend queries
- Correlation analysis for DFS stacking

### Example Conversations

**Fantasy user:**
> "Who are the top waiver wire adds this week? I need a center."

Billy: Gets low-ownership players → filters to centers → checks 7-day trends → checks news → synthesizes ranked recommendations.

**Fan:**
> "Can the Lakers realistically trade for Trae Young? What would it take?"

Billy: Looks up contracts → checks Lakers salaries → applies CBA rules → considers Hawks' asks → presents feasible structures.

**Bettor:**
> "Should I take Tyrese Maxey over 24.5 points tonight?"

Billy: Gets recent scoring → checks opponent defense → checks teammate status → looks at situational factors → compares to historical hit rate → presents case for/against.

---

## Agentic Features & Differentiation

### Why Billy Over Existing Tools?

**Current landscape limitations:**

| Existing Tool | What It Does Well | What's Missing |
|---------------|-------------------|----------------|
| ESPN/Yahoo | Broad coverage, news | No personalization, can't ask questions |
| Basketball Reference | Deep historical data | Manual querying, no synthesis |
| Spotrac | Salary/cap data | Static pages, not conversational |
| FantasyPros | Expert consensus | No reasoning about YOUR situation |
| Sharp/Action Network | Betting insights | Pre-packaged, not exploratory |
| StatMuse | Natural language stats | Query-response only, no multi-step research |

**The gap:** None can reason across sources, maintain context, or take action.

### Billy's Differentiator: Not a Dashboard, a Researcher

**Analogy:** The difference between Google and a research assistant.

Google gives you links. A research assistant:
- Understands your actual question
- Knows what you've asked before
- Gathers information from multiple places
- Synthesizes into an answer
- Can follow up and go deeper
- Can take action if you want

### Agentic Value Ladder

| Level | Capability | Example |
|-------|------------|---------|
| 1. Query | Answer questions | "What's LeBron averaging?" |
| 2. Research | Multi-step synthesis | "Should I start LeBron or KD this week?" |
| 3. Monitor | Persistent watching | "Alert me if LeBron is ruled out" |
| 4. Recommend | Proactive suggestions | "Based on your roster, consider picking up X" |
| 5. Execute | Take action | "Place this bet" / "Set my lineup" |
| 6. Strategize | Long-term planning | "Here's your fantasy playoff strategy" |
| 7. Learn | Improve over time | "Your prop bets hit 60% — here's what's working" |

Most existing tools are stuck at Level 1. Billy can climb the whole ladder.

### Key Agentic Features

**1. Autonomous Multi-Step Research**
- Not just returning stats, but reasoning about what analysis to run
- Synthesizing findings into actionable insights

**2. Personalized Context / Memory**
- Remembers favorite team, fantasy roster, betting preferences
- Filters news and recommendations accordingly

**3. Monitoring & Alerts (Persistent Agent)**
- Background watching for injuries, line movements, news
- "Alert me if any of my fantasy players get ruled out"

**4. Execution: Placing Bets / Making Moves**
- Connect Polymarket, DraftKings, PrizePicks credentials
- Connect Yahoo/ESPN fantasy accounts
- Remove friction between insight and action

**5. Backtesting & Simulation**
- "Would this betting strategy have been profitable last season?"
- "Simulate a trade where Lakers get Donovan Mitchell"

**6. Real-Time Game Companion**
- Live context during games
- "Tatum just picked up his 4th foul, does that change the spread?"

---

## Data Landscape

### Key Insight on Data Moat

**Data itself may not be the moat.** Basic stats are everywhere, even betting odds are commoditized.

**What's NOT commoditized:**
- Synthesis across sources
- Speed of surfacing relevant info
- Personalized filtering
- Reasoning about the data
- Execution capabilities

### NBA Data Sources

**Freely Available (No API Key):**

| Source | Data | Notes |
|--------|------|-------|
| nba_api (Python) | Play-by-play, box scores, stats, shot charts | Unofficial, could break |
| Basketball Reference | Historical stats, advanced metrics | Need to scrape |
| ESPN hidden APIs | Scores, news, schedules | Undocumented, fragile |

**Requires API Key (Free Tiers Exist):**

| Source | Data | Free Tier |
|--------|------|-----------|
| The Odds API | Betting lines, multiple books | 500 requests/month |
| Balldontlie | NBA stats, clean REST API | Generous |
| API-Sports | Scores, standings, players | 100 requests/day |
| SportsData.io | Stats, scores, news (aggregated) | $10-50/month |

**Paid / Enterprise Only:**

| Source | Data | Cost |
|--------|------|------|
| Sportradar | Official NBA partner, real-time, historical | $10k+/year minimum |
| Stats Perform | Tracking data, advanced metrics | Enterprise |
| Second Spectrum | Player tracking, spatial data | NBA teams only |
| Spotrac | Salaries, contracts, cap data | No API — scrape |

### User-Supplied API Keys Model

**Pros:**
- No data costs for you
- Users control rate limits
- Sidesteps TOS concerns
- Scales without infrastructure costs

**Cons:**
- Friction for casual users
- Support burden
- Inconsistent experience

**Hybrid approach recommended:**
- Billy provides basic data out of the box
- Power users can plug in their own keys
- Premium tier with better data sources

---

## Real-Time News Research

### The Real-Time News Problem

**Where sports news actually breaks:**

1. **Twitter/X** — Shams, beat reporters (Note: Woj has retired from NBA reporting — need updated source list)
2. **Team official accounts** — Injury reports, starting lineups
3. **Reddit** — r/nba aggregates Twitter within minutes
4. **Discord/Telegram** — Betting communities share fast
5. **RSS feeds** — ESPN, Bleacher Report (slower but legit)

### Research Findings: Real-Time Sports News APIs

**Sportradar:**
- Dominant B2B sports data provider (based in Switzerland)
- Official partner of NBA, NFL, MLB, NHL, NCAA
- Focus is on structured data (stats, odds, scores)
- Does NOT prominently offer news/editorial API
- Enterprise-priced ($10k+/year minimum)

**Key Finding:** Even Sportradar doesn't seem to offer real-time breaking news API.

**Summary Matrix:**

| Provider | Has News? | Real-Time? | API Access? | Price |
|----------|-----------|------------|-------------|-------|
| Sportradar | Limited | N/A | Enterprise | $10k+/year |
| SportsData.io | Yes | No (aggregated) | Yes | $10-50/month |
| API-Sports | Yes | No (aggregated) | Yes | $15-100/month |
| Rotoworld | Yes | Fast-ish | No API | N/A |
| Action Network | Yes | Yes | No API | N/A |
| TheScore | Yes | Yes | No API | N/A |
| ESPN | Yes | Yes | No API | N/A |
| Twitter/X | Yes | Yes | Yes | $5k+/month |

### Why the Gap Exists

**Pre-agent economics:** Who would pay for a news API?
- Sportsbooks have internal trading desks watching Twitter
- Serious bettors scroll Twitter themselves
- Fantasy players get push notifications from apps
- Developers building... what exactly?

**The insight:** Before agents, there wasn't a clear application for programmatic real-time news access.

### Why Agents Change This

| Pre-Agent World | Agent World |
|-----------------|-------------|
| Human scrolls Twitter | Agent needs API |
| Human notices news, makes decision | Agent needs structured input |
| Human places bet manually | Agent executes autonomously |
| Speed = human reaction time | Speed = API latency |

**The agent unlocks the value of the news API.**

### Strategic Conclusion

The product isn't "Real-time sports news API for developers."

The product is "Billy — an agent that acts on sports news for you."

The news layer is internal capability, not a standalone product:
- Users don't want a news API — they want outcomes
- Don't sell the news layer, sell Billy
- The news layer is what makes Billy fast/good — it's a moat, not a product

---

## Technical Approaches for News Monitoring

### Twitter/X Options

**Option 1: Official API**
- Basic ($100/month): 10,000 tweets/month — barely enough
- Pro ($5,000/month): 1M tweets/month — expensive

**Option 2: Browser Automation (Playwright/Puppeteer)**
- No API costs
- Twitter actively fights this
- Account ban risk, fragile

**Option 3: User's Own Session/Cookies**
- User provides auth, accepts risk
- Complex setup for non-technical users

**Option 4: Nitter Instances**
- Twitter has been killing these aggressively
- Mostly dead, not reliable

**Option 5: Scraping Services (Apify, etc.)**
- $49+/month
- They handle the cat-and-mouse
- Gray area legally

### Reddit (Much More Accessible)

**Official API:**
- Free tier: 100 requests/minute (OAuth)
- Can stream new posts in near-real-time
- Legal and stable

**Key Subreddits:**

| Subreddit | Content | Speed |
|-----------|---------|-------|
| r/nba | General NBA news | Fast (7M members) |
| r/fantasybball | Fantasy-relevant | Moderate |
| r/sportsbook | Betting discussion | Moderate |
| r/nbadiscussion | Deeper analysis | Slower |
| Team subs | Team-specific | Varies |

**Reddit vs Twitter:**

| Factor | Twitter | Reddit |
|--------|---------|--------|
| Speed | Fastest | 1-5 min behind |
| Access | Difficult/expensive | Easy/free |
| Signal/noise | High signal (right accounts) | More noise |
| API reliability | Hostile | Stable |
| Legal risk | TOS gray area | Legitimate |

### Recommended Tiered Approach

**Tier 1: No Twitter (Default)**
- Reddit + RSS only
- 1-5 min behind breaking news
- Free, reliable, legal

**Tier 2: User-Provided Twitter (Opt-in)**
- User provides API key or browser session
- They accept risk and cost
- Billy monitors their curated reporter list

**Tier 3: Scraping Service (Premium)**
- Billy uses Apify or similar
- Cost passed to user or absorbed

### Reddit Implementation Concept

```python
import praw

class NBANewsMonitor:
    def __init__(self):
        self.reddit = praw.Reddit(...)
        self.subreddits = ["nba", "fantasybball", "sportsbook"]
        
    def is_breaking_news(self, post):
        """Heuristics for breaking news detection"""
        signals = [
            "[Shams]" in post.title,  # Note: Woj retired
            "injury" in post.title.lower(),
            "ruled out" in post.title.lower(),
            "trade" in post.title.lower(),
            post.score > 100 and post.num_comments > 50,
        ]
        return any(signals)
    
    async def stream(self, callback):
        subreddit = self.reddit.subreddit("+".join(self.subreddits))
        for post in subreddit.stream.submissions(skip_existing=True):
            if self.is_breaking_news(post):
                await callback(post)
```

### News Agent Architecture

```
┌─────────────────────────────────────────────────────┐
│                 Billy News Agent                     │
├─────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │
│  │   Reddit    │  │   RSS/News  │  │   Twitter   │ │
│  │  (Primary)  │  │ (Secondary) │  │ (Optional)  │ │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘ │
│         │                │                │        │
│         ▼                ▼                ▼        │
│  ┌─────────────────────────────────────────────────┐│
│  │         Aggregation & Deduplication             ││
│  └─────────────────────────────────────────────────┘│
│                        │                            │
│                        ▼                            │
│  ┌─────────────────────────────────────────────────┐│
│  │    Entity Extraction (players, teams)           ││
│  └─────────────────────────────────────────────────┘│
│                        │                            │
│                        ▼                            │
│  ┌─────────────────────────────────────────────────┐│
│  │    Relevance Filtering & Categorization         ││
│  └─────────────────────────────────────────────────┘│
│                        │                            │
│                        ▼                            │
│  ┌─────────────────────────────────────────────────┐│
│  │         Billy Core Agent (Claude)               ││
│  └─────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────┘
```

---

## Core Terminal Product

### What Billy Actually Is

**Billy is an LLM-powered terminal with real-time sports data and quant tools.**

Three components:

| Component | What It Does | Example |
|-----------|--------------|---------|
| **LLM (Claude)** | Understands questions, orchestrates tools, synthesizes answers | "Who should I pick up?" → decides to check trends, news, ownership |
| **Data Layer** | Real-time access to stats, odds, contracts, news | nba_api, Odds API, Spotrac, Reddit |
| **Quant Tools** | Domain-specific computations and logic | CBA salary matching, trend detection, split analysis |

**The LLM is the interface. The data and tools are the product.**

**What Billy is NOT:**
- A sports chatbot
- A fine-tuned "sports AI"
- ChatGPT with better sports prompts

**What Billy IS:**
- A terminal that speaks natural language
- Real-time data you can't get from an LLM
- Quant tools that compute, not just retrieve

### The Moat

The LLM is commoditized — anyone can use Claude or GPT.

**Billy's defensibility is:**
1. **Data integrations** — APIs, partnerships, scrapers
2. **Quant tools** — CBA engine, trend detection, prop analysis
3. **Structured output** — Tables and numbers, not essays
4. **(Eventually) Execution layer** — Place bets, set lineups

### Why Not Just Use ChatGPT/Claude?

This is the key question. If an LLM can answer "tell me about Tyrese Maxey," why does Billy exist?

**What LLMs give you:**
- Biography and narrative ("breakout star," "improved each year")
- Stats from training data (months/years old)
- No current season numbers, recent games, or injury status
- Web search finds pages, not answers — you still do the work

**What Billy gives you:**
- Real-time data from live APIs
- Structured, tabular output
- Cross-source synthesis in one query
- Computed metrics (trends, splits, projections)

### Differentiation Matrix

| Dimension | LLM (Claude/ChatGPT) | Billy Terminal |
|-----------|----------------------|----------------|
| Data freshness | Months/years old | Real-time |
| Output format | Prose, narrative | Structured, tabular |
| Sources | Training data or web search | Direct API queries |
| Computation | None | Trends, splits, projections |
| Cross-reference | Manual | Automatic (stats + odds + injury) |
| Precision | "Around 26 points" | "26.3 PTS on 58.2 TS%" |

**One-liner:** ChatGPT tells you about basketball. Billy tells you the numbers.

### Example Terminal Session

```
> maxey

TYRESE MAXEY | PHI | G | 24 yrs
Season:        26.3 PTS | 5.2 AST | 3.8 REB | 58.2 TS%
Last 5:        29.1 PTS ↑ | 6.0 AST ↑ | 51% FG
Tonight:       vs NYK @ 7:30 ET | GTD (ankle)
Contract:      $38.3M / 5 yr (Year 2)

> maxey vs knicks history

Career vs NYK:  24.2 PTS | 5.8 AST | 3-9 record
Last meeting:   32 PTS (W) on Jan 12

> compare maxey brunson

            MAXEY       BRUNSON
PTS         26.3        28.1
AST         5.2         7.4
TS%         58.2%       59.1%
Salary      $38.3M      $36.9M
Trend       ↑ Hot       → Steady

> odds knicks sixers

NYK -4.5 (-110) | PHI +4.5 (-110)
O/U 218.5
ML: NYK -180 | PHI +155
(via DraftKings, 2:34 PM ET)

> maxey props

PTS: O/U 25.5 (-115/-105)
AST: O/U 5.5 (-120/+100)
3PM: O/U 2.5 (-130/+110)

> maxey on zero rest

12 games, 22.1 PTS (vs 26.3 avg)
TS% drops from 58.2% to 54.1%
```

### Terminal Features That Add Value

| Feature | Why It's Better Than LLM |
|---------|--------------------------|
| **Live stats** | Real-time, not training data |
| **Structured output** | Tables, not paragraphs |
| **Multi-source queries** | Stats + contract + injury + odds in one answer |
| **Computed metrics** | Trends, splits, projections |
| **Comparisons** | Side-by-side tables |
| **Historical splits** | vs team, home/away, rest days |
| **Watchlist** | "Update me on these 5 players" |
| **Saved queries** | "Run my usual morning check" |

### MVP Scope: Billy v0.1

**Dexter-level terminal with one smart feature:**

**Lookups:**
- "Tell me about [player]" → Stats, contract, status
- "Compare [player] vs [player]" → Side-by-side
- "[Team] cap situation" → Salaries, space
- "Odds for [game]" → Current lines
- "[Player] last N games" → Game log
- "[Player] vs [team] history" → Historical splits

**One Smart Command:**
- "Is [player] trending up?" → 7-day analysis, minutes trend, news check, simple verdict

**Build time:** 1-2 weeks

**Validates:** Data access, interaction model, user interest

**Learns:** What do people actually ask? What's missing?

---

## Novel Features: Trade Machine + Betting Research

Both features have high synergy with the core Terminal — ~70-80% data overlap and natural query flow. We can build both.

### Feature Synergy Analysis

| Component | Terminal | Trade Machine | Betting Research |
|-----------|----------|---------------|------------------|
| Player stats API | ✓ | ✓ (fit analysis) | ✓ (core) |
| Contract/salary data | ✓ | ✓ (core) | ✗ |
| Team roster data | ✓ | ✓ (core) | ✗ |
| Odds API | ✓ | ✗ | ✓ (core) |
| Props API | ✓ | ✗ | ✓ (core) |
| Historical splits | ✓ | ✓ (fit analysis) | ✓ (heavy usage) |
| Trend computation | ✓ | ✗ | ✓ (heavy usage) |
| CBA rules engine | ✗ | ✓ (new) | ✗ |
| News/rumors | Nice-to-have | Nice-to-have | Nice-to-have |

**Overlap is high.** Building the Terminal gives us most of what we need for both features.

### Feature 1: Trade Machine with Reasoning

**What exists today:**
- ESPN Trade Machine: Salary matching, no reasoning
- Spotrac: Detailed cap math, static/manual
- Reddit: Narratives but often cap-ignorant

**The gap:** You can check IF a trade works, but nobody explains WHY it makes sense for all parties.

**Billy's Trade Machine:**
```
> Can the Knicks trade for Trae Young?

Yes, here's a structure that works:

KNICKS send: Donte DiVincenzo, Miles McBride, 2 FRPs
HAWKS receive: Salary relief, young assets, draft capital

Salary math: ✓ Within 125% ($31.2M out, $37.8M in)

WHY IT MAKES SENSE:

For Knicks:
- Adds elite playmaker (28.5 AST%, top 5 in NBA)
- Brunson + Trae backcourt solves creation issues
- Competing now — picks are late firsts anyway

For Hawks:
- Trae wants out (reported tension with FO)
- Full rebuild mode — need picks and prospects
- McBride is cost-controlled, fits timeline

CONCERNS:
- Defensive fit: Trae + Brunson both minus defenders
- Depth: Knicks lose key rotation pieces
```

**What Billy adds:**
- Multi-party reasoning (not just "does it work" but "should it happen")
- Player context (stats, fit, contract trajectory)
- Historical comparables (what did similar players fetch?)
- News/rumor integration (is this player actually available?)

**Strengths:**
- High "wow" factor for demos
- Viral potential (fans share trade ideas)
- No regulatory complexity
- Showcases AI reasoning

**Limitations:**
- Narrower user base (fans, not bettors)
- Seasonal spikes (trade deadline, offseason)

### Feature 2: Betting Research

**What exists today:**
- Odds sites: Lines without context
- Action Network: Content, not queryable
- Heat Check: Real-time hot streaks, no deep research

**The gap:** Getting prop research requires checking 5 sites and doing mental math.

**Billy's Betting Research:**
```
> Should I take Maxey over 25.5 points tonight?

MAXEY vs NYK | O/U 25.5 PTS (-115)

Recent form:
- Last 5: 29.1 PPG (↑ vs 26.3 season avg)
- Trending hot, hit this line 4 of last 5

Matchup:
- Knicks: 8th in DEF RTG, but allow 26.2 to PGs
- Last 3 vs NYK: 24, 31, 28 (2 of 3 hit)

Situational:
- Home game ✓ (27.1 PPG at home vs 25.4 away)
- 1 day rest ✓ (no B2B concerns)
- Embiid playing ✓ (usage normal)

VERDICT: Lean OVER
- Recent form + home + favorable matchup
- Risk: Knicks may gameplan for him after last blowup
```

**What Billy adds:**
- Instant synthesis of form + matchup + situation
- Historical splits (vs team, home/away, rest)
- Trend detection (hot/cold streaks)
- Confidence framing (not "guaranteed win")

**Strengths:**
- Daily engagement during season
- Serves all user types (bettors, fantasy, fans)
- Clear path to monetization (affiliate, execution fees later)
- Tightest synergy with Terminal

**Limitations:**
- Regulatory complexity if we add execution
- "Tout" stigma risk
- Less viral (people don't share bets)

### User Segment Alignment

| User | Terminal | Trade Machine | Betting Research |
|------|----------|---------------|------------------|
| Fantasy player | ✓ Heavy | ✗ Rarely | ✓ Moderate |
| NBA fan | ✓ Moderate | ✓ Heavy | ✓ Light |
| Bettor | ✓ Heavy | ✗ Rarely | ✓ Heavy |

**Combined:** All three user segments have strong reasons to use Billy.

### MVP Strategy

**Phase 1: Terminal + Both Features (Research Only)**
- Core lookups (stats, contracts, odds, comparisons)
- Trade Machine with reasoning
- Betting research (props, splits, trends)
- No bet execution yet (avoids regulatory complexity)

**Phase 2: Execution + Real-Time**
- Sportsbook integration (place bets)
- Fantasy platform integration (set lineups)
- Real-time alerts during games

This gives us:
- Daily utility (betting research)
- Viral potential (trade reasoning)
- Full user coverage (fans + fantasy + bettors)
- No regulatory risk in v1

---

## Open Questions & Next Steps

### Strategic Questions

1. **Is Reddit-speed (1-5 min behind Twitter) good enough for V1?**

2. **Should Twitter be user-provided from start, or later addition?**

3. **What's the MVP scope?** Research agent first? Monitoring first? Execution first?

4. **Who's the primary user for V1?** Fantasy? Fans? Bettors?

### Research To-Do

- [ ] **Updated NBA Twitter sources** — Woj retired, who are the current breaking news reporters?
- [ ] **Sportradar direct inquiry** — What do they actually offer? (Local Swiss connection)
- [ ] **NBA / official data provider outreach** — Cold email about incubator programs (see Heat Check learnings)
- [ ] **Reddit API testing** — Prototype streaming from r/nba
- [ ] **Competitor deep-dive** — How do Sleeper, Action Network, etc. handle news?

---

## Competitive Intel: Heat Check

### What They Built

[Heat Check AI](https://apps.apple.com/app/heat-check-ai) — iOS app that surfaces real-time betting opportunities on overlooked players.

**Origin insight:** Founder noticed he made money betting on 7th-8th rotation guys (Deuce McBride, Landry Shamet) when they got hot. Lines on bench players are softer because fewer people watch them.

**Core features:**
- Monitors live game data
- Compares current pace to season averages
- Surfaces players outperforming in real-time
- Visual format for quick betting decisions

### Key Learnings

**1. Official Data Access Is Possible**

> "I sent a cold email to their official provider who had an incubator for new apps, and voila, 1 year of officially licensed data."

The NBA's official data provider has an incubator program — free/cheap access for startups. **We should pursue this before relying on scraping or unofficial APIs.**

Action: Cold email Sportradar and/or NBA data partners about incubator programs. Swiss connection could help.

**2. V1 Was Just Slack Notifications**

The founder validated the concept by pushing alerts to Slack before building the full iOS app. Minimal viable validation.

**3. Positioning: "Finance App, Not Edge"**

> "I liken it to a finance app. Something that helps you make more informed choices."

Smart positioning — doesn't promise wins, promises better information. Avoids "tout" stigma.

**4. Second Screen Use Case**

Not just betting — it's a companion for watching games. "Surface the best performers so you can tune in." Broader appeal than pure gambling.

### How Billy Differs

| Dimension | Heat Check | Billy |
|-----------|------------|-------|
| Focus | Real-time hot streaks | Research + context |
| Use case | Live betting during games | Pre-game, live, post-game analysis |
| Interface | Visual iOS app | Terminal / conversational |
| Depth | Surface-level alerts | Deep queries, historical, comparisons |
| Scope | In-game performance | Stats, contracts, odds, news, trends |

**Heat Check = Real-time opportunity radar**
**Billy = Your quant you can ask anything**

### Thoughts on Real-Time

**Real-time is essential for:**
- Live betting (Heat Check's core use case)
- Second-screen viewing experience

**Real-time is less critical for:**
- European fans streaming delayed/post-game
- Pre-game research
- Fantasy decisions (daily, not in-game)

**However:** Even for non-live viewing, in-game context adds value. "Landry Shamet scored 9 pts in the final 3 mins" is much richer than a flat box score showing 14 points. Billy could provide play-by-play context and momentum analysis even after the fact.

### Platform Strategy

Billy core product = Terminal with LLM API key (like Dexter)

Extensions (nice-to-have, not MVP):
- Telegram/Discord bot that queries Billy ("Ask Billy who's the best 4th quarter 3pt shooter")
- Real-time notifications during games

The terminal is the foundation. Bots and alerts are distribution channels built on top.

### Build Considerations

- [ ] Define MVP tool set (5-10 core tools)
- [ ] Test nba_api reliability and coverage
- [ ] Prototype Reddit news monitoring
- [ ] Design agent prompts and reasoning flow

### Potential Moats

1. **Execution integrations** — Actually placing bets, managing lineups
2. **Personalization depth** — The more Billy knows, the more valuable
3. **Community/network effects** — Shared predictions, leaderboards
4. **Proprietary analysis** — Better models/heuristics from usage data
5. **Speed** — First to surface opportunities

---

## V2 Ideas: News Layer via Telegram

**Context:** Reddit API now requires approval process (Feb 2025 policy change). Twitter is expensive ($5k+/mo). Need alternative for real-time news.

**Reference:** [StoryChase](https://storychase.co) — autonomous AI news agency built with Claude Code
- Post: https://www.reddit.com/r/ClaudeCode/comments/1qv4lqw/how_i_built_an_ai_news_agency_that_runs_itself/
- Full notes saved in `/research/storychase-reference.md`

### Key Insight: Telegram as News Source

StoryChase monitors 350+ Telegram channels for breaking news. Could apply to NBA:
- Beat reporter channels
- Team insider channels
- Betting community channels
- International basketball channels

### Architecture Pattern

```
Telegram channels → Clustering (detect events) →
Editor agent (is it newsworthy?) → Research agent →
Synthesis → Surface to user
```

### Cost Optimization: Local LLM for Heavy Lifting

StoryChase runs **96% local** (Qwen3-8B on RTX 3090), only uses Claude for final user-facing output.

**Billy V2 could:**
- Use local LLM for trend detection, entity extraction, clustering
- Reserve Claude API for research synthesis and user queries
- Dramatically reduce API costs

### Questions for V2

- [ ] What NBA Telegram channels exist?
- [ ] Discord as alternative? (betting communities active there)
- [ ] Minimum viable news layer scope?
- [ ] Local LLM feasibility for sports entity extraction?

---

## Reference Links

- [Dexter (inspiration)](https://github.com/virattt/dexter)
- [Predictions Arena](https://www.predictionarena.ai/)
- [nba_api](https://github.com/swar/nba_api)
- [The Odds API](https://the-odds-api.com/)
- [PRAW (Reddit API)](https://praw.readthedocs.io/)
- [Sportradar](https://sportradar.com/)
- [StoryChase](https://storychase.co) — AI news agency reference
