"""
Quant tools - trend detection, splits, CBA salary matching.
"""

from .stats import get_game_log
from .contracts import get_team_salaries


def compute_trend(player_name: str, stat: str = "pts", window: int = 5) -> dict:
    """
    Compare recent performance to season average.

    Args:
        player_name: Player name
        stat: Stat to analyze (pts, ast, reb, etc.)
        window: Number of recent games to compare

    Returns:
        Dict with trend analysis
    """
    # Get game log
    log_result = get_game_log(player_name, num_games=20)

    if "error" in log_result:
        return log_result

    games = log_result['games']

    if len(games) < window:
        return {"error": f"Not enough games ({len(games)}) for trend analysis"}

    stat_lower = stat.lower()

    # Get all values
    all_values = [g.get(stat_lower, 0) for g in games]
    recent_values = all_values[:window]

    season_avg = sum(all_values) / len(all_values)
    recent_avg = sum(recent_values) / len(recent_values)

    delta = recent_avg - season_avg
    pct_change = (delta / season_avg * 100) if season_avg > 0 else 0

    # Determine trend
    if pct_change > 10:
        trend = "hot"
        trend_symbol = "↑"
    elif pct_change < -10:
        trend = "cold"
        trend_symbol = "↓"
    else:
        trend = "stable"
        trend_symbol = "→"

    games_above = sum(1 for v in recent_values if v > season_avg)

    return {
        "player": log_result['player'],
        "stat": stat_lower,
        "season_avg": round(season_avg, 1),
        "last_n_avg": round(recent_avg, 1),
        "window": window,
        "delta": round(delta, 1),
        "pct_change": round(pct_change, 1),
        "trend": trend,
        "trend_symbol": trend_symbol,
        "games_above_avg": games_above,
        "recent_values": recent_values
    }


def compute_splits(player_name: str, split_type: str, split_value: str = None) -> dict:
    """
    Compute performance splits.

    Args:
        player_name: Player name
        split_type: Type of split - "home_away", "vs_team", "recent"
        split_value: For vs_team, the opponent abbreviation

    Returns:
        Dict with split analysis
    """
    # Get game log
    log_result = get_game_log(player_name, num_games=30)

    if "error" in log_result:
        return log_result

    games = log_result['games']

    def avg_stats(game_list):
        if not game_list:
            return {"games": 0, "ppg": 0, "apg": 0, "rpg": 0}
        return {
            "games": len(game_list),
            "ppg": round(sum(g['pts'] for g in game_list) / len(game_list), 1),
            "apg": round(sum(g['ast'] for g in game_list) / len(game_list), 1),
            "rpg": round(sum(g['reb'] for g in game_list) / len(game_list), 1),
        }

    if split_type == "home_away":
        # Parse matchup to determine home/away
        # Format: "PHI vs. NYK" (home) or "PHI @ NYK" (away)
        home_games = [g for g in games if 'vs.' in g['matchup']]
        away_games = [g for g in games if '@' in g['matchup']]

        return {
            "player": log_result['player'],
            "split_type": "home_away",
            "home": avg_stats(home_games),
            "away": avg_stats(away_games)
        }

    elif split_type == "vs_team":
        if not split_value:
            return {"error": "split_value (team abbreviation) required for vs_team split"}

        # Filter games against specific team
        vs_games = [g for g in games if split_value.upper() in g['matchup']]

        return {
            "player": log_result['player'],
            "split_type": "vs_team",
            "opponent": split_value.upper(),
            "stats": avg_stats(vs_games),
            "games": [
                {"date": g['date'], "pts": g['pts'], "ast": g['ast'], "reb": g['reb']}
                for g in vs_games
            ]
        }

    elif split_type == "recent":
        # Compare last 5 to last 10-20
        last_5 = games[:5]
        last_10_20 = games[5:20]

        return {
            "player": log_result['player'],
            "split_type": "recent",
            "last_5": avg_stats(last_5),
            "previous_15": avg_stats(last_10_20)
        }

    else:
        return {"error": f"Unknown split_type: {split_type}. Use 'home_away', 'vs_team', or 'recent'"}


def check_trade_salary(outgoing: list, incoming: list, team_over_cap: bool = True) -> dict:
    """
    Validate if a trade works under CBA salary matching rules.

    Args:
        outgoing: List of {"player": str, "salary": int}
        incoming: List of {"player": str, "salary": int}
        team_over_cap: Whether the acquiring team is over the cap

    Returns:
        Dict with trade validity
    """
    out_total = sum(p['salary'] for p in outgoing)
    in_total = sum(p['salary'] for p in incoming)

    if team_over_cap:
        # 125% + $100K rule for teams over cap
        max_incoming = int(out_total * 1.25) + 100_000
    else:
        # Under cap teams have more flexibility
        max_incoming = float('inf')

    valid = in_total <= max_incoming
    margin = max_incoming - in_total if max_incoming != float('inf') else None

    return {
        "valid": valid,
        "outgoing_players": [p['player'] for p in outgoing],
        "outgoing_total": out_total,
        "outgoing_total_formatted": f"${out_total:,}",
        "incoming_players": [p['player'] for p in incoming],
        "incoming_total": in_total,
        "incoming_total_formatted": f"${in_total:,}",
        "max_allowed": max_incoming if max_incoming != float('inf') else "unlimited",
        "max_allowed_formatted": f"${int(max_incoming):,}" if max_incoming != float('inf') else "unlimited",
        "margin": margin,
        "margin_formatted": f"${margin:,}" if margin else None,
        "rule_applied": "125% + $100K (over cap)" if team_over_cap else "under cap flexibility"
    }


def find_trade_pieces(team_abbrev: str, target_salary: int, tolerance: float = 0.25) -> dict:
    """
    Find players on a team whose salaries could match a target.

    Args:
        team_abbrev: Team abbreviation (e.g., "NYK")
        target_salary: Target salary to match
        tolerance: How much flexibility (default 25% = the 125% rule)

    Returns:
        Dict with possible trade combinations
    """
    team_result = get_team_salaries(team_abbrev)

    if "error" in team_result:
        return team_result

    contracts = team_result['contracts']

    # Calculate valid range
    # To receive target_salary, need to send at least: target / 1.25 - 100K
    min_outgoing = int((target_salary / 1.25) - 100_000)
    max_outgoing = target_salary  # Can always send more

    results = []

    # Single players
    for player in contracts:
        if min_outgoing <= player['aav_int'] <= max_outgoing * 1.5:
            results.append({
                "players": [player['player']],
                "total_salary": player['aav_int'],
                "total_formatted": f"${player['aav_int']:,}"
            })

    # Two-player combinations
    for i, p1 in enumerate(contracts):
        for p2 in contracts[i+1:]:
            combined = p1['aav_int'] + p2['aav_int']
            if min_outgoing <= combined <= max_outgoing * 1.5:
                results.append({
                    "players": [p1['player'], p2['player']],
                    "total_salary": combined,
                    "total_formatted": f"${combined:,}"
                })

    # Sort by how close to target
    results.sort(key=lambda x: abs(x['total_salary'] - target_salary))

    return {
        "team": team_abbrev.upper(),
        "target_salary": target_salary,
        "target_formatted": f"${target_salary:,}",
        "min_needed": min_outgoing,
        "min_needed_formatted": f"${min_outgoing:,}",
        "combinations_found": len(results),
        "combinations": results[:10]  # Top 10
    }
