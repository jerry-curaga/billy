"""
NBA stats tools - uses nba_api for player/team data.
"""

import time
from datetime import datetime
from nba_api.stats.endpoints import (
    playercareerstats,
    playergamelog,
    commonteamroster,
    commonplayerinfo,
    leaguedashplayerstats,
    leaguedashplayerclutch,
    leaguedashplayershotlocations,
    leagueseasonmatchups,
)
from nba_api.stats.static import players, teams


def _current_season() -> str:
    """Get the current NBA season string (e.g., '2025-26').

    NBA seasons start in October, so Oct-Dec belongs to the new season year.
    """
    now = datetime.now()
    year = now.year if now.month >= 10 else now.year - 1
    return f"{year}-{str(year + 1)[-2:]}"


# Mapping of user-friendly stat names to DataFrame column names
STAT_COLUMNS = {
    "pts": "PTS", "ppg": "PTS",
    "ast": "AST", "apg": "AST",
    "reb": "REB", "rpg": "REB",
    "stl": "STL", "spg": "STL",
    "blk": "BLK", "bpg": "BLK",
    "fg_pct": "FG_PCT", "fg%": "FG_PCT",
    "fg3_pct": "FG3_PCT", "3pt%": "FG3_PCT", "3pt": "FG3_PCT",
    "ft_pct": "FT_PCT", "ft%": "FT_PCT",
    "min": "MIN", "mpg": "MIN",
    "fgm": "FGM", "fga": "FGA",
    "fg3m": "FG3M", "fg3a": "FG3A",
    "ftm": "FTM", "fta": "FTA",
    "tov": "TOV", "pf": "PF",
    "plus_minus": "PLUS_MINUS",
    "stocks": "STOCKS",
}

# Stats that require measure_type_detailed_defense="Advanced"
ADVANCED_STAT_COLUMNS = {
    "def_rating": "DEF_RATING", "drtg": "DEF_RATING", "def_rtg": "DEF_RATING",
    "off_rating": "OFF_RATING", "ortg": "OFF_RATING", "off_rtg": "OFF_RATING",
    "net_rating": "NET_RATING", "nrtg": "NET_RATING", "net_rtg": "NET_RATING",
    "ts_pct": "TS_PCT", "ts%": "TS_PCT",
    "usg_pct": "USG_PCT", "usg": "USG_PCT",
    "pie": "PIE",
}

# Advanced stats where lower = better (ascending sort)
LOWER_IS_BETTER = {"DEF_RATING"}


def _find_player_id(player_name: str) -> dict:
    """Find player ID from name."""
    # Try exact match first
    player_list = players.find_players_by_full_name(player_name)

    if not player_list:
        # Try partial match
        all_players = players.get_active_players()
        name_lower = player_name.lower()
        player_list = [
            p for p in all_players
            if name_lower in p['full_name'].lower()
        ]

    if not player_list:
        return {"error": f"Player '{player_name}' not found"}

    return player_list[0]


def _find_team_id(team_name: str) -> dict:
    """Find team ID from name or abbreviation."""
    all_teams = teams.get_teams()

    name_lower = team_name.lower()
    for team in all_teams:
        if (name_lower == team['abbreviation'].lower() or
            name_lower in team['full_name'].lower() or
            name_lower in team['nickname'].lower()):
            return team

    return {"error": f"Team '{team_name}' not found"}


def get_player_info(player_name: str) -> dict:
    """
    Get biographical info for an NBA player (height, weight, draft, college, etc.).

    Args:
        player_name: Player name (e.g., "Tyrese Maxey")

    Returns:
        Dict with bio info or error
    """
    player = _find_player_id(player_name)
    if "error" in player:
        return player

    player_id = player['id']

    try:
        time.sleep(0.6)  # Rate limiting
        info = commonplayerinfo.CommonPlayerInfo(player_id=player_id)
        df = info.common_player_info.get_data_frame()

        if df.empty:
            return {"error": f"No info found for {player_name}"}

        row = df.iloc[0]

        draft_year = row.get('DRAFT_YEAR', 'Undrafted')
        draft_round = row.get('DRAFT_ROUND', '')
        draft_number = row.get('DRAFT_NUMBER', '')
        if draft_year and draft_year != 'Undrafted':
            draft_str = f"{draft_year} R{draft_round} Pick {draft_number}"
        else:
            draft_str = "Undrafted"

        return {
            "player": f"{row['FIRST_NAME']} {row['LAST_NAME']}",
            "player_id": player_id,
            "team": row.get('TEAM_ABBREVIATION', ''),
            "position": row.get('POSITION', ''),
            "height": row.get('HEIGHT', ''),
            "weight": row.get('WEIGHT', ''),
            "birthdate": row.get('BIRTHDATE', ''),
            "country": row.get('COUNTRY', ''),
            "school": row.get('SCHOOL', ''),
            "draft": draft_str,
            "years_pro": int(row.get('SEASON_EXP', 0)),
            "jersey": row.get('JERSEY', ''),
        }

    except Exception as e:
        return {"error": f"Failed to fetch player info: {str(e)}"}


