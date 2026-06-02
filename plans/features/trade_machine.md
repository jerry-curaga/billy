# Trade Machine — Status & Known Issues

## Current Implementation

### What works
- `get_player_contract` — looks up a player's salary, AAV, years remaining, year-by-year breakdown (SQLite from Basketball-Reference, CSV fallback)
- `get_team_salaries` — lists all contracts for a team, sorted by salary, includes salary cap + cap space
- `get_team_cap_info` — team payroll, salary cap, cap space, multi-year outlook
- `check_trade_salary` — validates a trade using the **125% + $100K** rule for over-cap teams
- `find_trade_pieces` — finds 1- or 2-player salary matching combos on a team

### Tools involved
| Tool | File | Purpose |
|------|------|---------|
| `get_player_contract` | `tools/contracts.py` | Single player contract lookup (SQLite-first) |
| `get_team_salaries` | `tools/contracts.py` | Team-wide salary sheet + cap space (SQLite-first) |
| `get_team_cap_info` | `tools/contracts.py` | Payroll, salary cap, cap space, multi-year outlook |
| `check_trade_salary` | `tools/quant.py` | CBA salary matching validation |
| `find_trade_pieces` | `tools/quant.py` | Find trade-eligible salary combos |

---

## Known Problems

### 1. CBA rules are oversimplified
The current `check_trade_salary` only implements the classic **125% + $100K** rule. The 2023 CBA introduced tiered trade rules based on apron status:

| Team status | Matching rule | Current support |
|-------------|--------------|-----------------|
| Under cap | Can absorb up to cap space | Partial (treats as unlimited) |
| Over cap, under 1st apron | 125% + $100K | Yes |
| Over 1st apron | 110% + $100K, no aggregation | No |
| Over 2nd apron | 110% + $100K, no aggregation, no cash, restricted picks | No |

**Impact**: Trade validation can be wrong for apron teams. A trade Billy says works might actually be illegal.

### 2. No apron/tax tracking
Billy now has salary cap data ($154,647,000 for 2025-26) and team payroll totals via `get_team_cap_info`. Still missing:
- First apron threshold
- Second apron threshold
- Logic to auto-detect team apron status and apply correct matching rule

### 3. Contract data ~~is a static CSV~~ (RESOLVED)
~~`data/nba_contracts.csv` is a Spotrac export loaded once at startup.~~

**Resolved in V2.1:** Contract data is now scraped daily from Basketball-Reference into `data/contracts.db` via `collector.py --contracts`. The Spotrac CSV is kept as fallback.

Remaining limitation: Basketball-Reference reflects current contract status but doesn't include player position (agent uses `get_player_info` instead).

### 4. Missing CBA features
- **Trade exceptions** (TPEs) — teams can absorb salary into a TPE without matching
- **Bi-annual exception**
- **Sign-and-trades** — different rules (120% of prior salary for Bird rights)
- **Three-team trades** — `check_trade_salary` only validates 2-team deals
- **No-trade clauses** — not tracked
- **Draft pick salary** — rookie scale not factored in

### 5. `find_trade_pieces` limited to 2-player combos
Only checks single players and 2-player packages. Real trades often involve 3+ players to match salary.

---

## Future Work

### Phase 1 — Data ✓ (mostly complete)
- [x] Sustainable contract data source (Basketball-Reference, scraped daily)
- [x] Salary cap number ($154,647,000 via contracts_meta)
- [x] Team total committed salary (team_payrolls table + get_team_cap_info)
- [ ] Add apron thresholds for current season (1st apron, 2nd apron)

### Phase 2 — Correct CBA logic
- [ ] Add apron-aware matching rules to `check_trade_salary`
- [ ] Accept `team_status` param (under_cap / over_cap / first_apron / second_apron)
- [ ] Auto-detect team status from salary data if available

### Phase 3 — Richer trades
- [ ] Support 3-player combos in `find_trade_pieces`
- [ ] Three-team trade validation
- [ ] Trade exception support
- [ ] Sign-and-trade rules
