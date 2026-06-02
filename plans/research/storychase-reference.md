# StoryChase Reference
## AI News Agency Architecture

**Source:** https://www.reddit.com/r/ClaudeCode/comments/1qv4lqw/how_i_built_an_ai_news_agency_that_runs_itself/

**Why relevant:** Alternative approach to real-time news that bypasses Reddit/Twitter API issues.

---

## Key Architecture Insights

### Data Ingestion: Telegram as Primary Source
- Monitors **350+ Telegram channels** in multiple languages
- Uses standard Telegram API (reliable, free)
- Channels hand-curated initially, then auto-discovery via mentions/forwards
- Languages: Arabic, Persian, Hebrew, Russian, Ukrainian, English (~7%)

**Billy application:** Could monitor NBA-related Telegram channels (beat reporters, team insiders, betting communities) instead of Reddit.

### Processing Pipeline
```
Telegram messages → Clustering (HDBSCAN) → Event detection →
Editor agent (is it newsworthy?) → Narrator agent (research) →
Story synthesis → Publish
```

### Local vs Cloud Split (Cost Optimization)
| Model | Usage | Where |
|-------|-------|-------|
| Qwen3-8B | 35M tokens/day | Local (RTX 3090) |
| Qwen3-VL | 3.8M tokens/day | Local (RTX 4060 Ti) |
| Claude Haiku | 1.6M tokens/day | Cloud API |

**96% local processing** — cloud only for final output users see.

### Key Technical Decisions

1. **Clustering:** HDBSCAN for event detection
   - Learned: Semantic similarity ≠ story similarity
   - Had to build custom logic beyond embeddings

2. **Entity extraction:** Local Qwen3 + Wikipedia verification
   - No custom training needed

3. **Bias detection:** Each channel scored -1 to +1
   - Tracks loaded terminology, emotional framing
   - Surfaces contradictions between sources

4. **Session logs as memory:** `.claude/sessions/YYYY-MM-DD-topic.md`
   - 144 sessions, 6,500+ lines of notes
   - Custom command to summarize each session

---

## Relevant Quotes

> "The product isn't 'Real-time sports news API for developers.' The product is 'Billy — an agent that acts on sports news for you.' The news layer is internal capability, not a standalone product."

> "Before agents, there wasn't a clear application for programmatic real-time news access."

> "Claude and I spent weeks A/B testing prompts specifically to avoid the generic 'According to reports...' style."

---

## Potential Billy Applications

1. **Telegram for NBA news:**
   - Beat reporter channels
   - Team insider channels
   - Betting community channels
   - International basketball channels

2. **Local LLM for heavy lifting:**
   - Trend detection
   - Entity extraction
   - Clustering similar news
   - Reserve Claude for user-facing synthesis

3. **Bias/credibility scoring:**
   - Track which sources are reliable
   - Surface when multiple sources confirm something

---

## Questions to Explore

- What NBA Telegram channels exist?
- Could we use Discord instead? (Many betting communities there)
- Is Qwen3-8B good enough for sports entity extraction?
- What's the minimum viable news layer for Billy V1?

---

## Cost Reference

- ~$1.50/day for Claude API (story generation only)
- Hardware: RTX 3090 + RTX 4060 Ti
- Electricity only for local inference

**Implication:** Heavy local processing is viable for cost-sensitive MVP.