def get_player_stats(player_name: str, season: str = None) -> dict:
    """
    Get season statistics for an NBA player.

    Args:
        player_name: Player name (e.g., "Tyrese Maxey")
        season: Optional season string (e.g., "2023-24"). If omitted, returns
                the most recent season with games played.

    Returns:
        Dict with season stats + career_summary, or error
    """
    player = _find_player_id(player_name)
    if "error" in player:
        return player

    player_id = player['id']

    try:
        time.sleep(0.6)  # Rate limiting
        career = playercareerstats.PlayerCareerStats(player_id=player_id)
        df = career.get_data_frames()[0]

        if df.empty:
            return {"error": f"No stats found for {player_name}"}

        # Build career summary (all seasons at a glance)
        career_summary = []
        for _, row in df.iterrows():
            gp = int(row['GP'])
            if gp == 0:
                continue
            career_summary.append({
                "season": row['SEASON_ID'],
                "team": row['TEAM_ABBREVIATION'],
                "gp": gp,
                "ppg": round(row['PTS'] / gp, 1),
                "apg": round(row['AST'] / gp, 1),
                "rpg": round(row['REB'] / gp, 1),
                "mpg": round(row['MIN'] / gp, 1),
            })

        # Select the target season row
        if season:
            match = df[df['SEASON_ID'] == season]
            if match.empty:
                available = [r['SEASON_ID'] for _, r in df.iterrows()]
                return {"error": f"No stats for {player_name} in {season}. Available seasons: {', '.join(available)}"}
            target = match.iloc[0]
        else:
            # Default: most recent season with games played
            played = df[df['GP'] > 0]
            if played.empty:
                return {"error": f"No games played for {player_name}"}
            target = played.iloc[-1]

        games = int(target['GP'])
        if games == 0:
            return {"error": f"No games played in {target['SEASON_ID']} for {player_name}"}

        return {
            "player": player['full_name'],
            "player_id": player_id,
            "team": target['TEAM_ABBREVIATION'],
            "season": target['SEASON_ID'],
            "games": games,
            "ppg": round(target['PTS'] / games, 1),
            "apg": round(target['AST'] / games, 1),
            "rpg": round(target['REB'] / games, 1),
            "spg": round(target['STL'] / games, 1),
            "bpg": round(target['BLK'] / games, 1),
            "fg_pct": round(target['FG_PCT'] * 100, 1) if target['FG_PCT'] else 0,
            "fg3_pct": round(target['FG3_PCT'] * 100, 1) if target['FG3_PCT'] else 0,
            "ft_pct": round(target['FT_PCT'] * 100, 1) if target['FT_PCT'] else 0,
            "mpg": round(target['MIN'] / games, 1),
            "career_summary": career_summary,
        }

    except Exception as e:
        return {"error": f"Failed to fetch stats: {str(e)}"}


def get_game_log(player_name: str, num_games: int = 10, season: str = None) -> dict:
    """
    Get recent game log for a player.

    Args:
        player_name: Player name
        num_games: Number of recent games to return
        season: Optional season string (e.g., "2023-24"). Defaults to current season.

    Returns:
        Dict with game log or error
    """
    player = _find_player_id(player_name)
    if "error" in player:
        return player

    player_id = player['id']

    try:
        time.sleep(0.6)  # Rate limiting
        target_season = season if season else _current_season()
        log = playergamelog.PlayerGameLog(player_id=player_id, season=target_season)
        df = log.get_data_frames()[0]

        if df.empty:
            return {"error": f"No game log found for {player_name} in {target_season}"}

        # Take most recent N games
        recent = df.head(num_games)

        games = []
        for _, row in recent.iterrows():
            games.append({
                "date": row['GAME_DATE'],
                "matchup": row['MATCHUP'],
                "result": row['WL'],
                "min": int(row['MIN']) if row['MIN'] else 0,
                "pts": int(row['PTS']),
                "ast": int(row['AST']),
                "reb": int(row['REB']),
                "stl": int(row['STL']),
                "blk": int(row['BLK']),
                "fg": f"{int(row['FGM'])}/{int(row['FGA'])}",
                "fg3": f"{int(row['FG3M'])}/{int(row['FG3A'])}",
                "ft": f"{int(row['FTM'])}/{int(row['FTA'])}",
                "plus_minus": int(row['PLUS_MINUS']) if row['PLUS_MINUS'] else 0
            })

        return {
            "player": player['full_name'],
            "season": target_season,
            "num_games": len(games),
            "games": games
        }

    except Exception as e:
        return {"error": f"Failed to fetch game log: {str(e)}"}


def get_team_roster(team_name: str) -> dict:
    """
    Get current roster for a team.

    Args:
        team_name: Team name or abbreviation

    Returns:
        Dict with roster or error
    """
    team = _find_team_id(team_name)
    if "error" in team:
        return team

    team_id = team['id']

    try:
        time.sleep(0.6)  # Rate limiting
        roster = commonteamroster.CommonTeamRoster(team_id=team_id)
        df = roster.get_data_frames()[0]

        if df.empty:
            return {"error": f"No roster found for {team_name}"}

        players_list = []
        for _, row in df.iterrows():
            players_list.append({
                "name": row['PLAYER'],
                "number": row['NUM'],
                "position": row['POSITION'],
                "height": row['HEIGHT'],
                "weight": row['WEIGHT'],
                "age": row['AGE'],
                "experience": row['EXP']
            })

        return {
            "team": team['full_name'],
            "team_abbrev": team['abbreviation'],
            "player_count": len(players_list),
            "players": players_list
        }

    except Exception as e:
        return {"error": f"Failed to fetch roster: {str(e)}"}


def _add_computed_columns(df):
    """Add derived stat columns (e.g., STOCKS = STL + BLK) to a DataFrame."""
    df["STOCKS"] = df["STL"] + df["BLK"]
    return df


def _safe_float(row, col, default=0):
    """Safely extract a float from a row, returning default if missing."""
    if col not in row.index:
        return default
    val = row[col]
    if val is None or (isinstance(val, float) and val != val):  # NaN check
        return default
    return float(val)


def _extract_player_row(row) -> dict:
    """Extract stat fields from a league dash DataFrame row.

    Handles both Base and Advanced measure types gracefully.
    """
    result = {
        "player": row["PLAYER_NAME"],
        "team": row.get("TEAM_ABBREVIATION", ""),
        "gp": int(row["GP"]),
        "min": round(_safe_float(row, "MIN"), 1),
    }

    # Base stats (present in Base measure type)
    for key, col in [("pts", "PTS"), ("ast", "AST"), ("reb", "REB"),
                     ("stl", "STL"), ("blk", "BLK"),
                     ("fgm", "FGM"), ("fga", "FGA"),
                     ("fg3m", "FG3M"), ("fg3a", "FG3A"),
                     ("ftm", "FTM"), ("fta", "FTA")]:
        if col in row.index:
            result[key] = round(_safe_float(row, col), 1)

    # Percentage stats (multiply by 100 for display)
    for key, col in [("fg_pct", "FG_PCT"), ("fg3_pct", "FG3_PCT"), ("ft_pct", "FT_PCT")]:
        if col in row.index:
            result[key] = round(_safe_float(row, col) * 100, 1)

    # Plus/minus
    if "PLUS_MINUS" in row.index:
        result["plus_minus"] = round(_safe_float(row, "PLUS_MINUS"), 1)

    # Computed: stocks
    if "STOCKS" in row.index:
        result["stocks"] = round(_safe_float(row, "STOCKS"), 1)
    elif "STL" in row.index and "BLK" in row.index:
        result["stocks"] = round(_safe_float(row, "STL") + _safe_float(row, "BLK"), 1)

    # Advanced stats (present in Advanced measure type)
    for key, col in [("def_rating", "DEF_RATING"), ("off_rating", "OFF_RATING"),
                     ("net_rating", "NET_RATING"), ("ts_pct", "TS_PCT"),
                     ("usg_pct", "USG_PCT"), ("pie", "PIE")]:
        if col in row.index:
            result[key] = round(_safe_float(row, col), 1)

    return result


def get_league_leaders(stat: str = "pts", player_name: str = None,
                       min_gp: int = 20, min_mpg: float = 0, limit: int = 10) -> dict:
    """
    Get league-wide stat leaders for the full season, or a single player's rank.

    Supports both base stats (pts, reb, stl, stocks, etc.) and advanced stats
    (def_rating, off_rating, net_rating, ts_pct, usg_pct, pie).

    Args:
        stat: Stat to sort by (pts, ast, reb, blk, stl, stocks, def_rating, etc.)
        player_name: Optional player name filter
        min_gp: Minimum games played (default 20)
        min_mpg: Minimum minutes per game filter (default 0, useful for advanced stats)
        limit: Number of results to return (default 10)

    Returns:
        Dict with ranked player list or single player stats, or error
    """
    is_advanced = stat.lower() in ADVANCED_STAT_COLUMNS
    sort_col = ADVANCED_STAT_COLUMNS.get(stat.lower()) if is_advanced else STAT_COLUMNS.get(stat.lower())

    if not sort_col:
        return {"error": f"Unknown stat '{stat}'. Try: pts, ast, reb, blk, stl, stocks, def_rating, off_rating, net_rating, ts_pct, etc."}

    ascending = sort_col in LOWER_IS_BETTER

    try:
        time.sleep(0.6)
        kwargs = {
            "season": _current_season(),
            "per_mode_detailed": "PerGame",
        }
        if is_advanced:
            kwargs["measure_type_detailed_defense"] = "Advanced"

        data = leaguedashplayerstats.LeagueDashPlayerStats(**kwargs)
        df = data.get_data_frames()[0]

        if df.empty:
            return {"error": "No league data available"}

        if not is_advanced:
            df = _add_computed_columns(df)

        # Filter minimum games played and minutes
        df = df[df["GP"] >= min_gp]
        if min_mpg > 0:
            df = df[df["MIN"] >= min_mpg]

        if player_name:
            name_lower = player_name.lower()
            match = df[df["PLAYER_NAME"].str.lower().str.contains(name_lower, na=False)]
            if match.empty:
                return {"error": f"Player '{player_name}' not found (or < {min_gp} GP)"}
            row = match.iloc[0]
            # Also compute rank
            ranked = df.sort_values(sort_col, ascending=ascending).reset_index(drop=True)
            rank_match = ranked[ranked["PLAYER_NAME"] == row["PLAYER_NAME"]]
            rank = int(rank_match.index[0]) + 1 if not rank_match.empty else None
            result = _extract_player_row(row)
            result["rank"] = rank
            result["ranked_by"] = stat
            return {"player": result}

        # League leaders — sort by requested stat
        if sort_col not in df.columns:
            return {"error": f"Column '{sort_col}' not found in data"}

        df = df.sort_values(sort_col, ascending=ascending).head(limit)
        players_list = []
        for rank, (_, row) in enumerate(df.iterrows(), 1):
            entry = _extract_player_row(row)
            entry["rank"] = rank
            players_list.append(entry)

        return {
            "stat": stat,
            "sort_column": sort_col,
            "min_gp": min_gp,
            "min_mpg": min_mpg,
            "lower_is_better": ascending,
            "count": len(players_list),
            "players": players_list,
        }

    except Exception as e:
        return {"error": f"Failed to fetch league leaders: {str(e)}"}


def get_quarter_stats(quarter: int, stat: str = "pts", player_name: str = None,
                      min_gp: int = 20, min_fga: int = 0, totals: bool = False,
                      limit: int = 10) -> dict:
    """
    Get per-quarter stats — league leaders or a single player breakdown.

    Args:
        quarter: Quarter number (1-4)
        stat: Stat to sort by (pts, fg3_pct, fg3m, ast, reb, etc.)
        player_name: Optional player name filter
        min_gp: Minimum games played (default 20)
        min_fga: Minimum field goal attempts in that quarter (default 0).
                 For 3PT stats, filters by FG3A; for FG stats, filters by FGA.
                 Only meaningful when totals=True.
        totals: If True, returns season totals instead of per-game averages.
                Use this when you need actual attempt counts (e.g., "min 50 3PA").
        limit: Number of results to return (default 10)

    Returns:
        Dict with player list or single player stats, or error
    """
    if quarter not in (1, 2, 3, 4):
        return {"error": "Quarter must be 1-4"}

    sort_col = STAT_COLUMNS.get(stat.lower())
    if not sort_col:
        return {"error": f"Unknown stat '{stat}'. Try: pts, ast, reb, fg3_pct, fg_pct, fg3m, fg3a, etc."}

    try:
        time.sleep(0.6)
        per_mode = "Totals" if totals else "PerGame"
        data = leaguedashplayerstats.LeagueDashPlayerStats(
            season=_current_season(),
            per_mode_detailed=per_mode,
            period=quarter,
        )
        df = data.get_data_frames()[0]

        if df.empty:
            return {"error": f"No Q{quarter} data available"}

        df = _add_computed_columns(df)

        # Filter minimum games played
        df = df[df["GP"] >= min_gp]

        # Filter by minimum attempts (for shooting stats)
        if min_fga > 0:
            # Determine which attempt column to use based on the stat
            if "FG3" in sort_col or stat.lower() in ("fg3_pct", "3pt%", "3pt", "fg3m", "fg3a"):
                attempt_col = "FG3A"
            else:
                attempt_col = "FGA"
            if attempt_col in df.columns:
                df = df[df[attempt_col] >= min_fga]

        if player_name:
            name_lower = player_name.lower()
            match = df[df["PLAYER_NAME"].str.lower().str.contains(name_lower, na=False)]
            if match.empty:
                return {"error": f"Player '{player_name}' not found in Q{quarter} stats (or < {min_gp} GP)"}
            row = match.iloc[0]
            return {
                "quarter": quarter,
                "totals": totals,
                "player": _extract_player_row(row),
            }

        # League leaders — sort descending by requested stat
        if sort_col not in df.columns:
            return {"error": f"Column '{sort_col}' not found in data"}

        df = df.sort_values(sort_col, ascending=False).head(limit)
        players_list = []
        for rank, (_, row) in enumerate(df.iterrows(), 1):
            entry = _extract_player_row(row)
            entry["rank"] = rank
            players_list.append(entry)

        return {
            "quarter": quarter,
            "stat": stat,
            "sort_column": sort_col,
            "min_gp": min_gp,
            "min_fga": min_fga,
            "totals": totals,
            "count": len(players_list),
            "players": players_list,
        }

    except Exception as e:
        return {"error": f"Failed to fetch Q{quarter} stats: {str(e)}"}


def get_clutch_stats(stat: str = "pts", player_name: str = None,
                     min_gp: int = 20, limit: int = 10) -> dict:
    """
    Get clutch time stats (last 5 minutes, within 5 points).

    Args:
        stat: Stat to sort by (pts, fg3_pct, ast, reb, etc.)
        player_name: Optional player name filter
        min_gp: Minimum games played (default 20)
        limit: Number of results to return (default 10)

    Returns:
        Dict with clutch leaders or single player stats, or error
    """
    sort_col = STAT_COLUMNS.get(stat.lower())
    if not sort_col:
        return {"error": f"Unknown stat '{stat}'. Try: pts, ast, reb, fg3_pct, fg_pct, etc."}

    try:
        time.sleep(0.6)
        data = leaguedashplayerclutch.LeagueDashPlayerClutch(
            season=_current_season(),
            per_mode_detailed="PerGame",
            clutch_time="Last 5 Minutes",
            ahead_behind="Ahead or Behind",
            point_diff=5,
        )
        df = data.get_data_frames()[0]

        if df.empty:
            return {"error": "No clutch data available"}

        df = _add_computed_columns(df)

        # Filter minimum games played
        df = df[df["GP"] >= min_gp]

        if player_name:
            name_lower = player_name.lower()
            match = df[df["PLAYER_NAME"].str.lower().str.contains(name_lower, na=False)]
            if match.empty:
                return {"error": f"Player '{player_name}' not found in clutch stats (or < {min_gp} GP)"}
            row = match.iloc[0]
            return {
                "definition": "Last 5 min, within 5 pts",
                "player": _extract_player_row(row),
            }

        # League leaders — sort descending
        if sort_col not in df.columns:
            return {"error": f"Column '{sort_col}' not found in data"}

        df = df.sort_values(sort_col, ascending=False).head(limit)
        players_list = [_extract_player_row(row) for _, row in df.iterrows()]

        return {
            "definition": "Last 5 min, within 5 pts",
            "stat": stat,
            "sort_column": sort_col,
            "min_gp": min_gp,
            "count": len(players_list),
            "players": players_list,
        }

    except Exception as e:
        return {"error": f"Failed to fetch clutch stats: {str(e)}"}


# Shot zone names as they appear in the multi-level DataFrame columns
SHOT_ZONES = {
    "left_corner_3": "Left Corner 3",
    "left_corner": "Left Corner 3",
    "right_corner_3": "Right Corner 3",
    "right_corner": "Right Corner 3",
    "corner_3": "Corner 3",
    "corner": "Corner 3",
    "above_the_break_3": "Above the Break 3",
    "above_the_break": "Above the Break 3",
    "top": "Above the Break 3",
    "mid_range": "Mid-Range",
    "midrange": "Mid-Range",
    "paint": "In The Paint (Non-RA)",
    "in_the_paint": "In The Paint (Non-RA)",
    "restricted_area": "Restricted Area",
    "rim": "Restricted Area",
}


def get_shot_zone_leaders(zone: str, player_name: str = None,
                          min_fga: int = 30, limit: int = 10) -> dict:
    """
    Get shooting leaders for a specific court zone, or a single player's
    zone-by-zone breakdown.

    Args:
        zone: Shot zone — 'left_corner_3', 'right_corner_3', 'corner_3',
              'above_the_break_3', 'mid_range', 'paint', 'restricted_area'.
              Use 'all' for a single player's full zone breakdown.
        player_name: Optional player name filter. When provided with zone='all',
                     returns all zones for that player.
        min_fga: Minimum total field goal attempts in that zone (default 30).
                 Filters out low-volume shooters.
        limit: Number of results to return (default 10)

    Returns:
        Dict with zone leaders or a player's zone breakdown, or error
    """
    want_all_zones = zone.lower() == "all"

    if not want_all_zones:
        zone_col = SHOT_ZONES.get(zone.lower())
        if not zone_col:
            valid = ", ".join(sorted(set(SHOT_ZONES.values())))
            return {"error": f"Unknown zone '{zone}'. Valid zones: {valid}"}

    try:
        # Fetch totals for volume filtering
        time.sleep(0.6)
        totals_data = leaguedashplayershotlocations.LeagueDashPlayerShotLocations(
            season=_current_season(),
            per_mode_detailed="Totals",
            distance_range="By Zone",
        )
        df = totals_data.get_data_frames()[0]

        if df.empty:
            return {"error": "No shot location data available"}

        # Single player, all zones breakdown
        if player_name and want_all_zones:
            name_lower = player_name.lower()
            mask = df[("", "PLAYER_NAME")].str.lower().str.contains(name_lower, na=False)
            match = df[mask]
            if match.empty:
                return {"error": f"Player '{player_name}' not found in shot data"}
            row = match.iloc[0]
            gp = int(row.get(("", "AGE"), 0))  # AGE is in the header; we need GP from elsewhere

            zones_data = []
            display_zones = [
                "Restricted Area", "In The Paint (Non-RA)", "Mid-Range",
                "Left Corner 3", "Right Corner 3", "Above the Break 3", "Corner 3",
            ]
            for z in display_zones:
                fgm = float(row.get((z, "FGM"), 0))
                fga = float(row.get((z, "FGA"), 0))
                pct = float(row.get((z, "FG_PCT"), 0))
                zones_data.append({
                    "zone": z,
                    "fgm": int(fgm),
                    "fga": int(fga),
                    "fg_pct": round(pct * 100, 1) if fga > 0 else 0,
                })

            return {
                "player": row[("", "PLAYER_NAME")],
                "team": row[("", "TEAM_ABBREVIATION")],
                "zones": zones_data,
            }

        # Single player, specific zone
        if player_name:
            name_lower = player_name.lower()
            mask = df[("", "PLAYER_NAME")].str.lower().str.contains(name_lower, na=False)
            match = df[mask]
            if match.empty:
                return {"error": f"Player '{player_name}' not found in shot data"}
            row = match.iloc[0]
            fgm = float(row.get((zone_col, "FGM"), 0))
            fga = float(row.get((zone_col, "FGA"), 0))
            pct = float(row.get((zone_col, "FG_PCT"), 0))
            return {
                "zone": zone_col,
                "player": row[("", "PLAYER_NAME")],
                "team": row[("", "TEAM_ABBREVIATION")],
                "fgm": int(fgm),
                "fga": int(fga),
                "fg_pct": round(pct * 100, 1) if fga > 0 else 0,
            }

        # League leaders for a zone — filter by min attempts, sort by FG_PCT
        fga_col = (zone_col, "FGA")
        pct_col = (zone_col, "FG_PCT")
        fgm_col = (zone_col, "FGM")

        filtered = df[df[fga_col] >= min_fga]

        if filtered.empty:
            return {"error": f"No players with {min_fga}+ attempts from {zone_col}"}

        filtered = filtered.sort_values(pct_col, ascending=False).head(limit)

        players_list = []
        for rank, (_, row) in enumerate(filtered.iterrows(), 1):
            players_list.append({
                "rank": rank,
                "player": row[("", "PLAYER_NAME")],
                "team": row[("", "TEAM_ABBREVIATION")],
                "fgm": int(row[fgm_col]),
                "fga": int(row[fga_col]),
                "fg_pct": round(float(row[pct_col]) * 100, 1),
            })

        return {
            "zone": zone_col,
            "min_fga": min_fga,
            "count": len(players_list),
            "players": players_list,
        }

    except Exception as e:
        return {"error": f"Failed to fetch shot zone data: {str(e)}"}


def _build_team_map() -> dict:
    """Build a player_id → team_abbreviation map from LeagueDashPlayerStats."""
    try:
        time.sleep(0.6)
        data = leaguedashplayerstats.LeagueDashPlayerStats(
            season=_current_season(),
            per_mode_detailed="Totals",
        )
        df = data.get_data_frames()[0]
        return dict(zip(df["PLAYER_ID"], df["TEAM_ABBREVIATION"]))
    except Exception:
        return {}


def _extract_matchup_row(row, team_map=None) -> dict:
    """Extract fields from a LeagueSeasonMatchups row."""
    fga = int(row["MATCHUP_FGA"])
    fg3a = int(row["MATCHUP_FG3A"])
    fta = int(row["MATCHUP_FTA"])
    result = {
        "off_player": row["OFF_PLAYER_NAME"],
        "def_player": row["DEF_PLAYER_NAME"],
        "gp": int(row["GP"]),
        "poss": round(float(row["PARTIAL_POSS"]), 1),
        "pts": int(row["PLAYER_PTS"]),
        "fgm": int(row["MATCHUP_FGM"]),
        "fga": fga,
        "fg_pct": round(float(row["MATCHUP_FG_PCT"]) * 100, 1) if fga > 0 else 0,
        "fg3m": int(row["MATCHUP_FG3M"]),
        "fg3a": fg3a,
        "fg3_pct": round(float(row["MATCHUP_FG3_PCT"]) * 100, 1) if fg3a > 0 else 0,
        "ftm": int(row["MATCHUP_FTM"]),
        "fta": fta,
        "ast": int(row["MATCHUP_AST"]),
        "tov": int(row["MATCHUP_TOV"]),
        "blk": int(row["MATCHUP_BLK"]),
    }
    if team_map:
        result["off_team"] = team_map.get(int(row["OFF_PLAYER_ID"]), "")
        result["def_team"] = team_map.get(int(row["DEF_PLAYER_ID"]), "")
    return result


def get_matchup_stats(player_name: str, vs_player: str = None,
                      mode: str = "offense", min_poss: float = 20,
                      limit: int = 10) -> dict:
    """
    Get player matchup stats — who defends a player, or who a player defends.

    Args:
        player_name: The primary player to look up
        vs_player: Optional specific opponent to filter to
        mode: 'offense' = who defends this player (default),
              'defense' = who does this player defend
        min_poss: Minimum partial possessions for the matchup (default 20)
        limit: Number of matchups to return (default 10)

    Returns:
        Dict with matchup data or error
    """
    player = _find_player_id(player_name)
    if "error" in player:
        return player

    player_id = player["id"]

    try:
        time.sleep(0.6)
        kwargs = {
            "season": _current_season(),
            "per_mode_simple": "Totals",
        }
        if mode == "offense":
            kwargs["off_player_id_nullable"] = player_id
        else:
            kwargs["def_player_id_nullable"] = player_id

        data = leagueseasonmatchups.LeagueSeasonMatchups(**kwargs)
        df = data.get_data_frames()[0]

        if df.empty:
            return {"error": f"No matchup data found for {player_name}"}

        # Build player_id → team map for enrichment
        team_map = _build_team_map()

        # Filter to specific opponent if requested
        if vs_player:
            vs = _find_player_id(vs_player)
            if "error" in vs:
                # Fall back to name search in the DataFrame
                vs_lower = vs_player.lower()
                if mode == "offense":
                    df = df[df["DEF_PLAYER_NAME"].str.lower().str.contains(vs_lower, na=False)]
                else:
                    df = df[df["OFF_PLAYER_NAME"].str.lower().str.contains(vs_lower, na=False)]
            else:
                if mode == "offense":
                    df = df[df["DEF_PLAYER_ID"] == vs["id"]]
                else:
                    df = df[df["OFF_PLAYER_ID"] == vs["id"]]

            if df.empty:
                return {"error": f"No matchup data between {player_name} and {vs_player}"}

            row = df.iloc[0]
            return {
                "mode": mode,
                "matchup": _extract_matchup_row(row, team_map),
            }

        # Filter by minimum possessions and sort
        df = df[df["PARTIAL_POSS"] >= min_poss]

        if df.empty:
            return {"error": f"No matchups with {min_poss}+ possessions for {player_name}"}

        df = df.sort_values("PARTIAL_POSS", ascending=False).head(limit)

        matchups = []
        for rank, (_, row) in enumerate(df.iterrows(), 1):
            entry = _extract_matchup_row(row, team_map)
            entry["rank"] = rank
            matchups.append(entry)

        return {
            "player": player["full_name"],
            "mode": mode,
            "description": f"Who defends {player['full_name']}" if mode == "offense" else f"Who {player['full_name']} defends",
            "min_poss": min_poss,
            "count": len(matchups),
            "matchups": matchups,
        }

    except Exception as e:
        return {"error": f"Failed to fetch matchup data: {str(e)}"}


def get_game_matchups(game_id: str, player_name: str = None) -> dict:
    """
    Get player-vs-player matchup data for a specific game.

    Args:
        game_id: NBA game ID (e.g., '0022500742')
        player_name: Optional player name to filter matchups for

    Returns:
        Dict with per-game matchup data or error
    """
    from nba_api.stats.endpoints import BoxScoreMatchupsV3

    try:
        time.sleep(0.6)
        data = BoxScoreMatchupsV3(game_id=game_id)
        df = data.get_data_frames()[0]

        if df.empty:
            return {"error": f"No matchup data found for game {game_id}"}

        # Filter by player if specified
        if player_name:
            name_lower = player_name.lower()
            # Check both offense and defense columns
            mask = (
                df["familyNameOff"].str.lower().str.contains(name_lower, na=False) |
                df["firstNameOff"].str.lower().str.contains(name_lower, na=False) |
                df["familyNameDef"].str.lower().str.contains(name_lower, na=False) |
                df["firstNameDef"].str.lower().str.contains(name_lower, na=False)
            )
            df = df[mask]

            if df.empty:
                return {"error": f"No matchups found for '{player_name}' in game {game_id}"}

        # Build matchup list
        matchups = []
        for _, row in df.iterrows():
            off_name = f"{row.get('firstNameOff', '')} {row.get('familyNameOff', '')}"
            def_name = f"{row.get('firstNameDef', '')} {row.get('familyNameDef', '')}"
            poss = row.get("partialPossessions", 0)
            fgm = row.get("matchupFieldGoalsMade", 0)
            fga = row.get("matchupFieldGoalsAttempted", 0)
            fg3m = row.get("matchupThreePointersMade", 0)
            fg3a = row.get("matchupThreePointersAttempted", 0)

            matchups.append({
                "off_player": off_name.strip(),
                "def_player": def_name.strip(),
                "off_team": row.get("teamTricode", ""),
                "poss": round(float(poss), 1) if poss else 0,
                "pts": int(row.get("playerPoints", 0)),
                "fgm": int(fgm),
                "fga": int(fga),
                "fg_pct": round(fgm / fga * 100, 1) if fga > 0 else 0,
                "fg3m": int(fg3m),
                "fg3a": int(fg3a),
                "fg3_pct": round(fg3m / fg3a * 100, 1) if fg3a > 0 else 0,
            })

        # Sort by possessions descending
        matchups.sort(key=lambda x: x["poss"], reverse=True)

        return {
            "game_id": game_id,
            "player_filter": player_name,
            "count": len(matchups),
            "matchups": matchups[:25],  # Limit to top 25 to avoid huge responses
        }

    except Exception as e:
        return {"error": f"Failed to fetch game matchups: {str(e)}"}
